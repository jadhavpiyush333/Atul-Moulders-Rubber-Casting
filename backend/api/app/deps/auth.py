from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decode_access_token, hash_token, utc_now
from app.models.phase1 import ConsentRecord, Customer, Owner, OwnerTrustedDevice


@dataclass
class AuthPrincipal:
    user_id: str
    role: str  # "OWNER" | "CUSTOMER"
    aal: str
    app_client: str | None
    device_id: str | None = None


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    return authorization[7:].strip()


async def require_owner(
    request: Request,
    authorization: str | None = Header(default=None),
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    db: AsyncSession = Depends(get_db),
) -> AuthPrincipal:
    settings = get_settings()
    token = _extract_bearer(authorization)

    try:
        claims = decode_access_token(
            token,
            expected_audience=settings.JWT_OWNER_AUDIENCE,
            expected_token_type="owner_access",
            expected_role="OWNER",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="JWT authentication is unavailable.") from exc

    role = claims.get("role")
    aal = claims.get("aal")
    user_id = claims.get("sub")

    if settings.ENFORCE_APP_CLIENT_HEADER and x_app_client != settings.SHOP_APP_ID:
        await record_audit_log(
            db,
            actor_id=user_id,
            actor_role=role if role in ("OWNER", "CUSTOMER") else "GUEST",
            app_client=x_app_client,
            action="UNAUTHORIZED_APP_CLIENT_ON_SHOP_ROUTE",
            resource_type="auth_guard",
            resource_id=request.url.path,
            ip_address=request.client.host if request.client else None,
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Shop app client identity required.")

    if role != "OWNER" or aal != "aal2":
        await record_audit_log(
            db,
            actor_id=user_id,
            actor_role=role if role in ("OWNER", "CUSTOMER") else "GUEST",
            app_client=x_app_client,
            action="UNAUTHORIZED_OWNER_ACCESS_ATTEMPT",
            resource_type="auth_guard",
            resource_id=request.url.path,
            ip_address=request.client.host if request.client else None,
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner MFA (aal2) access required.")

    owner = (await db.execute(select(Owner).where(Owner.id == user_id, Owner.is_active.is_(True)))).scalar_one_or_none()
    if owner is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner account inactive or not found.")

    if not x_device_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Trusted device token required.")

    device_hash = hash_token(x_device_token)
    device = (
        await db.execute(
            select(OwnerTrustedDevice).where(
                OwnerTrustedDevice.owner_id == owner.id,
                OwnerTrustedDevice.device_token_hash == device_hash,
                OwnerTrustedDevice.status == "ACTIVE",
            )
        )
    ).scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Device is not trusted or has been revoked.")

    device.last_seen_at = utc_now()
    await db.commit()

    return AuthPrincipal(
        user_id=owner.id,
        role="OWNER",
        aal=aal,
        app_client=x_app_client,
        device_id=device.id,
    )


async def require_customer(
    authorization: str | None = Header(default=None),
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> AuthPrincipal:
    settings = get_settings()
    token = _extract_bearer(authorization)

    try:
        claims = decode_access_token(
            token,
            expected_audience=settings.JWT_CUSTOMER_AUDIENCE,
            expected_token_type="customer_access",
            expected_role="CUSTOMER",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="JWT authentication is unavailable.") from exc

    if settings.ENFORCE_APP_CLIENT_HEADER and x_app_client != settings.CUSTOMER_APP_ID:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer app client identity required.")

    if claims.get("role") != "CUSTOMER":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer role required.")

    customer_id = claims.get("sub")
    customer = (await db.execute(select(Customer).where(Customer.id == customer_id))).scalar_one_or_none()
    authorization_version = claims.get("authorization_version")
    if (
        customer is None
        or customer.status != "APPROVED"
        or not isinstance(authorization_version, int)
        or authorization_version != customer.authorization_version
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer account unavailable.")

    return AuthPrincipal(
        user_id=customer.id,
        role="CUSTOMER",
        aal=claims.get("aal", "aal1"),
        app_client=x_app_client,
    )


async def require_customer_registration(
    authorization: str | None = Header(default=None),
    x_app_client: str | None = Header(default=None, alias="X-App-Client"),
    db: AsyncSession = Depends(get_db),
) -> AuthPrincipal:
    settings = get_settings()
    token = _extract_bearer(authorization)

    try:
        claims = decode_access_token(
            token,
            expected_audience=settings.JWT_CUSTOMER_AUDIENCE,
            expected_token_type="customer_registration",
            expected_role="CUSTOMER",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="JWT authentication is unavailable.") from exc

    if settings.ENFORCE_APP_CLIENT_HEADER and x_app_client != settings.CUSTOMER_APP_ID:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer app client identity required.")

    customer_id = claims.get("sub")
    customer = (await db.execute(select(Customer).where(Customer.id == customer_id))).scalar_one_or_none()
    authorization_version = claims.get("authorization_version")
    if (
        customer is None
        or customer.status not in ("PENDING", "APPROVED")
        or not isinstance(authorization_version, int)
        or authorization_version != customer.authorization_version
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer registration is not pending.")

    return AuthPrincipal(
        user_id=customer.id,
        role="CUSTOMER",
        aal=claims.get("aal", "aal1"),
        app_client=x_app_client,
    )


async def require_active_consented_customer(
    principal: AuthPrincipal = Depends(require_customer),
    db: AsyncSession = Depends(get_db),
) -> AuthPrincipal:
    customer = (await db.execute(select(Customer).where(Customer.id == principal.user_id))).scalar_one_or_none()
    if customer is None or customer.status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Onboarding and required data-processing consent must be completed first.",
        )

    latest_core = (
        await db.execute(
            select(ConsentRecord)
            .where(
                ConsentRecord.customer_id == customer.id,
                ConsentRecord.consent_type == "CORE_PROCESSING_CONSENT",
            )
            .order_by(ConsentRecord.captured_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if latest_core is None or latest_core.action != "GRANTED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Required personal-data processing consent is missing or withdrawn.",
        )

    return principal
