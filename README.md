Atul Molders and Rubber Casting
Project documentation and development status
Snapshot date: 26 December 2026
Status: Backend foundation and selected security groundwork in progress; external services and mobile applications are not yet production-ready.
This README records the project scope, confirmed implementation work, integration state, known blockers, and planned direction based on the latest development update available. It deliberately distinguishes implemented work from planned features. Do not treat mock tests, configuration placeholders, or registered cloud projects as proof of a live integration.

1. Project overview
Atul Molders and Rubber Casting is being developed as a jewellery-manufacturing and goldsmith-workflow platform—not simply a jewellery showroom or catalogue application.

The intended product consists of two connected applications backed by a shared secured backend:
1. Customer application — a public-facing Android and iOS application for discovering designs, submitting custom jewellery requests, receiving quotations, placing orders after an in-shop advance is verified, and tracking work.
2. Shop application — a private, owner-controlled Android application for managing customers, designs, quotations, orders, production, material balances, financial records, and business operations. It is not intended for public Play Store or App Store distribution.
The two applications are intended to share backend services and business data while enforcing separate customer and owner permissions.
Product principles
- Support a real jewellery manufacturing workflow from design request through production and pickup.
- Keep customer-facing access separate from owner-only administration.
- Preserve an auditable history for orders and financial/material transactions.
- Do not treat an uploaded image or AI-generated picture as a finished manufacturing CAD file.
- Keep secrets and privileged service credentials on the backend.
- Clearly distinguish implemented, tested, pending, and proposed functionality.
2. Application structure and intended users
Application	Intended platform	Intended access
Customer app	Android and iOS	Public distribution; customer login and guest catalogue browsing
Shop app	Android	Private owner-only application; not publicly listed
Backend	Server-side service	Shared APIs, authentication, business rules, integrations, and data access
The initial shop-app access model is owner-only. Do not assume staff accounts or staff role workflows are implemented.
Customer access concept
The planned customer onboarding flow is:
1. Customer enters a mobile number.
2. Customer completes OTP verification through MSG91.
3. Customer enters their profile details.
4. The backend checks the customer's approval status.
5. Only an accepted customer receives application access.
6. A rejected customer must not be allowed to log in.
This is the intended flow; complete live MSG91 and mobile-app implementation remains pending.
3. Technology and service direction
The project direction recorded so far includes:
Area	Selected or intended technology	Current qualification
Mobile applications	Flutter / Dart	Flutter customer and shop applications have not yet been created in the current project baseline
Backend	Python / FastAPI	Existing backend foundation is present
Database access	SQLAlchemy	Existing database/model infrastructure is present
Local/test database	SQLite	Alembic is retained for local SQLite testing
Hosted database	Supabase PostgreSQL	Cloud project exists; live connection is not verified
Hosted schema migrations	Supabase raw SQL migrations	Designated hosted migration path
OTP provider	MSG91	Backend verifier groundwork exists; live provider verification is pending
Push notifications	Firebase Cloud Messaging	Firebase project and Android app registrations exist; native FCM integration is not configured
Authentication	Existing backend authentication/session architecture	Final end-to-end mobile authentication flow is not yet verified
Jewellery CAD	Rhino 3D / editable .3dm output	Future capability; not implemented
AI design generation	Cloud AI design workflow	Future capability; not implemented
The repository already contains both Supabase SQL migration material and Alembic infrastructure. The current decision is to use raw SQL migrations for the hosted Supabase database and retain Alembic for local SQLite tests. These paths must remain coordinated and must not be run as competing hosted migration authorities.
4. Current implementation status
4.1 Backend foundation
The existing project contains a backend foundation and supporting infrastructure. Work recorded in the project includes:
- Backend configuration and environment-loading work.
- Customer authentication-related backend routes and services.
- OTP provider abstraction and MSG91 verification groundwork.
- Phase 1 backend test coverage.
- SQLAlchemy/Alembic infrastructure for local development and tests.
- Supabase SQL migration files for the hosted schema path.
- Security, rate-limiting, audit, and replay-protection groundwork in the MSG91 verifier.
The latest reported Phase 1 test result is 7 passed for tests/phase1/test_phase1_backend.py. This is the reported result for that test file, not proof that every project test or every external integration passes.
4.2 MSG91 backend verifier
The latest implementation report states that the backend-only MSG91 verifier has been implemented with:
- Access-token submission to the backend.
- Server-side verification flow.
- Verified-mobile validation.
- Rate limiting.
- Audit logging.
- Replay blocking.
The tests use mocks. No live MSG91 request has been made.

