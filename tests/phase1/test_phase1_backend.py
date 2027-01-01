import hashlib
import json
import os
import subprocess
import sys
import sqlite3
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
    monkeypatch.setenv("JWT_ISSUER", "atul-molders-api")
    monkeypatch.setenv("JWT_CUSTOMER_AUDIENCE", "com.atulmolders.customer")
    monkeypatch.setenv("JWT_OWNER_AUDIENCE", "com.atulmolders.shop")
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
    from pydantic import ValidationError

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
    Settings(
        JWT_SECRET_KEY="valid-jwt-secret-" + "a" * 32,
        OTP_HMAC_SECRET="valid-otp-secret-" + "b" * 32,
    )
    with pytest.raises(ValidationError, match="must not contain placeholder text"):
        Settings(
            JWT_SECRET_KEY="CHANGE_ME_JWT_SECRET_AT_LEAST_32_CHARS",
            OTP_HMAC_SECRET="b" * 40,
        )
    with pytest.raises(ValidationError, match="must be different"):
        Settings(
            JWT_SECRET_KEY="identical-secret-" + "a" * 32,
            OTP_HMAC_SECRET="identical-secret-" + "a" * 32,
        )
    with pytest.raises(ValidationError, match="is required"):
        Settings(JWT_SECRET_KEY="", OTP_HMAC_SECRET="")

    # Ensure no .env file is tracked by git
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert not any(Path(p).name == ".env" for p in tracked)


def test_strict_jwt_audience_and_token_type_validation(monkeypatch):
    import time
    import jwt

    from app.core.config import get_settings
    from app.core.security import create_access_token, decode_access_token

    secret = "controlled-test-jwt-secret-at-least-32-characters"
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    monkeypatch.setenv("JWT_ISSUER", "atul-molders-api")
    monkeypatch.setenv("JWT_CUSTOMER_AUDIENCE", "com.atulmolders.customer")
    monkeypatch.setenv("JWT_OWNER_AUDIENCE", "com.atulmolders.shop")
    monkeypatch.setenv("OTP_HMAC_SECRET", "controlled-test-otp-hmac-secret-at-least-32-characters")
    get_settings.cache_clear()

    now = int(time.time())
    base = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "role": "CUSTOMER",
        "aal": "aal1",
        "iss": "atul-molders-api",
        "aud": "com.atulmolders.customer",
        "iat": now,
        "exp": now + 300,
        "token_type": "customer_access",
    }

    customer_token = create_access_token(
        subject=base["sub"],
        role="CUSTOMER",
        token_type="customer_access",
        audience="com.atulmolders.customer",
        extra_claims={"authorization_version": 0},
    )
    owner_token = create_access_token(
        subject="00000000-0000-0000-0000-000000000002",
        role="OWNER",
        token_type="owner_access",
        audience="com.atulmolders.shop",
        aal="aal2",
    )
    mfa_token = create_access_token(
        subject="00000000-0000-0000-0000-000000000002",
        role="OWNER_CHALLENGE",
        token_type="owner_mfa_challenge",
        audience="com.atulmolders.shop",
        expires_minutes=5,
    )

    customer_claims = decode_access_token(
        customer_token,
        expected_audience="com.atulmolders.customer",
        expected_token_type="customer_access",
        expected_role="CUSTOMER",
    )
    owner_claims = decode_access_token(
        owner_token,
        expected_audience="com.atulmolders.shop",
        expected_token_type="owner_access",
        expected_role="OWNER",
    )
    assert customer_claims["aud"] == "com.atulmolders.customer"
    assert owner_claims["aud"] == "com.atulmolders.shop"
    assert customer_claims["token_type"] == "customer_access"
    assert owner_claims["token_type"] == "owner_access"
    assert mfa_token

    missing_audience = jwt.encode({k: v for k, v in base.items() if k != "aud"}, secret, algorithm="HS256")
    incorrect_audience = jwt.encode({**base, "aud": "com.atulmolders.shop"}, secret, algorithm="HS256")
    empty_audience = jwt.encode({**base, "aud": ""}, secret, algorithm="HS256")
    invalid_issuer = jwt.encode({**base, "iss": "wrong-issuer"}, secret, algorithm="HS256")
    expired = jwt.encode({**base, "exp": now - 1}, secret, algorithm="HS256")
    future_not_before = jwt.encode({**base, "aud": "com.atulmolders.customer", "nbf": now + 300}, secret, algorithm="HS256")
    missing_token_type = jwt.encode(
        {k: v for k, v in base.items() if k != "token_type"},
        secret,
        algorithm="HS256",
    )
    unknown_token_type = jwt.encode({**base, "token_type": "unknown"}, secret, algorithm="HS256")
    missing_authorization_version = jwt.encode({**base, "aud": "com.atulmolders.customer"}, secret, algorithm="HS256")
    negative_authorization_version = jwt.encode(
        {**base, "aud": "com.atulmolders.customer", "authorization_version": -1},
        secret,
        algorithm="HS256",
    )
    invalid_signature = jwt.encode(
        {**base, "aud": "com.atulmolders.customer"},
        "wrong-controlled-test-key-at-least-32-characters",
        algorithm="HS256",
    )
    unsupported_algorithm = jwt.encode({**base, "aud": "com.atulmolders.customer"}, secret, algorithm="HS384")

    rejection_cases = (
        missing_audience,
        incorrect_audience,
        empty_audience,
        invalid_issuer,
        expired,
        missing_token_type,
        unknown_token_type,
        invalid_signature,
        unsupported_algorithm,
        future_not_before,
        missing_authorization_version,
        negative_authorization_version,
    )
    for token in rejection_cases:
        with pytest.raises(jwt.PyJWTError):
            decode_access_token(
                token,
                expected_audience="com.atulmolders.customer",
                expected_token_type="customer_access",
                expected_role="CUSTOMER",
            )

    with pytest.raises(jwt.PyJWTError):
        decode_access_token(
            owner_token,
            expected_audience="com.atulmolders.customer",
            expected_token_type="customer_access",
            expected_role="CUSTOMER",
        )
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(
            customer_token,
            expected_audience="com.atulmolders.shop",
            expected_token_type="owner_access",
            expected_role="OWNER",
        )
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(
            mfa_token,
            expected_audience="com.atulmolders.shop",
            expected_token_type="owner_access",
            expected_role="OWNER",
        )

    monkeypatch.setenv("JWT_CUSTOMER_AUDIENCE", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="JWT audience configuration"):
        decode_access_token(
            customer_token,
            expected_audience="",
            expected_token_type="customer_access",
            expected_role="CUSTOMER",
        )

    monkeypatch.setenv("JWT_ISSUER", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="JWT issuer configuration"):
        decode_access_token(
            customer_token,
            expected_audience="com.atulmolders.customer",
            expected_token_type="customer_access",
            expected_role="CUSTOMER",
        )

    get_settings.cache_clear()


