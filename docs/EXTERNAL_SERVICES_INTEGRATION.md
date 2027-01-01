# External Services Integration Status

**Updated:** 2026-12-28  
**Scope:** Supabase, MSG91 OTP, and Firebase/FCM only.

## Status summary

| Service | Account / registration | Local credentials | Source configuration | Connection / integration test | Production ready |
|---|---|---|---|---|---|
| Supabase | Project URL/reference available; dashboard not checked | URL and publishable key are set; database password and service-role key are placeholders | Root `.env` loads centrally; SQLAlchemy uses `DATABASE_URL` | Unit/backend tests only; no connection or migration run | No |
| MSG91 | Widget ID available; account settings not checked | Widget ID is set; Authkey and widget token are placeholders | Backend token verifier exists; startup rejects missing/placeholder MSG91 settings when enabled | Mock contract and route tests only; API documentation conflicts; no live request | No |
| Firebase | Project and Android app IDs supplied | Android client JSON files and non-secret app IDs are present; no Admin credentials | Android JSON files are in the expected app directories and ignored by Git | Identifier inspection only; no SDK initialization or FCM test | No |

## Supabase

- Project URL: `https://kdmfpudllokavhqvbkcc.supabase.co`
- Project reference: `kdmfpudllokavhqvbkcc`
- The Supabase CLI is unavailable. No CLI operation, cloud connection, schema inspection, hosted migration, or live RLS test was performed.
- Backend PostgreSQL connections use SQLAlchemy's async engine and `DATABASE_URL`; `asyncpg` is now declared as a backend dependency but is not installed in the current test environment. The Supabase URL and keys are not used by a Supabase SDK in the current backend.
- Configuration precedence is process environment first, then the single repository-root `.env`. The settings loader resolves the root file independently of the working directory; it no longer reads `.env.local`.
- The root `.env` has the supplied project URL and publishable key set. Its database URL is PostgreSQL-formatted but its credential is a placeholder, and the service-role key is a placeholder. No credential value is reproduced here.
- No valid database credentials are available, so no database connection was attempted or verified.
- `database/migrations/` is the authoritative Supabase/PostgreSQL migration path because it contains PostgreSQL-specific RLS and trigger definitions. Alembic is retained for local SQLite backend tests. Do not apply both histories to the hosted database.
- `0002_phase1_rls_and_storage.sql` now creates `public.storage_objects` before applying RLS; previously it referenced a table not created by the raw SQL migrations. This code change has not been applied to Supabase.
- RLS policies are incomplete for direct API database writes: customer inserts/updates, profile inserts (only customer-owned profile updates are allowed), consent inserts, audit inserts, and storage metadata inserts lack corresponding policies. The API issues its own JWT while policies rely on Supabase `auth.uid()`/`auth.jwt()`; no identity-forwarding or database-role design maps the API principal to Supabase. Direct SQLAlchemy access using a privileged database role may bypass RLS. Production RLS isolation is therefore **not verified**; do not rely on these policies until the identity and role design is resolved.
- Supabase Storage remains unimplemented. Customer reference uploads currently use local storage only; catalogue assets and generated designs have no storage flow. Selecting `STORAGE_BACKEND=supabase_private` now returns an explicit 503 rather than reporting a successful upload without storing the file. No private bucket, object policy, or signed-URL workflow was tested.
- The project reference in `backend/supabase/config.toml` now points at the supplied existing project. This does not link the CLI or connect to the cloud project by itself.

Required local variables:

```text
SUPABASE_URL
SUPABASE_PUBLISHABLE_KEY
DATABASE_URL
SUPABASE_SERVICE_ROLE_KEY
```

The current backend does not use a Supabase API key or service-role key. Keep the service-role key server-only and unset unless a reviewed backend feature needs it. For PostgreSQL, use the `postgresql+asyncpg` SQLAlchemy scheme and percent-encode reserved characters in the password (for example, `@` becomes `%40`). Never print the resulting URL.

## MSG91 OTP

