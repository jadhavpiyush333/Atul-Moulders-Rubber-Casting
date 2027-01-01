-- ============================================================================
-- Migration 0002: Phase 1 Row Level Security & Storage Boundaries (PostgreSQL)
-- Atul Molders and Rubber Casting
-- ============================================================================

CREATE OR REPLACE FUNCTION security.is_owner()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.owners o
        WHERE o.id = auth.uid()
          AND o.is_active = TRUE
    )
    AND COALESCE(auth.jwt()->>'aal', '') = 'aal2';
$$;

CREATE OR REPLACE FUNCTION security.is_active_customer()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.customers c
        WHERE c.id = auth.uid()
          AND c.status = 'APPROVED'
    );
$$;

-- Keep the hosted schema aligned with the backend's private object metadata.
CREATE TABLE IF NOT EXISTS public.storage_objects (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bucket            TEXT NOT NULL CHECK (bucket IN ('customer-references', 'brand-assets', 'policy-documents')),
    object_path       TEXT NOT NULL UNIQUE,
    owner_customer_id UUID REFERENCES public.customers(id) ON DELETE RESTRICT,
    mime_type         TEXT NOT NULL,
    size_bytes        INTEGER NOT NULL CHECK (size_bytes > 0),
    sha256_hex        CHAR(64) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable & force RLS on every Phase 1 table
ALTER TABLE public.owners ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.owners FORCE ROW LEVEL SECURITY;
ALTER TABLE public.owner_trusted_devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.owner_trusted_devices FORCE ROW LEVEL SECURITY;
ALTER TABLE public.owner_login_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.owner_login_events FORCE ROW LEVEL SECURITY;
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customers FORCE ROW LEVEL SECURITY;
ALTER TABLE public.customer_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customer_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE public.otp_challenges ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.otp_challenges FORCE ROW LEVEL SECURITY;
ALTER TABLE public.policy_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.policy_versions FORCE ROW LEVEL SECURITY;
ALTER TABLE public.consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consent_records FORCE ROW LEVEL SECURITY;
ALTER TABLE public.privacy_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.privacy_requests FORCE ROW LEVEL SECURITY;
ALTER TABLE public.app_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_settings FORCE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs FORCE ROW LEVEL SECURITY;
ALTER TABLE public.storage_objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.storage_objects FORCE ROW LEVEL SECURITY;

-- Owner tables: strictly owner-only (customers/anon denied completely)
CREATE POLICY owners_select_self ON public.owners
    FOR SELECT USING (security.is_owner() AND id = auth.uid());

CREATE POLICY owner_devices_select_self ON public.owner_trusted_devices
    FOR SELECT USING (security.is_owner() AND owner_id = auth.uid());

CREATE POLICY owner_login_events_select_self ON public.owner_login_events
    FOR SELECT USING (security.is_owner() AND owner_id = auth.uid());

-- Customers & profiles: strict tenant isolation (customer sees own row only; owner sees all)
CREATE POLICY customers_select_own_or_owner ON public.customers
    FOR SELECT USING (security.is_owner() OR id = auth.uid());

CREATE POLICY customer_profiles_select_own_or_owner ON public.customer_profiles
    FOR SELECT USING (security.is_owner() OR customer_id = auth.uid());

CREATE POLICY customer_profiles_update_own ON public.customer_profiles
    FOR UPDATE USING (security.is_active_customer() AND customer_id = auth.uid())
    WITH CHECK (security.is_active_customer() AND customer_id = auth.uid());

-- OTP challenges: never readable by client PostgREST roles (service_role / backend RPC only)
CREATE POLICY otp_challenges_deny_all ON public.otp_challenges
    FOR ALL USING (FALSE) WITH CHECK (FALSE);

-- Policy versions: public read for published notices; owner write
CREATE POLICY policy_versions_public_read ON public.policy_versions
    FOR SELECT USING (is_current = TRUE OR security.is_owner());

CREATE POLICY policy_versions_owner_insert ON public.policy_versions
    FOR INSERT WITH CHECK (security.is_owner());

-- Consent records: customer sees own; owner sees all; direct updates/deletes blocked by trigger
CREATE POLICY consent_records_select_own_or_owner ON public.consent_records
    FOR SELECT USING (security.is_owner() OR customer_id = auth.uid());

-- Privacy requests: customer sees/creates own; owner manages all
CREATE POLICY privacy_requests_select_own_or_owner ON public.privacy_requests
    FOR SELECT USING (security.is_owner() OR customer_id = auth.uid());

CREATE POLICY privacy_requests_insert_own ON public.privacy_requests
    FOR INSERT WITH CHECK (customer_id = auth.uid());

-- App settings: public keys readable by all; private settings strictly owner-only
CREATE POLICY app_settings_select_scoped ON public.app_settings
    FOR SELECT USING (is_public = TRUE OR security.is_owner());

CREATE POLICY app_settings_owner_write ON public.app_settings
    FOR ALL USING (security.is_owner()) WITH CHECK (security.is_owner());

-- Audit logs: owner read-only; no client inserts/updates/deletes
CREATE POLICY audit_logs_owner_read ON public.audit_logs
    FOR SELECT USING (security.is_owner());

-- Storage metadata is private: a customer may read only their own object rows;
-- the owner may read all rows. Client writes remain backend-only.
CREATE POLICY storage_objects_select_own_or_owner ON public.storage_objects
    FOR SELECT USING (security.is_owner() OR owner_customer_id = auth.uid());
