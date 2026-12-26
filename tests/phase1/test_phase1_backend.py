import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "backend" / "api"
sys.path.insert(0, str(API_DIR))


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    db_path = tmp_path / "test_phase1.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test_jwt_secret_key_at_least_32_characters_long_1234")
    monkeypatch.setenv("OTP_HMAC_SECRET", "test_otp_hmac_secret_at_least_32_characters_long_1234")
    monkeypatch.setenv("OTP_PROVIDER", "dev_local_sink")
    monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "0")
    monkeypatch.setenv("LOCAL_STORAGE_ROOT", str(storage_dir))
    monkeypatch.setenv("ENFORCE_APP_CLIENT_HEADER", "true")

    from app.core.config import get_settings

    get_settings.cache_clear()
    yield db_path, storage_dir
    get_settings.cache_clear()


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    env["JWT_SECRET_KEY"] = "test_jwt_secret_key_at_least_32_characters_long_1234"
    env["OTP_HMAC_SECRET"] = "test_otp_hmac_secret_at_least_32_characters_long_1234"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(API_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def _setup_app_and_seed_owner(db_path: Path):
    import asyncio
    from app.core import database as db_mod
    from app.core.security import generate_totp_secret, hash_password
    from app.main import create_app
    from app.models.phase1 import Owner
    from app.services.otp_provider import clear_dev_otp_sink

    clear_dev_otp_sink()
    db_url = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    _run_alembic(db_url, "upgrade", "head")

    engine, session_factory = db_mod.create_engine_and_session(db_url)
    db_mod._engine = engine
    db_mod._session_factory = session_factory

    totp_secret = generate_totp_secret()
    owner_id = str(uuid.uuid4())

    async def _seed():
        async with session_factory() as session:
            session.add(
                Owner(
                    id=owner_id,
                    full_name="Atul Owner",
                    email="owner@atulmolders.in",
                    password_hash=hash_password("StrongOwnerPass!2026"),
                    totp_secret_enc=totp_secret,
                    mfa_enabled=True,
                    is_active=True,
                )
            )
            await session.commit()

    asyncio.run(_seed())
    app = create_app()
    return app, session_factory, owner_id, totp_secret


def _login_owner(client: TestClient, totp_secret: str, fp: str = "device-fp-001") -> tuple[str, str, str]:
    from app.core.security import current_totp_code

    shop_headers = {"X-App-Client": "com.atulmolders.shop"}
    r1 = client.post(
        "/v1/shop/auth/login",
        headers=shop_headers,
        json={"email": "owner@atulmolders.in", "password": "StrongOwnerPass!2026"},
    )
    assert r1.status_code == 200, r1.text
    challenge = r1.json()["challenge_token"]

    r2 = client.post(
        "/v1/shop/auth/mfa/verify",
        headers=shop_headers,
        json={
            "challenge_token": challenge,
            "totp_code": current_totp_code(totp_secret),
            "device_fingerprint": fp,
            "device_label": "Owner Pixel 8",
        },
    )
    assert r2.status_code == 200, r2.text
    data = r2.json()
    return data["access_token"], data["device_token"], data["device_id"]


def _publish_all_policies(client: TestClient, owner_token: str, device_token: str) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {owner_token}",
        "X-App-Client": "com.atulmolders.shop",
        "X-Device-Token": device_token,
    }
    ids = {}
    for doc_type in ("PRIVACY_POLICY", "TERMS", "CORE_PROCESSING_NOTICE", "MARKETING_NOTICE"):
        r = client.post(
            "/v1/shop/policies",
            headers=headers,
            json={
                "doc_type": doc_type,
                "version_tag": "v1.0",
                "title_en": f"{doc_type} EN",
                "title_hi": f"{doc_type} HI",
                "body_en": "English legal notice text for Atul Molders and Rubber Casting.",
                "body_hi": "अतुल मोल्डर्स एंड रबर कास्टिंग के लिए हिंदी सूचना।",
                "make_current": True,
            },
        )
        assert r.status_code == 200, r.text
        ids[doc_type] = r.json()["id"]
    return ids


def test_alembic_upgrade_downgrade_upgrade(isolated_env):
    db_path, _ = isolated_env
    db_url = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    _run_alembic(db_url, "upgrade", "head")
    _run_alembic(db_url, "downgrade", "base")
    _run_alembic(db_url, "upgrade", "head")


def test_environment_and_secret_safety():
    from app.core.config import Settings

    # Staging/prod must reject SQLite, CHANGE_ME secrets, and dev_local_sink
    with pytest.raises(ValueError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="sqlite+aiosqlite:///./bad.db",
            JWT_SECRET_KEY="a" * 40,
            OTP_HMAC_SECRET="b" * 40,
            OTP_PROVIDER="msg91",
        )
    with pytest.raises(ValueError):
        Settings(
            APP_ENV="staging",
            DATABASE_URL="postgresql+asyncpg://user:pass@host:5432/db",
            JWT_SECRET_KEY="CHANGE_ME_STAGING_SECRET_AT_LEAST_32_CHARS",
            OTP_HMAC_SECRET="b" * 40,
            OTP_PROVIDER="twilio",
        )
    with pytest.raises(ValueError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+asyncpg://user:pass@host:5432/db",
            JWT_SECRET_KEY="a" * 40,
            OTP_HMAC_SECRET="b" * 40,
            OTP_PROVIDER="dev_local_sink",
        )

    # Ensure no .env file is tracked by git
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert not any(Path(p).name == ".env" for p in tracked)


def test_owner_auth_mfa_lockout_and_device_revocation(isolated_env):
    db_path, _ = isolated_env
    app, _, _, totp_secret = _setup_app_and_seed_owner(db_path)
    client = TestClient(app)

    # Public owner signup must NOT exist
    assert client.post("/v1/shop/auth/register", json={}).status_code == 404

    # Wrong app client header rejected
    r_bad_app = client.post(
        "/v1/shop/auth/login",
        headers={"X-App-Client": "com.atulmolders.customer"},
        json={"email": "owner@atulmolders.in", "password": "StrongOwnerPass!2026"},
    )
    assert r_bad_app.status_code == 403

    # Brute-force lockout after 5 failed attempts
    for _ in range(5):
        r_fail = client.post(
            "/v1/shop/auth/login",
            headers={"X-App-Client": "com.atulmolders.shop"},
            json={"email": "owner@atulmolders.in", "password": "WrongPassword!123"},
        )
        assert r_fail.status_code == 401
    r_locked = client.post(
        "/v1/shop/auth/login",
        headers={"X-App-Client": "com.atulmolders.shop"},
        json={"email": "owner@atulmolders.in", "password": "StrongOwnerPass!2026"},
    )
    assert r_locked.status_code == 429

    # Reset lock via fresh DB file for clean MFA + device revocation test
    db_path_mfa = db_path.with_name("test_phase1_mfa.db")
    app, _, _, totp_secret = _setup_app_and_seed_owner(db_path_mfa)
    client = TestClient(app)

    token, dev_token, dev_id = _login_owner(client, totp_secret)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-App-Client": "com.atulmolders.shop",
        "X-Device-Token": dev_token,
    }
    assert client.get("/v1/shop/auth/devices", headers=headers).status_code == 200

    # Revoke device -> subsequent admin call must fail with 403
    assert client.post(f"/v1/shop/auth/devices/{dev_id}/revoke", headers=headers).status_code == 200
    assert client.get("/v1/shop/customers", headers=headers).status_code == 403