- Official references checked:
  - [MSG91 OTP widget skill](https://control.msg91.com/app/assets/ai-skills/msg91-otp-widget/SKILL.md)
  - [MSG91 Flutter/mobile SDK instructions](https://control.msg91.com/app/assets/ai-skills/msg91-otp-widget/references/mobile.md)
  - [MSG91 server-side token verification guide](https://control.msg91.com/app/assets/ai-skills/msg91-otp-widget/references/server.md)
  - [MSG91 OTP widget integration guide](https://msg91.com/help/sendotp/how-to-integrate-the-new-login-with-otp-widget)
  - [MSG91 OTP Widget API index](https://docs.msg91.com/otp-widget/llms.txt)
  - [MSG91 Verify Access Token OpenAPI](https://docs.msg91.com/otp-widget/verify-access-token.openapi.yml)
  - [sendotp_flutter_sdk on pub.dev](https://pub.dev/packages/sendotp_flutter_sdk)
- The official Flutter instructions use `sendotp_flutter_sdk` with `OTPWidget.initializeWidget`, `sendOTP`, `retryOTP`, and `verifyOTP`; no compatibility test was possible because there are no Flutter apps or Flutter toolchain in this repository.
- MSG91's official mobile guide describes that SDK as the Flutter client integration; the apps are not present, so no client implementation was added.
- Backend `POST /v1/auth/customer/otp/verify` accepts either the existing development-only `otp` or an MSG91 `access_token`. In MSG91 mode, backend OTP sending is rejected so the client must use the official SDK. The server calls MSG91, requires `type == "success"`, compares the returned mobile with the requested E.164 mobile, rate-limits by mobile and IP, records audit events without the access token, and stores a deterministic token fingerprint to reject replay.
- The provider's verification response is trusted to reject expired tokens. The local backend does not decode an untrusted JWT to establish identity. The implementation fails closed if the provider response does not return the expected mobile value.
- **Official-source discrepancy remains unresolved:** the Verify Access Token OpenAPI declares `https://api.msg91.com/api/v5/widget/verifyAccessToken`, `authkey` in a header, and `access-token` in JSON. MSG91's current widget skill/server guide instead declares `https://control.msg91.com/api/v5/widget/verifyAccessToken` and puts both `authkey` and `access-token` in JSON. The backend currently implements the OpenAPI form. Do not make a live request or claim account compatibility until MSG91 confirms the contract for this widget/account.
- Root `.env` contains the supplied widget ID; the Authkey and `tokenAuth` are placeholders and are not used. Enabling `OTP_PROVIDER=msg91` now fails startup until all three MSG91 values are configured with non-placeholder values. Any historically exposed Authkey/token must be treated as compromised and rotated before use. No live request was made. DLT templates were not added.
- If MSG91 account-level IP allowlisting is enabled, confirm its requirements with MSG91 and use a backend host with an allowed static outbound IP. No egress allowlist requirement was verified.

Environment names:

```text
MSG91_AUTHKEY
MSG91_WIDGET_ID
MSG91_TOKEN_AUTH
```

`MSG91_AUTHKEY` is server-only. `MSG91_WIDGET_ID` and widget `tokenAuth` are consumed by the mobile SDK and become part of the client app; they are not substitutes for the server Authkey. A Flutter app must supply them through its local build/secret configuration, not committed Dart source.

## Firebase / FCM

- The Customer JSON identifies project `atul-molders-rubber-casting` and app/package `1:318420898952:android:92a883ef903052bc7ffb3d` / `com.atulmolders.customer`. The Shop JSON contains that customer entry and the Shop app/package `1:318420898952:android:56fbe345aa39696e7ffb3d` / `com.atulmolders.shop`.
- The JSON files are present at `apps/customer_app/android/app/google-services.json` and `apps/shop_app/android/app/google-services.json`. Both are ignored by Git and are not tracked.
- There are no Flutter `pubspec.yaml`, Android Gradle files, or iOS projects, so the declared package IDs cannot be checked against native `applicationId` or bundle IDs. No iOS config file was fabricated.
- No Firebase Core, FCM, device-token API/storage, notification channels, permissions, background handlers, or Firebase Admin backend is implemented.
- iOS app registration and APNs configuration are unverified. No notification delivery or physical-device testing was performed.

Owner-supplied configuration required after the apps exist:

- The separate Android client config files are present locally at the paths above; verify the package IDs against each future app's Gradle `applicationId`.
- Confirm each Android `applicationId`; register/update Firebase apps only if the IDs do not match.
- Register the iOS bundle ID, then supply `GoogleService-Info.plist` and APNs configuration.
- Keep any Firebase Admin service-account credential exclusively in the backend secret store. Do not add it to Flutter or this repository.
- `FIREBASE_PROJECT_ID`, `FIREBASE_CUSTOMER_APP_ID`, and `FIREBASE_SHOP_APP_ID` are populated in root `.env` and exposed through central backend settings. These values do not connect an app or enable FCM by themselves.
- No Firebase Admin service-account JSON/private key was supplied. `FIREBASE_ADMIN_CREDENTIALS_PATH` is present but unset. No Firebase Admin SDK initialization exists to configure.

## Environment and secret handling

- `.env.example` contains safe placeholders. The real root `.env` is present and ignored; only `.env.example` is exempted from the `.env.*` ignore rule. Firebase client JSON, Admin service-account JSON, private keys, certificates, and signing credentials are ignored.
- The supplied non-secret project URL, publishable key, widget ID, Firebase project ID, and Android app IDs are set in root `.env`. Database credentials, service-role key, MSG91 Authkey, and widget token remain placeholders or unset. The currently available working tree has no tracked `.env` or Firebase credential/config files.
- External variable inventory: `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` set; `SUPABASE_SERVICE_ROLE_KEY` placeholder; `DATABASE_URL` set but its DB credential is a placeholder; `MSG91_WIDGET_ID` set with `MSG91_AUTHKEY` and `MSG91_TOKEN_AUTH` placeholders; Firebase project/customer/shop app IDs set; `FIREBASE_ADMIN_CREDENTIALS_PATH` empty.
- Pydantic `SecretStr` protects database URL, JWT/HMAC secrets, MSG91 auth/token values, and the Supabase service-role key in settings representations. Validation errors suppress submitted values. Public API routes return only explicitly public database settings; they do not return service configuration.
- Do not put database passwords, service keys, Authkeys, or Firebase Admin credentials in source, SQL, documentation, logs, or a mobile app.

## Tests and exact local steps

Executed for this update:

- `python -m pytest tests/phase1/test_phase1_backend.py -q` — **11 passed, 0 failed**. Includes root `.env` location, missing MSG91 config, settings/log secret redaction, storage fail-closed behavior, and existing auth/OTP tests.
- Inspected Firebase JSON identifiers without displaying API keys or other client config contents; expected project and app/package identifiers were present.
- `git check-ignore` confirmed root `.env`, `.env.production.example`, `.env.staging.example`, and both Firebase JSON files are ignored; `.env.example` remains the only `.env.*` exception.
- `git ls-files` returned no tracked `.env`, Firebase config, private-key, certificate, or service-account files.
- MSG91 provider and route tests use mocked responses. They do not prove account credentials, network access, widget settings, or live response compatibility.
- No Supabase connection/migration/RLS/Storage, MSG91 live API, Firebase Admin/FCM, Android, iOS, or physical-device integration test was run.

To run backend tests from the repository root:

```powershell
python -m pytest tests/phase1/test_phase1_backend.py -q
```

If setting up a fresh checkout with no `.env`, initialize it from the safe template:

```powershell
Set-Location 'D:\projects\Atul Moulders'
if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env' }
```

Edit the existing root `.env` locally with newly rotated values only. Encode reserved database-password characters before constructing `DATABASE_URL`; use `%40` for `@`. Do not run Alembic against Supabase. Before any hosted migration, inspect the live schema, take an appropriate backup, compare it with `database/migrations/`, and obtain owner approval. Apply and verify migrations using the chosen Supabase/PostgreSQL SQL path only; the CLI and valid credentials are currently unavailable.

For MSG91 after Flutter apps are created, use the official custom UI SDK calls to send/retry/verify, POST the resulting access token with the intended mobile to `/v1/auth/customer/otp/verify`, and confirm MSG91 logs plus the app session result. Do not log the token or Authkey.

For FCM after native apps are configured, test token registration/refresh and notification receipt on physical Android devices in foreground, background, and terminated states. Test iOS only after its app registration and APNs setup are complete.

## Remaining blockers / owner actions

1. Treat any historically exposed DB password, service-role key, MSG91 Authkey, or widget token as compromised. Rotate it in the provider and configure replacements locally in root `.env`; do not share values in chat.
2. Provide valid rotated DB credentials, install/link Supabase CLI if desired, inspect the hosted schema, and verify connectivity before considering any hosted migration. Resolve the API JWT-to-Supabase identity/database-role strategy and add/test the required policies.
3. Ask MSG91 to confirm the supported verification URL and authkey placement for this specific widget/account; then configure rotated values locally and perform an authorized live verification test.
4. Create the Customer and Shop Flutter projects, verify Gradle application IDs against the supplied Firebase JSON files, and configure Firebase Core/FCM and device-token handling.
5. Register the Customer iOS bundle ID, add its matching `GoogleService-Info.plist`, and configure APNs entitlements/key and notification capabilities before testing iOS push.
6. Implement and test a private Supabase Storage bucket/object policy or keep local storage selected. Define authorization and private URL handling for catalogue images, customer inspiration images, and generated designs.
7. Supply Firebase Admin credentials only through a backend secret store if/when a backend notification feature is implemented; never place them in a Flutter app or this repository.
