# Secure Authentication and Database Authorization Architecture

**Status:** Architecture design review complete; implementation not yet approved for staging.

**Execution status:** Documentation only. This document creates no migration, database role, RLS policy, grant or authentication change.

This document finalizes the approved direction recorded in `docs/SUPABASE_IDENTITY_AND_RLS_SECURITY_AUDIT.md`. It preserves FastAPI as the authentication authority and does not introduce Supabase Auth.

**Adversarial review correction:** `set_config(..., true)` is only transaction-local propagation. It is not authentication and is not safe as the sole database boundary. The implementation also must add explicit JWT audience validation, a dedicated non-BYPASSRLS application role, live account-status helper validation and narrow write/RPC boundaries. The architecture is not staging-ready until these corrections are implemented and tested.

## 1. Approved architecture

```text
Mobile/Shop client
  -> verified FastAPI authentication
  -> verified custom HS256 JWT
  -> FastAPI authentication principal
  -> FastAPI central authorization check
  -> dedicated PostgreSQL application role
  -> transaction-local application identity GUC
  -> RLS and database constraints
```

Responsibilities are separated as follows:

- FastAPI authentication verifies OTP or owner password/TOTP, signatures, issuer, audience, subject, expiry and active account state.
- FastAPI authorization derives the role from the verified database-backed principal and checks app type, status, permissions and object ownership.
- PostgreSQL identity propagation carries the already verified principal into the transaction.
- RLS is a second, independent boundary for protected table access.
- The application role performs normal data operations only and cannot bypass RLS.
- Migration credentials and administrative credentials are used only outside request handling.

Supabase service-role credentials are not part of normal application database operations.

## 2. Custom JWT requirements

**Current implementation correction:** The existing decoder currently validates the HS256 signature and issuer but does not pass an expected audience to PyJWT and does not create an `aud` claim. A JWT without an audience is accepted. Explicit `aud` and token-type claims must be implemented before this architecture is staged.

The existing JWT decoder must validate:

- HS256 algorithm only.
- Signature using `JWT_SECRET_KEY`.
- Exact issuer.
- Exact application audience.
- `exp`, `iat` and `nbf` when present.
- String `sub` that is a UUID and exists in the matching account table.
- Exact role (`CUSTOMER`, `OWNER`, or future `STAFF`).
- Exact owner AAL (`aal2`) where required.
- Challenge role rejection outside the MFA verification endpoint.
- Missing, unknown or conflicting claims rejected.

Customer and owner status must be reloaded from the database during the request. JWT role/status claims must not grant authorization by themselves.

The owner JWT must remain tied to an active owner row and active trusted device. A customer JWT must require an active, approved customer. An MFA challenge JWT must be short-lived and never usable as an owner access JWT.

The app-client header is routing metadata and not a database identity. X-App-Client checks supplement, but never replace, JWT and database authorization.

## 3. PostgreSQL transaction identity propagation

### 3.1 Recommended mechanism

Use PostgreSQL transaction-local settings set through `set_config(..., true)` and dedicated account-validation helper functions.

Recommended names:

```text
app.identity_id
app.identity_role
app.identity_aal
app.device_id
app.request_id
```

After FastAPI has verified the JWT and account:

1. Start one SQLAlchemy transaction.
2. Call a database context function inside that same transaction.
3. Perform the protected query.
4. Commit or roll back normally.
5. Clear context as a defensive measure on completion/failure.

The RLS helper must read these settings with `current_setting(..., true)`, not only trust them.

The context-setting function should be named, for example:

```sql
security.set_app_identity(identity_id uuid, identity_role text, identity_aal text,
                           device_id uuid, request_id uuid)
```

It should be implemented as a `SECURITY DEFINER` function owned by a migration role, have a fixed `search_path`, and verify:

- `session_user` is the dedicated application role.
- `identity_id` is a valid UUID.
- `identity_role` is one of `CUSTOMER`, `OWNER`, or `STAFF`.
- For `CUSTOMER`, the row exists and is approved and active.
- For `OWNER`, the row exists, `is_active` is true, AAL is `aal2`, and the supplied device exists and is `ACTIVE` for that owner.
- For `STAFF`, the row exists, is owner-approved and active.
- `request_id` is present for audit correlation.

