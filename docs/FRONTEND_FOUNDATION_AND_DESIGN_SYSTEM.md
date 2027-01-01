# Frontend Foundation and Design System

## Purpose

This document records the initial Flutter foundation for the Atul Molders and
Rubber Casting customer and private shop applications. These foundations are
UI-only and do not integrate OTP providers, Firebase, Supabase, payments,
backend APIs, or financial operations.

## Versions

- Flutter: 3.50.4 stable
- Dart: 3.14.4
- Java: OpenJDK 21.0.11 observed locally
- Android SDK: `D:\projects\Android\Sdk`
- Android compile/build target: API 36/37 toolchain
- Android NDK: 28.2.13676358
- Emulator: `emulator-5554`

## Repository Structure

```text
apps/
  customer_app/
    android/
    ios/
    lib/
      app/
      l10n/
    l10n/
    test/
  shop_app/
    android/
    lib/
      app/
      l10n/
    l10n/
    test/
packages/
  brand_ui/
    assets/brand/
    lib/
assets/
  brand/
    atul_molders_primary.png
docs/
  FRONTEND_FOUNDATION_AND_DESIGN_SYSTEM.md
```

## Architecture

Each application is independent and uses the following separation:

- `lib/app/`: application-level MaterialApp, routing, and feature screens.
- `lib/l10n/`: generated English and Hindi localization classes.
- `l10n/`: source ARB localization files.
- `test/`: widget and navigation tests.
- `android/` and `ios/`: platform shells.
- `packages/brand_ui/`: shared design tokens, theme, and official logo widget.

The foundations use Flutter `StatefulWidget` state and `Navigator` routes rather
than a state-management package. This avoids unnecessary dependencies while
the data and authentication APIs remain unimplemented.

## Design System

The shared package defines:

- Warm ivory and soft cream surfaces
- Champagne gold primary accents
- Elegant charcoal and warm slate text
- Emerald, amber, crimson, and suspended semantic colors
- Spacing: 4, 8, 16, 24, and 32 logical pixels
- Radii: 8, 14, and 20 logical pixels
- Minimum 48-pixel touch targets
- Elevated, outlined, and text form conventions
- Card elevation and rounded borders
- Light Material 3 theme configuration

The approved logo is used through `BrandLogo` without resizing, cropping, or
recreating the artwork.

The source artwork is opaque and rectangular, so the shared app asset is a
separate high-resolution circular mask of the approved PNG. The circular asset
uses transparency outside the circular boundary and is used by both
customer and shop apps. Its four corners are transparent. Previews were
verified on warm ivory and charcoal backgrounds.

## Unified Android Branding

Both Android applications use the same canonical circular PNG and the same
adaptive-icon artwork.

- Customer package: `com.atulmolders.customer_app`
- Shop package: `com.atulmolders.shop_app`
- Adaptive foreground: `ic_launcher_foreground.png`
- Adaptive background: warm ivory `#FAF7F2`
- Adaptive resource: `mipmap-anydpi-v26/ic_launcher.xml`
- Legacy mipmaps: mdpi, hdpi, xhdpi, xxhdpi, and xxxhdpi
- Customer and shop foreground resources are byte-identical.

No original rectangular logo is used for launcher icons or task-switcher
artwork. The adaptive foreground uses a safe-zone inset so Android masks do
not crop the logo. The app drawer was reinstalled and inspected on
`emulator-5554`; customer and shop showed identical circular icons.

## Customer App

Implemented screens and flows:

- Splash
- Welcome
- English/Hindi language selection
- Mobile-number login with validation
- OTP entry with validation
- Customer registration
- Registration completion confirmation
- Home navigation
- Catalogue placeholder
- Gold/silver rate placeholder
- Custom design request placeholder
- Orders placeholder
- Account placeholder
- Shop contact placeholder

No customer-registration owner approval screen is used. Registration
access is not presented as granted until the backend confirms it.

## Shop App

