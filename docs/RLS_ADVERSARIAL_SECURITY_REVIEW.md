# PostgreSQL RLS and Identity Security Adversarial Review

**Status:** Review and design validation complete; implementation not approved.

**Scope:** Read-only source, migration and live-database evidence review. No migrations, database objects, roles, grants, RLS policies, OTP delivery or production data were changed.

## 1. Executive summary

The proposed architecture is not yet safe for staging implementation.

The existing application has a coherent custom JWT authentication model, but PostgreSQL and RLS do not yet implement the proposed identity propagation. The live database also does not expose the Phase 1 `public`/`security` tables. The migration files rely on Supabase `auth.uid()` and `auth.jwt()`, which the custom FastAPI JWT does not establish.

The proposed `set_config(..., true)` mechanism is suitable for transaction-local propagation and accidental-pooled-connection isolation, but it is not an authentication mechanism. A normal application role that can execute arbitrary SQL or direct GUC calls may impersonate another identity if RLS helpers trust GUC values instead of independently validating live account state and caller role.

No critical live database vulnerability could be proven because live Phase 1 migrations and RLS are absent. The unresolved security architecture contains unresolved High-severity issues that block staging:

- No custom-JWT-to-PostgreSQL identity mechanism is implemented.
- Existing migration helper functions depend on Supabase Auth identities and claims not present in FastAPI's PostgreSQL sessions.
- No dedicated application role or least-privilege grant set exists in the repository.
- JWT decoding does not explicitly validate a configured audience.
- The proposed GUC mechanism is vulnerable to arbitrary-SQL compromise unless RLS and writes are strongly constrained.
- Staff, explicit customer rejection/approval, and financial ledgers are not implemented.
- Live RLS, role, grant and helper-function behavior is UNVERIFIED.

## 2. Architecture reviewed

Evidence sources:

- `docs/SUPABASE_IDENTITY_AND_RLS_SECURITY_AUDIT.md`
- `docs/SECURE_AUTHENTICATION_AND_DATABASE_ARCHITECTURE.md`
- `backend/api/app/core/security.py`
- `backend/api/app/core/database.py`
- `backend/api/app/deps/auth.py`
- `backend/api/app/routers/auth_customer.py`
- `backend/api/app/routers/auth_owner.py`
- `backend/api/app/models/phase1.py`
- `database/migrations/0001_phase1_core_schema.sql`
- `database/migrations/0002_phase1_rls_and_storage.sql`
- `scripts/provision_owner.py`
- `tests/phase1/test_phase1_backend.py`
- root environment loading and live read-only PostgreSQL catalog

No source code evidence of staff accounts or staff permissions was found.

## 3. Existing implementation evidence

### 3.1 JWT authentication

`decode_access_token()`:

- Uses `algorithms=["HS256"]`.
- Verifies the HMAC signature.
- Verifies issuer.
- Verifies `exp` through PyJWT.
- Does not pass an expected `aud` to `jwt.decode`.
- Does not explicitly validate `nbf`.
- Does not add or validate a token type claim.
- Does not implement refresh-token rotation or a JWT revocation table.

Token creation supplies `sub`, `role`, `aal`, `iss`, `iat`, `exp` and `jti`, but no `aud`.

Owner MFA challenge and full owner access are distinguished by role and short-lived expiry, not token type. The MFA endpoint correctly checks `OWNER_CHALLENGE`, and owner routes require `OWNER` plus `aal2`.

Account status is checked again in FastAPI:

- Customer: row exists and status is not `SUSPENDED` or `ANONYMIZED_DELETED`; active consent is checked by a separate dependency.
- Owner: row exists and `is_active=true`; trusted-device hash and status are checked.

### 3.2 Database and session management

The SQLAlchemy engine is created from `DATABASE_URL`. Normal application sessions use the same session factory and have no identity propagation.

There is no:

- `set_config()` call.
- `current_setting()` helper.
- Dedicated database role.
- Role or grant migration.
- SQLAlchemy transaction identity context manager.
- `RESET` or defensive identity cleanup wrapper.

Connection reuse is currently not an identity-propagation concern because no GUC identity is implemented. The proposed design must nevertheless be implemented transaction-locally and tested.

### 3.3 Existing migrations

Migration 0001 creates Phase 1 tables and append-only triggers.

Migration 0002:

- Enables and forces RLS on 12 Phase 1 tables.
- Defines `security.is_owner()` as `SECURITY DEFINER`.
- Defines `security.is_active_customer()` as `SECURITY DEFINER`.
- Both helpers use `auth.uid()` and `auth.jwt()`.
- The helpers have no explicit fixed `search_path`.
- No explicit migration grants or revoke statements exist.
- Policies are incomplete for many direct INSERT/UPDATE/DELETE operations.
- The OTP deny policy is appropriate for direct client access.
- The migration does not define staff accounts or permissions.

No live public tables or policies were returned by read-only catalog inspection.

### 3.4 Existing tests

The existing suite passes:

```text
13 passed
```

Tests cover:

- Customer and owner role separation.
- Wrong app-client rejection.
- Customer-to-customer storage metadata isolation.
- OTP attempt and consent behavior.
- Owner trusted-device revocation.
- Settings/JWT secret redaction.

They do not execute live PostgreSQL RLS or role/grant tests. Mocked and SQLite-backed tests cannot prove RLS isolation.

## 4. Identity propagation threat analysis

### 4.1 Trusted transaction context

Transaction-local GUC values set by FastAPI can provide accidental isolation for pooled connections. A transaction setting cannot survive commit/rollback or leak to another transaction.

However, `set_config(..., true)` is not cryptographic identity:

- It is callable by SQL-capable roles.
- It is not a JWT signature verification result.
- A compromised backend process that has arbitrary SQL can set a different identity.
- SQL injection in the application is a separate compromise boundary.
- It may leak identity only across savepoints or outer transactions if application code reuses the same outer transaction with a second principal.
- Transaction-local settings do not prevent the application role from bypassing RLS if it has privileges or role inheritance.

### 4.2 SQL injection

SQL injection may allow arbitrary application SQL to invoke `set_config`. If RLS only compares GUC values to rows, and does not validate that the current SQL role is the dedicated application role plus live account state, an injected statement may impersonate an active customer or owner.

Parameter binding is present in the SQLAlchemy/ORM paths reviewed. No dynamic PostgreSQL identity SQL currently exists because propagation is absent. SQL injection risk remains a generic application risk and must be mitigated by parameterization and least privilege.

The proposed context-setting function must not accept user-supplied SQL text or concatenate arbitrary values.

### 4.3 Nested transactions

The final architecture must avoid changing identity inside a nested savepoint. PostgreSQL transaction-local GUC values set with `true` persist through savepoints and are restored to their outer value at savepoint rollback only for savepoints that alter GUC state.

SQLAlchemy nested transaction handling must enforce:

- One identity per outer transaction.
- No second principal in the same transaction.
- Context set after authentication and before protected SQL.
- Context cleared only after the outer transaction completes.
- Failure rollback discards GUC state.

### 4.4 Reliable impersonation prevention

The practical minimum is:

1. FastAPI verifies JWT signature, issuer, audience, expiry and account state.
2. The application role is non-superuser, not `BYPASSRLS`, and cannot `SET ROLE` privileged roles.
3. Only a dedicated context function can establish application identity.
4. The function checks `session_user`, live account status, owner MFA/device state and role.
5. RLS helpers independently validate live account state, not GUC strings alone.
6. Sensitive writes use narrowly granted RPC functions or allowlisted backend operations.
7. Arbitrary client database access is prohibited.

This is strong against accidental cross-request leaks, but not against a fully compromised backend process that possesses the app-role credential and arbitrary SQL. That compromise boundary must be accepted and reduced by RPC/operation boundaries, auditing and secret isolation.

## 5. Option comparison

### Option A: Trusted backend context

Strengths:

- Simple and compatible with custom FastAPI JWT.
- Uses verified principal values established at the API boundary.
- Transaction-local GUC values work with connection pooling.
- Live account and permission checks remain possible.

Weaknesses:

- GUC values are not cryptographically authenticated.
- A compromised application can set arbitrary values if arbitrary SQL is available.
- It depends on correct transaction and role implementation.

### Option B: Cryptographically authenticated identity context

A signed context could carry:

- Subject.
- Role.
- Issuer.
- Audience.
- Expiry and issued-at.
- Device or MFA context.
- Request nonce.

PostgreSQL would need a signature-verification implementation or a service extension. It would still need live account status, MFA, permissions and replay checks. Key management and key rotation add substantial complexity.

For this application, cryptographic verification in PostgreSQL is not the safest practical first implementation. FastAPI is already the authentication boundary and is better positioned to verify JWTs. PostgreSQL should independently validate live account status and permissions.

Cryptographic context becomes necessary only if:

- The database must accept mutually untrusted backend components.
- FastAPI identity is not a sufficient trust boundary.
- Direct database clients need authenticated application identity.

It is not introduced in the current custom-JWT model.