The function then sets the GUC values using `set_config(..., true)`.

This function does not make a database connection cryptographically verify the JWT signature. It establishes the security boundary that FastAPI has already verified the JWT and account, and it prevents ordinary SQL from succeeding with an unknown or invalid account state.

### 3.2 Why `set_config(..., true)` is suitable

`set_config(name, value, true)` makes the setting local to the current transaction. It:

- Prevents identity from surviving a commit or rollback.
- Is isolated from transaction-independent pooled connection state.
- Allows nested SQLAlchemy operations to share the identity only within the outer transaction.
- Makes `RESET ALL` or `set_config(..., false)` unnecessary for normal operation.

The application should still clear values in `finally` after commit/rollback in its session wrapper. Clearing must not occur inside an inner savepoint if an outer protected transaction is active.

### 3.3 Nested transactions and connection reuse

Recommended SQLAlchemy behavior:

- Every authenticated protected request acquires one transaction with `async with db.begin()`.
- Set context once after the authenticated principal is established.
- Use nested savepoints for local atomic sections.
- Do not call context-setting again with a different identity in the same outer transaction.
- If a nested operation receives a different principal, raise a database/application invariant error.
- Roll back on exception and dispose context through the transaction/session lifecycle.
- Never place authenticated context in the engine, global cache or process state.

A dedicated FastAPI dependency or database context manager should own propagation. Routers must not accept user-supplied identity GUC values.

### 3.4 Direct GUC and impersonation risk

**Adversarial review conclusion:** A GUC-based context is not sufficient against a compromised application process executing arbitrary SQL. The application role must be non-superuser, non-BYPASSRLS and unable to change privileged roles; protected writes must use narrow operations or RPC functions; and helper functions must validate live account state.

PostgreSQL GUCs are not secret or cryptographically authenticated. The application role can deliberately call `set_config` directly if it has SQL access. Therefore:

- RLS helpers must validate GUC values against live account tables and status.
- RLS must not trust role or identity claims from GUC values alone.
- SQL writes must use allowlisted application operations or RPC functions where financial or approval actions are sensitive.
- The backend must reject mismatched GUC values instead of embedding them into user-supplied SQL.
- Database access credentials must belong only to the application process.
- Privileged roles must never be granted to FastAPI request paths.

A future hardening option is to derive context from a random, server-registered transaction nonce stored in a short-lived database table and compare it in RLS helpers. That may reduce deliberate impersonation, but it is not required for the first staging implementation if the application role and context function are tightly controlled.

### 3.5 Missing or invalid context

RLS helper functions must return false when:

- The identity UUID is missing or malformed.
- The role is unknown.
- The account is missing.
- The customer is not approved/active.
- The owner is inactive or lacks an active MFA device.
- The staff account is inactive or owner-unapproved.
- The GUC identity contradicts the owner/customer/staff row.
- The request context is absent.

No policy should fail open to public or privileged reads on an invalid context.

## 4. Database role architecture

| Role | Purpose | Required properties |
|---|---|---|
| Migration/admin role | Schema migrations, policy deployment, role/grant changes | Separate credential, elevated temporarily, never in request configuration, not granted to application role |
| `atul_app` | Normal FastAPI SQLAlchemy operations | LOGIN, NOSUPERUSER, NOBYPASSRLS, not table owner, minimum table/sequence/RPC grants |
| Optional `atul_readonly` | Reporting, backup verification or read-only jobs | SELECT only where required, RLS active, no writes or RPC execution |
| `atul_ops` | Owner provisioning or explicitly reviewed operational jobs | Restricted network/process, no normal HTTP use, owner/staff provisioning only, time-bounded credentials |

The normal application role must:

- Not be `postgres`, a superuser or a Supabase service role.
- Not have `BYPASSRLS`.
- Not own protected tables.
- Have only required `SELECT`, `INSERT`, `UPDATE` and `DELETE` privileges.
- Have no broad schema `CREATE`, `USAGE` on secrets, or migration privileges unless strictly necessary.
- Have sequence privileges only for tables that require sequences.
- Execute only explicitly approved RPC functions.
- Use a different database credential from migration/admin credentials.
- Never receive the Supabase publishable or service-role key.

