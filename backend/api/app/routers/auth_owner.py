import secrets
import uuid
from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_token,
    utc_now,
    verify_password,
    verify_totp,
)
from app.deps.auth import AuthPrincipal, require_owner
from app.models.phase1 import Owner, OwnerLoginEvent, OwnerTrustedDevice
from app.schemas.phase1 import (
    OwnerLoginRequest,
    OwnerLoginResponse,
    OwnerMfaVerifyRequest,
    OwnerMfaVerifyResponse,
)

router = APIRouter(prefix="/v1/shop/auth", tags=["owner-auth"])


def _check_shop_client(x_app_client: str | None) -> None:
    settings = get_settings()
    if settings.ENFORCE_APP_CLIENT_HEADER and x_app_client != settings.SHOP_APP_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Shop application client identity required.",
        )


@router.post("/login", response_model=OwnerLoginResponse)
async def owner_login(
    payload: OwnerLoginRequest,
    request: Request,
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> OwnerLoginResponse:
    _check_shop_client(x_app_client)
    settings = get_settings()
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    owner = (await db.execute(select(Owner).where(Owner.email == payload.email.lower()))).scalar_one_or_none()
    now = utc_now()

    if owner is None or not owner.is_active:
        db.add(
            OwnerLoginEvent(
                owner_id=owner.id if owner else None,
                email_used=payload.email.lower(),
                ip_address=ip,
                user_agent=ua,
                event_type="LOGIN_FAIL",
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if owner.locked_until and owner.locked_until.replace(tzinfo=now.tzinfo) > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Account temporarily locked due to repeated failed attempts.",
        )

    if not verify_password(owner.password_hash, payload.password):
        owner.failed_attempts += 1
        event_type = "LOGIN_FAIL"
        if owner.failed_attempts >= settings.OWNER_MAX_FAILED_LOGINS:
            owner.locked_until = now + timedelta(minutes=settings.OWNER_LOCKOUT_MINUTES)
            event_type = "LOCKED_OUT"
        db.add(
            OwnerLoginEvent(
                owner_id=owner.id,
                email_used=owner.email,
                ip_address=ip,
                user_agent=ua,
                event_type=event_type,
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if not owner.mfa_enabled or not owner.totp_secret_enc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner MFA must be provisioned before login.",
        )

    owner.failed_attempts = 0
    owner.locked_until = None
    db.add(
        OwnerLoginEvent(
            owner_id=owner.id,
            email_used=owner.email,
            ip_address=ip,
            user_agent=ua,
            event_type="LOGIN_OK",
        )
    )
    await db.commit()

    challenge_token = create_access_token(
        subject=owner.id,
        role="OWNER_CHALLENGE",
        token_type="owner_mfa_challenge",
        audience=settings.JWT_OWNER_AUDIENCE,
        aal="aal1",
        expires_minutes=5,
    )
    return OwnerLoginResponse(mfa_required=True, challenge_token=challenge_token)


@router.post("/mfa/verify", response_model=OwnerMfaVerifyResponse)
async def owner_verify_mfa(
    payload: OwnerMfaVerifyRequest,
    request: Request,
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> OwnerMfaVerifyResponse:
    _check_shop_client(x_app_client)
    settings = get_settings()
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    try:
        claims = decode_access_token(
            payload.challenge_token,
            expected_audience=get_settings().JWT_OWNER_AUDIENCE,
            expected_token_type="owner_mfa_challenge",
            expected_role="OWNER_CHALLENGE",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired MFA challenge.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="JWT authentication is unavailable.") from exc

    if claims.get("role") != "OWNER_CHALLENGE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid challenge token role.")

    owner = (
        await db.execute(select(Owner).where(Owner.id == claims.get("sub"), Owner.is_active.is_(True)))
    ).scalar_one_or_none()
    if owner is None or not owner.totp_secret_enc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner MFA unavailable.")

    if not verify_totp(owner.totp_secret_enc, payload.totp_code):
        db.add(
            OwnerLoginEvent(
                owner_id=owner.id,
                email_used=owner.email,
                ip_address=ip,
                user_agent=ua,
                event_type="MFA_FAIL",
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid TOTP code.")

    fp_hash = hash_token(payload.device_fingerprint)
    raw_device_token = secrets.token_urlsafe(32)
    device_token_hash = hash_token(raw_device_token)

    device = (
        await db.execute(
            select(OwnerTrustedDevice).where(
                OwnerTrustedDevice.owner_id == owner.id,
                OwnerTrustedDevice.device_fingerprint_hash == fp_hash,
            )
        )
    ).scalar_one_or_none()

    if device is None:
        device = OwnerTrustedDevice(
            id=str(uuid.uuid4()),
            owner_id=owner.id,
            device_fingerprint_hash=fp_hash,
            device_label=payload.device_label,
            device_token_hash=device_token_hash,
            status="ACTIVE",
            last_seen_at=utc_now(),
        )
        db.add(device)
        await db.flush()
        db.add(
            OwnerLoginEvent(
                owner_id=owner.id,
                email_used=owner.email,
                device_id=device.id,
                ip_address=ip,
                user_agent=ua,
                event_type="DEVICE_REGISTERED",
            )
        )
    else:
        if device.status == "REVOKED":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This device has been revoked.")
        device.device_label = payload.device_label
        device.device_token_hash = device_token_hash
        device.status = "ACTIVE"
        device.last_seen_at = utc_now()

    db.add(
        OwnerLoginEvent(
            owner_id=owner.id,
            email_used=owner.email,
            device_id=device.id,
            ip_address=ip,
            user_agent=ua,
            event_type="MFA_OK",
        )
    )
    await record_audit_log(
        db,
        actor_id=owner.id,
        actor_role="OWNER",
        app_client=x_app_client,
        action="OWNER_MFA_VERIFIED",
        resource_type="owner_trusted_device",
        resource_id=device.id,
        ip_address=ip,
    )
    await db.commit()

    access_token = create_access_token(
        subject=owner.id,
        role="OWNER",
        token_type="owner_access",
        audience=settings.JWT_OWNER_AUDIENCE,
        aal="aal2",
        extra_claims={"device_id": device.id},
    )
    return OwnerMfaVerifyResponse(
        access_token=access_token,
        device_id=device.id,
        device_token=raw_device_token,
    )


@router.get("/devices")
async def list_trusted_devices(
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(OwnerTrustedDevice).where(OwnerTrustedDevice.owner_id == principal.user_id)
        )
    ).scalars().all()
    return {
        "devices": [
            {
                "id": d.id,
                "device_label": d.device_label,
                "status": d.status,
                "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ]
    }


@router.post("/devices/{device_id}/revoke")
async def revoke_trusted_device(
    device_id: str,
    request: Request,
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    device = (
        await db.execute(
            select(OwnerTrustedDevice).where(
                OwnerTrustedDevice.id == device_id,
                OwnerTrustedDevice.owner_id == principal.user_id,
            )
        )
    ).scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")

    device.status = "REVOKED"
    device.revoked_at = utc_now()
    db.add(
        OwnerLoginEvent(
            owner_id=principal.user_id,
            device_id=device.id,
            ip_address=request.client.host if request.client else None,
            event_type="DEVICE_REVOKED",
        )
    )
    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="OWNER",
        app_client=principal.app_client,
        action="OWNER_DEVICE_REVOKED",
        resource_type="owner_trusted_device",
        resource_id=device.id,
    )
    await db.commit()
    return {"revoked": True, "device_id": device.id}
