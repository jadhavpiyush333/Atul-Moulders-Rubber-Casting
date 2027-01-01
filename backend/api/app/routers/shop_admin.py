import hashlib
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import utc_now
from app.deps.auth import AuthPrincipal, require_owner
from app.models.phase1 import (
    AppSetting,
    AuditLog,
    ConsentRecord,
    Customer,
    CustomerProfile,
    PolicyVersion,
    PrivacyRequest,
)
from app.schemas.phase1 import AppSettingUpsert, CustomerStatusUpdate, PolicyVersionCreate

router = APIRouter(prefix="/v1/shop", tags=["shop-admin"])


@router.post("/policies")
async def publish_policy_version(
    payload: PolicyVersionCreate,
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if payload.make_current:
        await db.execute(
            update(PolicyVersion)
            .where(PolicyVersion.doc_type == payload.doc_type, PolicyVersion.is_current.is_(True))
            .values(is_current=False)
        )

    sha = hashlib.sha256(f"{payload.body_en}\n---\n{payload.body_hi}".encode("utf-8")).hexdigest()
    policy = PolicyVersion(
        id=str(uuid.uuid4()),
        doc_type=payload.doc_type,
        version_tag=payload.version_tag,
        title_en=payload.title_en,
        title_hi=payload.title_hi,
        body_en=payload.body_en,
        body_hi=payload.body_hi,
        content_sha256=sha,
        is_current=payload.make_current,
        published_by=principal.user_id,
    )
    db.add(policy)
    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="OWNER",
        app_client=principal.app_client,
        action="POLICY_VERSION_PUBLISHED",
        resource_type="policy_version",
        resource_id=policy.id,
        after_state={"doc_type": payload.doc_type, "version_tag": payload.version_tag},
    )
    await db.commit()
    return {"id": policy.id, "doc_type": policy.doc_type, "version_tag": policy.version_tag}


@router.put("/settings/{setting_key}")
async def upsert_app_setting(
    setting_key: str,
    payload: AppSettingUpsert,
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    existing = (
        await db.execute(select(AppSetting).where(AppSetting.setting_key == setting_key))
    ).scalar_one_or_none()
    before = existing.setting_value if existing else None

    if existing is None:
        existing = AppSetting(
            setting_key=setting_key,
            setting_value=payload.setting_value,
            is_public=payload.is_public,
            updated_by=principal.user_id,
        )
        db.add(existing)
    else:
        existing.setting_value = payload.setting_value
        existing.is_public = payload.is_public
        existing.updated_by = principal.user_id
        existing.updated_at = utc_now()

    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="OWNER",
        app_client=principal.app_client,
        action="APP_SETTING_UPSERTED",
        resource_type="app_setting",
        resource_id=setting_key,
        before_state=before,
        after_state=payload.setting_value,
    )
    await db.commit()
    return {"setting_key": setting_key, "is_public": existing.is_public}


@router.get("/customers")
async def list_customers_admin(
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (await db.execute(select(Customer).order_by(Customer.created_at.desc()))).scalars().all()
    return {
        "customers": [
            {
                "id": c.id,
                "customer_code": c.customer_code,
                "mobile_e164": c.mobile_e164,
                "status": c.status,
                "preferred_language": c.preferred_language,
                "created_at": c.created_at.isoformat(),
            }
            for c in rows
        ]
    }


@router.get("/customers/pending")
async def list_pending_customers(
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(select(Customer).where(Customer.status == "PENDING").order_by(Customer.created_at.desc()))
    ).scalars().all()
    return {
        "customers": [
            {
                "id": customer.id,
                "customer_code": customer.customer_code,
                "mobile_e164": customer.mobile_e164,
                "status": customer.status,
                "created_at": customer.created_at.isoformat(),
            }
            for customer in rows
        ]
    }


@router.patch("/customers/{customer_id}/status")
async def change_customer_status(
    customer_id: str,
    payload: CustomerStatusUpdate,
    request: Request,
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    customer = (
        await db.execute(select(Customer).where(Customer.id == customer_id).with_for_update())
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    allowed = {
        ("PENDING", "APPROVED"),
        ("PENDING", "REJECTED"),
        ("APPROVED", "SUSPENDED"),
        ("APPROVED", "REJECTED"),
        ("SUSPENDED", "APPROVED"),
        ("SUSPENDED", "REJECTED"),
    }
    if (customer.status, payload.status) not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid customer status transition: {customer.status} -> {payload.status}.",
        )

    previous_status = customer.status
    customer.status = payload.status
    customer.status_reason = payload.reason
    customer.status_changed_by = principal.user_id
    customer.status_changed_at = utc_now()
    customer.authorization_version += 1

    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="OWNER",
        app_client=principal.app_client,
        action=f"CUSTOMER_STATUS_{payload.status}",
        resource_type="customer",
        resource_id=customer.id,
        before_state={"status": previous_status, "authorization_version": customer.authorization_version - 1},
        after_state={
            "status": payload.status,
            "authorization_version": customer.authorization_version,
            "reason": payload.reason,
        },
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {
        "customer_id": customer.id,
        "previous_status": previous_status,
        "status": customer.status,
        "authorization_version": customer.authorization_version,
    }


@router.get("/customers/{customer_id}")
async def get_customer_detail_admin(
    customer_id: str,
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    customer = (await db.execute(select(Customer).where(Customer.id == customer_id))).scalar_one_or_none()
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    profile = (
        await db.execute(select(CustomerProfile).where(CustomerProfile.customer_id == customer_id))
    ).scalar_one_or_none()
    consents = (
        await db.execute(
            select(ConsentRecord)
            .where(ConsentRecord.customer_id == customer_id)
            .order_by(ConsentRecord.captured_at.desc())
        )
    ).scalars().all()
    return {
        "id": customer.id,
        "customer_code": customer.customer_code,
        "mobile_e164": customer.mobile_e164,
        "status": customer.status,
        "shop_name": profile.shop_name if profile else None,
        "consents": [
            {
                "consent_type": r.consent_type,
                "action": r.action,
                "policy_version_id": r.policy_version_id,
                "captured_at": r.captured_at.isoformat(),
            }
            for r in consents
        ],
    }


@router.get("/privacy-requests")
async def list_all_privacy_requests(
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(select(PrivacyRequest).order_by(PrivacyRequest.requested_at.desc()))
    ).scalars().all()
    return {
        "requests": [
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "request_type": r.request_type,
                "status": r.status,
                "requested_at": r.requested_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/audit-logs")
async def list_audit_logs(
    principal: AuthPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200))
    ).scalars().all()
    return {
        "audit_logs": [
            {
                "id": a.id,
                "actor_id": a.actor_id,
                "actor_role": a.actor_role,
                "app_client": a.app_client,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }
