-- ============================================================================
-- Migration 0001: Phase 1 Core Schema (PostgreSQL / Supabase)
-- Atul Molders and Rubber Casting
-- Covers: Owners, MFA/Trusted Devices, Customers, Profiles, OTP, Policies,
--         Consents, Privacy Requests, App Settings, Immutable Audit Logs.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS security;

-- Shared trigger rejecting mutations on append-only/immutable tables
CREATE OR REPLACE FUNCTION security.fn_reject_immutable_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Immutable record in table % cannot be modified or deleted.', TG_TABLE_NAME
        USING ERRCODE = '42501';
END;
$$;

-- ----------------------------------------------------------------------------
-- 1. Owner Accounts & Security (NO public owner registration)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.owners (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name       TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    totp_secret_enc TEXT,
    mfa_enabled     BOOLEAN NOT NULL DEFAULT FALSE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.owner_trusted_devices (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id                UUID NOT NULL REFERENCES public.owners(id) ON DELETE RESTRICT,
    device_fingerprint_hash TEXT NOT NULL,
    device_label            TEXT NOT NULL,
    device_token_hash       TEXT NOT NULL UNIQUE,
    status                  TEXT NOT NULL CHECK (status IN ('PENDING', 'ACTIVE', 'REVOKED')),
    last_seen_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at              TIMESTAMPTZ,
    UNIQUE (owner_id, device_fingerprint_hash)
);

CREATE INDEX IF NOT EXISTS idx_owner_trusted_devices_owner
    ON public.owner_trusted_devices(owner_id, status);

CREATE TABLE IF NOT EXISTS public.owner_login_events (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID REFERENCES public.owners(id) ON DELETE RESTRICT,
    email_used  TEXT,
    device_id   UUID REFERENCES public.owner_trusted_devices(id) ON DELETE RESTRICT,
    ip_address  TEXT,
    user_agent  TEXT,
    event_type  TEXT NOT NULL CHECK (event_type IN ('LOGIN_OK', 'MFA_OK', 'LOGIN_FAIL', 'MFA_FAIL', 'DEVICE_REGISTERED', 'DEVICE_REVOKED', 'LOCKED_OUT')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_owner_login_events_owner_time
    ON public.owner_login_events(owner_id, created_at DESC);

CREATE TRIGGER trg_owner_login_events_immutable
    BEFORE UPDATE OR DELETE ON public.owner_login_events
    FOR EACH ROW EXECUTE FUNCTION security.fn_reject_immutable_mutation();

-- ----------------------------------------------------------------------------
-- 2. Customer Accounts, Shop Profiles & OTP Challenges
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.customers (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_code      TEXT NOT NULL UNIQUE,
    mobile_e164        TEXT NOT NULL UNIQUE,
    status             TEXT NOT NULL DEFAULT 'PENDING_ONBOARDING'
                           CHECK (status IN ('PENDING_ONBOARDING', 'ACTIVE', 'SUSPENDED', 'ANONYMIZED_DELETED')),
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'hi')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_customers_mobile ON public.customers(mobile_e164);

CREATE TABLE IF NOT EXISTS public.customer_profiles (
    customer_id        UUID PRIMARY KEY REFERENCES public.customers(id) ON DELETE RESTRICT,
    full_name          TEXT NOT NULL,
    shop_name          TEXT NOT NULL,
    shop_address_line1 TEXT NOT NULL,
    shop_address_line2 TEXT,
    landmark           TEXT,
    city               TEXT NOT NULL,
    state              TEXT NOT NULL,
    pin_code           TEXT NOT NULL CHECK (pin_code ~ '^[1-9][0-9]{5}$'),
    country            TEXT NOT NULL DEFAULT 'India',
    email              TEXT,
    profile_photo_path TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.otp_challenges (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mobile_e164     TEXT NOT NULL,
    purpose         TEXT NOT NULL CHECK (purpose IN ('LOGIN_REGISTER', 'MOBILE_CHANGE')),
    otp_hmac_hash   TEXT NOT NULL,
    attempts        INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts    INTEGER NOT NULL DEFAULT 5,
    expires_at      TIMESTAMPTZ NOT NULL,
    consumed_at     TIMESTAMPTZ,
    request_ip      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_otp_challenges_mobile_time
    ON public.otp_challenges(mobile_e164, created_at DESC);

-- ----------------------------------------------------------------------------
-- 3. Bilingual Policy Versions, Granular Consents & Privacy Requests
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.policy_versions (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_type       TEXT NOT NULL CHECK (doc_type IN ('PRIVACY_POLICY', 'TERMS', 'CORE_PROCESSING_NOTICE', 'MARKETING_NOTICE', 'AI_NOTICE')),
    version_tag    TEXT NOT NULL,
    title_en       TEXT NOT NULL,
    title_hi       TEXT NOT NULL,
    body_en        TEXT NOT NULL,
    body_hi        TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_current     BOOLEAN NOT NULL DEFAULT FALSE,
    published_by   UUID REFERENCES public.owners(id) ON DELETE RESTRICT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (doc_type, version_tag)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_policy_versions_one_current
    ON public.policy_versions(doc_type) WHERE is_current = TRUE;

CREATE TABLE IF NOT EXISTS public.consent_records (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id       UUID NOT NULL REFERENCES public.customers(id) ON DELETE RESTRICT,
    policy_version_id UUID NOT NULL REFERENCES public.policy_versions(id) ON DELETE RESTRICT,
    consent_type      TEXT NOT NULL CHECK (consent_type IN (
                          'PRIVACY_POLICY_ACK',
                          'TERMS_ACCEPTANCE',
                          'CORE_PROCESSING_CONSENT',
                          'MARKETING_CONSENT',
                          'AI_PROCESSING_CONSENT'
                      )),
    action            TEXT NOT NULL CHECK (action IN ('GRANTED', 'WITHDRAWN', 'REJECTED')),
    language_shown    TEXT NOT NULL CHECK (language_shown IN ('en', 'hi')),
    client_meta       JSONB NOT NULL DEFAULT '{}'::jsonb,
    captured_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_consent_records_customer_time
    ON public.consent_records(customer_id, captured_at DESC);

CREATE TRIGGER trg_consent_records_immutable
    BEFORE UPDATE OR DELETE ON public.consent_records
    FOR EACH ROW EXECUTE FUNCTION security.fn_reject_immutable_mutation();

CREATE TABLE IF NOT EXISTS public.privacy_requests (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id            UUID NOT NULL REFERENCES public.customers(id) ON DELETE RESTRICT,
    request_type           TEXT NOT NULL CHECK (request_type IN ('DATA_EXPORT', 'CORRECTION', 'CONSENT_WITHDRAWAL', 'ACCOUNT_DELETION')),
    status                 TEXT NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN ('SUBMITTED', 'IN_REVIEW', 'COMPLETED', 'REJECTED')),
    details                TEXT,
    owner_resolution_notes TEXT,
    requested_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at            TIMESTAMPTZ,
    resolved_by            UUID REFERENCES public.owners(id) ON DELETE RESTRICT
);

-- ----------------------------------------------------------------------------
-- 4. Application Settings & Immutable Audit Logs
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.app_settings (
    setting_key    TEXT PRIMARY KEY,
    setting_value  JSONB NOT NULL,
    is_public      BOOLEAN NOT NULL DEFAULT FALSE,
    updated_by     UUID REFERENCES public.owners(id) ON DELETE RESTRICT,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id       UUID,
    actor_role     TEXT NOT NULL CHECK (actor_role IN ('OWNER', 'CUSTOMER', 'GUEST', 'SYSTEM')),
    app_client     TEXT,
    action         TEXT NOT NULL,
    resource_type  TEXT NOT NULL,
    resource_id    TEXT,
    before_state   JSONB,
    after_state    JSONB,
    ip_address     TEXT,
    correlation_id TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_time ON public.audit_logs(actor_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action_time ON public.audit_logs(action, created_at DESC);

CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION security.fn_reject_immutable_mutation();
