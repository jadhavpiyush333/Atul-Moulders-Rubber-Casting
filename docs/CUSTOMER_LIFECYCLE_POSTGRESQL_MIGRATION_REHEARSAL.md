# Customer Lifecycle PostgreSQL Migration Rehearsal

**Status:** Static and isolated SQLite rehearsal complete; live PostgreSQL rehearsal blocked.

No live Supabase migration was intentionally executed. The configured database URL is a Supabase PostgreSQL URL. Because strict isolation was required, no live migration command should be used for this rehearsal. During this investigation, a general Alembic command was observed to choose a PostgreSQL context from the root environment; its live outcome must be verified by an owner/operator before further work. It must not be assumed to be applied or safe.

## 1. Migration files reviewed

- `backend/api/alembic/versions/20261218_0001_phase1_core.py`
- `backend/api/alembic/versions/20261231_0002_customer_status_lifecycle.py`
- `database/migrations/0001_phase1_core_schema.sql`
- `database/migrations/0003_customer_status_lifecycle.sql`
- `backend/api/alembic/env.py`
- `backend/api/alembic.ini`
- `backend/api/app/models/phase1.py`

Migration order:

```text
Alembic 20261218_0001 -> 20261231_0002
Raw SQL 0001 -> 0003
```

Alembic and raw SQL migrations remain separate deployment paths. They must not both be applied to the same database.

## 2. Database isolation

Environment classification:

- Configured root database URL: PostgreSQL/Supabase.
- Supabase host: detected.
- Local PostgreSQL process: not detected.
- No isolated local PostgreSQL server was available.
- Production/unknown database was not used for synthetic PostgreSQL testing.

PostgreSQL execution status: **BLOCKED**.

Isolated migration execution was performed against a temporary SQLite database, not Supabase.

## 3. Alembic/raw SQL compatibility

The migrations now implement compatible fields:

- `PENDING`, `APPROVED`, `REJECTED`, `SUSPENDED`, `ANONYMIZED_DELETED` status values.
- `status_reason`.
- `status_changed_by` foreign key to `owners`.
- `status_changed_at`.
- `authorization_version` with a non-negative check.
- `idx_customers_status`.

Differences:

- SQLite uses batch table operations and named constraints.
- PostgreSQL migration uses direct `ALTER TABLE` operations.
- The raw migration is explicitly staging-only and has no downgrade script.
- Alembic provides upgrade and downgrade functions.

The Alembic migration now names the `status_changed_by` foreign key, because unnamed SQLite batch foreign keys fail.

## 4. Legacy mapping rehearsal

Synthetic SQLite records were inserted under revision 0001 for:

- `PENDING_ONBOARDING`
- `ACTIVE`
- `SUSPENDED`
- `ANONYMIZED_DELETED`

After migration 0002:

```text
PENDING_ONBOARDING -> PENDING
ACTIVE -> PENDING
SUSPENDED -> SUSPENDED
ANONYMIZED_DELETED -> ANONYMIZED_DELETED
```

Results:

- Legacy `ACTIVE` was not mapped to `APPROVED`.
- Suspended and anonymized records remained blocked.
- Four customer rows were preserved.
- Authorization version initialized to zero.
- Invalid status insertion was rejected.
- Negative authorization version insertion was rejected.

Operational impact: existing legacy `ACTIVE` customers must be owner-reviewed and reapproved before ordinary access.

## 5. Constraints and indexes

Verified in isolated SQLite:

- Status CHECK constraint rejects invalid values.
- Authorization-version CHECK constraint rejects negative values.
- Authorization-version default initializes to zero.
- Status index is created.
- Existing mobile uniqueness remains outside lifecycle migration scope.
- Customer identity UUID values are not changed.

Live PostgreSQL constraint/index inspection: **NOT EXECUTED**.

## 6. Transaction and concurrency

Isolated SQLite upgrade and downgrade transactions:

- Upgrade from 0001 to 0002 passed.
- Downgrade from 0002 to 0001 passed.
- Re-upgrade after downgrade passed.
- Customer rows remained present after downgrade.
- Lifecycle-only columns were removed after downgrade.

PostgreSQL concurrency tests:

- Concurrent status updates: **BLOCKED**.
- Duplicate customer records: **BLOCKED**.
- Negative authorization versions: statically constrained; live behavior **BLOCKED**.
- Audit consistency under database failure: **BLOCKED**.
- PostgreSQL row locking behavior: **NOT LIVE-VERIFIED**.

## 7. Rollback assessment

The Alembic downgrade is the safer implementation for this migration chain. It:

- Drops the new status constraint.
- Maps `PENDING` back to `PENDING_ONBOARDING`.
- Maps `APPROVED` back to `ACTIVE`.
- Maps `REJECTED` to `SUSPENDED`.
- Recreates the original status constraint.
- Removes lifecycle-only columns.
- Drops the status index.

The raw migration has no downgrade and should be treated as forward-only staging SQL.

## 8. Tests executed

Full suite:

```text
python -m pytest tests/phase1/test_phase1_backend.py -q
15 passed
```

Targeted migration rehearsal:

- Fresh temporary SQLite upgrade: passed.
- Temporary SQLite downgrade: passed.
- Temporary SQLite re-upgrade: passed.
- Synthetic legacy mapping: passed.
- Invalid status insert: rejected.
- Negative authorization version: rejected.
- Customer row preservation: passed.

## 9. Remaining risks

- Live Supabase/PostgreSQL migration state is UNVERIFIED.
- Live constraint names and existing customer statuses must be inventoried before staged deployment.
- No live concurrency or rollback testing occurred.
- Raw SQL migration must not be applied alongside the Alembic migration.
- Audit transaction consistency requires live database or staging integration tests.
- The migration rehearsal database was disposable SQLite and does not prove PostgreSQL execution.

## 10. Migration readiness

Migration definitions are internally consistent for the reviewed SQLite chain, but isolated PostgreSQL migration readiness is **NO** until an explicitly authorized, disposable PostgreSQL database is available.
