-- UNAPPROVED STAGING MIGRATION ONLY
-- Do not execute against production.

ALTER TABLE public.customers
    ADD COLUMN IF NOT EXISTS status_reason TEXT,
    ADD COLUMN IF NOT EXISTS status_changed_by UUID REFERENCES public.owners(id) ON DELETE RESTRICT,
    ADD COLUMN IF NOT EXISTS status_changed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS authorization_version INTEGER NOT NULL DEFAULT 0
        CHECK (authorization_version >= 0);

ALTER TABLE public.customers DROP CONSTRAINT IF EXISTS ck_customer_status;

UPDATE public.customers
SET status = 'PENDING'
WHERE status = 'PENDING_ONBOARDING';

UPDATE public.customers
SET status = 'PENDING'
WHERE status = 'ACTIVE';

ALTER TABLE public.customers
    ADD CONSTRAINT ck_customer_status
    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED', 'ANONYMIZED_DELETED'));

ALTER TABLE public.customers DROP CONSTRAINT IF EXISTS ck_customer_authorization_version;
ALTER TABLE public.customers
    ADD CONSTRAINT ck_customer_authorization_version
    CHECK (authorization_version >= 0);

CREATE INDEX IF NOT EXISTS idx_customers_status ON public.customers(status);