Sequence usage is not required for the current UUID-default Phase 1 tables, but it must be granted explicitly if any future identity or business table uses sequences.

Migrations run separately:

- Raw SQL migrations are the current authority for PostgreSQL RLS and grants.
- Alembic remains for local SQLite test migrations.
- The migration role applies schema changes to an isolated staging project.
- `atul_app` credentials are set only in the FastAPI environment.
- Migration credentials are not placed in mobile binaries, public settings or application `.env` variables used by ordinary processes.

## 5. Identity and account model

### 5.1 Customer

The existing `customers` table provides:

- `id`: UUID subject and permanent database identity.
- `customer_code`: business identifier.
- `mobile_e164`: verified OTP association.
- `status`: current account state.
- `preferred_language`.

The staging migration should explicitly add or evolve:

- `approval_status` (`PENDING`, `APPROVED`, `REJECTED`, `ANONYMIZED`) or a compatible owner-approval workflow.
- `account_status` (`ACTIVE`, `SUSPENDED`, `ANONYMIZED_DELETED`) if separate from approval.
- `approved_by`, `approved_at`, `rejected_by`, `rejected_at`, `rejection_reason`.
- `suspended_by`, `suspended_at`, `suspension_reason`.
- `activated_at` and `updated_at`.

To preserve existing behavior, a migration may keep `status` as the combined compatibility field initially, but the implementation must have an explicit state transition preventing:

- `PENDING` or `REJECTED` from becoming protected-resource active accounts.
- A customer changing approval or suspension fields.
- A customer granting its own consent to an owner-approved state.

Customer consent activates an account only after required consent is recorded and an owner approval state is satisfied. The existing onboarding flow currently activates immediately after consent; any future owner-approval requirement must be explicit and tested.

### 5.2 Owner

The existing `owners` table remains the owner identity:

- `id`: UUID subject.
- `is_active`: account activation.
- MFA and password fields.
- trusted devices in `owner_trusted_devices`.

The owner design should add no customer-manageable role field.

Owner authorization requires:

- Active owner row.
- MFA AAL2.
- Active, owner-bound trusted device.
- Shop app client ID where enforced.
- Optional server-side policy for sensitive owner operations.

### 5.3 Staff

The current schema has no staff model. The minimal secure design is:

```text
staff_accounts
  id UUID PK
  owner_id UUID FK NOT NULL
  email unique
  password_hash
  totp_secret_enc
  mfa_enabled
  status ('PENDING_APPROVAL','ACTIVE','SUSPENDED','ANONYMIZED')
  approved_by UUID FK owners
  approved_at timestamptz
  suspended_at timestamptz
  suspended_by UUID FK owners
  created_at, updated_at

staff_permissions
  staff_id UUID FK
  permission_code text
  granted_by UUID FK owners
  granted_at timestamptz
  revoked_at timestamptz nullable
  PRIMARY KEY/stable grant ID

staff_permission_change_history
  id UUID PK
  staff_id UUID FK
  permission_code text
  change_type ('GRANT','REVOKE')
  changed_by UUID FK owners
  reason text
  changed_at timestamptz
```

Staff permissions must be:

- Explicitly allowlisted.
- Granted and revoked only by an active owner.
- Readable by a staff principal only to obtain their own permissions.
- Recorded in append-only change history.
- Never derived from a JWT claim or a request payload.
- Evaluated for every protected operation.

Owner-only operations must never become staff-authorized solely through a staff permission name that is too broad.

## 6. Central authorization model

Authentication must be separate from authorization:

1. Verify JWT and extract immutable principal values.
2. Reload account status and role from PostgreSQL.
3. Resolve owner MFA/device or staff permission state.
4. Determine allowed resource operations from a server-side policy.
5. Check record ownership.
6. Apply business restrictions.
7. Set transaction identity context.
8. Execute the protected SQL.
9. Record audit result.

