"""CLI utility to provision the private Owner account (zero public signup).

Usage:
    python scripts/provision_owner.py --name "Atul Jadhav" --email "owner@atulmolders.in" --password "<strong-password>"
"""
import argparse
import asyncio
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "api"))

from sqlalchemy import select  # noqa: E402

from app.core.audit import record_audit_log  # noqa: E402
from app.core.database import create_engine_and_session  # noqa: E402
from app.core.security import generate_totp_secret, hash_password  # noqa: E402
from app.models.phase1 import Owner  # noqa: E402


async def provision(name: str, email: str, password: str) -> None:
    engine, session_factory = create_engine_and_session()
    async with session_factory() as db:
        existing = (await db.execute(select(Owner).where(Owner.email == email.lower()))).scalar_one_or_none()
        if existing is not None:
            print(f"Owner already exists: {email}")
            return
        secret = generate_totp_secret()
        owner = Owner(
            id=str(uuid.uuid4()),
            full_name=name,
            email=email.lower(),
            password_hash=hash_password(password),
            totp_secret_enc=secret,
            mfa_enabled=True,
            is_active=True,
        )
        db.add(owner)
        await record_audit_log(
            db,
            actor_id=owner.id,
            actor_role="SYSTEM",
            app_client="cli",
            action="OWNER_PROVISIONED",
            resource_type="owner",
            resource_id=owner.id,
        )
        await db.commit()
        print("Owner provisioned successfully.")
        print(f"Owner ID: {owner.id}")
        print(f"TOTP Secret (enroll in Authenticator): {secret}")
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    asyncio.run(provision(args.name, args.email, args.password))
