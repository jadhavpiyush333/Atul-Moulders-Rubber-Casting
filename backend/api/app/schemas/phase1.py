from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Owner Auth ---
class OwnerLoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class OwnerLoginResponse(StrictModel):
    mfa_required: bool = True
    challenge_token: str


class OwnerMfaVerifyRequest(StrictModel):
    challenge_token: str = Field(min_length=16)
    totp_code: str = Field(pattern=r"^\d{6}$")
    device_fingerprint: str = Field(min_length=8, max_length=256)
    device_label: str = Field(min_length=2, max_length=120)


class OwnerMfaVerifyResponse(StrictModel):
    access_token: str
    token_type: str = "bearer"
    aal: str = "aal2"
    device_id: str
    device_token: str


# --- Customer OTP & Onboarding ---
class CustomerOtpSendRequest(StrictModel):
    mobile_e164: str = Field(pattern=r"^\+91[6-9]\d{9}$")


class CustomerOtpVerifyRequest(StrictModel):
    mobile_e164: str = Field(pattern=r"^\+91[6-9]\d{9}$")
    otp: str | None = Field(default=None, pattern=r"^\d{6}$")
    access_token: str | None = Field(default=None, min_length=16, max_length=8192)

    @model_validator(mode="after")
    def require_one_verification_credential(self) -> "CustomerOtpVerifyRequest":
        if (self.otp is None) == (self.access_token is None):
            raise ValueError("Provide exactly one of otp or access_token.")
        return self


class CustomerAuthResponse(StrictModel):
    access_token: str
    token_type: str = "bearer"
    customer_id: str
    customer_code: str
    status: str
    onboarding_required: bool


class CustomerOnboardingRequest(StrictModel):
    preferred_language: Literal["en", "hi"] = "en"
    privacy_policy_version_id: str
    privacy_policy_ack: bool
    terms_version_id: str
    terms_acceptance: bool
    core_notice_version_id: str
    core_processing_consent: bool
    marketing_notice_version_id: str | None = None
    marketing_consent: bool = False

    full_name: str = Field(min_length=2, max_length=120)
    shop_name: str = Field(min_length=2, max_length=160)
    shop_address_line1: str = Field(min_length=4, max_length=250)
    shop_address_line2: str | None = Field(default=None, max_length=250)
    landmark: str | None = Field(default=None, max_length=160)
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    pin_code: str = Field(pattern=r"^[1-9][0-9]{5}$")
    country: str = Field(default="India", max_length=80)
    email: EmailStr | None = None

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: str) -> str:
        return v.strip() or "India"


class CustomerProfileUpdateRequest(StrictModel):
    preferred_language: Literal["en", "hi"] | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    shop_name: str | None = Field(default=None, min_length=2, max_length=160)
    shop_address_line1: str | None = Field(default=None, min_length=4, max_length=250)
    shop_address_line2: str | None = Field(default=None, max_length=250)
    landmark: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, min_length=2, max_length=120)
    state: str | None = Field(default=None, min_length=2, max_length=120)
    pin_code: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")
    email: EmailStr | None = None


class ConsentUpdateRequest(StrictModel):
    policy_version_id: str
    consent_type: Literal[
        "PRIVACY_POLICY_ACK",
        "TERMS_ACCEPTANCE",
        "CORE_PROCESSING_CONSENT",
        "MARKETING_CONSENT",
        "AI_PROCESSING_CONSENT",
    ]
    action: Literal["GRANTED", "WITHDRAWN"]
    language_shown: Literal["en", "hi"] = "en"


class PrivacyRequestCreate(StrictModel):
    request_type: Literal["DATA_EXPORT", "CORRECTION", "CONSENT_WITHDRAWAL", "ACCOUNT_DELETION"]
    details: str | None = Field(default=None, max_length=1000)


# --- Admin Policy & Settings ---
class PolicyVersionCreate(StrictModel):
    doc_type: Literal["PRIVACY_POLICY", "TERMS", "CORE_PROCESSING_NOTICE", "MARKETING_NOTICE", "AI_NOTICE"]
    version_tag: str = Field(min_length=2, max_length=32)
    title_en: str = Field(min_length=3, max_length=200)
    title_hi: str = Field(min_length=3, max_length=200)
    body_en: str = Field(min_length=10)
    body_hi: str = Field(min_length=10)
    make_current: bool = True


class AppSettingUpsert(StrictModel):
    setting_value: dict[str, Any]
    is_public: bool = False


class AuditLogOut(StrictModel):
    id: str
    actor_id: str | None
    actor_role: str
    app_client: str | None
    action: str
    resource_type: str
    resource_id: str | None
    created_at: datetime
