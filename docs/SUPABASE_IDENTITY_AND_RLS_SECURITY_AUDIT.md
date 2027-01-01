# Supabase Identity and RLS Security Audit

## 1. Audit scope and evidence

This audit is read-only and design-focused. No migrations, database objects, RLS settings, grants, production data, or authentication behaviour were changed.

Files inspected:

- `backend/api/app/core/config.py`
- `backend/api/app/core/database.py`
- `backend/api/app/core/security.py`
- `backend/api/app/core/audit.py`
- `backend/api/app/deps/auth.py`
- `backend/api/app/routers/auth_customer.py`
- `backend/api/app/routers/auth_owner.py`
- `backend/api/app/routers/customer.py`
- `backend/api/app/routers/shop_admin.py`
- `backend/api/app/routers/public.py`
- `backend/api/app/services/otp_provider.py`
- `backend/api/app/services/storage.py`
- `backend/api/app/models/phase1.py`
- `backend/api/app/schemas/phase1.py`
- `backend/api/alembic/versions/20261218_0001_phase1_core.py`
- `database/migrations/0001_phase1_core_schema.sql`
- `database/migrations/0002_phase1_rls_and_storage.sql`
- `scripts/provision_owner.py`
- `tests/phase1/test_phase1_backend.py`
- `docs/DATABASE_DESIGN.md`
- `docs/SECURITY_PLAN.md`
- `docs/ROLE_AND_PERMISSION_MATRIX.md`
- `docs/EXTERNAL_SERVICES_INTEGRATION.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/MASTER_PROJECT_AUDIT.md`
- Root `.env` configuration was inspected only for presence and validation; secret values were not reported.

Live database verification:

- Root database URL loads successfully.
- Read-only `SELECT 1` succeeded.
- No `public` or `security` base tables were returned by the read-only catalog inventory.
- No public-table RLS metadata or `pg_policies` rows were returned.
- No Supabase role table grants were visible for `anon`, `authenticated`, or `service_role`.
- The live absence of the Phase 1 catalog therefore means that current migrations/RLS cannot be confirmed applied. The result is not evidence that the migrations are secure.

## 2. Existing authentication architecture

The application uses custom backend authentication. Supabase Auth is not used by the Python backend:

1. Customers receive a numeric OTP through `dev_local_sink` in development or an MSG91 access token in live provider mode.
2. OTP verification finds or creates a `customers` row.
3. The backend signs an HS256 JWT containing `sub`, `role`, `aal`, issuer and expiry.
4. Customer routes verify the JWT locally, app-client header, role, and customer database status.
5. Owner login verifies Argon2id password, TOTP, active owner row and a hashed trusted-device token.
6. Owner routes require role `OWNER`, `aal2`, active owner status and an active trusted device.

Supabase `auth.uid()` and `auth.jwt()` are referenced by migration policy helper functions, but no existing backend code establishes that identity for SQLAlchemy/Supabase database connections. The SQLAlchemy engine connects directly with the PostgreSQL connection URL and is not mapped to a Supabase Auth session.

No refresh-token table or revoke list exists. JWTs are short-lived, but revocation of issued customer JWTs is not implemented. Owner revocation removes the trusted device rather than invalidating all previously issued JWTs.

## 3. Current identity mapping

| Identity | Existing representation | Database identity | Approval/activation state | Gap |
|---|---|---|---|---|
| Customer | Verified OTP/mobile and custom HS256 JWT `sub` | `customers.id` UUID | `PENDING_ONBOARDING`, `ACTIVE`, `SUSPENDED`, `ANONYMIZED_DELETED` | No explicit rejected state or owner approval field |
| Owner | Provisioned `owners` row, password, TOTP and trusted-device token | `owners.id` UUID | `is_active`, failed-attempt lockout | No staff model or delegated permissions |
| Staff | Not implemented | None | None | Staff role, owner approval and permission assignments are absent |
| Supabase Auth user | Not linked | Not present in backend code | Not applicable | `auth.uid()` cannot be derived from the existing custom JWT in the backend |