There is a documentation discrepancy that must be resolved before production use: the implementation follows the current MSG91 OpenAPI host/header format, while the older widget skill describes a different host and Authkey placement. Confirm the correct current endpoint, headers, and authentication format against the official documentation and a real controlled test before enabling production login.

There is no completed Flutter application in the current baseline, so the MSG91 mobile SDK UI and complete customer login flow remain pending.
4.3 Supabase preparation
The Supabase cloud project has been created and its project reference is known. The latest reported local work includes:
- .env.local loading support.
- Environment-variable placeholders.
- Existing project reference configuration.
- A designated hosted SQL migration path.
The following have not been verified:
- Live PostgreSQL connection.
- Hosted migration execution.
- Live Row Level Security (RLS) behaviour.
- RLS identity mapping between the application's authentication model and Supabase.
- Supabase Storage configuration and access policies.
The Supabase CLI and working local cloud credentials were unavailable in the latest reported state. Do not claim a live Supabase connection or successful hosted migration until these are actually tested.
4.4 Firebase preparation
The Firebase project exists and two Android app registrations have been supplied.

Firebase project ID

atul-molders-rubber-casting

Registered customer Android Firebase App ID

1:318420898952:android:92a883ef903052bc7ffb3d

Registered shop Android Firebase App ID

1:318420898952:android:56fbe345aa39696e7ffb3d

These are Firebase App IDs. They are not Android application package IDs. Verify the actual Flutter/Android applicationId values against the Firebase registrations before building.

Current status:
- No Flutter/native project or Firebase configuration files were present in the latest reported repository baseline.
- Firebase Core is not confirmed as initialized in either Android application.
- FCM is not configured or tested.
- Device-token registration and backend token management are pending.
- Customer iOS Firebase registration and APNs setup remain unverified.
- Firebase Admin SDK backend configuration and real notification delivery remain pending.
The two Android apps must use their own matching google-services.json files in the correct native app directories. The iOS app requires its matching GoogleService-Info.plist and APNs configuration. Do not fabricate these files or treat Firebase App IDs alone as complete configuration.
5. External service configuration
5.1 Supabase
Project name: Atul Moulders and Rubber Casting
Project URL: https://kdmfpudllokavhqvbkcc.supabase.co
Project reference: kdmfpudllokavhqvbkcc
Organization: jadhavpiyush333's Org
Plan recorded: Free

Expected backend environment-variable names:
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_SERVICE_ROLE_KEY=
DATABASE_URL=
Security and implementation rules:
- Keep the database password and service-role/secret key on the backend only.
- A publishable key may be used in a client only where the access model and RLS policies make that safe.
- Never use a service-role key in Flutter.
- Do not print credential-bearing connection strings in logs.
- URL-encode reserved characters if a database URI must contain them.
- Verify RLS policies with real authenticated identities; merely enabling RLS is not sufficient.
- Do not run destructive migrations without reviewing the current schema and migration history.
5.2 MSG91
Known non-secret project configuration:
- Widget ID: 366c796c4a71313734313133
- Verification endpoint under review: https://control.msg91.com/api/v5/widget/verifyAccessToken
- Backend Authkey variable: MSG91_AUTHKEY
Potential environment-variable names, subject to current SDK requirements:
MSG91_WIDGET_ID=
MSG91_TOKEN_AUTH=
MSG91_AUTHKEY=
Important:
- A previously shared widget token was exposed and must not be reused. Revoke it and use a replacement.
- Keep MSG91_AUTHKEY on the backend only.
- Do not put Authkey or private widget credentials in Flutter source code.
- Verify the current Flutter SDK contract and server verification API before live use.
- Treat the user as verified only after successful server-side verification and matching the verified mobile number to the intended account.
- Retain rate limiting, expiry checks, replay protection, and audit logging.
- Do not substitute a locally generated OTP for provider verification.
Official references supplied for implementation:
- Widget skill: https://control.msg91.com/app/assets/ai-skills/msg91-otp-widget/SKILL.md
- Integration guide: https://msg91.com/help/sendotp/how-to-integrate-the-new-login-with-otp-widget
- API documentation index: https://docs.msg91.com/llms.txt
5.3 Firebase
Known project details are listed in Section 4.4.

Expected backend configuration may include:
FIREBASE_PROJECT_ID=atul-molders-rubber-casting
FIREBASE_ADMIN_CREDENTIALS_PATH=
Use the actual configuration required by the selected Firebase Admin SDK setup. Prefer a secure credential file path or workload identity where supported. Never put a Firebase Admin private key in a mobile app or commit it to source control.

