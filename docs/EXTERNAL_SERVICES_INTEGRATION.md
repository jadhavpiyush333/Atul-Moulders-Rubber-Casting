# External Services Integration Status

**Updated:** 2026-12-26  
**Scope:** Supabase, MSG91 OTP, and Firebase/FCM only.

## Status summary

| Service | Account / registration | Local credentials | Source configuration | Connection / integration test | Production ready |
|---|---|---|---|---|---|
| Supabase | Existing project details supplied by owner; dashboard settings not independently checked | URL and publishable key populated; database password and service-role key left as rotation-required placeholders | SQLAlchemy uses `DATABASE_URL`; root `.env` is loaded | Not verified; no live query or migration was run | No |
| MSG91 | Widget ID supplied by owner; account settings not independently checked | Widget ID populated; exposed Authkey and widget token replaced with rotation-required placeholders | Backend access-token verifier implemented; no Flutter app exists | Mock contract and route tests only; no provider request was made | No |
| Firebase | Supplied client configs match the reported project and both app registrations | No Admin service-account credentials supplied | Android client configs copied to each app's conventional location; no Flutter/Gradle app exists | Config JSON identifiers verified; SDK initialization/FCM not tested | No |

## Supabase

- Project URL: `https://kdmfpudllokavhqvbkcc.supabase.co`
- Project reference: `kdmfpudllokavhqvbkcc`
- The local Supabase CLI is unavailable. No CLI operation, cloud connection, schema inspection, migration, or RLS test was performed.
- Backend PostgreSQL connections use SQLAlchemy's async engine and `DATABASE_URL`; the supplied Supabase project URL and keys are configuration values, not a separate Supabase SDK connection.
- Settings load environment variables from the process first, then root `.env` and `.env.local` files. `.env.local` is ignored by Git.
- The root `.env` contains the supplied Supabase URL and publishable key. It deliberately omits the database password and service-role key pasted in chat; those values are exposed and must be rotated before local use.
- Current `DATABASE_URL` is a nonfunctional rotation placeholder using the SQLAlchemy `postgresql+asyncpg` dialect. It is not a verified database connection.
- `database/migrations/` is the authoritative Supabase/PostgreSQL migration path because it contains PostgreSQL-specific RLS and trigger definitions. Alembic is retained for local SQLite backend tests. Do not apply both histories to the hosted database.
- The SQL migration files were inspected. RLS is present on the main application tables; private `storage_objects` metadata now has RLS enabled with owner-or-own-row read policy and no client write policy. This edit has not been applied to Supabase.
- The current API issues its own application JWT, while the SQL RLS predicates use Supabase `auth.uid()`/`auth.jwt()`. No verified mechanism currently forwards the application's identity into the Supabase database session. Direct SQLAlchemy access using a privileged database role may bypass RLS. Production RLS isolation is therefore **not verified** and requires an explicit identity/database-role design; do not rely on these policies until then.
- Supabase Storage remains unimplemented: the current backend writes local files, and no private bucket or signed-URL workflow was tested.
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
  - [MSG91 OTP widget integration guide](https://msg91.com/help/sendotp/how-to-integrate-the-new-login-with-otp-widget)
  - [MSG91 OTP Widget API index](https://docs.msg91.com/otp-widget/llms.txt)
  - [MSG91 Verify Access Token OpenAPI](https://docs.msg91.com/otp-widget/verify-access-token.openapi.yml)
  - [sendotp_flutter_sdk on pub.dev](https://pub.dev/packages/sendotp_flutter_sdk)
- The published Flutter instructions use `sendotp_flutter_sdk` with `OTPWidget.initializeWidget`, `sendOTP`, `retryOTP`, and `verifyOTP`. The published package page currently reports version `0.0.2`, but it could not be installed or compatibility-tested because there are no Flutter apps or Flutter toolchain in this repository.
- Backend `POST /v1/auth/customer/otp/verify` accepts either the existing development-only `otp` or an MSG91 `access_token`. In MSG91 mode, backend OTP sending is rejected so the client must use the official SDK. The server calls MSG91, requires `type == "success"`, compares the returned mobile with the requested E.164 mobile, rate-limits by mobile and IP, records audit events without the access token, and stores a deterministic token fingerprint to reject replay.
- The provider's verification response is trusted to reject expired tokens. The local backend does not decode an untrusted JWT to establish identity. The implementation fails closed if the provider response does not return the expected mobile value.
- **Official-source discrepancy:** the current OpenAPI specification lists `https://api.msg91.com/api/v5/widget/verifyAccessToken` and an `authkey` header with `access-token` in the JSON body. The widget skill's example uses `https://control.msg91.com` and places `authkey` in the JSON body. The implementation follows the current OpenAPI host/header form. A live test must confirm which form is enabled for this widget/account before production.
- Root `.env` contains the supplied widget ID only. The supplied Authkey and widget token were exposed and are not reused; replace them with newly rotated values before selecting `OTP_PROVIDER=msg91`. No live request was made. DLT registration/templates are not part of this login-only widget verification flow.
- If MSG91 account-level IP allowlisting is enabled, confirm its requirements with MSG91 and use a backend host with an allowed static outbound IP. No egress allowlist requirement was verified.

Environment names:

```text
MSG91_AUTHKEY
MSG91_WIDGET_ID
MSG91_TOKEN_AUTH
```

`MSG91_AUTHKEY` is server-only. `MSG91_WIDGET_ID` and widget `tokenAuth` are consumed by the mobile SDK and become part of the client app; they are not substitutes for the server Authkey. A Flutter app must supply them through its local build/secret configuration, not committed Dart source.

## Firebase / FCM

- Both supplied JSON files identify project `atul-molders-rubber-casting`. The Customer file contains app ID/package `1:318420898952:android:92a883ef903052bc7ffb3d` / `com.atulmolders.customer`; the supplied Shop file contains both app entries, including Shop `1:318420898952:android:56fbe345aa39696e7ffb3d` / `com.atulmolders.shop`.
- The provided Customer config was copied to `apps/customer_app/android/app/google-services.json`; the provided Shop config was copied to `apps/shop_app/android/app/google-services.json`. Both files are ignored by Git and were not staged.
- The app IDs/package names cannot be compared against Gradle `applicationId` declarations because there are no Flutter `pubspec.yaml`, Android Gradle files, or iOS project files.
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

- `.env.example` contains development defaults and safe placeholders. Root `.env` is created and ignored by Git; `.env.local`, when present, also remains ignored.
- Secret-bearing `.env` files are ignored by Git; checked-in `.env.example`, `.env.staging.example`, and `.env.production.example` templates are explicitly unignored. Firebase client files, Admin service-account JSON files, private keys, and signing certificates are ignored by Git.
- The supplied non-secret project URL, publishable key, widget ID, Firebase project/app IDs were populated in ignored root `.env`. The exposed database password, service-role key, MSG91 Authkey, and widget token were not copied or used. Rotate those values and configure replacements locally; do not reuse them.
- Do not put database passwords, service keys, Authkeys, or Firebase Admin credentials in source, SQL, documentation, logs, or a mobile app.

## Tests and exact local steps

Executed here:

- `tests/phase1/test_phase1_backend.py` — **7 passed** (including mocked MSG91 provider and route tests).
- Root `.env` settings were loaded and matched expected non-secret project/app identifiers when launched from `C:\`, outside the repository.
- Both copied Firebase JSON files were parsed; each contained one matching app ID/package for its target path.
- `git check-ignore` confirmed `.env` and both Firebase config files are ignored; `git ls-files` returned no tracked credential/config files.
- MSG91 provider and route tests use mocked responses. They do not prove MSG91 account credentials, network access, widget settings, or live response compatibility.
- No Supabase, MSG91, Firebase, Android, iOS, or physical-device integration test was run.

To run backend tests from the repository root:

```powershell
Set-Location 'D:\projects\Atul Moulders\backend\api'
& 'C:\Python314\python.exe' -m pytest '..\..\tests\phase1\test_phase1_backend.py' -q
```

After rotating credentials, update the existing root `.env` locally. If setting up a fresh checkout with no `.env`, initialize it from the safe template:

```powershell
Set-Location 'D:\projects\Atul Moulders'
if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env' }
```

Edit `.env` with newly rotated values. Encode reserved database-password characters before constructing `DATABASE_URL`; use `%40` for `@`. Do not run Alembic against Supabase. Before any hosted migration, inspect the live schema, take an appropriate backup, compare it with `database/migrations/`, and obtain owner approval. Apply and verify migrations using the chosen Supabase/PostgreSQL SQL path only; the CLI and valid credentials are currently unavailable.

For MSG91 after Flutter apps are created, use the official custom UI SDK calls to send/retry/verify, POST the resulting access token with the intended mobile to `/v1/auth/customer/otp/verify`, and confirm MSG91 logs plus the app session result. Do not log the token or Authkey.

For FCM after native apps are configured, test token registration/refresh and notification receipt on physical Android devices in foreground, background, and terminated states. Test iOS only after its app registration and APNs setup are complete.

## Remaining blockers / owner actions

1. Rotate credentials exposed in chat (database password, service-role key, MSG91 Authkey, and widget token); set only replacements in root `.env`. Do not send them in chat.
2. Set the rotated database password in `DATABASE_URL` and replacement service key, then verify connectivity/schema/RLS without applying migrations until cloud state is inspected.
3. Install/link the Supabase CLI if CLI-based project inspection is required; it was unavailable during this task.
4. Confirm the current MSG91 endpoint/authkey placement against the widget account and provide replacement Authkey/widget token locally; then run a live test.
5. Create or provide the actual Customer and Shop Flutter projects, verify their Gradle application IDs against the supplied configs, and add/configure FlutterFire/FCM.
6. Supply the Firebase Admin service-account file securely and set `FIREBASE_ADMIN_CREDENTIALS_PATH` only if/when a backend notification service is implemented.
7. Configure iOS Firebase/APNs, device-token persistence, and notification delivery after the apps and backend contract are available.