Mobile number is persisted uniquely in `customers.mobile_e164`, but the current JWT subject is a separate UUID. This is a good basis for avoiding mobile number as the permanent authorization key. It must remain paired with verified OTP/provider verification, not used as the authorization claim alone.

## 4. Role and permission matrix

Legend: R = read, C = create, U = update, D = delete, A = approve/execute, Own = owning customer only.

| Resource | Customer | Staff | Owner |
|---|---|---|---|
| Own profile | R own, C/U own non-verified fields | As explicitly permitted | R/U all |
| Other customer profiles | Denied | As explicitly permitted and audited | R/U all |
| Catalogue and public policies | R published/current | C/R/U if catalogue permission | C/R/U/A |
| Own orders and quotations | R own, accept/request changes own | As permitted | R/U/A all |
| Other customer orders | Denied | As permitted and scoped | R/U/A all |
| Gold/silver ledgers | R own permitted statement | Read/restricted transaction operations only | C verified entries/reversals, R/A all |
| Cash ledger and advances | R own verified history | Restricted by owner-granted permission | C verify/reverse, R/A all |
| Quotations | R own published revisions; own acceptance/change request | As permitted | C publish; R/A all |
| Customer approval | Denied | Denied unless an explicit future owner grant says otherwise | A only |
| Staff management | Denied | Denied | A only |
| Privacy requests | C/R own | Restricted processing only if granted | R/A all |
| Audit history | Denied | R only explicitly granted, read-only | R authorized, append/immutable |
| Refund/cancellation | C own request | Denied or execute only under explicit permission | A/execute only |
| Customer design files | R own, C own; private storage | Only explicitly permitted | R all |
| Production/CAD records | R own approved previews/locked approvals | As permitted | C/R/U/A all |

There is currently no staff principal or staff permission table. Staff permissions must not be inferred from a user-editable role claim.

## 5. Live and migration RLS status

### Live Supabase

- RLS status is not implemented or visible at the live catalog checked.
- `pg_policies` returned no rows.
- Live table/grant inventory returned no public tables.
- Supabase migration 0001/0002 can therefore not be considered applied or tested.

### Migration intent

Migration 0002 enables and forces RLS on 11 Phase 1 tables. It defines `security.is_owner()` and `security.is_active_customer()` as `SECURITY DEFINER` functions.

Existing policies:

| Table | Existing migration policy | Audit result |
|---|---|---|
| `owners` | Owner may select self | No owner insert/update/delete policy. Backend-owner provisioning not mapped to Supabase Auth. |
| `owner_trusted_devices` | Owner may select own | No direct insert/update/revoke policy. Direct writes are backend-only, but no backend role is grounded in auth identity. |
| `owner_login_events` | Owner may select own | Append-only trigger protects update/delete, but no explicit insert policy. |
| `customers` | Owner may select all; current identity may select own | No active-status restriction on select. No customer update/insert/delete policies. |
| `customer_profiles` | Own/owner select; active customer owns own update | No insert policy, so onboarding profile creation cannot succeed through a direct PostgREST identity. UPDATE ownership field is not constrained in `WITH CHECK` beyond customer ID. |
| `otp_challenges` | Deny all | Appropriate for direct clients; backend privileged database access must remain server-only. |
| `policy_versions` | Public read for current; owner insert | No owner update/delete policy; immutability behavior is not implemented for published versions in this migration. |
| `consent_records` | Own/owner select | Append-only trigger is applied. No insert policy. Direct customer inserts are therefore blocked without a policy. |
| `privacy_requests` | Own/owner select; customer insert own | No update policy for owner resolution. Direct backend resolution will need a separately authorized role/design. |
| `app_settings` | Public read or owner; owner full write | Owner helper requires `auth.uid`, `aal2` and active owner. `is_owner()` claim dependencies remain unresolved. |
| `audit_logs` | Owner read only | No insert policy. Backend privileged writes are the likely intended path. Append-only trigger protects mutation. |
| `storage_objects` | Own/owner select | No insert/update/delete policy. Local/backend-only storage writes are consistent with current implementation but direct Supabase Storage is not implemented. |