### Option C: Alternative mechanisms

Alternatives include:

- Dedicated PostgreSQL RPC functions receiving verified account IDs.
- Role-per-user PostgreSQL sessions.
- Supabase Auth identities.
- TLS/mTLS service identities.

Dedicated RPC functions are stronger for financial and owner-only operations because they authorize specific operations and accept only allowlisted arguments.

Supabase Auth is not recommended for this phase without a compelling migration requirement.

### Recommendation

Use a trusted FastAPI identity context in a transaction-local GUC, combined with:

- Dedicated least-privilege app role.
- Live account-status validation.
- Independent RLS.
- Narrow backend/RPC write boundaries for finance and approvals.
- No arbitrary privileged database credentials.

Do not rely on GUCs or RLS alone. RLS is an additional boundary, not a replacement for FastAPI authorization.

## 6. Helper-function security

### 6.1 Existing helper functions

Both existing functions are `SECURITY DEFINER`:

- `security.is_owner()`
- `security.is_active_customer()`

Findings:

- They execute as a definer role, increasing exposure if publicly executable.
- They use `auth.uid()` and `auth.jwt()`, which are not established by the custom FastAPI PostgreSQL connection.
- No fixed `search_path` is defined.
- Public `EXECUTE` permission is not explicitly revoked.
- They have no explicit account-approval or suspended/rejected-state model.
- No staff helper is defined.
- Recursive RLS risk is unknown until live schema and role behavior is tested.

Their current result in this custom-JWT architecture is UNVERIFIED and likely cannot be mapped securely to FastAPI identities.

### 6.2 Secure future helper pattern

Proposed helpers must:

- Use `SECURITY INVOKER` where possible.
- If `SECURITY DEFINER` is required, be owned by a migration role and have `SET search_path = pg_catalog, public, security`.
- Be `REVOKE EXECUTE` from `PUBLIC`, `anon`, and arbitrary users.
- Grant `EXECUTE` only to `atul_app` or an approved operational role.
- Validate the PostgreSQL session user.
- Validate GUC format and account state.
- Avoid dynamic SQL.
- Avoid broad table-owner privileges.
- Not accept an identity ID supplied as a RLS argument unless that argument is compared with the context and live row.

### 6.3 Context-setting function

The proposed `security.set_app_identity(...)` function must be reviewed before creation:

- It must not be executable by `PUBLIC`.
- It must allow only the dedicated app role.
- It must validate identity against live customer/owner/staff rows.
- It must reject an owner claim unless MFA and active device state are true.
- It must reject unknown roles and missing request IDs.
- It must set GUC values using `set_config(..., true)`.
- It must not be directly callable with arbitrary identity values from untrusted client SQL.

If a context-setting RPC is not strongly constrained, it is safer to set GUC values inside a narrowly owned application transaction helper and keep the context-setting privilege separate from table privilege.

## 7. Database role and privilege review

### 7.1 Existing evidence

No live role or grant inventory could be obtained because no public Phase 1 tables were returned. No repository migration creates the proposed `atul_app`, `atul_readonly`, `atul_ops` or migration roles.

Therefore:

- SUPERUSER status: UNVERIFIED.
- BYPASSRLS status: UNVERIFIED.
- Table ownership: UNVERIFIED.
- Role inheritance: UNVERIFIED.
- SET ROLE privileges: UNVERIFIED.
- Schema/table/function privileges: UNVERIFIED.
- Sequence privileges: UNVERIFIED.
- Default privileges: UNVERIFIED.
- Service-role usage: UNVERIFIED for live database.

The current SQLAlchemy credential is a single application/database URL and cannot be confirmed to use a least-privilege role.

### 7.2 Required role design

`atul_app`:

- LOGIN only.
- No superuser.
- No `BYPASSRLS`.
- No table ownership.
- No role membership that grants privileged roles.
- Explicit table and sequence grants.
- No migration schema write privileges.
- Explicitly approved RPC execution only.
- No service-role key.

Migration/admin role:

- Separate credential.
- Used outside HTTP request execution.
- Can create schema objects, policies, roles and grants.
- Must not be inherited by `atul_app`.

Read-only role:

- SELECT-only.
- RLS forced.
- No write or sensitive RPC grants.
- Used only for reporting or verification.

Operational role:

- Restricted to approved provisioning and reconciliation jobs.
- Separate from normal HTTP access.
- MFA/owner approval may be required for sensitive operations.
- No public network or service-role key.

## 8. JWT and authentication classification