Denials must happen before protected SQL when practical.

Operations requiring only authentication:

- Public policy/config reads.
- Customer OTP verification.
- Customer own profile read after active consent.

Operations requiring owner MFA and active trusted device:

- Customer approval/rejection.
- Staff approval and permission changes.
- Policy publication.
- App-setting changes.
- Official order confirmation.
- Ledger posting/reversal.
- Refund approval and execution.
- Cancellation approval.
- Invoice issuance.
- Production/customer-material reconciliation.

Additional verification may be required for high-risk operations, such as a fresh MFA confirmation or idempotency key.

## 7. RLS strategy

RLS is an additional boundary. It does not replace FastAPI authentication or authorization.

Replace `auth.uid()` and `auth.jwt()` helpers with transaction-context helpers. The proposed helper model is:

```sql
security.app_identity_id()
security.app_identity_role()
security.app_identity_aal()
security.app_device_id()
security.is_active_customer()
security.is_owner()
security.is_active_staff()
security.staff_has_permission(permission_code text)
```

Each helper must have a fixed `search_path` and validate database account state.

### 7.1 Existing protected tables

Separate policies are required for SELECT, INSERT, UPDATE and DELETE.

#### `customers`

- SELECT: owner can read all active/administrative records; active customer can read own row; staff only if permissioned.
- INSERT: no direct customer insert except the controlled OTP onboarding RPC/server role.
- UPDATE: owner/staff only as permitted; customer may update only allowlisted profile fields, not status or approval fields.
- DELETE: denied; account anonymization must use an approved RPC.

#### `customer_profiles`

- SELECT: active customer own row; owner/staff as permitted.
- INSERT: active customer own row during onboarding, with server validation.
- UPDATE: active customer own row; owner/staff support updates only as permitted.
- DELETE: denied; profile anonymization is an approved workflow.
- Ownership fields must be included in `WITH CHECK`.

#### `consent_records`

- SELECT: own customer or owner; staff only if permissioned.
- INSERT: active customer own row or approved backend RPC.
- UPDATE/DELETE: denied because the trigger makes records append-only.

#### `privacy_requests`

- SELECT: own customer or owner; staff only under explicit permission.
- INSERT: own customer, with fixed initial `SUBMITTED` status.
- UPDATE: owner or staff resolution permission only; ownership/status transitions constrained server-side.
- DELETE: denied.

#### `otp_challenges`

- SELECT/INSERT/UPDATE/DELETE: denied to direct application-client roles.
- Normal OTP challenge operations use only a dedicated server RPC or application function with no direct mobile access.

#### `policy_versions`

- SELECT: current policies public; owner/staff if permitted; historical versions read by approved roles.
- INSERT: owner with MFA.
- UPDATE/DELETE: denied or executed only as a new immutable publication/version workflow.

#### `app_settings`

- SELECT: public rows only for guest/public; private rows owner/staff as permitted.
- INSERT/UPDATE/DELETE: owner MFA only.

#### `audit_logs`

- SELECT: owner; staff only explicitly permitted, read-only.
- INSERT: backend service function only.
- UPDATE/DELETE: denied by trigger and RLS.

#### `owner_trusted_devices`

- SELECT: owner own devices.
- INSERT/UPDATE/DELETE: owner own device operations or owner account workflow.
- Trusted device IDs and token hashes must not be customer-readable or customer-writable.

#### `owner_login_events`

- SELECT: owner own events.
- INSERT: backend authentication service only.
- UPDATE/DELETE: denied and append-only.

#### `storage_objects`

- SELECT: owner/owner staff as permitted, or customer own row.
- INSERT: backend only.
- UPDATE/DELETE: backend/owner workflow only; direct Supabase client operations remain denied without reviewed object policies.

#### Proposed staff tables

- Staff account SELECT: self for own account; owner all.
- Staff account UPDATE: owner only for activation, suspension and approval.
- Staff permission SELECT: self or owner.
- Staff permission INSERT/UPDATE/DELETE: owner only through a dedicated RPC.
- Permission history SELECT: owner; restricted staff read if explicitly permitted.
- UPDATE/DELETE on permission history: denied.