No migration currently implements the larger Phase 1/Phase 2 business schema shown in design documents. Gold/silver ledgers, ledgers, quotations, orders, production, warranties, staff, and most other future tables do not exist in Phase 1 migrations. RLS cannot be audited for those invented/future tables; implementation is a blocker.

### RLS findings

1. **High: custom JWT identity is not connected to Supabase `auth.uid()`.** Existing policies will not recognize the backend JWT as owner/customer unless the Supabase JWT integration is designed and tokens originate from Supabase Auth.
2. **High: direct table write policies are incomplete.** Customers cannot insert profiles/consents, owners cannot update all required resources, and audit writes lack an explicit controlled path.
3. **High: service-role or PostgreSQL owner access bypasses RLS.** The backend direct SQL connection has not been shown to use a least-privilege role.
4. **High: helper functions are `SECURITY DEFINER` and do not set `search_path`.** This creates defensive-hardening and role-resolution risk unless fixed with `SET search_path = pg_catalog, public/security` appropriate to deployment.
5. **Medium: app-client header is not a database identity.** It is spoofable and must never be the only authorization boundary.
6. **Medium: customer and owner status checks are incomplete.** Customer rejection must become an explicit state. Rejected/suspended checks are partly inconsistent in backend and RLS.
7. **Medium: owner-only operations need server-side permission checks.** RLS policy cannot replace backend authorization for owner workflows.
8. **Low/Medium: policies do not cover future staff permissions.** No staff principal or permission model exists.

## 6. Database privilege findings

No live table, role, sequence, function, view or storage grants could be inventoried because no Phase 1 public tables were present.

Migration-based observations:

- The SQL migration uses `CREATE EXTENSION pgcrypto` and creates a `security` schema.
- No explicit least-privilege `GRANT` or `REVOKE` statements are present for `anon`, `authenticated`, or backend database roles.
- No backend-specific PostgreSQL role is defined.
- Direct SQLAlchemy access uses a database URL; its exact live role/grants are unknown and must not be assumed.
- `SUPABASE_SERVICE_ROLE_KEY` is not currently used by application code and must remain backend-only if introduced.
- `SECURITY DEFINER` helper functions require ownership and execution controls.
- Sequence privileges are not relevant to current UUID-default tables but become relevant if later tables use sequences.
- Supabase Storage policies and buckets are not implemented or verified.

## 7. Proposed policy and privilege architecture

Recommended default: retain the existing custom FastAPI architecture initially, and make PostgreSQL the transaction authority with a dedicated backend database role plus backend authorization. Do not mix custom JWT claims ad hoc with Supabase `auth.uid()` until a deliberate migration is chosen.

### Option A — recommended for current implementation

- Keep backend-issued JWTs for API authentication.
- Verify signature, issuer, audience, role, subject, expiry and token state in FastAPI.
- Use one dedicated backend PostgreSQL role with least privileges.
- Keep RLS enabled for defense-in-depth and direct Supabase access, but do not allow direct mobile writes that rely on custom JWT identity.
- Require backend RPC or server endpoint logic for all writes.
- Add explicit staff tables and permissions if staff support is needed.
- Adopt Supabase Auth only in a separate migration phase after mapping every owner/customer UUID and testing compatibility.

### Option B — full Supabase Auth future migration

- Customer identity: Supabase Auth UID or a stable external ID mapped 1:1 to `customers.id`.
- Owner identity: Supabase Auth UID mapped 1:1 to `owners.id`, with no public owner signup.
- Staff identity: Supabase Auth UID mapped to staff rows and scoped permissions.
- Mobile verification may remain through MSG91, but the provider must exchange verified identity for a Supabase Auth session using an approved server-side mechanism.
- RLS uses `auth.uid()` and immutable server-trusted claims only.
- Implement refresh/revoke/session handling using Supabase Auth.

This audit does not implement Option A or B.

### Proposed policy example

The following is an example only, and must be adapted after schema deployment and identity choice:

```sql
CREATE POLICY customers_select_own_or_owner
ON public.customers
FOR SELECT
USING (
    security.is_owner()
    OR (auth.role() = 'authenticated' AND id = auth.uid())
);
```

For a backend-only role bypassing RLS, RLS is not the primary database write control. The backend role should have only the required DML and RPC permissions, and API logic must enforce active status and object ownership.