def test_firebase_admin_initialization_fail_closed(tmp_path, monkeypatch):
    import firebase_admin
    from firebase_admin import credentials

    from app.core.config import get_settings
    import app.core.firebase_admin as firebase_module

    monkeypatch.setenv("OTP_HMAC_SECRET", "controlled-test-otp-hmac-secret-at-least-32-characters")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "atul-molders-rubber-casting")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    monkeypatch.setenv("FIREBASE_ADMIN_CREDENTIALS_PATH", "")
    get_settings.cache_clear()
    firebase_module._firebase_app = None

    with pytest.raises(firebase_module.FirebaseConfigurationError, match="not configured"):
        firebase_module.initialize_firebase_admin()

    credential_path = tmp_path / "firebase-admin.json"
    credential_path.write_text(
        '{"type":"service_account","project_id":"atul-molders-rubber-casting",'
        '"private_key":"-----BEGIN PRIVATE KEY-----controlled-test-----END PRIVATE KEY-----",'
        '"client_email":"controlled@example.test"}',
        encoding="utf-8",
    )
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(credential_path))
    get_settings.cache_clear()

    monkeypatch.setattr(firebase_admin, "get_app", lambda: (_ for _ in ()).throw(ValueError()))
    monkeypatch.setattr(credentials, "Certificate", lambda _path: object())
    mock_app = object()
    monkeypatch.setattr(firebase_admin, "initialize_app", lambda *_args, **_kwargs: mock_app)

    assert firebase_module.initialize_firebase_admin() is mock_app
    assert firebase_module.initialize_firebase_admin() is mock_app

    mismatch_path = tmp_path / "firebase-admin-mismatch.json"
    mismatch_path.write_text(
        '{"type":"service_account","project_id":"wrong-project",'
        '"private_key":"controlled-test-private-key","client_email":"controlled@example.test"}',
        encoding="utf-8",
    )
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(mismatch_path))
    get_settings.cache_clear()
    firebase_module._firebase_app = None

    with pytest.raises(firebase_module.FirebaseConfigurationError, match="does not match"):
        firebase_module.initialize_firebase_admin()

    get_settings.cache_clear()


