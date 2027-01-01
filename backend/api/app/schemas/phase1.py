from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.input_validation import (
    normalize_text,
    reject_unsafe_unicode,
    validate_address,
    validate_name,
    validate_pin_code,
    validate_shop_name,
)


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
        return normalize_text(reject_unsafe_unicode(v)) or "India"

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        return validate_name(v, field_label="Full name")

    @field_validator("shop_name")
    @classmethod
    def validate_customer_shop_name(cls, v: str) -> str:
        return validate_shop_name(v)

    @field_validator("shop_address_line1")
    @classmethod
    def validate_shop_address_line1(cls, v: str) -> str:
        return validate_address(v)

    @field_validator("shop_address_line2", "landmark")
    @classmethod
    def validate_optional_address_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        normalized = reject_unsafe_unicode(v)
        if not normalized:
            return None
        if len(normalized) > 250:
            raise ValueError("Address text is too long")
        return normalized

    @field_validator("city", "state")
    @classmethod
    def validate_location_name(cls, v: str) -> str:
        return validate_name(v, field_label="City or state", min_length=2, max_length=120)

    @field_validator("pin_code")
    @classmethod
    def validate_customer_pin(cls, v: str) -> str:
        return validate_pin_code(v)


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

    @field_validator("full_name")
    @classmethod
    def validate_profile_full_name(cls, v: str | None) -> str | None:
        return None if v is None else validate_name(v, field_label="Full name")

    @field_validator("shop_name")
    @classmethod
    def validate_profile_shop_name(cls, v: str | None) -> str | None:
        return None if v is None else validate_shop_name(v)

    @field_validator("shop_address_line1")
    @classmethod
    def validate_profile_address(cls, v: str | None) -> str | None:
        return None if v is None else validate_address(v)

    @field_validator("shop_address_line2")
    @classmethod
    def validate_profile_optional_address(cls, v: str | None) -> str | None:
        if v is None:
            return None
        normalized = reject_unsafe_unicode(v)
        if len(normalized) > 250:
            raise ValueError("Address text is too long")
        return normalized or None

    @field_validator("city", "state")
    @classmethod
    def validate_profile_location(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validate_name(v, field_label="City or state", min_length=2, max_length=120)

    @field_validator("pin_code")
    @classmethod
    def validate_profile_pin(cls, v: str | None) -> str | None:
        return None if v is None else validate_pin_code(v)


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


class CustomerStatusUpdate(StrictModel):
    status: Literal["APPROVED", "REJECTED", "SUSPENDED"]
    reason: str = Field(min_length=2, max_length=500)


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
