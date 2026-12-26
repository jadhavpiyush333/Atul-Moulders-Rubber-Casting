# Project Overview — Atul Molders and Rubber Casting

**Document Status:** Phase 0 — Architecture & Requirements Baseline (Pending Owner Review)  
**Target Ecosystem:** Connected Customer Application (Android & iOS) + Private Shop Application (Android Only) + Secured Backend, AI & CAD Services  
**Languages:** English (`en`) and Hindi (`hi`)

---

## 1. Business Summary & Non-Negotiable Principles

**Atul Molders and Rubber Casting** operates a specialized custom jewellery, moulding, and rubber-casting business with physical counter transactions, metal-carry-forward accounting, customer-owned gemstone custody, and Rhino 3D CAD manufacturing.

This ecosystem is **not** a generic e-commerce storefront. Every workflow enforces physical-shop accountability:

1. **Dual-App Strict Separation:**
   - **Customer Application** (`com.atulmolders.customer`): Publicly distributed on Google Play Store and Apple App Store. Supports Guest browsing and OTP-authenticated customer features (own data only). Contains zero administrative UI or owner endpoints.
   - **Shop Application** (`com.atulmolders.shop`): Private Android-only application exclusively for the business owner. Never publicly listed. Acts as the complete administrative, ledger, workshop, CAD, and customer-app management console.
2. **Physical Counter Settlements Only:** No online payment gateway, no courier delivery. Fulfilment is **shop pickup only**, and customer addresses capture the customer's **jewellery/business shop address**.
3. **Request vs. Official Order Rule:** A customer order request or accepted quotation does **not** create an official order. An official order exists only when the owner verifies physical advance (gold, silver, and/or cash), records any customer gemstones, the backend validates minimum advance rules, and the server records `official_order_at`.
4. **Immutable Financial & Audit History:** Historical quotations, ledger entries, gemstone custody events, orders, and audit records are append-only/immutable. Corrections require audited reversals or new revisions.
5. **Separated Metal & Monetary Ledgers:**
   - **Gold Ledger:** Fine-gold-equivalent carry-forward ledger (never merged with silver or rupees).
   - **Silver Ledger:** Independent carry-forward ledger (never merged with gold).
   - **Cash Ledger:** Separate INR monetary ledger.
   - **Customer Gemstones:** Customer-owned custody ledger; **AD (American Diamond) stone weight is never deducted** in the gemstone deduction calculator. No certificate or gemstone quality-grading document management.
6. **AI Concepts vs. Genuine Rhino `.3dm` CAD:** AI Design Studio generates labelled conceptual inspirations only (`AI CONCEPT — NOT MANUFACTURING CAD`). Manufacturing CAD uses genuine editable `.3dm` files (NURBS/SubD/B-rep across 7 standardized layers) edited by the external designer in Rhino 3D on a laptop. Mesh-only `.3dm` files are rejected as editable CAD.

---

## 2. Confirmed Business Decisions Matrix

| Domain | Confirmed Final Decision |
|---|---|
| Business Name | Atul Molders and Rubber Casting |
| Customer App Platforms | Android & iOS (Public Play Store / App Store) |
| Shop App Platform | Android only (Private distribution, owner-only) |
| Authentication | Customer: Mobile OTP; Owner: Private credentials + MFA + Trusted Device (no public registration) |
| Languages | English (`en`) and Hindi (`hi`) across UI, notifications, and legal notices |
| Payment Method | Physical payment at shop only (no online payment gateway) |
| Fulfilment | Shop pickup only (no delivery/courier flows) |
| Customer Address Meaning | Customer's jewellery/business shop address |
| Minimum Advance | Owner-configurable minimum advance per order (backend-validated, owner override with reason) |
| Gold Ledger | Fine-gold-equivalent carry-forward ledger |
| Silver Ledger | Separate carry-forward ledger |
| Cancellations & Refunds | Owner approval required; audited reversal transactions only |
| CAD Tooling | Rhino 3D on external designer's laptop; primary format = editable `.3dm` |
| Customer Gemstones | Separately tracked customer-owned custody; **AD diamond weight NOT deducted**; no certificate/quality docs |

---

## 3. Proposed Repository & Project Structure

A modular monorepo keeps strict isolation between customer and owner targets while sharing immutable value objects, localization strings, and brand UI tokens safely.

