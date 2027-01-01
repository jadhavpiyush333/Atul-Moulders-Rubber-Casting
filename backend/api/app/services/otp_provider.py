import re
from collections import defaultdict
from dataclasses import dataclass

import httpx
from app.core.config import get_settings


MSG91_VERIFY_URL = "https://api.msg91.com/api/v5/widget/verifyAccessToken"


@dataclass
class OtpDispatchResult:
    delivered: bool
    provider: str
    status: str


@dataclass(frozen=True)
class OtpVerificationResult:
    verified: bool
    mobile_e164: str | None = None


class Msg91ProviderError(RuntimeError):
    pass


# In-memory test/dev sink ONLY active when OTP_PROVIDER == "dev_local_sink".
_DEV_OTP_SINK: dict[str, list[str]] = defaultdict(list)


def get_dev_last_otp(mobile_e164: str) -> str | None:
    if get_settings().OTP_PROVIDER != "dev_local_sink":
        return None
    codes = _DEV_OTP_SINK.get(mobile_e164)
    return codes[-1] if codes else None


def clear_dev_otp_sink() -> None:
    _DEV_OTP_SINK.clear()


async def send_sms_otp(mobile_e164: str, otp: str) -> OtpDispatchResult:
    settings = get_settings()
    if settings.OTP_PROVIDER == "dev_local_sink":
        _DEV_OTP_SINK[mobile_e164].append(otp)
        return OtpDispatchResult(delivered=True, provider="dev_local_sink", status="QUEUED_DEV_SINK")

    if settings.OTP_PROVIDER == "msg91":
        raise RuntimeError("MSG91 OTP delivery must use the configured mobile SDK.")

    raise RuntimeError(f"Unsupported OTP provider: {settings.OTP_PROVIDER}")


def _normalize_msg91_mobile(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    return None


async def verify_msg91_access_token(
    access_token: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> OtpVerificationResult:
    authkey = get_settings().MSG91_AUTHKEY.get_secret_value()
    if not authkey:
        raise Msg91ProviderError("MSG91_AUTHKEY is not configured.")

    async def verify_with(client_to_use: httpx.AsyncClient) -> OtpVerificationResult:
        try:
            response = await client_to_use.post(
                MSG91_VERIFY_URL,
                headers={"authkey": authkey},
                json={"access-token": access_token},
            )
        except httpx.HTTPError as exc:
            raise Msg91ProviderError("MSG91 verification request failed.") from exc

        if response.status_code in (401, 403, 429) or response.status_code >= 500:
            raise Msg91ProviderError("MSG91 verification service is unavailable.")
        try:
            payload = response.json()
        except ValueError as exc:
            raise Msg91ProviderError("MSG91 returned an invalid verification response.") from exc

        if not response.is_success or not isinstance(payload, dict) or payload.get("type") != "success":
            return OtpVerificationResult(verified=False)

        return OtpVerificationResult(
            verified=True,
            mobile_e164=_normalize_msg91_mobile(payload.get("message")),
        )

    if client is not None:
        return await verify_with(client)

    async with httpx.AsyncClient(timeout=10.0) as client_to_use:
        return await verify_with(client_to_use)
