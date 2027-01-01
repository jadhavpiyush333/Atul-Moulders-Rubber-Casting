import secrets
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_numeric_otp,
    hash_token,
    hmac_otp,
    utc_now,
    verify_hmac_otp,
)
from app.deps.auth import AuthPrincipal, require_customer, require_customer_registration
from app.models.phase1 import (
    AuditLog,
    ConsentRecord,
    Customer,
    CustomerProfile,
    OtpChallenge,
    PolicyVersion,
)
from app.schemas.phase1 import (
    CustomerAuthResponse,
    CustomerOnboardingRequest,
    CustomerOtpSendRequest,
    CustomerOtpVerifyRequest,
)
from app.services.otp_provider import Msg91ProviderError, send_sms_otp, verify_msg91_access_token

router = APIRouter(tags=["customer-auth"])


def _check_customer_client(x_app_client: str | None) -> None:
    settings = get_settings()
    if settings.ENFORCE_APP_CLIENT_HEADER and x_app_client != settings.CUSTOMER_APP_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer application client identity required.",
        )


@router.post("/v1/auth/customer/otp/send")
async def send_customer_otp(
    payload: CustomerOtpSendRequest,
    request: Request,
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    _check_customer_client(x_app_client)
    settings = get_settings()
    if settings.OTP_PROVIDER == "msg91":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Use the MSG91 mobile widget to send and verify the OTP.",
        )
    now = utc_now()
    client_ip = request.client.host if request.client else None
    mobile_fingerprint = hmac_otp(
        payload.mobile_e164,
        "REGISTRATION_RATE_LIMIT",
        "LOGIN_REGISTER",
    )
    one_hour_ago = now - timedelta(hours=1)
    mobile_attempts = (
        await db.execute(
            select(func.count(AuditLog.id)).where(
                AuditLog.action == "CUSTOMER_OTP_SEND_ATTEMPT",
                AuditLog.resource_id == mobile_fingerprint,
                AuditLog.created_at >= one_hour_ago,
            )
        )
    ).scalar_one()
    ip_attempts = 0
    if client_ip is not None:
        ip_attempts = (
            await db.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action == "CUSTOMER_OTP_SEND_ATTEMPT",
                    AuditLog.ip_address == client_ip,
                    AuditLog.created_at >= one_hour_ago,
                )
            )
        ).scalar_one()
    if (
        mobile_attempts >= settings.OTP_RATE_LIMIT_PER_HOUR
        or ip_attempts >= settings.OTP_IP_RATE_LIMIT_PER_HOUR
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="OTP request limit reached. Please try again later.",
        )
    await record_audit_log(
        db,
        actor_id=None,
        actor_role="GUEST",
        app_client=x_app_client,
        action="CUSTOMER_OTP_SEND_ATTEMPT",
        resource_type="customer_otp",
        resource_id=mobile_fingerprint,
        ip_address=client_ip,
    )
    await db.commit()

    latest = (
        await db.execute(
            select(OtpChallenge)
            .where(
                OtpChallenge.mobile_e164 == payload.mobile_e164,
                OtpChallenge.purpose == "LOGIN_REGISTER",
            )
            .order_by(OtpChallenge.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if latest is not None:
        created = latest.created_at.replace(tzinfo=now.tzinfo)
        if (now - created).total_seconds() < settings.OTP_RESEND_COOLDOWN_SECONDS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Please wait before requesting another OTP.",
            )

    one_hour_ago = now - timedelta(hours=1)
    recent_count = (
        await db.execute(
            select(func.count(OtpChallenge.id)).where(
                OtpChallenge.mobile_e164 == payload.mobile_e164,
                OtpChallenge.created_at >= one_hour_ago,
            )
        )
    ).scalar_one()

    if recent_count >= settings.OTP_RATE_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Hourly OTP limit reached for this mobile number.",
        )

    otp_code = generate_numeric_otp(6)
    challenge = OtpChallenge(
        id=str(uuid.uuid4()),
        mobile_e164=payload.mobile_e164,
        purpose="LOGIN_REGISTER",
        otp_hmac_hash=hmac_otp(otp_code, payload.mobile_e164, "LOGIN_REGISTER"),
        max_attempts=settings.OTP_MAX_ATTEMPTS,
        expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
        request_ip=request.client.host if request.client else None,
    )
    db.add(challenge)
    await db.commit()

    dispatch = await send_sms_otp(payload.mobile_e164, otp_code)
    return {
        "sent": dispatch.delivered,
        "provider": dispatch.provider,
        "expires_in_seconds": settings.OTP_TTL_SECONDS,
    }


@router.post("/v1/auth/customer/otp/verify", response_model=CustomerAuthResponse)
async def verify_customer_otp(
    payload: CustomerOtpVerifyRequest,
    request: Request,
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> CustomerAuthResponse:
    _check_customer_client(x_app_client)
    now = utc_now()

    if get_settings().OTP_PROVIDER == "msg91":
        if payload.access_token is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MSG91 access token is required.")

        token_hash = hash_token(payload.access_token)
        replay_id = str(uuid.uuid5(uuid.NAMESPACE_URL, token_hash))
        mobile_fingerprint = hmac_otp(payload.mobile_e164, "MSG91_RATE_LIMIT", "LOGIN_REGISTER")
        one_hour_ago = now - timedelta(hours=1)
        attempts = (
            await db.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action == "CUSTOMER_MSG91_VERIFY_ATTEMPT",
                    AuditLog.resource_id == mobile_fingerprint,
                    AuditLog.created_at >= one_hour_ago,
                )
            )
        ).scalar_one()
        client_ip = request.client.host if request.client else None
        ip_attempts = 0
        if client_ip is not None:
            ip_attempts = (
                await db.execute(
                    select(func.count(AuditLog.id)).where(
                        AuditLog.action == "CUSTOMER_MSG91_VERIFY_ATTEMPT",
                        AuditLog.ip_address == client_ip,
                        AuditLog.created_at >= one_hour_ago,
                    )
                )
            ).scalar_one()
        if max(attempts, ip_attempts) >= get_settings().OTP_RATE_LIMIT_PER_HOUR:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Hourly OTP verification limit reached for this mobile number.",
            )

        await record_audit_log(
            db,
            actor_id=None,
            actor_role="GUEST",
            app_client=x_app_client,
            action="CUSTOMER_MSG91_VERIFY_ATTEMPT",
            resource_type="customer_otp",
            resource_id=mobile_fingerprint,
            ip_address=client_ip,
        )
        await db.commit()

        async def record_msg91_outcome(action: str) -> None:
            await record_audit_log(
                db,
                actor_id=None,
                actor_role="GUEST",
                app_client=x_app_client,
                action=action,
                resource_type="customer_otp",
                resource_id=mobile_fingerprint,
                ip_address=client_ip,
            )
            await db.commit()

        if await db.get(OtpChallenge, replay_id) is not None:
            await record_msg91_outcome("CUSTOMER_MSG91_VERIFY_REJECTED")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OTP token was already used.")

        try:
            verification = await verify_msg91_access_token(payload.access_token)
        except Msg91ProviderError as exc:
            await record_msg91_outcome("CUSTOMER_MSG91_VERIFY_ERROR")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OTP verification service is unavailable.",
            ) from exc

        if not verification.verified or verification.mobile_e164 != payload.mobile_e164:
            await record_msg91_outcome("CUSTOMER_MSG91_VERIFY_REJECTED")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MSG91 could not verify this mobile number.",
            )

        db.add(
            OtpChallenge(
                id=replay_id,
                mobile_e164=payload.mobile_e164,
                purpose="LOGIN_REGISTER",
                otp_hmac_hash=token_hash,
                max_attempts=get_settings().OTP_MAX_ATTEMPTS,
                expires_at=now + timedelta(seconds=get_settings().OTP_TTL_SECONDS),
                consumed_at=now,
                request_ip=request.client.host if request.client else None,
            )
        )
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            await record_msg91_outcome("CUSTOMER_MSG91_VERIFY_REJECTED")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="OTP token was already used.")
    else:
        if payload.otp is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP is required.")

        now = utc_now()
        client_ip = request.client.host if request.client else None
        mobile_fingerprint = hmac_otp(
            payload.mobile_e164,
            "OTP_VERIFY_RATE_LIMIT",
            "LOGIN_REGISTER",
        )
        one_hour_ago = now - timedelta(hours=1)
        mobile_attempts = (
            await db.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action == "CUSTOMER_OTP_VERIFY_ATTEMPT",
                    AuditLog.resource_id == mobile_fingerprint,
                    AuditLog.created_at >= one_hour_ago,
                )
            )
        ).scalar_one()
        ip_attempts = 0
        if client_ip is not None:
            ip_attempts = (
                await db.execute(
                    select(func.count(AuditLog.id)).where(
                        AuditLog.action == "CUSTOMER_OTP_VERIFY_ATTEMPT",
                        AuditLog.ip_address == client_ip,
                        AuditLog.created_at >= one_hour_ago,
                    )
                )
            ).scalar_one()
        settings = get_settings()
        if (
            mobile_attempts >= settings.OTP_RATE_LIMIT_PER_HOUR
            or ip_attempts >= settings.OTP_IP_RATE_LIMIT_PER_HOUR
        ):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="OTP verification limit reached. Please try again later.",
            )
        await record_audit_log(
            db,
            actor_id=None,
            actor_role="GUEST",
            app_client=x_app_client,
            action="CUSTOMER_OTP_VERIFY_ATTEMPT",
            resource_type="customer_otp",
            resource_id=mobile_fingerprint,
            ip_address=client_ip,
        )
        await db.commit()

        challenge = (
            await db.execute(
                select(OtpChallenge)
                .where(
                    OtpChallenge.mobile_e164 == payload.mobile_e164,
                    OtpChallenge.purpose == "LOGIN_REGISTER",
                    OtpChallenge.consumed_at.is_(None),
                )
                .order_by(OtpChallenge.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        if challenge is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active OTP challenge found.")

        if challenge.expires_at.replace(tzinfo=now.tzinfo) < now:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired.")

        if challenge.attempts >= challenge.max_attempts:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Maximum OTP attempts exceeded.")

        challenge.attempts += 1
        if not verify_hmac_otp(payload.otp, payload.mobile_e164, "LOGIN_REGISTER", challenge.otp_hmac_hash):
            await db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid OTP.")

        challenge.consumed_at = now

    customer = (
        await db.execute(select(Customer).where(Customer.mobile_e164 == payload.mobile_e164))
    ).scalar_one_or_none()

    if customer is None:
        customer = Customer(
            id=str(uuid.uuid4()),
            customer_code=f"AMC-{secrets.token_hex(4).upper()}",
            mobile_e164=payload.mobile_e164,
            status="PENDING",
            preferred_language="en",
        )
        db.add(customer)
        await db.flush()
    elif customer.status in ("REJECTED", "SUSPENDED", "ANONYMIZED_DELETED"):
        await db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer account is disabled.")

    await record_audit_log(
        db,
        actor_id=customer.id,
        actor_role="CUSTOMER",
        app_client=x_app_client,
        action="CUSTOMER_OTP_VERIFIED",
        resource_type="customer",
        resource_id=customer.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    if customer.status == "APPROVED":
        token = create_access_token(
            subject=customer.id,
            role="CUSTOMER",
            token_type="customer_access",
            audience=get_settings().JWT_CUSTOMER_AUDIENCE,
            aal="aal1",
            extra_claims={
                "customer_code": customer.customer_code,
                "authorization_version": customer.authorization_version,
            },
        )
        onboarding_required = False
    else:
        token = create_access_token(
            subject=customer.id,
            role="CUSTOMER",
            token_type="customer_registration",
            audience=get_settings().JWT_CUSTOMER_AUDIENCE,
            aal="aal1",
            expires_minutes=5,
            extra_claims={
                "customer_code": customer.customer_code,
                "authorization_version": customer.authorization_version,
            },
        )
        onboarding_required = True
    return CustomerAuthResponse(
        access_token=token,
        customer_id=customer.id,
        customer_code=customer.customer_code,
        status=customer.status,
        onboarding_required=onboarding_required,
    )


@router.post("/v1/customer/onboarding")
async def complete_customer_onboarding(
    payload: CustomerOnboardingRequest,
    request: Request,
    principal: AuthPrincipal = Depends(require_customer_registration),
    db: AsyncSession = Depends(get_db),
) -> dict:
    customer = (await db.execute(select(Customer).where(Customer.id == principal.user_id))).scalar_one()

    existing_profile = (
        await db.execute(select(CustomerProfile).where(CustomerProfile.customer_id == customer.id))
    ).scalar_one_or_none()

    submitted_profile = {
        "preferred_language": payload.preferred_language,
        "full_name": payload.full_name,
        "shop_name": payload.shop_name,
        "shop_address_line1": payload.shop_address_line1,
        "shop_address_line2": payload.shop_address_line2,
        "landmark": payload.landmark,
        "city": payload.city,
        "state": payload.state,
        "pin_code": payload.pin_code,
        "country": payload.country,
        "email": str(payload.email) if payload.email else None,
    }

    if existing_profile is not None:
        needed_ids = {
            payload.privacy_policy_version_id,
            payload.terms_version_id,
            payload.core_notice_version_id,
        }
        if payload.marketing_notice_version_id:
            needed_ids.add(payload.marketing_notice_version_id)
        policies = (
            await db.execute(select(PolicyVersion).where(PolicyVersion.id.in_(needed_ids)))
        ).scalars().all()
        if len(policies) != len(needed_ids):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid policy version ID supplied.")
        existing_profile_values = {
            "preferred_language": customer.preferred_language,
            "full_name": existing_profile.full_name,
            "shop_name": existing_profile.shop_name,
            "shop_address_line1": existing_profile.shop_address_line1,
            "shop_address_line2": existing_profile.shop_address_line2,
            "landmark": existing_profile.landmark,
            "city": existing_profile.city,
            "state": existing_profile.state,
            "pin_code": existing_profile.pin_code,
            "country": existing_profile.country,
            "email": existing_profile.email,
        }
        if existing_profile_values != submitted_profile:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Registration retry conflicts with the existing registration.",
            )

        if customer.status != "APPROVED":
            customer.status = "APPROVED"
            await record_audit_log(
                db,
                actor_id=customer.id,
                actor_role="CUSTOMER",
                app_client=principal.app_client,
                action="CUSTOMER_ONBOARDING_COMPLETED",
                resource_type="customer",
                resource_id=customer.id,
                after_state={"status": "APPROVED"},
            )
        await db.commit()
        token = create_access_token(
            subject=customer.id,
            role="CUSTOMER",
            token_type="customer_access",
            audience=get_settings().JWT_CUSTOMER_AUDIENCE,
            aal="aal1",
            extra_claims={
                "customer_code": customer.customer_code,
                "authorization_version": customer.authorization_version,
            },
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "status": "APPROVED",
            "customer_id": customer.id,
        }

    # Validate referenced policy versions exist
    needed_ids = {
        payload.privacy_policy_version_id,
        payload.terms_version_id,
        payload.core_notice_version_id,
    }
    if payload.marketing_notice_version_id:
        needed_ids.add(payload.marketing_notice_version_id)

    policies = (
        await db.execute(select(PolicyVersion).where(PolicyVersion.id.in_(needed_ids)))
    ).scalars().all()
    if len(policies) != len(needed_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid policy version ID supplied.")

    meta = {"ip": request.client.host if request.client else None}

    # Always record separate acknowledgement vs consent events
    db.add(
        ConsentRecord(
            customer_id=customer.id,
            policy_version_id=payload.privacy_policy_version_id,
            consent_type="PRIVACY_POLICY_ACK",
            action="GRANTED" if payload.privacy_policy_ack else "REJECTED",
            language_shown=payload.preferred_language,
            client_meta=meta,
        )
    )
    db.add(
        ConsentRecord(
            customer_id=customer.id,
            policy_version_id=payload.terms_version_id,
            consent_type="TERMS_ACCEPTANCE",
            action="GRANTED" if payload.terms_acceptance else "REJECTED",
            language_shown=payload.preferred_language,
            client_meta=meta,
        )
    )
    db.add(
        ConsentRecord(
            customer_id=customer.id,
            policy_version_id=payload.core_notice_version_id,
            consent_type="CORE_PROCESSING_CONSENT",
            action="GRANTED" if payload.core_processing_consent else "REJECTED",
            language_shown=payload.preferred_language,
            client_meta=meta,
        )
    )
    if payload.marketing_notice_version_id:
        db.add(
            ConsentRecord(
                customer_id=customer.id,
                policy_version_id=payload.marketing_notice_version_id,
                consent_type="MARKETING_CONSENT",
                action="GRANTED" if payload.marketing_consent else "REJECTED",
                language_shown=payload.preferred_language,
                client_meta=meta,
            )
        )

    # Block account activation if Privacy Policy Ack, Terms, or Core Processing Consent is rejected
    if not (payload.privacy_policy_ack and payload.terms_acceptance and payload.core_processing_consent):
        customer.status = "PENDING"
        await record_audit_log(
            db,
            actor_id=customer.id,
            actor_role="CUSTOMER",
            app_client=principal.app_client,
            action="CUSTOMER_ONBOARDING_CONSENT_REJECTED",
            resource_type="customer",
            resource_id=customer.id,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Required privacy acknowledgement, terms acceptance, and core processing consent are mandatory to activate an account. Guest browsing remains available.",
        )

    customer.preferred_language = payload.preferred_language
    customer.status = "APPROVED"

    profile = (
        await db.execute(select(CustomerProfile).where(CustomerProfile.customer_id == customer.id))
    ).scalar_one_or_none()
    if profile is None:
        profile = CustomerProfile(
            customer_id=customer.id,
            full_name=payload.full_name,
            shop_name=payload.shop_name,
            shop_address_line1=payload.shop_address_line1,
            shop_address_line2=payload.shop_address_line2,
            landmark=payload.landmark,
            city=payload.city,
            state=payload.state,
            pin_code=payload.pin_code,
            country=payload.country,
            email=str(payload.email) if payload.email else None,
        )
        db.add(profile)

    await record_audit_log(
        db,
        actor_id=customer.id,
        actor_role="CUSTOMER",
        app_client=principal.app_client,
        action="CUSTOMER_ONBOARDING_COMPLETED",
        resource_type="customer",
        resource_id=customer.id,
        after_state={"status": "APPROVED", "shop_name": payload.shop_name},
    )
    await db.commit()
    token = create_access_token(
        subject=customer.id,
        role="CUSTOMER",
        token_type="customer_access",
        audience=get_settings().JWT_CUSTOMER_AUDIENCE,
        aal="aal1",
        extra_claims={
            "customer_code": customer.customer_code,
            "authorization_version": customer.authorization_version,
        },
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "status": "APPROVED",
        "customer_id": customer.id,
    }