The live policy design should not create broad `FOR ALL` policies merely to satisfy direct writes. Insert/update/delete policies must use separate verbs and `WITH CHECK` ownership constraints.

## 8. Security threat assessment

| Severity | Component | Exploit scenario | Mitigation | Required tests |
|---|---|---|---|---|
| High | Custom JWT/Supabase RLS | Backend JWT role/sub claims are mistaken for Supabase identity | Choose identity architecture; never rely on an unverified claim; bind JWT subject to active database identity | Issuer/audience/signature/expiry tests; cross-identity tests |
| High | RLS direct access | Supabase `anon`/`authenticated` can access a missing or broad policy surface | Deploy tested policies and execute grants deny-by-default | Two-user SQL session tests |
| High | Privileged SQL role | Compromised backend gains unrestricted database changes | Dedicated least-privilege role; RPC/service boundaries; secret rotation; monitoring | Role grant inventory; denied direct DML tests |
| High | Customer approval status | PENDING/SUSPENDED/rejected user reaches protected resources | Add explicit rejected/approval fields; enforce on every protected dependency | Rejected/suspended/PENDING endpoint tests |
| High | Financial ledgers | Duplicate, negative or ownership-manipulated ledger entry | PostgreSQL locks, numeric constraints, idempotency and immutable reversal entries | Concurrent duplicate/reversal tests |
| High | Staff/role model | Future staff claim or customer payload grants owner permissions | No user-controlled role fields; server-side permission records and role-specific guards | Privilege escalation and mass-assignment tests |
| High | Supabase/Storage service role | Key in mobile binary or logs enables unrestricted access | Secret manager; backend-only key; restricted bucket policies | Secret scanner and direct unauthenticated storage tests |
| Medium | JWT/session revocation | Stolen customer/owner token remains usable | Refresh/revoke model, short TTL, owner trusted-device revocation and session invalidation | Revoked-device/compromised-session tests |
| Medium | IDOR | Customer changes `customer_id` in request/profile/storage lookup | Derive ownership from principal subject in backend and RLS | Cross-customer read/update/delete tests |
| Medium | OTP brute force/rate limiting | OTP pumping or guessing | Cooldown/hourly/IP limits, attempt limits, provider-side delivery controls | Rate, expiry, replay and wrong-code tests |
| Medium | SQL injection | Unsafe dynamic query or RPC input | Parameterized SQLAlchemy/asyncpg and strict schemas | Input fuzzing |
| Medium | Mass assignment | Role/status/approval fields accepted from customer payload | Pydantic `extra="forbid"` plus allowlisted update fields | Payload-role/status fuzz tests |
| Medium | Race conditions | Concurrent profile/status/ledger updates | Transaction isolation, row locks and constraints | Parallel state-transition tests |
| Medium | TOTP secret storage | Base64/text TOTP secret not encrypted | Application or KMS-backed encryption, rotate support and key separation | Secret-at-rest test |
| Medium | X-App-Client trust | Customer spoofs Shop app header | Treat header as routing metadata; enforce role/MFA/device server-side | Cross-app route tests |
| Medium | Storage | Direct object access or path traversal | Private buckets, signed URLs, ownership metadata and strict MIME/size checks | Cross-owner object and signed-URL tests |
| Medium | Audit trail | Audited action without immutable actor/ownership evidence | Correlation IDs, server-derived actor, immutable DB triggers | Tamper/update/delete tests |
| Low/Medium | Public settings | Internal setting accidentally marked public | Explicit allowlist and public-key policy | Public endpoint content tests |

## 9. Business-specific requirements

The implemented Phase 1 schema does not contain the jewellery financial entities listed in the design documents. Future implementation must:

- Store gold and silver advances in separate immutable ledgers.
- Derive balances with row locks and fixed-point `NUMERIC`.
- Store reversals rather than update/delete financial records.
- Use idempotency keys for financial and state-transition operations.
- Prevent customer-supplied totals, weights, purity or owner-approval fields from being accepted.
- Require owner approval for refunds, cancellations and customer/staff approvals.
- Protect order weight/purity, production, CAD, gemstone custody, quotation snapshots and warranties.
- Make consent, audit, receipt and custody histories append-only.
- Preserve financial records when an account is anonymized/deleted.
- Verify customer and owner ownership at both backend and database layers.

