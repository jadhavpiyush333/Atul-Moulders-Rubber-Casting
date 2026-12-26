import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.deps.auth import AuthPrincipal, require_active_consented_customer
from app.models.phase1 import (
    ConsentRecord,
    Customer,
    CustomerProfile,
    PolicyVersion,
    PrivacyRequest,
    StorageObject,
)
from app.schemas.phase1 import (
    ConsentUpdateRequest,
    CustomerProfileUpdateRequest,
    PrivacyRequestCreate,
)
from app.services.storage import save_private_customer_file

router = APIRouter(prefix="/v1/customer", tags=["customer"])


@router.get("/profile")
async def get_own_profile(
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    customer = (await db.execute(select(Customer).where(Customer.id == principal.user_id))).scalar_one()
    profile = (
        await db.execute(select(CustomerProfile).where(CustomerProfile.customer_id == principal.user_id))
    ).scalar_one_or_none()
    return {
        "customer_id": customer.id,
        "customer_code": customer.customer_code,
        "mobile_e164": customer.mobile_e164,
        "status": customer.status,
        "preferred_language": customer.preferred_language,
        "profile": {
            "full_name": profile.full_name,
            "shop_name": profile.shop_name,
            "shop_address_line1": profile.shop_address_line1,
            "shop_address_line2": profile.shop_address_line2,
            "landmark": profile.landmark,
            "city": profile.city,
            "state": profile.state,
            "pin_code": profile.pin_code,
            "country": profile.country,
            "email": profile.email,
        }
        if profile
        else None,
    }


@router.patch("/profile")
async def update_own_profile(
    payload: CustomerProfileUpdateRequest,
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    customer = (await db.execute(select(Customer).where(Customer.id == principal.user_id))).scalar_one()
    profile = (
        await db.execute(select(CustomerProfile).where(CustomerProfile.customer_id == principal.user_id))
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer profile not found.")

    if payload.preferred_language is not None:
        customer.preferred_language = payload.preferred_language

    for field in (
        "full_name",
        "shop_name",
        "shop_address_line1",
        "shop_address_line2",
        "landmark",
        "city",
        "state",
        "pin_code",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)
    if payload.email is not None:
        profile.email = str(payload.email)

    await record_audit_log(
        db,
        actor_id=customer.id,
        actor_role="CUSTOMER",
        app_client=principal.app_client,
        action="CUSTOMER_PROFILE_UPDATED",
        resource_type="customer_profile",
        resource_id=customer.id,
    )
    await db.commit()
    return {"updated": True}


@router.get("/consents")
async def list_own_consents(
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(ConsentRecord)
            .where(ConsentRecord.customer_id == principal.user_id)
            .order_by(ConsentRecord.captured_at.desc())
        )
    ).scalars().all()
    return {
        "consents": [
            {
                "id": r.id,
                "consent_type": r.consent_type,
                "action": r.action,
                "policy_version_id": r.policy_version_id,
                "language_shown": r.language_shown,
                "captured_at": r.captured_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/consents")
async def record_consent_change(
    payload: ConsentUpdateRequest,
    request: Request,
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    policy = (
        await db.execute(select(PolicyVersion).where(PolicyVersion.id == payload.policy_version_id))
    ).scalar_one_or_none()
    if policy is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid policy version ID.")

    rec = ConsentRecord(
        id=str(uuid.uuid4()),
        customer_id=principal.user_id,
        policy_version_id=payload.policy_version_id,
        consent_type=payload.consent_type,
        action=payload.action,
        language_shown=payload.language_shown,
        client_meta={"ip": request.client.host if request.client else None},
    )
    db.add(rec)
    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="CUSTOMER",
        app_client=principal.app_client,
        action=f"CONSENT_{payload.action}",
        resource_type="consent_record",
        resource_id=rec.id,
        after_state={"consent_type": payload.consent_type, "action": payload.action},
    )
    await db.commit()
    return {"id": rec.id, "consent_type": rec.consent_type, "action": rec.action}


@router.post("/privacy-requests")
async def submit_privacy_request(
    payload: PrivacyRequestCreate,
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    req = PrivacyRequest(
        id=str(uuid.uuid4()),
        customer_id=principal.user_id,
        request_type=payload.request_type,
        status="SUBMITTED",
        details=payload.details,
    )
    db.add(req)
    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="CUSTOMER",
        app_client=principal.app_client,
        action="PRIVACY_REQUEST_SUBMITTED",
        resource_type="privacy_request",
        resource_id=req.id,
        after_state={"request_type": payload.request_type},
    )
    await db.commit()
    return {"id": req.id, "status": req.status, "request_type": req.request_type}


@router.get("/privacy-requests")
async def list_own_privacy_requests(
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(PrivacyRequest).where(PrivacyRequest.customer_id == principal.user_id)
        )
    ).scalars().all()
    return {
        "requests": [
            {
                "id": r.id,
                "request_type": r.request_type,
                "status": r.status,
                "requested_at": r.requested_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/storage/upload")
async def upload_customer_reference(
    file: UploadFile = File(...),
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw = await file.read()
    rel_path, mime_type, size_bytes, sha256_hex = save_private_customer_file(principal.user_id, raw)
    obj = StorageObject(
        id=str(uuid.uuid4()),
        bucket="customer-references",
        object_path=rel_path,
        owner_customer_id=principal.user_id,
        mime_type=mime_type,
        size_bytes=size_bytes,
        sha256_hex=sha256_hex,
    )
    db.add(obj)
    await record_audit_log(
        db,
        actor_id=principal.user_id,
        actor_role="CUSTOMER",
        app_client=principal.app_client,
        action="CUSTOMER_FILE_UPLOADED",
        resource_type="storage_object",
        resource_id=obj.id,
    )
    await db.commit()
    return {"object_id": obj.id, "bucket": obj.bucket, "mime_type": obj.mime_type, "size_bytes": obj.size_bytes}


@router.get("/storage/{object_id}")
async def get_own_storage_metadata(
    object_id: str,
    principal: AuthPrincipal = Depends(require_active_consented_customer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    obj = (await db.execute(select(StorageObject).where(StorageObject.id == object_id))).scalar_one_or_none()
    if obj is None or obj.owner_customer_id != principal.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to storage object.")
    return {
        "object_id": obj.id,
        "bucket": obj.bucket,
        "object_path": obj.object_path,
        "mime_type": obj.mime_type,
        "size_bytes": obj.size_bytes,
    }