| Control | Status | Evidence |
|---|---|---|
| HS256 algorithm enforcement | IMPLEMENTED | `algorithms=["HS256"]` |
| Signature verification | IMPLEMENTED | PyJWT decode with configured secret |
| Issuer verification | IMPLEMENTED | `issuer=settings.JWT_ISSUER` |
| Expiration verification | IMPLEMENTED | PyJWT `exp` check |
| Issued-at validation | PARTIALLY IMPLEMENTED | `iat` is created; decoder does not explicitly validate policy |
| Not-before validation | UNVERIFIED/PARTIAL | No explicit application policy; PyJWT can enforce if claim exists |
| Audience validation | IMPLEMENTED | Separate customer and owner audiences are created and verified in FastAPI |
| Token-type separation | PARTIALLY IMPLEMENTED | Role claim separates challenge/access in handlers |
| Customer identity separation | IMPLEMENTED | Customer row lookup by JWT `sub` |
| Rejected customer status | MISSING | No explicit rejected state in current model |
| Suspended customer restriction | IMPLEMENTED | FastAPI rejects suspended/anonymized |
| Owner MFA | IMPLEMENTED | TOTP and `aal2` checks |
| Trusted device | IMPLEMENTED | DB device lookup and hash |
| Refresh rotation | MISSING | No refresh-token implementation |
| Token revocation | MISSING | No customer/session revocation table |
| Owner session invalidation | PARTIAL | Device revocation invalidates subsequent trusted-device checks |
| Secret rotation | UNVERIFIED | Secret configuration exists but rotation procedure is not verified |
| OTP replay protection | IMPLEMENTED/PARTIAL | Consumed challenge and MSG91 replay audit/fingerprint exist |
| Live MSG91 verification | UNVERIFIED | Development sink/tests only; no live provider test |

Direct local checks performed:

- Forged JWT: rejected.
- Expired JWT: rejected.
- No-audience JWT: **accepted**.
- Wrong-audience JWT with no explicitly configured audience is rejected by PyJWT default behavior, but this is not exact customer/shop audience enforcement.
- Future-NBF behavior was not exercised as a separate application claim test.

## 9. Adversarial test matrix

| Test | Attack scenario | Expected behavior | Existing protection | Executable now | Actual result |
|---|---|---|---|---|---|
| Customer A reads Customer B | Cross-tenant identifier | Deny | Backend application checks/SQLite tests | Yes | Test suite passed storage cross-owner test |
| Customer A modifies Customer B | Cross-tenant update | Deny | Existing profile endpoint derives own principal | Yes | No dedicated update test executed |
| Customer impersonates owner | Owner route with customer JWT | Deny | Role/audience/app-client checks | Yes | Existing suite: customer spoofed Shop app and was denied |
| Customer calls set_config as B | GUC impersonation | Deny | No GUC implementation | No live RLS | Proposed only; not executable |
| Staff owner-only operation | Staff role and permission | Deny | No staff model exists | No | Not implemented |
| Suspended customer old JWT | Reuse JWT after suspension | Deny | FastAPI reload | Yes | Backend behavior exists; dedicated test proposed |
| Rejected customer auth | No explicit rejected state | Deny | Missing | No live model | Missing |
| Expired identity context | Context from expired transaction/JWT | Deny | JWT expiry plus FastAPI context | No live propagation | Proposed only |
| Missing context | Protected SELECT/INSERT | Deny | RLS migration not live | No live RLS | UNVERIFIED |
| SQL injection GUC | Inject set_config | Reject/deny | No context implementation | No live RLS | Proposed test only |
| Concurrent GUC leak | Customer A and B pool sessions | Isolated | Proposed transaction-local GUC | No live PostgreSQL | Proposed only |
| Failed transaction leakage | Commit/rollback/exception | Context cleared | Proposed transaction lifecycle | No live implementation | Proposed only |
| Direct helper call | Anonymous app call helper | Deny | Existing public execute not restricted in migration | No live migration | UNVERIFIED |
| SET ROLE escalation | App tries privileged role | Deny | No role design exists | No live role | UNVERIFIED |
| SECURITY DEFINER bypass | Helper/view bypass | Deny | No live helper evidence | No live migration | UNVERIFIED |
| Direct financial write | Customer SQL/endpoint | Deny | Future financial tables absent | No | Not implemented |
| Background job cross-tenant access | Job omitted tenant | Deny or explicit authorization | No job identity model | No | UNVERIFIED |
| Audit mutation | Update/delete audit row | Deny | Trigger migration | No live table | Migration evidence only |

## 10. Financial data security assessment