```text
Atul Moulders/
├── assets/
│   └── brand/
│       ├── atul_molders_primary.png        # Official owner-approved champagne-gold primary logo (UNMODIFIED artwork)
│       └── derivatives/                    # Proportion-preserving resized assets (splash, headers, login, promos, PDFs, icons)
│
├── apps/
│   ├── customer_app/                       # Public Flutter app (Android & iOS) — ZERO admin screens/logic
│   │   ├── android/
│   │   ├── ios/
│   │   ├── lib/
│   │   │   ├── app/                        # GoRouter, DI, theme, l10n bootstrap
│   │   │   └── features/
│   │   │       ├── auth_consent/           # OTP login, shop-address onboarding, granular DPDP consent
│   │   │       ├── home_catalogue/         # Guest-safe homepage, categories, search, compare, favourites
│   │   │       ├── ai_studio/              # Prompt/reference concept generation (clearly labelled AI concept)
│   │   │       ├── custom_requests/        # Custom design requests & measurements
│   │   │       ├── orders_quotations/      # Order requests, quotation revisions, acceptance, 21-stage tracker
│   │   │       ├── ledgers_view/           # Read-only Gold, Silver, Cash, Gemstone & Invoice statements
│   │   │       ├── repairs_warranty/       # Customer repair/alteration requests & warranty views
│   │   │       └── profile_privacy/        # Profile, mobile change, notifications, privacy requests, deletion
│   │   └── test/
│   │
│   └── shop_app/                           # Private Android-only Owner Flutter app
│       ├── android/                        # Restricted package ID, private release signing
│       ├── lib/
│       │   ├── app/                        # Owner MFA gate, trusted-device check, offline outbox banner
│       │   └── features/
│       │       ├── dashboard/              # Real-data operational queues & summary metrics
│       │       ├── orders/                 # Request review, official order confirmation, QR scan, handover
│       │       ├── quotations/             # Snapshot-locked quotation & revision builder
│       │       ├── customers/              # Customer CRM, shop details, consent history, privacy requests
│       │       ├── catalogue_cms/          # Designs, images, banners, announcements, availability rules
│       │       ├── workshop/               # 21-stage production transitions, reconciliation, repairs/warranty
│       │       ├── cad_studio/             # CAD jobs, .3dm validation status, designer downloads/uploads, lock
│       │       ├── gold_ledger/            # Gold receipts, fine-gold math, allocations, carry-forward, returns
│       │       ├── silver_ledger/          # Independent silver receipts, allocations, carry-forward, returns
│       │       ├── gemstones/              # Customer gemstone custody, non-AD deduction calc, returns
│       │       ├── payments/               # Physical cash receipts, sequential receipt numbers, refunds
│       │       ├── inventory/              # Shop metal/casting supplies & stock tracking
│       │       ├── reports/                # Separated revenue vs metal liability vs estimated margin reports
│       │       ├── offline_outbox/         # Sync queue viewer & explicit conflict resolution (drafts only)
│       │       └── settings_security/      # Metal rates, min advance policy, GST config, policies, audit, backups
│       └── test/
│
├── packages/                               # Shared Dart packages (NO admin logic or secrets!)
│   ├── design_system/                      # Warm ivory/champagne-gold/charcoal theme, logo widgets, typography
│   ├── core_models/                        # Shared immutable DTOs, enums, decimal/weight formatters
│   ├── l10n/                               # English & Hindi ARB localization bundles
│   └── api_client/                         # Typed HTTP/Supabase client, idempotency key helper, app-identity header
│
├── database/
│   ├── migrations/                         # Ordered PostgreSQL DDL, constraints, triggers, RLS policies, RPCs
│   ├── seeds/                              # Reference lookup seeds (jewellery categories, initial policy templates)
│   └── tests/                              # pgTAP / SQL RLS isolation & ledger invariant tests
│
├── backend/
│   └── supabase/
│       ├── config.toml                     # Local/staging/prod project config
│       └── functions/                      # Deno/TS Edge Functions (order confirmation, ledger ops, QR, notifications)
│
├── services/
│   ├── ai_service/                         # Python FastAPI service: prompt/image validation, quotas, AI provider boundary
│   │   ├── app/
│   │   └── tests/
│   └── cad_service/                        # Python FastAPI service: rhino3dm .3dm builder, 7-layer & NURBS/Brep validator
│       ├── app/
│       └── tests/
│
├── tests/                                  # Cross-system integration, security (IDOR/RBAC), E2E & backup-restore tests
├── scripts/                                # Env checks, asset sizing, DB migration, backup verification scripts
└── docs/                                   # Phase 0–8 living architecture, security, legal & operational documentation
```