## 10. Implementation sequence

1. Resolve whether the project adopts custom FastAPI identity or Supabase Auth.
2. If custom identity is retained, define a dedicated backend DB role and backend RPC/write boundary.
3. Add explicit customer approval/rejection and staff/permission tables.
4. Add identity mapping and foreign-key constraints for Supabase UID if Supabase Auth is adopted.
5. Deploy Phase 1 schema and migration reconciliation to an isolated staging project first.
6. Replace the broad/incomplete RLS policies with verb-specific owner/customer policies.
7. Fix and harden `SECURITY DEFINER` functions with explicit schema/search-path controls and minimal execution privileges.
8. Define and test least-privilege table, sequence and RPC grants.
9. Implement private Supabase Storage buckets and object policies if cloud storage is selected.
10. Implement the future financial tables and immutable ledger/RPC design.
11. Add a two-customer, owner, staff and anonymous integration test suite.
12. Run live RLS policy tests as the identity of `anon`, `authenticated`, owner and customer.
13. Compare live and migration schemas; reconcile Alembic and raw SQL deployment paths.
14. Take a verified backup and only then plan a production migration.

## 11. Rollback strategy

- No migration should be applied until the target SQL and grants are reviewed in a disposable staging database.
- Store the previous DDL, RLS policy definitions and role grants for point-in-time rollback.
- For RLS changes, first deploy non-destructive `CREATE POLICY` changes or a staged policy replacement and verify in staging.
- Rollback must preserve immutable financial/audit data and must not delete production tables or rows.
- Supabase Auth adoption should be phased by adding UID mappings and dual-read fallback, not by changing existing subject IDs abruptly.
- Storage policy changes should be rehearsed before private bucket restrictions are introduced.
- Restore testing must occur on a separate instance and must verify invariants, not only successful backup restore.

## 12. Security testing strategy

Required future tests:

- Customer A cannot SELECT Customer B profile, consent, privacy request or storage metadata.
- Customer A cannot UPDATE/DELETE Customer B records.
- Rejected, suspended, anonymized and PENDING customers cannot access protected resources.
- Staff cannot perform owner-only actions.
- Staff cannot change their own role or permission set.
- Customer cannot approve own account or consent status.
- Customer cannot modify customer ID, owner ID, status, balance or approval fields.
- Missing, expired, malformed and forged JWTs are rejected.
- JWT from wrong issuer/audience or wrong app identity is rejected.
- RLS denies protected direct database operations for `anon` and `authenticated`.
- Owner RLS requires active owner, `aal2` or the explicitly chosen equivalent, and MFA/device state.
- Financial ownership and idempotency cannot be manipulated.
- Duplicate and concurrent financial operations do not double-post or create negative balances.
- Private storage denies cross-owner reads and rejects disallowed files.
- Audit and consent records cannot be updated or deleted.
- Supabase service-role key is absent from client binaries, source and logs.

## 13. Unresolved decisions and blockers

- Supabase migrations are absent from the live database observed.
- The authoritative identity model is unresolved: custom FastAPI JWT versus Supabase Auth.
- Live PostgreSQL role and grant inventory is unavailable because the migration tables are absent.
- Live RLS and live Storage have not been implemented or tested.
- The staff model and permission system do not exist.
- Customer status has no explicit rejected state or owner-approval workflow.
- Refresh-token and JWT revoke handling do not exist.
- Future full business tables exist only in design documents and are not implemented.
- TOTP secrets are stored as text fields in the current model and require encryption/key management.
- MSG91 live verification is not active.
- Supabase service-role credentials and mobile direct-access patterns are not implemented.

## 14. Safety conclusion

Implementation of the next authentication/RLS phase is **not safe to begin on the live hosted database until an identity architecture is selected and a staging migration/test plan is approved**.

Backend unit behavior and the existing 13 backend tests pass, but that is not evidence of Supabase RLS security or live database authorization.
