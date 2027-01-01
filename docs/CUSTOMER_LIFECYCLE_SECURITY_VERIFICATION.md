# Customer Lifecycle Security Verification

**Status:** Independent review complete; staging implementation still requires live PostgreSQL verification.

**Execution status:** No production migration or live database change was executed.

## 1. Source files inspected

- `backend/api/app/models/phase1.py`
- `backend/api/app/deps/auth.py`
- `backend/api/app/core/security.py`
- `backend/api/app/routers/auth_customer.py`
- `backend/api/app/routers/auth_owner.py`
- `backend/api/app/routers/customer.py`
- `backend/api/app/routers/shop_admin.py`
- `backend/api/app/schemas/phase1.py`
- `backend/api/app/core/audit.py`
- `backend/api/alembic/versions/20261218_0001_phase1_core.py`
- `backend/api/alembic/versions/20261231_0002_customer_status_lifecycle.py`
- `database/migrations/0001_phase1_core_schema.sql`
- `database/migrations/0003_customer_status_lifecycle.sql`
- `tests/phase1/test_phase1_backend.py`
- `docs/CUSTOMER_ACCOUNT_STATUS_AND_AUTHORIZATION.md`
- `docs/JWT_AUDIENCE_AND_TOKEN_TYPE_HARDENING.md`
- `docs/SECURE_AUTHENTICATION_AND_DATABASE_ARCHITECTURE.md`
- `docs/RLS_ADVERSARIAL_SECURITY_REVIEW.md`

## 2. Status lifecycle verification

The implementation now uses:

```text
PENDING -> APPROVED
PENDING -> REJECTED
APPROVED -> SUSPENDED
APPROVED -> REJECTED
SUSPENDED -> APPROVED
SUSPENDED -> REJECTED
REJECTED/ANONYMIZED_DELETED -> no self-service transition
```

Only owner-protected endpoints can change status. Customer status payload fields are not accepted by customer endpoints.

OTP verification issues:

- `customer_access` only for `APPROVED`.
- `customer_registration` only for `PENDING`.
- No ordinary access for `REJECTED`, `SUSPENDED`, or `ANONYMIZED_DELETED`.

Owner approval is not automatic after onboarding.

## 3. Legacy status mapping

Legacy mappings are intentionally conservative:

| Legacy status | New status | Reason |
|---|---|---|
| `PENDING_ONBOARDING` | `PENDING` | Registration remains awaiting owner approval |
| `ACTIVE` | `PENDING` | Legacy `ACTIVE` represented consent activation, not proven owner approval |
| `SUSPENDED` | `SUSPENDED` | Preserve blocked access |
| `ANONYMIZED_DELETED` | `ANONYMIZED_DELETED` | Preserve unavailable state |

Legacy `ACTIVE` must not be mapped directly to `APPROVED`. That would accidentally grant protected access to customers never explicitly owner-approved.

## 4. Authorization-version findings

Customer access and registration tokens now carry `authorization_version`.

The JWT decoder rejects missing or negative customer authorization versions.

Protected customer dependencies:

- Reload the trusted database customer row.
- Require `APPROVED` status for ordinary access.
- Require exact customer audience and access token type.
- Require the claim to match the current database version.

The registration dependency requires `PENDING`, exact registration token type and matching version.

Status changes increment the version in the same transaction as the status and audit record. The owner status endpoint locks the customer row with `FOR UPDATE` on PostgreSQL to serialize concurrent transitions.

Restoration increments the version, so restoration also invalidates old tokens.

## 5. Registration-token isolation

The registration token:

- Uses the customer audience.
- Uses `token_type=customer_registration`.
- Expires in five minutes.
- Is issued after OTP verification.
- Is accepted only by onboarding.
- Cannot be used by ordinary customer routes or owner routes.

Ordinary customer routes require `customer_access`. Owner routes require `owner_access` plus MFA and trusted-device checks.

## 6. Owner authorization verification

Owner status endpoints require `require_owner`, which preserves:

- Owner role.
- `aal2`.
- Active owner row.
- Active trusted device.
- Shop app client identity.

The status endpoint validates the customer ID and exact transition set:

- `PENDING -> APPROVED`
- `PENDING -> REJECTED`
- `APPROVED -> SUSPENDED`
- `APPROVED -> REJECTED`
- `SUSPENDED -> APPROVED`
- `SUSPENDED -> REJECTED`

The status and audit insert/update occur in one SQLAlchemy transaction.

## 7. Migration compatibility findings

The Alembic lifecycle migration now:

- Drops the status constraint before legacy status updates.
- Maps legacy statuses safely.
- Recreates the status CHECK constraint.
- Adds a non-negative authorization-version CHECK constraint.
- Creates an index on customer status.
- Reorders downgrade constraints before legacy downgrade values are written.
- Maps `REJECTED` to `SUSPENDED` during downgrade to avoid granting access.

The raw `0003_customer_status_lifecycle.sql` now:

- Drops the old status constraint before legacy updates.
- Maps legacy `ACTIVE` to `PENDING`.
- Recreates status and authorization-version constraints.
- Creates a status index.
- Remains explicitly labelled staging-only.

Migration systems describe compatible status and authorization fields. The 0001 migrations now include the new status values and authorization-version fields.

`ACTIVE` should never be assumed to mean owner approval in migrations or runtime code.

## 8. Audit and privacy findings

Status-change audit entries contain:

- Owner actor ID.
- Customer identity.
- Previous and new status.
- Authorization version.
- Reason.
- Timestamp.
- IP address.

OTP values, JWT strings and credentials are not recorded.

Audit mutation remains append-only where the existing trigger is deployed. Live trigger behavior remains UNVERIFIED.

## 9. Corrections made

Corrected defects:

1. Legacy `ACTIVE` now maps to `PENDING`, not `APPROVED`.
2. Registration token expiry is set to five minutes.
3. Missing or negative customer authorization versions are rejected by JWT validation.
4. Customer status updates lock the customer row for concurrent transitions.
5. Migration CHECK constraints are dropped before legacy status transformations.
6. Downgrade status transformations now occur without violating new constraints.
7. Status and authorization-version CHECK constraints are documented and migration-backed.

## 10. Tests executed

Full suite:

```text
python -m pytest tests/phase1/test_phase1_backend.py -q
15 passed
```

Key actual test names:

- `test_strict_jwt_audience_and_token_type_validation`
- `test_customer_account_status_lifecycle`
- `test_customer_otp_consent_isolation_and_audit`
- `test_environment_and_secret_safety`
- `test_owner_auth_mfa_lockout_and_device_revocation`
- `test_alembic_upgrade_downgrade_upgrade`

The lifecycle test exercises:

- Pending registration token isolation.
- Owner pending listing.
- Pending-to-APPROVED and pending-to-REJECTED.
- Invalid pending suspension.
- Rejected OTP login denial.
- Approved authentication.
- Customer self-change denial.
- Suspension stale-token denial.
- Suspension restore/reauthentication.
- Old-token denial after restoration.
- Approved-to-REJECTED stale-token denial.

The strict JWT test now includes missing and negative authorization-version claim cases.

## 11. Remaining risks

- Live PostgreSQL migration execution remains UNVERIFIED.
- Live constraint names and existing status values remain UNVERIFIED.
- Live RLS/role/grant enforcement remains UNVERIFIED.
- Concurrent status-change behavior is implemented in PostgreSQL but requires live integration testing.
- Database-failure injection for status/audit consistency is not currently an explicit test.
- Account deletion/anonymization behavior remains partially dependent on future data-retention workflows.
- Rejected-account reapplication is not specified and remains blocked.

## 12. Staging readiness

Staging implementation is **NOT READY** until:

- A disposable PostgreSQL/Supabase staging database is available.
- The migration is applied and a pre/post status inventory is verified.
- Live constraint, index and rollback behavior is tested.
- Live owner and customer RLS/role tests are executed.
- Database-failure and concurrent-transition tests are added.