---

## 4. Workspace & Environment Assessment (Inspected Baseline)

An initial inspection of `D:\projects\Atul Moulders` and the host environment on `2026-12-18` established:

| Component | Current Status | Notes / Impact |
|---|---|---|
| Workspace (`D:\projects\Atul Moulders`) | Empty (no `.git`, no prior source) | Ready for clean initialization in Phase 1 |
| Python | **Installed** (`3.14.6`) | `fastapi`, `uvicorn`, `pydantic`, `SQLAlchemy`, `alembic`, `pytest`, `pillow`, `cryptography`, `openai`, `twilio` present. Note: direct `pip.exe` is blocked by Windows App Control; `python -m pip` executes normally. |
| Node.js / npm | **Installed** (`v24.13.0` / `npm 11.17.0`) | Usable for tooling and Supabase Edge Function/CLI helpers |
| Git / GitHub CLI | **Installed** (`git 2.55.0`, `gh` in PATH) | Ready for repo setup & CI |
| Flutter / Dart SDK | **Not Found on PATH** | Blocking prerequisite before Phase 1 mobile target builds |
| Android SDK / `adb` / JDK | **Not Found / `java.exe` hung** | `ANDROID_HOME` & `ANDROID_SDK_ROOT` unset; Oracle `javapath\java.exe` stalled. Needs clean JDK 17 + Android Studio/SDK setup before Phase 1. |
| Xcode / macOS Build Host | **Not Available locally (Windows host)** | Required for Customer iOS builds/signing (use Mac or CI macOS runner) |
| Supabase CLI & Docker | **Not Found on PATH** | Required for local Postgres/Supabase/RLS testing & migrations |
| `rhino3dm` Python package | **Not Installed** | Required in `services/cad_service` before Phase 5 (verify Python 3.14 wheel availability early!) |
| Brand Logo Asset (`atul_molders_primary.png`) | **Approved & Stored** | Owner-approved champagne-gold primary logo (`1006×1024` RGB) stored at `assets/brand/atul_molders_primary.png` with AM monogram and Hindi lettering preserved unchanged. |

---

## 5. Brand & Visual Identity Rules

- **Official Primary Logo:** `assets/brand/atul_molders_primary.png` is the **sole approved primary brand logo** for Atul Molders and Rubber Casting. It features the champagne-gold cursive **AM** monogram inside an open circular frame, the Hindi lettering **"अतुल मोल्डर्स — ॲन्ड कास्टींग"**, warm ivory/cream and champagne-gold accents, and dark-charcoal corner framing.
- **Strict Artwork Preservation Rules:**
  1. Use this latest champagne-gold logo (`assets/brand/atul_molders_primary.png`) as the primary brand identity in both the **Customer App** (Android & iOS) and the **Private Owner Shop App** (Android only).
  2. Preserve the exact AM monogram and Hindi lettering without recreating text with AI or substituting generated lettering.
  3. Never stretch, distort, or crop the primary logo artwork.
  4. Generate proportion-preserving sized derivatives (`assets/brand/derivatives/`) only as needed for splash screens, headers, login screens, promotional graphics, quotations, invoices, and app icons.
  5. Maintain high contrast and clear mobile readability across all screen sizes.
- **Colour Palette (Brand-Aligned):**
  - Primary Canvas: Warm Ivory (`#FAF7F2`) and Soft Cream (`#F3ECE1`)
  - Accent / Highlight: Champagne Gold (`#B8965A` / `#C8A96E` for borders, subtle icons, badges — never low-contrast gold body text on ivory!)
  - Primary Ink / Typography: Dark Charcoal (`#23201D`) and Warm Slate (`#5C564F`)
  - Semantic Status (Restrained): Deep Emerald (`#2E6F4E` verified/completed), Warm Amber (`#B36B00` pending verification), Crimson (`#9E2A2B` shortfall/blocked)
