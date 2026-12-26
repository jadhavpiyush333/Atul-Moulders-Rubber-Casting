"""Phase 1 core schema

Revision ID: 20261218_0001
Revises:
Create Date: 2026-12-18 22:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261218_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "owners",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("totp_secret_enc", sa.Text(), nullable=True),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "owner_trusted_devices",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("device_fingerprint_hash", sa.String(length=128), nullable=False),
        sa.Column("device_label", sa.Text(), nullable=False),
        sa.Column("device_token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("owner_id", "device_fingerprint_hash", name="uq_owner_device_fp"),
        sa.CheckConstraint("status IN ('PENDING', 'ACTIVE', 'REVOKED')", name="ck_owner_device_status"),
    )
    op.create_index("idx_owner_trusted_devices_owner", "owner_trusted_devices", ["owner_id", "status"])

    op.create_table(
        "owner_login_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("email_used", sa.String(length=255), nullable=True),
        sa.Column("device_id", sa.String(length=36), sa.ForeignKey("owner_trusted_devices.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('LOGIN_OK', 'MFA_OK', 'LOGIN_FAIL', 'MFA_FAIL', 'DEVICE_REGISTERED', 'DEVICE_REVOKED', 'LOCKED_OUT')",
            name="ck_owner_login_event_type",
        ),
    )
    op.create_index("idx_owner_login_events_owner_time", "owner_login_events", ["owner_id", "created_at"])

    op.create_table(
        "customers",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("customer_code", sa.String(length=32), nullable=False, unique=True),
        sa.Column("mobile_e164", sa.String(length=20), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("preferred_language", sa.String(length=4), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING_ONBOARDING', 'ACTIVE', 'SUSPENDED', 'ANONYMIZED_DELETED')",
            name="ck_customer_status",
        ),
        sa.CheckConstraint("preferred_language IN ('en', 'hi')", name="ck_customer_lang"),
    )
    op.create_index("idx_customers_mobile", "customers", ["mobile_e164"])

    op.create_table(
        "customer_profiles",
        sa.Column("customer_id", sa.String(length=36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("shop_name", sa.Text(), nullable=False),
        sa.Column("shop_address_line1", sa.Text(), nullable=False),
        sa.Column("shop_address_line2", sa.Text(), nullable=True),
        sa.Column("landmark", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("pin_code", sa.String(length=10), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("profile_photo_path", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "otp_challenges",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("mobile_e164", sa.String(length=20), nullable=False),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("otp_hmac_hash", sa.String(length=128), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("request_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("purpose IN ('LOGIN_REGISTER', 'MOBILE_CHANGE')", name="ck_otp_purpose"),
    )
    op.create_index("idx_otp_challenges_mobile_time", "otp_challenges", ["mobile_e164", "created_at"])

    op.create_table(
        "policy_versions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("doc_type", sa.String(length=32), nullable=False),
        sa.Column("version_tag", sa.String(length=32), nullable=False),
        sa.Column("title_en", sa.Text(), nullable=False),
        sa.Column("title_hi", sa.Text(), nullable=False),
        sa.Column("body_en", sa.Text(), nullable=False),
        sa.Column("body_hi", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("published_by", sa.String(length=36), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("doc_type", "version_tag", name="uq_policy_doc_version"),
        sa.CheckConstraint(
            "doc_type IN ('PRIVACY_POLICY', 'TERMS', 'CORE_PROCESSING_NOTICE', 'MARKETING_NOTICE', 'AI_NOTICE')",
            name="ck_policy_doc_type",
        ),
    )

    op.create_table(
        "consent_records",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("customer_id", sa.String(length=36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("policy_version_id", sa.String(length=36), sa.ForeignKey("policy_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("consent_type", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("language_shown", sa.String(length=4), nullable=False),
        sa.Column("client_meta", sa.JSON(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "consent_type IN ('PRIVACY_POLICY_ACK', 'TERMS_ACCEPTANCE', 'CORE_PROCESSING_CONSENT', 'MARKETING_CONSENT', 'AI_PROCESSING_CONSENT')",
            name="ck_consent_type",
        ),
        sa.CheckConstraint("action IN ('GRANTED', 'WITHDRAWN', 'REJECTED')", name="ck_consent_action"),
        sa.CheckConstraint("language_shown IN ('en', 'hi')", name="ck_consent_lang"),
    )
    op.create_index("idx_consent_records_customer_time", "consent_records", ["customer_id", "captured_at"])

    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("customer_id", sa.String(length=36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("request_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("owner_resolution_notes", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.String(length=36), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=True),
        sa.CheckConstraint(
            "request_type IN ('DATA_EXPORT', 'CORRECTION', 'CONSENT_WITHDRAWAL', 'ACCOUNT_DELETION')",
            name="ck_privacy_req_type",
        ),
        sa.CheckConstraint(
            "status IN ('SUBMITTED', 'IN_REVIEW', 'COMPLETED', 'REJECTED')",
            name="ck_privacy_req_status",
        ),
    )

    op.create_table(
        "app_settings",
        sa.Column("setting_key", sa.String(length=120), primary_key=True),
        sa.Column("setting_value", sa.JSON(), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_by", sa.String(length=36), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("actor_role", sa.String(length=16), nullable=False),
        sa.Column("app_client", sa.String(length=80), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("before_state", sa.JSON(), nullable=True),
        sa.Column("after_state", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("actor_role IN ('OWNER', 'CUSTOMER', 'GUEST', 'SYSTEM')", name="ck_audit_actor_role"),
    )
    op.create_index("idx_audit_logs_actor_time", "audit_logs", ["actor_id", "created_at"])
    op.create_index("idx_audit_logs_action_time", "audit_logs", ["action", "created_at"])

    op.create_table(
        "storage_objects",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("bucket", sa.String(length=64), nullable=False),
        sa.Column("object_path", sa.Text(), nullable=False, unique=True),
        sa.Column("owner_customer_id", sa.String(length=36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("mime_type", sa.String(length=80), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hex", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("bucket IN ('customer-references', 'brand-assets', 'policy-documents')", name="ck_storage_bucket"),
    )


def downgrade() -> None:
    op.drop_table("storage_objects")
    op.drop_index("idx_audit_logs_action_time", table_name="audit_logs")
    op.drop_index("idx_audit_logs_actor_time", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_table("app_settings")
    op.drop_table("privacy_requests")
    op.drop_index("idx_consent_records_customer_time", table_name="consent_records")
    op.drop_table("consent_records")
    op.drop_table("policy_versions")
    op.drop_index("idx_otp_challenges_mobile_time", table_name="otp_challenges")
    op.drop_table("otp_challenges")
    op.drop_table("customer_profiles")
    op.drop_index("idx_customers_mobile", table_name="customers")
    op.drop_table("customers")
    op.drop_index("idx_owner_login_events_owner_time", table_name="owner_login_events")
    op.drop_table("owner_login_events")
    op.drop_index("idx_owner_trusted_devices_owner", table_name="owner_trusted_devices")
    op.drop_table("owner_trusted_devices")
    op.drop_table("owners")
