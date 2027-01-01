# Rotated Credentials Verification Report

**Verification date:** 2026-12-31

**Secret handling:** No credential values are recorded in this report.

## Summary

| Area | Status |
|---|---|
| JWT secret configuration | PASS locally, but live key revocation history is BLOCKED |
| OTP HMAC secret | FAIL: root value is 27 characters |
| MSG91 Authkey | BLOCKED for live provider; it is present and appears reused as the OTP HMAC secret |
| MSG91 widget token | BLOCKED for live provider; present, not live-tested |
| DATABASE_URL | PASS for read-only `SELECT 1` |
| Supabase publishable key | PASS format |
| Supabase service-role key | PASS JWT-format claim check; live privilege/RLS behavior BLOCKED |
| Firebase Android configuration | PASS for local file presence/ignore; Admin initialization BLOCKED |
| Git credential protection | PASS |
| Existing backend suite | PASS: 16 tests |

## A. Credential inventory

### JWT_SECRET_KEY

- Present: PASS
- Placeholder: PASS (none detected)
- Loaded by backend settings: PASS
- Length: 88 characters
- Independent from OTP HMAC: PASS
- Signing/verification: PASS with controlled test key
- Audience/issuer/token-type: PASS
- Previous-key rejection: PASS for a synthetic wrong key; no previous real key was available for a live fixture
- Live provider: not applicable

### OTP_HMAC_SECRET

- Present: PASS
- Placeholder: none detected
- Backend settings load: FAIL
- Length: 27 characters
- Required length: at least 32 characters
- Independent of JWT: PASS
- Independent of MSG91 Authkey: FAIL (same value is present)
- HMAC generation/verification: TESTED in mocked endpoint tests
- Wrong OTP: PASS
- Replay: PASS
- Expiry: PASS
- Live OTP delivery: NOT TESTED

### MSG91_AUTHKEY

- Present: PASS
- Placeholder: none detected
- Provider mode in root environment: `dev_local_sink`
- Live provider verification: BLOCKED/not authorized
- Mock provider contract: TESTED
- Isolation finding: the value is identical to the current OTP HMAC secret
- Recommended correction: rotate or replace with a distinct server-only MSG91 Authkey

### MSG91 widget access token / `MSG91_TOKEN_AUTH`

- Present: PASS
- Placeholder: none detected
- Independent of OTP HMAC: PASS
- Live SDK verification: BLOCKED/not authorized
- Mock integration: TESTED
- Replayed mock access tokens: TESTED

### DATABASE_URL

- Present: PASS
- Placeholder: none detected
- PostgreSQL scheme parsing: PASS
- SQLAlchemy normalization: PASS
- Read-only `SELECT 1`: PASS
- Live schema/migration state: LIVE VERIFIED only for connectivity; not live RLS verification
- Credentials or username/password values: not printed

### Supabase API keys

- Publishable key format: PASS
- Publishable key: present
- Service-role key format: PASS as a Supabase service-role JWT
- Service-role key backend-only usage: PASS based on source/config inspection
- Service-role live privilege/RLS test: BLOCKED
- No live migration or schema change performed

### Firebase Admin

- Firebase Admin credential path: empty/not configured
- Firebase Admin file: NOT TESTED/NOT AVAILABLE
- Firebase Admin SDK initialization: NOT TESTED
- Android customer and shop `google-services.json`: present
- Android Firebase project references: PASS for local JSON inspection
- JSON files ignored by Git: PASS
- FCM delivery: NOT TESTED

## B. Local configuration loading

The root `.env` loads the JWT, OTP, MSG91, database and Supabase fields as present values, but the backend settings validator currently fails because `OTP_HMAC_SECRET` is 27 characters. Therefore:

- Root backend configuration loading: FAIL
- JWT settings load in isolation: PASS
- OTP settings load in isolation: FAIL
- Placeholder-safe configuration: PARTIAL

## C. JWT validation

Verified by controlled test key:

- HS256-only decoding.
- Signature verification.
- Issuer verification.
- Separate customer/owner audiences.
- Separate access, registration and MFA challenge token types.
- Missing/wrong/empty audience rejection.
- Missing/wrong token-type rejection.
- Customer/owner cross-use rejection.
- Expired token rejection.
- Invalid signature rejection.
- Unsupported algorithm rejection.
- Missing not-before/future-not-before rejection.
- Missing JWT secret/issuer/audience fail-safe configuration behavior.

Old real JWT key rejection was not live-tested. A synthetic wrong key was rejected.

## D. OTP validation

Tested in isolated data:

- OTP HMAC verification.
- Incorrect OTP rejection.
- OTP replay rejection after consumption.
- Expired challenge rejection.
- Existing resend/rate-limit tests.

No real SMS or OTP provider request was made.

## E. MSG91 validation

Mocked tests exist and passed for:

- Authkey header and access-token JSON format.
- Successful verified mobile return.
- Expired/invalid response handling.
- Mismatched mobile rejection.
- Replay rejection.
- Hourly mismatch/rate-limit behavior.

Live MSG91 verification: BLOCKED/not authorized.

## F. Supabase database validation

Read-only `SELECT 1`: PASS.

No migration, schema, role, grant or RLS operation was performed.

## G. Cross-application credential scan

- Mobile app backend secret reference scan: PASS
- Backend JWT secret not found in mobile files: PASS
- Database password not found in mobile files: PASS
- Supabase service-role key not found in mobile files: PASS
- Customer and shop Firebase JSON files are ignored: PASS
- Flutter application source is absent, so native app dependency/configuration proof is BLOCKED

## H. Git and secret scanning

- `.env` ignored: PASS
- `.env` untracked: PASS
- No credential-like source values found in tracked application files: PASS
- Test fixtures contain only controlled synthetic values
- `.env.example` correctly uses placeholders

## I. Automated tests

Executed:

```text
python -m pytest tests/phase1/test_phase1_backend.py -q
16 passed
```

Relevant test cases include:

- Strict JWT audience/token-type validation.
- Customer/owner token separation.
- MFA challenge isolation.
- OTP HMAC expiry and replay.
- MSG91 mocked contract and replay.
- Customer lifecycle and stale-token invalidation.
- Settings secret redaction.
- Git `.env` protection.
- Database URL normalization.

Dependency consistency:

- `python -m pip check`: PASS
- `pip-audit`: NOT AVAILABLE/BLOCKED

## J. Remaining risks

1. `OTP_HMAC_SECRET` must be replaced with a cryptographically secure value of at least 32 characters.
2. MSG91 Authkey must not reuse the OTP HMAC secret.
3. Root backend settings cannot fully load until the OTP HMAC length is corrected.
4. Live JWT old-key revocation is not proven.
5. MSG91 live verification is not proven.
6. Supabase RLS, role isolation and live privilege behavior are not proven.
7. Firebase Admin initialization and FCM delivery are not configured/tested.
8. Database password should remain rotated and secret; no live provider credential claim beyond successful read-only connectivity can be made.

## K. Production deployment verification still required

- Replace or rotate the short OTP HMAC secret locally.
- Replace MSG91 Authkey with a distinct secret.
- Rebuild and retest backend settings loading.
- Verify live MSG91 provider contract and widget credentials with authorization.
- Verify live JWT old-key rejection and production audience/issuer configuration.
- Verify Supabase RLS and role grants in an isolated or authorized staging database.
- Configure Firebase Admin only if a backend notification implementation is actually required.
