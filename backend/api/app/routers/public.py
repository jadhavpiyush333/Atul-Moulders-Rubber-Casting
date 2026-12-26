from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.phase1 import AppSetting, PolicyVersion

router = APIRouter(tags=["public"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }


@router.get("/v1/public/policies/current")
async def get_current_policies(db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.execute(select(PolicyVersion).where(PolicyVersion.is_current.is_(True)))
    ).scalars().all()
    return {
        "policies": [
            {
                "id": r.id,
                "doc_type": r.doc_type,
                "version_tag": r.version_tag,
                "title_en": r.title_en,
                "title_hi": r.title_hi,
                "body_en": r.body_en,
                "body_hi": r.body_hi,
                "effective_from": r.effective_from.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/v1/public/config")
async def get_public_config(db: AsyncSession = Depends(get_db)) -> dict:
    rows = (
        await db.execute(select(AppSetting).where(AppSetting.is_public.is_(True)))
    ).scalars().all()
    return {"settings": {r.setting_key: r.setting_value for r in rows}}
