import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.phase1 import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_id: str | None,
    actor_role: str,
    app_client: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    ip_address: str | None = None,
    correlation_id: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        id=str(uuid.uuid4()),
        actor_id=actor_id,
        actor_role=actor_role,
        app_client=app_client,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
        correlation_id=correlation_id or str(uuid.uuid4()),
    )
    db.add(entry)
    return entry