Financial and business ledgers are not implemented in the live or migration Phase 1 schema. Design documents describe them but do not provide executable current security.

Required controls are not yet implemented:

- Fixed-point ledger tables.
- Transaction-local row locks.
- Idempotency keys.
- Immutable ledger triggers.
- Reversal record workflows.
- Owner-only financial RPCs.
- RLS policies for ledgers, quotations or refunds.
- Direct write denial.

Existing migration triggers protect audit, consent and login-event tables against update/delete only. They do not establish financial integrity.

Current financial integrity risk is **UNIMPLEMENTED**, not proof of an active vulnerability. No financial tables or live data were changed or inspected.

## 11. Critical and high-severity findings

### Critical

No live critical database vulnerability was verified. The live migrations were absent. Do not extrapolate the proposed design into an active production exploit.

### High

1. **High: Migration RLS is incompatible with custom FastAPI JWT identity.** `auth.uid()`/`auth.jwt()` are not established by the current SQLAlchemy connection.
2. **High: Proposed GUC context is not authentication.** Arbitrary SQL from a compromised app role could change identity unless strict live validation, role isolation and RPC boundaries are enforced.
3. **High: No dedicated PostgreSQL application role or grants exist.** The normal credential and live privilege state are UNVERIFIED.
4. **High: SECURITY DEFINER helpers are unsafe in the migration as written.** Fixed `search_path`, explicit execution grants and custom identity replacement are absent.
5. **Resolved in Task 4: JWT audience and token-type validation.** Customer and owner tokens now require separate configured audiences and explicit token types.
6. **High: Customer rejection and staff authorization are absent.** Rejected customers and staff cannot be represented or enforced in the current model.
7. **High: Financial tables and protections are absent.** Future financial integrity controls are design-only.

## 12. Medium and low findings

### Medium

- No refresh/revoke/session model exists.
- Customer suspended status is backend-only; old JWT behavior is not protected by RLS context until live propagation is implemented.
- Owner TOTP secret storage encryption/key management is not verified.
- App-client headers are not cryptographic identity.
- Existing RLS write policies are incomplete.
- Security-definer helper exposure and role ownership are UNVERIFIED.
- Direct live backup/restore and role testing is missing.

### Low

- Some operational documentation is inconsistent on Supabase Auth and alternative providers.
- Existing audit may contain actor-controlled fields if not server-derived in future endpoints.
- Correlation and before/after state data require strict size and content handling.

## 13. Required corrections before staging

1. Implement explicit JWT audience and issuer configuration.
2. Add `aud`, token type, and application-role claim semantics.
3. Replace migration `auth.uid()/auth.jwt()` helpers with custom application-context helpers.
4. Implement and grant a dedicated context-setting function to only `atul_app`.
5. Add live account status validation inside RLS helpers.
6. Create `atul_app`, migration, optional read-only and operational roles; verify grants and role inheritance.
7. Add staff account/permission tables and owner-approved state transitions.
8. Add explicit rejected customer approval state and suspended/account status separation.
9. Replace direct financial table writes with narrowly granted RPCs or strict backend operations.
10. Implement transaction identity context in SQLAlchemy with outer-transaction enforcement.
11. Add live PostgreSQL RLS tests with real roles and two customers.
12. Add concurrent pooled-connection tests, rollback tests and nested-transaction tests.
13. Add JWT forged, expired, wrong-audience, missing-audience, wrong-role and wrong-app tests.
14. Add refresh/revoke or versioned session invalidation if account invalidation is required.

## 14. Final architecture decision

- Is current identity propagation safe? **No; it is not implemented.**
- Is `set_config(..., true)` sufficient? **No by itself.**
- Is cryptographic identity verification necessary? **Not in PostgreSQL for the recommended architecture.**
- Can SQL injection or arbitrary application SQL impersonate another identity? **Yes, unless strict role isolation and live helper validation prevent it.**
- Are helper functions secure? **Existing helper security is UNVERIFIED; migration helpers are incompatible with custom JWT identity.**
- Are database roles sufficiently isolated? **UNVERIFIED; no role/grant implementation exists.**
- Can RLS reliably protect customer data? **Not until context, roles, policies and live tests are implemented.**
- FastAPI compromise boundary: a compromised backend role must be treated as able to set the application identity and query protected application data. Narrow RPCs and database constraints limit the blast radius.
- Staging readiness: **NO.**

The final practical architecture remains custom FastAPI JWT plus transaction-local GUC propagation, dedicated least-privilege app role, live account validation, independent RLS and sensitive operation RPC boundaries.