Implemented screens and flows:

- Owner login interface
- MFA verification interface
- Dashboard
- Customer management placeholder
- Catalogue management placeholder
- Order management placeholder
- Production tracking placeholder
- Gold ledger placeholder
- Silver ledger placeholder
- Staff management placeholder

Login and MFA fields do not authenticate. They only validate and navigate the
frontend foundation. No operational or financial action is implemented.

## Navigation

The customer app uses named routes for splash, welcome, login, OTP,
registration, registration completion, and home. The home shell uses a Material
NavigationBar and grid entry points.

The shop app uses named routes for login, MFA, and dashboard. Dashboard cards
open foundation detail pages through the Navigator.

## Localization

Both apps include English and Hindi ARB source files and generated
`AppLocalizations` classes. The customer app can switch locale from the welcome
screen. The shop app can switch locale from the login screen.

Generated localization classes support the same English and Hindi locale names
throughout Material, form labels, navigation labels, status descriptions, and
screen titles.

## Security Boundaries

- No backend credentials or private keys are stored in Flutter source.
- No Supabase service-role key or Firebase Admin credential is included.
- OTP and password values are held only in temporary widget controllers.
- No OTP, password, or token persistence is implemented.
- No authentication success is fabricated by the frontend.
- Account approval and owner authorization remain backend concerns.
- Android manifests contain no network permission beyond Flutter defaults.
- The existing `google-services.json` files are preserved but are not configured
  into a Firebase plugin or used by this foundation.
- All future API communication must use HTTPS and backend authorization.

## Dependencies

- `flutter_localizations`: official Flutter localization delegates.
- `intl`: locale and internationalization support.
- `brand_ui`: local path package for shared tokens and logo presentation.
- `flutter_lints`: static analysis.
- `flutter_test`: widget testing.

No runtime HTTP, authentication, Firebase, Supabase, notification, payment,
secure-storage, or state-management dependency was added.

## Build Instructions

```powershell
Set-Location "apps\customer_app"
flutter pub get
flutter test
flutter analyze
flutter build apk --debug

Set-Location "..\shop_app"
flutter pub get
flutter test
flutter analyze
flutter build apk --debug
```

For a live customer run:

```powershell
flutter run -d emulator-5554
```

## Testing Results

- Customer `flutter test`: 2 tests passed.
- Shop `flutter test`: 2 tests passed.
- Customer navigation and validation test: passed.
- Customer English/Hindi locale test: passed.
- Shop foundation navigation test: passed.
- Shop English/Hindi locale test: passed.
- Customer `flutter analyze --no-fatal-infos`: no fatal diagnostics; 6
  informational deprecation notices from Flutter 3.50 APIs.
- Shop `flutter analyze --no-fatal-infos`: no fatal diagnostics; 6
  informational deprecation notices from Flutter 3.50 APIs.
- Android customer debug APK: built successfully.
- Android shop debug APK: built successfully.
- Customer live emulator startup: verified on `emulator-5554`.
- Shop live emulator startup: not run.
- iOS build: not verified because this environment is Windows.

## Remaining Integration Work

- Add HTTPS API client and typed backend repositories.
- Integrate real customer OTP only through approved provider APIs.
- Integrate backend-authoritative account status.
- Integrate owner credentials, MFA, trusted devices, and authorization.
- Add secure token storage only after backend integration is defined.
- Add real catalogue, rates, orders, account, and shop contact data.
- Replace placeholders with server-provided models.
- Configure production signing and store metadata separately.
- Build and test iOS in macOS/CI environment.

## Customer API Connectivity Configuration

The customer app uses compile-time `--dart-define` settings:

- `API_ENV=emulator` uses `http://10.0.2.2:8000` unless
  `EMULATOR_API_URL` or `API_BASE_URL` overrides it.
- `API_ENV=physical` requires `API_BASE_URL`, such as
  `http://192.168.1.50:8000`.
