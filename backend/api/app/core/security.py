import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_password_hasher = PasswordHasher()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_at(secret_b32: str, counter: int, digits: int = 6) -> str:
    padded = secret_b32.upper() + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return f"{code_int:0{digits}d}"


def verify_totp(secret_b32: str, code: str, window: int = 1) -> bool:
    if not code.isdigit() or len(code) != 6:
        return False
    step = int(time.time() // 30)
    for offset in range(-window, window + 1):
        expected = _totp_at(secret_b32, step + offset)
        if hmac.compare_digest(expected, code):
            return True
    return False


def current_totp_code(secret_b32: str) -> str:
    return _totp_at(secret_b32, int(time.time() // 30))


def generate_numeric_otp(length: int = 6) -> str:
    return f"{secrets.randbelow(10**length):0{length}d}"


def hmac_otp(otp: str, mobile_e164: str, purpose: str) -> str:
    secret = get_settings().OTP_HMAC_SECRET.encode("utf-8")
    payload = f"{mobile_e164}:{purpose}:{otp}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def verify_hmac_otp(otp: str, mobile_e164: str, purpose: str, stored_hash: str) -> bool:
    candidate = hmac_otp(otp, mobile_e164, purpose)
    return hmac.compare_digest(candidate, stored_hash)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    role: str,
    aal: str = "aal1",
    extra_claims: dict[str, Any] | None = None,
    expires_minutes: int | None = None,
) -> str:
    settings = get_settings()
    now = utc_now()
    ttl = expires_minutes or settings.JWT_ACCESS_TOKEN_MINUTES
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "aal": aal,
        "iss": settings.JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
        "jti": secrets.token_hex(16),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=["HS256"],
        issuer=settings.JWT_ISSUER,
    )