def test_customer_otp_consent_isolation_and_audit(isolated_env):
    db_path, _ = isolated_env
    app, _, _, totp_secret = _setup_app_and_seed_owner(db_path)
    client = TestClient(app)

    owner_token, dev_token, _ = _login_owner(client, totp_secret)
    policy_ids = _publish_all_policies(client, owner_token, dev_token)

    # Owner sets both public and private app settings
    shop_headers = {
        "Authorization": f"Bearer {owner_token}",
        "X-App-Client": "com.atulmolders.shop",
        "X-Device-Token": dev_token,
    }
    client.put(
        "/v1/shop/settings/shop_hours",
        headers=shop_headers,
        json={"setting_value": {"mon_sat": "10:30-20:00"}, "is_public": True},
    )
    client.put(
        "/v1/shop/settings/internal_sms_margin",
        headers=shop_headers,
        json={"setting_value": {"secret_cfg": 123}, "is_public": False},
    )
    pub_cfg = client.get("/v1/public/config").json()["settings"]
    assert "shop_hours" in pub_cfg
    assert "internal_sms_margin" not in pub_cfg

    from app.services.otp_provider import get_dev_last_otp

    cust_headers = {"X-App-Client": "com.atulmolders.customer"}

    # Customer A OTP flow
    assert client.post("/v1/auth/customer/otp/send", headers=cust_headers, json={"mobile_e164": "+919876543210"}).status_code == 200
    otp_a = get_dev_last_otp("+919876543210")
    assert otp_a is not None

    # Wrong OTP fails
    assert client.post("/v1/auth/customer/otp/verify", headers=cust_headers, json={"mobile_e164": "+919876543210", "otp": "000000"}).status_code == 401

    v_a = client.post("/v1/auth/customer/otp/verify", headers=cust_headers, json={"mobile_e164": "+919876543210", "otp": otp_a})
    assert v_a.status_code == 200
    token_a = v_a.json()["access_token"]
    auth_a = {"Authorization": f"Bearer {token_a}", "X-App-Client": "com.atulmolders.customer"}

    # Rejecting CORE_PROCESSING_CONSENT blocks account activation (403) while recording REJECTED
    r_rej = client.post(
        "/v1/customer/onboarding",
        headers=auth_a,
        json={
            "preferred_language": "en",
            "privacy_policy_version_id": policy_ids["PRIVACY_POLICY"],
            "privacy_policy_ack": True,
            "terms_version_id": policy_ids["TERMS"],
            "terms_acceptance": True,
            "core_notice_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
            "core_processing_consent": False,
            "full_name": "Ramesh Jewellers",
            "shop_name": "Ramesh Gold House",
            "shop_address_line1": "12 Zaveri Bazaar",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pin_code": "400002",
        },
    )
    assert r_rej.status_code == 403
    # Protected endpoint remains blocked
    assert client.get("/v1/customer/profile", headers=auth_a).status_code == 403
    # Guest/public policies remain accessible
    assert client.get("/v1/public/policies/current").status_code == 200

    # Granting required consents activates Customer A
    r_ok = client.post(
        "/v1/customer/onboarding",
        headers=auth_a,
        json={
            "preferred_language": "hi",
            "privacy_policy_version_id": policy_ids["PRIVACY_POLICY"],
            "privacy_policy_ack": True,
            "terms_version_id": policy_ids["TERMS"],
            "terms_acceptance": True,
            "core_notice_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
            "core_processing_consent": True,
            "marketing_notice_version_id": policy_ids["MARKETING_NOTICE"],
            "marketing_consent": False,
            "full_name": "Ramesh Jewellers",
            "shop_name": "Ramesh Gold House",
            "shop_address_line1": "12 Zaveri Bazaar",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pin_code": "400002",
        },
    )
    assert r_ok.status_code == 200
    assert client.get("/v1/customer/profile", headers=auth_a).status_code == 200

    # Customer A MUST NOT access owner admin APIs (even if spoofing X-App-Client!)
    assert client.get("/v1/shop/customers", headers=auth_a).status_code == 403
    assert (
        client.get(
            "/v1/shop/customers",
            headers={"Authorization": f"Bearer {token_a}", "X-App-Client": "com.atulmolders.shop"},
        ).status_code
        == 403
    )

    # Customer A uploads a valid PNG; invalid executable upload rejected
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    up_ok = client.post(
        "/v1/customer/storage/upload",
        headers=auth_a,
        files={"file": ("ref.png", png_bytes, "image/png")},
    )
    assert up_ok.status_code == 200
    obj_id = up_ok.json()["object_id"]

    up_bad = client.post(
        "/v1/customer/storage/upload",
        headers=auth_a,
        files={"file": ("evil.exe", b"MZ\x90\x00evil", "application/octet-stream")},
    )
    assert up_bad.status_code == 415

    # Customer B OTP + onboarding -> verify Customer B cannot access Customer A's storage object
    client.post("/v1/auth/customer/otp/send", headers=cust_headers, json={"mobile_e164": "+919123456789"})
    otp_b = get_dev_last_otp("+919123456789")
    token_b = client.post(
        "/v1/auth/customer/otp/verify",
        headers=cust_headers,
        json={"mobile_e164": "+919123456789", "otp": otp_b},
    ).json()["access_token"]
    auth_b = {"Authorization": f"Bearer {token_b}", "X-App-Client": "com.atulmolders.customer"}
    client.post(
        "/v1/customer/onboarding",
        headers=auth_b,
        json={
            "preferred_language": "en",
            "privacy_policy_version_id": policy_ids["PRIVACY_POLICY"],
            "privacy_policy_ack": True,
            "terms_version_id": policy_ids["TERMS"],
            "terms_acceptance": True,
            "core_notice_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
            "core_processing_consent": True,
            "full_name": "Suresh Ornaments",
            "shop_name": "Suresh Jewels",
            "shop_address_line1": "44 Johari Bazaar",
            "city": "Jaipur",
            "state": "Rajasthan",
            "pin_code": "302003",
        },
    )
    assert client.get(f"/v1/customer/storage/{obj_id}", headers=auth_b).status_code == 403
    assert client.get(f"/v1/customer/storage/{obj_id}", headers=auth_a).status_code == 200

    # Consent withdrawal of CORE_PROCESSING_CONSENT blocks protected endpoints immediately
    w_res = client.post(
        "/v1/customer/consents",
        headers=auth_a,
        json={
            "policy_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
            "consent_type": "CORE_PROCESSING_CONSENT",
            "action": "WITHDRAWN",
            "language_shown": "hi",
        },
    )
    assert w_res.status_code == 200
    assert client.get("/v1/customer/profile", headers=auth_a).status_code == 403

    # Verify audit logs captured owner and security events
    logs = client.get("/v1/shop/audit-logs", headers=shop_headers).json()["audit_logs"]
    actions = {entry["action"] for entry in logs}
    assert "OWNER_MFA_VERIFIED" in actions
    assert "POLICY_VERSION_PUBLISHED" in actions
    assert "APP_SETTING_UPSERTED" in actions
    assert "UNAUTHORIZED_APP_CLIENT_ON_SHOP_ROUTE" in actions
    assert "UNAUTHORIZED_OWNER_ACCESS_ATTEMPT" in actions
    assert "CUSTOMER_ONBOARDING_CONSENT_REJECTED" in actions
    assert "CUSTOMER_ONBOARDING_COMPLETED" in actions
    assert "CUSTOMER_FILE_UPLOADED" in actions