def test_otp_hmac_expiry_and_replay(isolated_env, monkeypatch):
    from app.services.otp_provider import get_dev_last_otp

    db_path, _ = isolated_env
    app, _, _, _ = _setup_app_and_seed_owner(db_path)
    client = TestClient(app)
    headers = {"X-App-Client": "com.atulmolders.customer"}
    mobile = "+919876543210"

    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=headers,
        json={"mobile_e164": mobile},
    ).status_code == 200
    otp = get_dev_last_otp(mobile)
    assert otp is not None
    assert client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": mobile, "otp": "000000"},
    ).status_code == 401

    assert client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": mobile, "otp": otp},
    ).status_code == 200
    assert client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": mobile, "otp": otp},
    ).status_code == 400

    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=headers,
        json={"mobile_e164": "+919123456789"},
    ).status_code == 200
    expired_mobile = "+919123456789"
    expired_otp = get_dev_last_otp(expired_mobile)
    assert expired_otp is not None

    connection = sqlite3.connect(db_path)
    connection.execute(
        "UPDATE otp_challenges SET expires_at='2000-01-01 00:00:00' WHERE mobile_e164=?",
        (expired_mobile,),
    )
    connection.commit()
    connection.close()
    assert client.post(
        "/v1/auth/customer/otp/verify",
        headers=headers,
        json={"mobile_e164": expired_mobile, "otp": expired_otp},
    ).status_code == 400


def test_root_env_loads_from_outside_working_directory(tmp_path, monkeypatch):
    import app.core.config as config

    env_root = tmp_path / "repo"
    env_root.mkdir()
    (env_root / ".env").write_text(
        "APP_NAME=loaded-from-root-env\n"
        "JWT_SECRET_KEY=test-root-env-jwt-secret-aaaaaaaaaaaaaaaa\n"
        "OTP_HMAC_SECRET=test-root-env-otp-secret-bbbbbbbbbbbbbbbb\n",
        encoding="utf-8",
    )
    outside_cwd = tmp_path / "outside"
    outside_cwd.mkdir()
    monkeypatch.chdir(outside_cwd)
    monkeypatch.setattr(config, "REPOSITORY_ROOT", env_root)
    monkeypatch.delenv("APP_NAME", raising=False)
    config.get_settings.cache_clear()

    try:
        assert config.get_settings().APP_NAME == "loaded-from-root-env"
    finally:
        config.get_settings.cache_clear()


def test_missing_msg91_configuration_fails_safely():
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError, match="Valid configuration is required for MSG91") as exc_info:
        Settings(
            OTP_PROVIDER="msg91",
            OTP_HMAC_SECRET="controlled-test-otp-hmac-secret-at-least-32-characters",
            MSG91_AUTHKEY="ROTATE_AND_CONFIGURE_LOCALLY",
            MSG91_WIDGET_ID="widget-id",
            MSG91_TOKEN_AUTH="REGENERATE_AND_CONFIGURE_IN_MOBILE_BUILD",
        )
    assert "ROTATE_AND_CONFIGURE_LOCALLY" not in str(exc_info.value)
    assert "REGENERATE_AND_CONFIGURE_IN_MOBILE_BUILD" not in str(exc_info.value)