Client configuration files are separate from backend Admin credentials:
- Customer Android: matching customer google-services.json.
- Shop Android: matching shop google-services.json.
- Customer iOS: matching GoogleService-Info.plist and APNs setup.
Firebase client configuration files must remain in their platform-required locations; they are not replaced by putting their entire contents into .env.
6. Environment-file and secret-management policy
The intended approach is to centralize backend secrets in a root .env file and load them through the backend's central configuration module.

Example variable names:
# Supabase
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_SERVICE_ROLE_KEY=
DATABASE_URL=

# MSG91
MSG91_WIDGET_ID=
MSG91_TOKEN_AUTH=
MSG91_AUTHKEY=

# Firebase backend
FIREBASE_PROJECT_ID=atul-molders-rubber-casting
FIREBASE_ADMIN_CREDENTIALS_PATH=
This is a template only; actual secret values must be configured locally.

Required repository hygiene:
.env
.env.*
!.env.example
Also exclude Firebase Admin service-account files, private keys, certificates, local databases, and other secret-bearing artifacts. Preserve the Firebase client JSON/plist files required for builds, but review their handling and repository exposure deliberately.

Additional rules:
- .env.example contains variable names and safe placeholders only.
- Do not commit .env, .env.local, Admin private keys, or API secrets.
- Do not log secret values.
- Do not expose backend-only secrets through Flutter build-time variables.
- Check Git tracking and staged files before every commit.
- If a secret was exposed or committed, rotate it; deleting the latest copy does not erase Git history.
- Avoid maintaining multiple competing sources of truth for the same backend configuration.
7. Intended business capabilities
The following describes the agreed product direction. It is not a claim that these features are implemented.
Customer application
- Mobile OTP login and customer profile.
- English and Hindi language support.
- Guest browsing of the design catalogue.
- Gold, silver, and diamond jewellery categories.
- Design browsing, favourites, and custom design requests.
- Uploading inspiration/reference images.
- AI-assisted jewellery design generation with variations.
- Customer measurements and design selections.
- Quotations and order tracking.
- Gold and silver balance visibility.
- Advance receipts and transaction history.
- Customer-supplied gemstone tracking.
- Repair, warranty, and service history.
- Shop contact details and notifications.
Owner-only shop application
- Customer approval and account management.
- Catalogue and design-photo management.
- Custom design request management.
- Quotations and order management.
- Production status and traceability.
- Customer measurement profiles.
- Gold and silver material ledgers.
- Advance verification and receipts.
- Gemstone receipt and return tracking.
- Inventory and material reconciliation.
- Rhino CAD file workflow.
- Warranty and service records.
- Reports, analytics, audit history, security settings, and backup operations.
Manufacturing and financial rules agreed for future implementation
- The customer app does not take online payments in the agreed initial workflow.
- Customers provide gold, silver, or cash advance at the shop.
- The owner verifies and accepts the advance before the official order is placed.
- The official order date is the server-recorded date of qualifying advance verification; request, quotation, acceptance, receipt, and verification timestamps should remain distinct.
- The owner can configure the minimum advance requirement.
- Gold balances must use a fine-gold-equivalent ledger so that different purities are not treated as equal weights.
- Silver has a separate carry-forward ledger.
- Cash is tracked in currency, separately from material grams.
- Unused material must be either carried forward or returned, never both.
- Customer-supplied gemstones are tracked separately from metal; AD diamond stones are not deducted as customer-supplied gemstone weight.
- Quotations should preserve snapshots of rates, purity, weight, wastage, making charges, stones, taxes, discounts, advances, and final payable amount.
- Cancellation and refunds require owner approval and auditable reversal entries.
- Initial fulfilment is shop pickup only.
- Offline operation is limited; official orders and financial finalization must not be completed offline.
These rules require implementation, tests, and appropriate business/legal review before production.
8. AI design and Rhino CAD direction
The agreed future design workflow includes prompt-based jewellery generation, design variations, and customer selection of a design for a custom request.

The manufacturing goal is an editable Rhino .3dm CAD deliverable for the shop/designer—not merely a rendered image or an uneditable mesh. The intended workflow is for a designer to review and refine CAD on a laptop; a separate desktop application is not part of the initial plan.