### 7.2 Public access

No public policy should expose:

- Customer profile or mobile data.
- OTP challenges.
- Login events or audit logs.
- Financial ledgers or quotations.
- Privacy requests.
- Owner or staff accounts.
- Private storage objects.

Only current public policy versions and explicitly marked public app settings may be readable without identity context.

## 8. Financial and business-data protection

The existing migrations do not implement gold ledger, silver ledger, quotations, payments or order-financial tables. The following controls apply when those tables are introduced.

### 8.1 Data design

- Use `NUMERIC` fixed-point values for money and fine-metal weights.
- Keep gold and silver ledgers separate.
- Store signed deltas and immutable source entries.
- Derive balances server-side only.
- Add `idempotency_key UNIQUE` for every financial or state transition.
- Store quoted snapshot values, exchange/purity details and owner confirmation fields.
- Use foreign keys for customer and order ownership.
- Store reversal references for corrections instead of update/delete.
- Use `ON DELETE RESTRICT` for financial business rows.

### 8.2 Transaction control

Sensitive operations must:

1. Run inside one database transaction.
2. Set and validate transaction identity.
3. Lock relevant customer metal/cash account rows with `SELECT ... FOR UPDATE`.
4. Validate customer/order ownership.
5. Validate idempotency key before mutation.
6. Apply database constraints and account invariant checks.
7. Write immutable ledger entry and audit record.
8. Commit atomically.

No customer-facing endpoint may accept:

- Financial balance.
- Signed ledger delta.
- Purity or fine-metal equivalent.
- Owner confirmation.
- Payment verification status.
- Refund amount or approval status.
- Order stage as owner-authorized state.

Refunds and cancellations require owner MFA, owner record activation and an explicit approved/execute RPC.

### 8.3 RLS protection

Future financial records should use separate verb policies:

- SELECT: owning customer only for permitted statement fields; staff only explicit permission; owner all.
- INSERT/UPDATE/DELETE: direct application role denied; only controlled owner/ops RPC functions.
- RLS must enforce `customer_id = app identity`, but ownership must also be constrained in backend transactions and immutable constraints.

Financial tables should use append-only triggers and correction/reversal entries.

## 9. Staging environment

### 9.1 Environment isolation

A separate Supabase staging project is the recommended default. It avoids accidental reuse of production data and credentials.

Required staging variables:

```text
APP_ENV=staging
DATABASE_URL=postgresql+asyncpg://<licensed-app-role>@<staging-host>/<database>
DATABASE_MIGRATION_URL=postgresql://<migration-role>@<staging-host>/<database>
JWT_SECRET_KEY=<staging-only-random-secret>
JWT_ISSUER=<staging-issuer>
JWT_CUSTOMER_AUDIENCE=com.atulmolders.customer
JWT_OWNER_AUDIENCE=com.atulmolders.shop
OTP_HMAC_SECRET=<staging-only-random-secret>
OTP_PROVIDER=<approved staging provider or dev_local_sink only if allowed>
SUPABASE_URL=<staging-project-url>
SUPABASE_PUBLISHABLE_KEY=<staging-publishable-key>
STORAGE_BACKEND=<approved staging storage backend>
```

Do not mix a staging `DATABASE_URL` with production JWT, MSG91 or Supabase credentials. The migration URL must not be shipped to normal application processes.

### 9.2 Migration sequence

1. Create an owner-approved staging project or isolated staging database.
2. Back up or snapshot if it contains any existing data.
3. Apply `pgcrypto` and schema extensions.
4. Apply the reconciled Phase 1 core migration.
5. Add explicit customer approval/suspension columns and staff tables.
6. Add transaction context helper functions.
7. Enable and force RLS.
8. Replace Supabase `auth.uid()` helpers with application-context helpers.
9. Create roles and explicit least-privilege grants.
10. Apply verb-specific policies.
11. Apply immutability and financial constraints when those tables exist.
12. Run schema, grant and RLS verification queries.
13. Run local and live integration tests.
14. Review migration and grant diffs before any production scheduling.