@pytest.mark.asyncio
async def test_msg91_access_token_provider_contract(isolated_env, monkeypatch):
    import httpx

    from app.core.config import get_settings
    from app.services.otp_provider import MSG91_VERIFY_URL, verify_msg91_access_token

    monkeypatch.setenv("MSG91_AUTHKEY", "test-msg91-authkey")
    get_settings.cache_clear()

    async def respond(request):
        assert str(request.url) == MSG91_VERIFY_URL
        assert request.headers["authkey"] == "test-msg91-authkey"
        assert json.loads(request.content) == {"access-token": "test-access-token-123456"}
        return httpx.Response(200, json={"type": "success", "message": "919876543210"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await verify_msg91_access_token("test-access-token-123456", client=client)

    assert result.verified is True
    assert result.mobile_e164 == "+919876543210"

    async def reject_expired(request):
        return httpx.Response(200, json={"type": "error", "message": "Access token expired."})

    async with httpx.AsyncClient(transport=httpx.MockTransport(reject_expired)) as client:
        expired = await verify_msg91_access_token("test-expired-access-token", client=client)

    assert expired.verified is False
    assert expired.mobile_e164 is None


def test_msg91_customer_login_binds_number_and_rejects_replay(isolated_env, monkeypatch):
    from app.core.config import get_settings
    from app.services.otp_provider import OtpVerificationResult

    app, _, _, _ = _setup_app_and_seed_owner(isolated_env[0])
    monkeypatch.setenv("OTP_PROVIDER", "msg91")
    monkeypatch.setenv("MSG91_AUTHKEY", "test-msg91-authkey")
    get_settings.cache_clear()

    calls = []

    async def verify_token(token):
        calls.append(token)
        return OtpVerificationResult(verified=True, mobile_e164="+919876543210")

    monkeypatch.setattr("app.routers.auth_customer.verify_msg91_access_token", verify_token)
    client = TestClient(app)
    headers = {"X-App-Client": "com.atulmolders.customer"}
    request_data = {
        "mobile_e164": "+919876543210",
        "access_token": "test-access-token-single-use",
    }

    assert client.post("/v1/auth/customer/otp/send", headers=headers, json={"mobile_e164": "+919876543210"}).status_code == 409
    first = client.post("/v1/auth/customer/otp/verify", headers=headers, json=request_data)
    replay = client.post("/v1/auth/customer/otp/verify", headers=headers, json=request_data)

    assert first.status_code == 200
    assert replay.status_code == 401
    assert calls == ["test-access-token-single-use"]


def test_msg91_mismatched_number_is_rejected_and_rate_limited(isolated_env, monkeypatch):
    from app.core.config import get_settings
    from app.services.otp_provider import OtpVerificationResult

    app, _, _, _ = _setup_app_and_seed_owner(isolated_env[0])
    monkeypatch.setenv("OTP_PROVIDER", "msg91")
    monkeypatch.setenv("MSG91_AUTHKEY", "test-msg91-authkey")
    monkeypatch.setenv("OTP_RATE_LIMIT_PER_HOUR", "1")
    get_settings.cache_clear()

    calls = []

    async def verify_token(token):
        calls.append(token)
        return OtpVerificationResult(verified=True, mobile_e164="+919123456789")

    monkeypatch.setattr("app.routers.auth_customer.verify_msg91_access_token", verify_token)
    client = TestClient(app)
    headers = {"X-App-Client": "com.atulmolders.customer"}

    mismatched = client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": "+919876543210", "access_token": "test-access-token-mismatch"},
    )
    limited = client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": "+919876543210", "access_token": "test-access-token-next"},
    )

    assert mismatched.status_code == 401
    assert limited.status_code == 429
    assert calls == ["test-access-token-mismatch"]