- `API_ENV=production` requires `API_BASE_URL` and rejects a non-HTTPS URL.

Example emulator run:

```powershell
flutter run -d emulator-5554 --dart-define=API_ENV=emulator --dart-define=EMULATOR_API_URL=http://10.0.2.2:8000
```

The FastAPI development server for this project binds to
`0.0.0.0:8000` so Android emulator traffic can reach the Windows host.
Production builds must provide a valid HTTPS URL and must not use emulator
host addresses or cleartext HTTP.

Android cleartext access is enabled only in the customer app's debug manifest
for local development. The production/main manifest remains HTTPS-oriented and
does not enable a global cleartext policy.

Network failures are classified without exposing sensitive request data.
Development logs record only the HTTP method, sanitized endpoint path, host,
port, status code, and failure category. OTP values, bearer tokens, mobile
numbers, names, addresses, and credentials are never logged.

## Customer Registration and Order Workflow

Customer registration is not owner approval. The frontend sequence is mobile
number, OTP validation, validated customer details, registration processing,
and access to the customer home after backend confirmation.

The UI is not a backend registration implementation. The completion screen
states that backend integration is required and must not claim that a real
customer account was created. There is no account owner-approval screen,
registration pending state, registration rejection state, or registration
suspension flow in the current UI.

Legitimate account suspension or security blocking remains a future
backend-authoritative feature. The frontend does not assign or infer that
state.

Jewellery order approval is a separate lifecycle. An order request is not a
customer account activation action. The customer foundation keeps order
submission separate from account access and does not implement financial
transactions or owner approval.

Future shop customer management must be fed only by authorized backend
records. The current shop customer-management foundation provides loading,
empty, search, disconnected, and error-state structure without demonstration
customers or a local synchronized database.

The existing API operations to integrate later are:

- Register customer.
- Retrieve the authenticated customer profile.
- List customers for authorized shop users.
- Retrieve customer details.
- Submit a jewellery order request.
- Retrieve customer orders.
- Retrieve pending orders for shop review.

Cross-app visibility is impossible without a verified shared backend and
must not be simulated with local state.

## Registration Validation and Security

The backend is authoritative. It validates Unicode, control characters,
placeholder names, repeated-character spam, keyboard patterns, address
quality, and Indian PIN-code format before creating a profile or activating
a customer.

Flutter mirrors the UX validation and also prevents duplicate submission,
but it is not a security boundary. Direct API requests remain subject to
Pydantic structure/type validation and backend model checks.

The verified mobile identity is constrained by the unique customer mobile
column. Onboarding is idempotent for an identical retry and returns a conflict
when retry data differs from the existing profile. OTP challenges are hashed,
expiry-bound, replay-protected, and rate-limited by mobile/IP audit counters.

## Independent Security and Quality Audit

The implementation was re-audited on 2027-01-01.

### Remediations Applied

- Android backup and device-transfer extraction are disabled for both apps.
- Data-extraction rules exclude application, database, file, preferences, and
  external storage domains.
- Customer account status no longer defaults to a fabricated approved/pending
  state. The status screen shows "status unavailable" until a real server value
  is supplied.
- Mobile, OTP, required-field, and MFA validation strings are externalized in
  English and Hindi ARB resources.
- Widget tests now include invalid mobile, OTP, login, and MFA input behavior.

### Remaining Findings

- Debug release signing is still configured for `release` build types in both
  Android projects. This is a High-risk release-blocking concern for store
  distribution, but changing signing keys is production security configuration
  and is intentionally outside this audit.
- The repository contains existing `google-services.json` files. They expose
  only a key/configuration name and project identifier, and no Firebase plugin
  is configured. They should remain excluded from source control and removed
  from future distributions unless Firebase integration is intentionally added.
- Flutter 3.50.4 analyzer output reports informational deprecation notices for
  `package:flutter/material.dart`, generated localization delegates, and test
  imports. No fatal analyzer errors are present.