def test_placeholder_live_database_and_supabase_storage_fail_safely():
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError, match="valid PostgreSQL DATABASE_URL"):
        Settings(
            DATABASE_URL="postgresql+asyncpg://postgres:REPLACE_PASSWORD@db.example.supabase.co:5432/postgres",
            JWT_SECRET_KEY="a" * 40,
            OTP_HMAC_SECRET="b" * 40,
        )

    with pytest.raises(ValidationError, match="Valid configuration is required for Supabase Storage"):
        Settings(
            APP_ENV="development",
            DATABASE_URL="sqlite+aiosqlite:///./test.db",
            STORAGE_BACKEND="supabase_private",
            SUPABASE_URL="https://YOUR_PROJECT_REF.supabase.co",
            SUPABASE_PUBLISHABLE_KEY="",
            SUPABASE_SERVICE_ROLE_KEY="REPLACE_WITH_SERVICE_ROLE_KEY",
            JWT_SECRET_KEY="a" * 40,
            OTP_HMAC_SECRET="b" * 40,
        )


def test_async_database_url_normalizes_postgresql_scheme():
    from app.core.config import normalize_async_database_url

    assert normalize_async_database_url("postgresql://user:pass@host/db").startswith(
        "postgresql+asyncpg://"
    )
    assert normalize_async_database_url("postgres://user:pass@host/db").startswith(
        "postgresql+asyncpg://"
    )


def test_settings_repr_and_logs_redact_secrets(caplog):
    import logging

    from app.core.config import Settings

    secrets = (
        "db-password-unique",
        "jwt-secret-unique",
        "otp-secret-unique",
        "msg91-authkey-unique",
        "widget-token-unique",
        "supabase-service-key-unique",
    )
    settings = Settings(
        DATABASE_URL=f"postgresql+asyncpg://user:{secrets[0]}@db.example.test/app",
        JWT_SECRET_KEY=secrets[1] * 4,
        OTP_HMAC_SECRET=secrets[2] * 4,
        MSG91_AUTHKEY=secrets[3],
        MSG91_TOKEN_AUTH=secrets[4],
        SUPABASE_SERVICE_ROLE_KEY=secrets[5],
    )

    logging.getLogger("settings-redaction-test").warning("Settings loaded: %s", settings)
    for secret in secrets:
        assert secret not in repr(settings)
        assert secret not in caplog.text


def test_supabase_storage_selection_does_not_report_success_without_storage(isolated_env, monkeypatch):
    from fastapi import HTTPException

    from app.core.config import get_settings
    from app.services.storage import save_private_customer_file

    monkeypatch.setenv("STORAGE_BACKEND", "supabase_private")
    get_settings.cache_clear()

    with pytest.raises(HTTPException) as exc_info:
        save_private_customer_file("customer-id", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)

    assert exc_info.value.status_code == 503
    assert "has not been implemented" in exc_info.value.detail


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