- **UX Philosophy:**
  - **Customer App:** Editorial, spacious, image-led jewellery showcase with clear badges separating *Estimated Weight* vs *Official Quotation* and *AI Concept* vs *Approved CAD*.
  - **Shop App:** High-clarity, task-oriented operational workbench optimized for counter verification speed, zero accidental commits, and explicit dual-confirmation dialogs on irreversible ledger/order actions.

---

## 6. Third-Party Services & Configuration Matrix

Every external dependency sits behind an explicit server-side interface and starts in a **Pending Configuration** state until real credentials are provisioned.

| Capability | Recommended Service | Where Used | Environment Variables / Config Needed | Status |
|---|---|---|---|---|
| Auth, Postgres DB, RLS, Storage, Edge Functions | **Supabase** (existing hosted project) | Core Backend | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL` | Credentials and live verification pending |
| Customer OTP | **MSG91 mobile widget SDK + backend access-token verification** | Customer Login | `MSG91_AUTHKEY` (backend), `MSG91_WIDGET_ID`, `MSG91_TOKEN_AUTH` (mobile build) | Backend verifier implemented; Flutter app and live credentials pending |
| Push Notifications | **Firebase Cloud Messaging (FCM)** | Both Apps | `FIREBASE_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_JSON`, Android `google-services.json`, iOS `GoogleService-Info.plist` | Pending Setup |
| AI Concept Generation | **Google Gemini / Imagen** or **OpenAI Image API** | `services/ai_service` | `AI_PROVIDER`, `AI_API_KEY`, `AI_MONTHLY_BUDGET_LIMIT`, `AI_PER_CUSTOMER_DAILY_QUOTA` | Pending Setup |
| CAD Processing | **Python `rhino3dm`** (+ optional **Rhino.Compute** later) | `services/cad_service` | `CAD_SERVICE_INTERNAL_TOKEN`, `RHINO_COMPUTE_URL` (optional) | Pending `rhino3dm` Check |
| Error & Crash Monitoring | **Sentry** (PII-scrubbed config) | Flutter Apps + Backend Services | `SENTRY_DSN_CUSTOMER`, `SENTRY_DSN_SHOP`, `SENTRY_DSN_BACKEND` | Pending Setup |
| Automated Offsite Backups | **Supabase PITR / pg_dump + Encrypted S3/R2 Bucket** | Disaster Recovery | `BACKUP_STORAGE_BUCKET`, `BACKUP_ENCRYPTION_KEY`, `BACKUP_RETENTION_DAYS` | Pending Setup |
| App Signing & Distribution | **Google Play Console**, **Apple Developer Program**, Private Android Keystore | Release Pipeline | Customer Play keystore, Apple Distribution Cert/Provisioning Profile, Separate Shop Private Keystore | Pending Setup |

> [!NOTE]
> DLT registration is not part of the login-only MSG91 widget access-token verification flow.

---

## 7. Major Technical Risks & Open Owner Decisions (Summary)

Full risk register and sign-off items are tracked in [`docs/PHASE_CHECKLIST.md`](file:///d:/projects/Atul%20Moulders/docs/PHASE_CHECKLIST.md#L120-L210). Critical items requiring owner confirmation before Phase 4 (note: primary brand logo `assets/brand/atul_molders_primary.png` is approved and locked):

1. **Fine-Gold Equivalence Standard:** Confirm shop fineness basis for 24K (`1000‰` vs `999‰` vs `995‰`) and 22K (`916‰` vs `916.67‰`) and weight rounding scale (`0.001 g` / 3 decimals vs `0.0001 g` / 4 decimals).
2. **Minimum Advance Rule Policy:** Confirm default minimum advance rules (percentage of cash making/total vs required minimum metal weight vs owner-configured formula).
3. **Shop-Counter Payment Instruments:** Confirm whether "physical payment at the shop only" includes shop-counter UPI/bank-transfer/cheque verified in person by the owner, or strictly physical cash notes only.
4. **GST & Invoice Tax Rules:** Confirm HSN codes and GST split (e.g., 3% on metal/finished jewellery vs 5%/18% job-work rules) verified by the business's Chartered Accountant prior to Phase 4 coding.
5. **External Designer CAD Flow:** Confirm whether the Rhino 3D designer receives/uploads `.3dm` files via a dedicated link/portal or via the owner's Shop App, and confirm minimum Rhino version (Rhino 7 / Rhino 8).