Current status:
- AI generation is not implemented.
- Rhino CAD generation/export is not implemented.
- No claim of editable .3dm output should be made until a real file is generated and validated in Rhino.
9. Security, privacy, and operational requirements
The intended security baseline includes:
- Role-separated customer and owner access.
- Server-side authorization for every privileged operation.
- Strong secret management and credential rotation.
- RLS policies aligned with the application's actual identity model.
- Rate limiting and abuse protection for authentication endpoints.
- Audit records for sensitive actions.
- Replay protection for one-time verification tokens.
- Immutable or append-only financial/material transaction history.
- Secure device/session management and owner MFA/trusted-device controls.
- Backups and tested restoration procedures.
- Privacy Policy, Terms & Conditions, and explicit consent for account/order data processing.
- Data Safety disclosures for app distribution.
- No false claims about encryption, compliance, backups, or production readiness without implementation evidence.
10. Tests and validation
Latest reported validation:
Test item	Reported result	What it proves
tests/phase1/test_phase1_backend.py	7 passed	The reported Phase 1 backend tests pass in the reported run
MSG91 live verification	Not performed	Mock tests do not prove provider connectivity
Supabase live database connection	Not performed	Configuration groundwork does not prove cloud connectivity
Supabase hosted migrations/RLS	Not performed	Requires credentials, CLI or another migration runner, and live checks
Firebase initialization/FCM	Not performed	App registrations do not prove native setup or message delivery
Android/iOS end-to-end app tests	Pending	Mobile projects and device tests are not yet available in the reported baseline
Always rerun tests against the current working tree before release and record the exact command and output. Do not present an old test result as a fresh run.
11. Known blockers and next development milestones
Current blockers
1. Supabase credentials and database password must be configured locally.
2. Supabase CLI was unavailable in the latest report.
3. Supabase live database connectivity, hosted migrations, RLS identity mapping, and Storage policies remain unverified.
4. MSG91's current API host/header/Authkey format must be reconciled with the older widget skill before live verification.
5. A replacement MSG91 widget token must be used; any exposed token must be revoked.
6. Flutter customer and shop applications must be created or brought into the repository.
7. Firebase Android package IDs must be checked against the registered Firebase apps.
8. Correct Android Firebase configuration files must be placed in their respective app directories.
9. Customer iOS Firebase registration and APNs setup must be completed and verified.
10. Firebase Admin SDK and FCM delivery must be implemented and tested.
11. The final authentication architecture and identity mapping must be verified end to end.
Recommended sequence
1. Review and protect all existing credentials; rotate any exposed secrets.
2. Complete Supabase local configuration and verify a real database connection.
3. Review and apply hosted SQL migrations safely; verify RLS using real identities.
4. Resolve MSG91 documentation differences and complete a controlled live OTP test.
5. Establish the Flutter customer and private shop app foundations.
6. Configure Firebase Core and FCM independently for customer and shop Android apps.
7. Configure customer iOS Firebase and APNs.
8. Implement backend notification delivery and test on real devices.
9. Implement and test the agreed jewellery workflows incrementally.
10. Add AI design and editable Rhino CAD only after the core order/manufacturing data model is stable.
12. Repository documentation and implementation notes
The latest reported integration work mentions these related files:
- config.py
- otp_provider.py
- auth_customer.py
- phase1.py
- .env.example
- Supabase RLS migration
- docs/EXTERNAL_SERVICES_INTEGRATION.md
This list is based on the latest implementation report; verify exact paths and current contents in the repository. Do not assume the list is a complete repository tree.

The external-service status document should remain the detailed operational record for connection setup, configuration, test evidence, and outstanding blockers. Keep this README as the top-level project overview and development-status guide.
13. Definition of done for external integrations
A service is not complete merely because its project exists, a key is present, or an SDK dependency is installed.
Supabase is complete only when
- The backend connects using the intended project credentials.
- The selected hosted migration path runs successfully.
- Schema state is verified.
- RLS is tested with the actual customer and owner identities.
- Storage policies are tested if Storage is used.
- Secrets remain server-side and are not exposed in logs or Git.
MSG91 is complete only when
- The supported Flutter SDK flow is integrated.
- A real OTP can be requested and verified.
- The backend verifies the provider access token successfully.
- The verified mobile number is matched to the intended account.
- Rate limits, expiry, replay protection, and customer approval are tested.
- Failure and resend states work correctly.
Firebase is complete only when
- Customer and shop Android apps initialize using their own matching configuration files.
- The actual Android package IDs match the Firebase registrations.
- FCM device tokens are registered and refreshed safely.
- The backend can send a test notification.
- Foreground, background, and terminated-state behaviour is tested on devices.
- Customer iOS Firebase and APNs configuration is verified and push delivery is tested.
14. Project status statement
As of the snapshot date in this README, the project has a backend foundation, selected security/integration groundwork, Supabase project preparation, Firebase project registrations, and a backend-only MSG91 verifier with mock-based tests.

The three external services are not fully connected or production-ready. The Flutter customer and shop applications, live Supabase verification, live MSG91 OTP flow, Firebase native/FCM integration, and AI/Rhino capabilities remain pending or unverified.