def test_customer_account_status_lifecycle(isolated_env):
    db_path, _ = isolated_env
    app, _, _, totp_secret = _setup_app_and_seed_owner(db_path)
    client = TestClient(app)
    owner_token, device_token, _ = _login_owner(client, totp_secret)
    owner_headers = {
        "Authorization": f"Bearer {owner_token}",
        "X-App-Client": "com.atulmolders.shop",
        "X-Device-Token": device_token,
    }
    customer_headers = {"X-App-Client": "com.atulmolders.customer"}

    policy_ids = _publish_all_policies(client, owner_token, device_token)
    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210"},
    ).status_code == 200
    from app.services.otp_provider import get_dev_last_otp

    otp = get_dev_last_otp("+919876543210")
    registration = client.post(
        "/v1/auth/customer/otp/verify",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210", "otp": otp},
    )
    assert registration.status_code == 200
    registration_data = registration.json()
    assert registration_data["status"] == "PENDING"
    assert registration_data["onboarding_required"] is True
    registration_headers = {
        "Authorization": f"Bearer {registration_data['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }
    assert client.get("/v1/customer/profile", headers=registration_headers).status_code == 401

    onboarding = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json={
            "preferred_language": "en",
            "privacy_policy_version_id": policy_ids["PRIVACY_POLICY"],
            "privacy_policy_ack": True,
            "terms_version_id": policy_ids["TERMS"],
            "terms_acceptance": True,
            "core_notice_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
            "core_processing_consent": True,
            "full_name": "Status Test Jewellers",
            "shop_name": "Status Test Shop",
            "shop_address_line1": "1 Test Road",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pin_code": "400001",
        },
    )
    assert onboarding.status_code == 200
    assert onboarding.json()["status"] == "APPROVED"
    onboarding_headers = {
        "Authorization": f"Bearer {onboarding.json()['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }
    assert client.get("/v1/customer/profile", headers=onboarding_headers).status_code == 200

    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=customer_headers,
        json={"mobile_e164": "+919123456789"},
    ).status_code == 200
    rejected_registration = client.post(
        "/v1/auth/customer/otp/verify",
        headers=customer_headers,
        json={"mobile_e164": "+919123456789", "otp": get_dev_last_otp("+919123456789")},
    )
    assert rejected_registration.status_code == 200
    rejected_id = rejected_registration.json()["customer_id"]
    rejected = client.patch(
        f"/v1/shop/customers/{rejected_id}/status",
        headers=owner_headers,
        json={"status": "REJECTED", "reason": "Registration verification failed"},
    )
    assert rejected.status_code == 200, rejected.text
    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=customer_headers,
        json={"mobile_e164": "+919123456789"},
    ).status_code == 200
    assert client.post(
        "/v1/auth/customer/otp/verify",
        headers=customer_headers,
        json={
            "mobile_e164": "+919123456789",
            "otp": get_dev_last_otp("+919123456789"),
        },
    ).status_code == 403

    access_headers = {
        "Authorization": f"Bearer {onboarding.json()['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }
    assert client.get("/v1/customer/profile", headers=access_headers).status_code == 200

    self_change = client.patch(
        f"/v1/shop/customers/{registration_data['customer_id']}/status",
        headers=access_headers,
        json={"status": "APPROVED", "reason": "Self approval"},
    )
    assert self_change.status_code == 401

    suspended = client.patch(
        f"/v1/shop/customers/{registration_data['customer_id']}/status",
        headers=owner_headers,
        json={"status": "SUSPENDED", "reason": "Security review"},
    )
    assert suspended.status_code == 200
    assert client.get("/v1/customer/profile", headers=access_headers).status_code == 403

    invalid_transition = client.patch(
        f"/v1/shop/customers/{registration_data['customer_id']}/status",
        headers=owner_headers,
        json={"status": "SUSPENDED", "reason": "Invalid repeated suspension"},
    )
    assert invalid_transition.status_code == 409

    restored = client.patch(
        f"/v1/shop/customers/{registration_data['customer_id']}/status",
        headers=owner_headers,
        json={"status": "APPROVED", "reason": "Security review completed"},
    )
    assert restored.status_code == 200
    assert client.get("/v1/customer/profile", headers=access_headers).status_code == 403
    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210"},
    ).status_code == 200
    restored_access = client.post(
        "/v1/auth/customer/otp/verify",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210", "otp": get_dev_last_otp("+919876543210")},
    )
    assert restored_access.status_code == 200
    restored_headers = {
        "Authorization": f"Bearer {restored_access.json()['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }
    assert client.get("/v1/customer/profile", headers=restored_headers).status_code == 200
    rejected_after_approval = client.patch(
        f"/v1/shop/customers/{registration_data['customer_id']}/status",
        headers=owner_headers,
        json={"status": "REJECTED", "reason": "Account rejected after review"},
    )
    assert rejected_after_approval.status_code == 200
    assert client.get("/v1/customer/profile", headers=restored_headers).status_code == 403

    logs = client.get("/v1/shop/audit-logs", headers=owner_headers).json()["audit_logs"]
    actions = {entry["action"] for entry in logs}
    assert "CUSTOMER_STATUS_APPROVED" in actions
    assert "CUSTOMER_STATUS_SUSPENDED" in actions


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
    assert client.get("/v1/customer/profile", headers=auth_a).status_code == 401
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
    assert r_ok.json()["status"] == "APPROVED"
    auth_a = {
        "Authorization": f"Bearer {r_ok.json()['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }
    assert client.get("/v1/customer/profile", headers=auth_a).status_code == 200

    customer_a_id = r_ok.json()["customer_id"]

    # Customer A MUST NOT access owner admin APIs (even if spoofing X-App-Client!)
    assert client.get("/v1/shop/customers", headers=auth_a).status_code == 401
    assert (
        client.get(
            "/v1/shop/customers",
            headers={"Authorization": f"Bearer {token_a}", "X-App-Client": "com.atulmolders.shop"},
        ).status_code
        == 401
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
    assert client.get(f"/v1/customer/storage/{obj_id}", headers=auth_b).status_code == 401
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
    monkeypatch.setenv("MSG91_WIDGET_ID", "test-msg91-widget")
    monkeypatch.setenv("MSG91_TOKEN_AUTH", "test-msg91-token-auth")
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
    monkeypatch.setenv("MSG91_WIDGET_ID", "test-msg91-widget")
    monkeypatch.setenv("MSG91_TOKEN_AUTH", "test-msg91-token-auth")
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


@pytest.mark.parametrize(
    "value",
    [
        "abc",
        "x y z",
        "test test",
        "qwerty",
        "123456",
        "Aaaabbbb",
        "unknown",
        "Ab1\u200bcd",
    ],
)
def test_registration_name_validation_rejects_invalid_values(value):
    from app.core.input_validation import validate_name

    with pytest.raises(ValueError):
        validate_name(value, field_label="Full name")


@pytest.mark.parametrize(
    "value",
    [
        "Ramesh Sharma",
        "रमेश शर्मा",
        "S. N. Iyer",
        "Anne-Marie O'Connor",
        "李 明",
    ],
)
def test_registration_name_validation_accepts_legitimate_names(value):
    from app.core.input_validation import validate_name

    assert validate_name(value, field_label="Full name") == value


def test_registration_api_bypass_validation_duplicate_retry_and_unicode(isolated_env):
    db_path, _ = isolated_env
    app, _, _, totp_secret = _setup_app_and_seed_owner(db_path)
    client = TestClient(app)
    owner_token, device_token, _ = _login_owner(client, totp_secret)
    policy_ids = _publish_all_policies(client, owner_token, device_token)
    customer_headers = {"X-App-Client": "com.atulmolders.customer"}

    assert client.post(
        "/v1/auth/customer/otp/send",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210"},
    ).status_code == 200
    from app.services.otp_provider import get_dev_last_otp

    otp = get_dev_last_otp("+919876543210")
    registration = client.post(
        "/v1/auth/customer/otp/verify",
        headers=customer_headers,
        json={"mobile_e164": "+919876543210", "otp": otp},
    )
    assert registration.status_code == 200
    registration_headers = {
        "Authorization": f"Bearer {registration.json()['access_token']}",
        "X-App-Client": "com.atulmolders.customer",
    }

    base_payload = {
        "preferred_language": "hi",
        "privacy_policy_version_id": policy_ids["PRIVACY_POLICY"],
        "privacy_policy_ack": True,
        "terms_version_id": policy_ids["TERMS"],
        "terms_acceptance": True,
        "core_notice_version_id": policy_ids["CORE_PROCESSING_NOTICE"],
        "core_processing_consent": True,
        "full_name": "रमेश शर्मा",
        "shop_name": "Shree Ganesh Jewellers",
        "shop_address_line1": "Shop 12, Zaveri Bazaar",
        "city": "Mumbai",
        "state": "Maharashtra",
        "pin_code": "400002",
    }

    invalid_payload = dict(base_payload)
    invalid_payload["full_name"] = "test test"
    invalid = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=invalid_payload,
    )
    assert invalid.status_code == 422
    assert "full_name" in invalid.text

    invalid_pin = dict(base_payload)
    invalid_pin["pin_code"] = "111111"
    invalid_pin_result = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=invalid_pin,
    )
    assert invalid_pin_result.status_code == 422

    malicious_payload = dict(base_payload)
    malicious_payload["full_name"] = "Ramesh\u202esharma"
    malicious = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=malicious_payload,
    )
    assert malicious.status_code == 422

    successful = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=base_payload,
    )
    assert successful.status_code == 200
    assert successful.json()["status"] == "APPROVED"
    assert successful.json()["access_token"]

    retry = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=base_payload,
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == "APPROVED"

    conflicting = dict(base_payload)
    conflicting["full_name"] = "Anjali Sharma"
    conflict_result = client.post(
        "/v1/customer/onboarding",
        headers=registration_headers,
        json=conflicting,
    )
    assert conflict_result.status_code == 409