No staging project or migration should be created until the architecture is approved and credentials are provided.

### 9.3 Local SQLite compatibility

Existing SQLite tests remain supported by Alembic. PostgreSQL-only context propagation and RLS should be tested behind PostgreSQL feature checks or separate PostgreSQL integration tests, not implemented in SQLite as a simulated RLS replacement.

Tests should:

- Run Alembic upgrade/downgrade against SQLite for existing local behavior.
- Exercise SQLAlchemy transaction identity only where PostgreSQL is available.
- Preserve local OTP, owner and JWT unit behavior.
- Not depend on live Supabase credentials for normal unit tests.

### 9.4 Schema verification

Before staging migration approval, verify:

- Every expected table exists.
- RLS is enabled and forced on protected tables.
- Policies exist for the required verbs.
- Default privileges and role grants are least privilege.
- Migration role does not have application role membership.
- Application role is not superuser or `BYPASSRLS`.
- App role owns no protected tables.
- `SECURITY DEFINER` functions use fixed `search_path`.
- No table is writable without an explicit policy.
- The live schema matches migration history.

### 9.5 Rollback

For staging only:

- Preserve the prior migration state and schema dump.
- Record role memberships, grants and policy definitions.
- Prefer forward correction over destructive rollback when data exists.
- Drop newly created tables only in a disposable staging database.
- RLS policy replacements must be staged and tested before dropping old policies.
- Never roll back immutable financial or audit data.
- Restore only to an isolated verification environment.

## 10. Required test plan

### 10.1 Backend tests

- Customer A cannot read or modify Customer B profile, consents, privacy requests or storage records.
- Rejected customer cannot access protected customer routes.
- Suspended and anonymized customers cannot access protected routes.
- Staff cannot perform owner-only endpoints.
- Staff cannot grant, revoke or alter their own permissions.
- Customer cannot set role, status, approval or owner fields.
- Missing, malformed, expired, forged or wrong-audience JWT is rejected.
- Wrong issuer and wrong app identity are rejected.
- MFA challenge token cannot access owner routes.
- Missing identity context rejects protected database operations.
- Pooled connections do not leak identity.
- Concurrent customer A and customer B transactions remain isolated.
- Direct financial field changes are rejected.
- Duplicate financial operations are not posted twice.

### 10.2 PostgreSQL RLS integration tests

Run against PostgreSQL or Supabase with real connections and real policies:

- Anonymous role cannot access protected tables.
- Application role cannot bypass RLS.
- Customer context can SELECT/UPDATE only its own customer data.
- Customer context cannot INSERT/UPDATE another customer's owner or approval fields.
- Rejected/suspended customer context returns no protected rows.
- Owner context satisfies active owner, MFA and device checks.
- Staff context receives only granted permission reads/writes.
- Staff cannot change staff permission history or grant itself permissions.
- OTP challenges are inaccessible to application and anonymous clients.
- Audit and consent records cannot be updated/deleted.
- Financial tables deny direct insert/update/delete and allow only approved RPC operations.
- Cross-transaction and concurrent-session context changes do not leak.
- Commit and rollback clear context for reused pooled connections.
- Nested savepoints preserve outer identity and cannot change it.

Mocked JWT tests prove backend behavior only. Live RLS tests with real PostgreSQL roles are required to prove database authorization.

## 11. Remaining decisions

1. Separate `approval_status` and `account_status` or use a compatible combined customer status.
2. Final staff permission names and owner-approved staff provisioning process.
3. Whether MSG91 verification establishes a customer session in the current backend without changing authentication behavior.
4. Whether owner trusted-device state will be strengthened with platform attestation.
5. Whether customer refresh/revoke support is added before the next phase.
6. Whether all sensitive writes use SQL functions/RPC or one role plus strict backend endpoints.
7. Whether a separate staging Supabase project will be authorized.
8. Whether production migration credentials and RLS deployment will use Supabase SQL Editor, CLI or an external migration runner.
9. Final table and privilege set for future gold, silver, quotation, payment and order tables.
10. Whether a short-lived transaction nonce is required to reduce deliberate application-role impersonation.
