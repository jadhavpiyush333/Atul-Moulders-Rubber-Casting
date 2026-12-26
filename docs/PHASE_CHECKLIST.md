# Phase-Wise Implementation Checklist, Risks & Open Decisions

**Document Status:** Phase 0 Baseline (Active Tracking Document)  
**Rule:** Do not mark a phase complete until every acceptance criterion and automated test for that phase passes.

---

## 1. Master Phase-Wise Implementation Checklist

### Phase 0 — Requirements Validation & System Design (Current Phase)
- [x] Inspect workspace (`D:\projects\Atul Moulders`) and installed development toolchains
- [x] Propose modular monorepo structure (`docs/PROJECT_OVERVIEW.md`)
- [x] Design system architecture, offline outbox, storage buckets & notification flow (`docs/SYSTEM_ARCHITECTURE.md`)
- [x] Map Customer App & Shop App navigation routes and guards (`docs/NAVIGATION_MAPS.md`)
- [x] Design normalized PostgreSQL schema & Mermaid ER diagram (`docs/DATABASE_DESIGN.md`)
- [x] Define Guest / Customer / Owner permission matrix & RLS rules (`docs/ROLE_AND_PERMISSION_MATRIX.md`)
- [x] Specify 21-stage order lifecycle, official order rule, pickup, refunds & repairs (`docs/ORDER_WORKFLOW.md`)
- [x] Design Gold (fine-gold-equiv), Silver, Cash, Gemstone (non-AD deduction) & Quotation snapshot ledgers (`docs/LEDGER_DESIGN.md`)
- [x] Specify AI Design Studio vs native editable Rhino `.3dm` CAD workflow (`docs/AI_AND_CAD_WORKFLOW.md`)
- [x] Specify API contracts & idempotency rules (`docs/API_SPECIFICATION.md`)
- [x] Document Security, DPDP Privacy & Backup/DR plan (`docs/SECURITY_PLAN.md`)
- [x] Compile environment gaps, technical risks & owner sign-off items (`docs/PHASE_CHECKLIST.md`)
- [ ] **Owner Review & Sign-Off** on Phase 0 documentation & Open Business Decisions (Section 4 below)

### Phase 1 — Project Foundation & Backend
- [ ] Resolve local tooling prerequisites (Flutter/Dart SDK, JDK 17 + Android SDK, Supabase CLI/Docker, `rhino3dm`)
- [x] Store exact owner-approved champagne-gold primary logo at `assets/brand/atul_molders_primary.png` unchanged
- [ ] Generate proportion-preserving resized derivatives (`assets/brand/derivatives/`) for splash screens, headers, login screens, promotional graphics, PDFs, and app icons (without cropping/distortion)
- [x] Initialize Git repository, `.gitignore`, env separation (`.env.example`, `.env.staging.example`, `.env.production.example`)
- [ ] Scaffold Flutter workspaces: `apps/customer_app` (Android + iOS), `apps/shop_app` (Android only), `packages/design_system`, `packages/core_models`, `packages/l10n`, `packages/api_client` *(Blocked locally: Flutter/Dart SDK & Android SDK not installed)*
- [x] Create ordered SQL migrations in `database/migrations/` (`0001_phase1_core_schema.sql`, `0002_phase1_rls_and_storage.sql`) & runnable Alembic migrations (`backend/api/alembic/versions/20261218_0001_phase1_core.py`)
- [x] Define & enforce PostgreSQL RLS policies (`0002_phase1_rls_and_storage.sql`) + backend API role/ownership/app-client isolation guards *(Live PostgreSQL RLS execution pending Supabase/Postgres host)*
- [x] Implement Owner Auth (`scripts/provision_owner.py`, Argon2id password, RFC 6238 TOTP MFA `aal2`, trusted device registration & revocation, login event monitoring, brute-force lockout; zero public owner signup)
- [x] Implement Customer OTP Auth (HMAC-SHA256 OTP, expiry, cooldown & hourly rate limits, pluggable SMS boundary)
- [x] Implement Granular DPDP Consent & Policy Versioning (`PRIVACY_POLICY_ACK`, `TERMS_ACCEPTANCE`, `CORE_PROCESSING_CONSENT`, optional `MARKETING_CONSENT`, blocking activation when core consent rejected, consent withdrawal)
- [x] Configure private Storage boundaries (`StorageObject` ownership, magic-byte MIME validation, 10 MB limit, path-traversal protection)
- [x] **Backend Acceptance Gate:** Alembic migrations, `uvicorn` startup, owner MFA, customer OTP, role/record isolation, consent enforcement, audit logging & secret safety tests pass 100% (`4/4` `pytest` suites passed)

### Phase 2 — Customer Application
- [ ] Implement EN & HI localization (`l10n`) & brand-themed design system (warm ivory, champagne gold, dark charcoal, `assets/brand/atul_molders_primary.png` with exact AM monogram and Hindi lettering)
- [ ] Guest browsing: Home banners, featured designs, categories, search/filters, design details (estimated weight range only, no invented prices), announcements, shop info
- [ ] Customer registration: Shop address collection (`shop_name`, `shop_address`, city/state/PIN/India) + OTP linkage
- [ ] Granular DPDP Consent flows (`PRIVACY_POLICY_ACK`, `TERMS_ACCEPTANCE`, `CORE_PROCESSING_CONSENT`, optional `MARKETING_CONSENT`), consent withdrawal, data export & account deletion requests
- [ ] Customer measurements (multiple profiles, clear units, shop-verification indicator)
- [ ] Favourites, recently viewed, design comparison & design enquiries
- [ ] Custom design requests (reference image upload with validation, metal/purity/gemstone selection)
- [ ] Customer Orders & Quotations view (request list, quotation revision viewer, accept exact revision / request change, 21-stage read-only progress)
- [ ] Customer read-only Gold, Silver, Cash, Gemstone custody & Invoice views
- [ ] **Acceptance Gate:** Guest, OTP, consent separation, customer isolation & real-backend integration tests pass

### Phase 3 — Shop Application & Owner Administration
- [ ] Owner MFA & trusted-device lock + responsive Shop Control Centre shell
- [ ] Real-data Dashboard queues (requests, pending quotes, pending physical advance verification, gemstone reconciliation, ready for pickup)
- [ ] Customer CRM (search, 360° balances, custody, consent history, privacy requests, soft anonymization)
- [ ] Catalogue CMS (designs, multi-image upload, publication states `Draft -> Published / Coming Soon / Temp Unavailable / Archived`, banners, categories, announcements)
- [ ] Metal Rate Manager (24K/22K/18K/Silver, units, effective timestamp, immutable rate audit log)
- [ ] Enquiry & Quotation Revision Builder (snapshot capture, publish, rejection reasons)
- [ ] App Settings (policy EN/HI versioning, customer stage labels, audit log viewer)
- [ ] **Acceptance Gate:** Owner manages all customer app CMS/rates/quotes; customer access to shop APIs returns `403`

### Phase 4 — Order Management, Advances & Financial Ledgers
- [ ] Implement `advance_policies` & backend Minimum Advance Validator (shortfall blocking + audited override)
- [ ] Implement atomic `confirm_official_order` RPC (creates `orders`, sets server `official_order_at`, preserves 6 distinct timestamps)
- [ ] Implement Gold Ledger RPCs (fine-gold-equiv conversion, `FOR UPDATE` locks, 9 states, allocation != consumption, exclusive Carry-Forward vs Physical Return, audited reversals)
- [ ] Implement completely separate Silver Ledger RPCs & UI
- [ ] Implement Cash & Payment Ledger (counter verification only, sequential receipt numbers, no screenshot confirmation)
- [ ] Implement Customer-Owned Gemstone Custody Ledger + Non-AD Diamond Deduction Calculator (`AD_DIAMOND` never deducted)
- [ ] Implement immutable Quotation Snapshots & PDF Quotation/Invoice generation with `assets/brand/atul_molders_primary.png`
- [ ] **Acceptance Gate:** Concurrent race-condition tests, fine-gold precision tests, AD diamond exclusion tests, and snapshot immutability tests pass

### Phase 5 — AI Design Studio & Rhino CAD Workflow
- [ ] Deploy `services/ai_service` (FastAPI, server-side API keys, file/prompt validation, daily quotas, cost logging, `AI CONCEPT` badge)
- [ ] Build Customer AI Studio (2–4 variants, follow-up instructions, compare, save, submit to custom request) with `AI_PROCESSING_CONSENT`
- [ ] Deploy `services/cad_service` (FastAPI + `rhino3dm`, algorithmic seed `.3dm` builder with 7 layers + UserText metadata, `MANUAL_CAD_REQUIRED` fallback)
- [ ] Implement `.3dm` automated validator (`File3dm.Read`, units, bounds, 7 layers, metadata, **hard rejection of mesh-only `.3dm` as editable CAD**)
- [ ] Build Shop App CAD Studio (create CAD job, download seed/refs for Rhino laptop, upload designer revision, view validation report, owner lock, customer revision approval)
- [ ] **Acceptance Gate:** Real `.3dm` NURBS vs mesh-only test fixtures validated; AI cannot touch rates/ledgers

### Phase 6 — Workshop, Manufacturing & Service Management
- [ ] Implement 21-stage Production Board + audited conditional skipping (`CAD`, `STONE_SETTING`)
- [ ] Implement QR code generation (opaque token) & owner-only QR scanner resolution
- [ ] Implement Final Weight & Material Reconciliation (actual weights, wastage, unused carry-forward/return, gemstone return)
- [ ] Implement Final Settlement & Shop-Pickup Handover (`handover_customer_ack_at`, `COMPLETED`)
- [ ] Implement Cancellation & Refund Request Workflow (mandatory owner approval + audited reversals)
- [ ] Implement Repairs, Alterations & Warranties across Shop App and Customer App
- [ ] **Acceptance Gate:** End-to-end Request -> Official Order -> Workshop -> Reconciliation -> Pickup & Refund E2E tests pass

### Phase 7 — Reports, Analytics, Notifications & Offline Support
- [ ] Build Owner Reports (orders, separated revenue vs gold/silver liability, advances, workload, repairs, explicitly labelled estimated profitability)
- [ ] Implement FCM Push + Bilingual In-App Notifications (verified zero PII/financial leakage in lockscreen payloads)
- [ ] Build Shop App Encrypted Offline Cache & Draft Outbox (strict block on offline finalization of rates/payments/ledgers/orders/refunds; explicit conflict UI)
- [ ] Implement automated DB + Storage backups & verified automated restore drill script
- [ ] **Acceptance Gate:** Offline conflict/block tests, notification privacy tests, and live backup restoration test pass

### Phase 8 — Security, Compliance, QA & Release
- [ ] Full security penetration test suite (IDOR, privilege escalation, OTP abuse, upload abuse, SQLi, ledger concurrency, binary secret scan)
- [ ] Complete EN & HI DPDP legal texts (after owner's legal counsel review), grievance workflow & deletion drill
- [ ] Prepare Google Play Data Safety & Apple App Privacy disclosures matching audited SDK/data inventory
- [ ] Validate Android & iOS Customer release builds + Private Android Shop release build + Production migrations + Rollback plan + Owner User Guide
- [ ] **Acceptance Gate:** Zero unresolved high/critical findings; verified backup restore; release sign-off

---

## 2. Environment & Tooling Gaps Identified During Phase 0 Inspection

1. **Flutter & Dart SDK Missing on Build Machine:** `flutter` and `dart` were not found on PATH. Must install Flutter stable SDK (3.x) before Phase 1.
2. **Android Toolchain & JDK Issue:** `ANDROID_HOME` / `ANDROID_SDK_ROOT` / `adb` not configured, and `C:\Program Files\Common Files\Oracle\Java\javapath\java.exe` stalled during inspection. Install clean JDK 17 (Temurin/Zulu or Android Studio bundled JBR) and Android SDK Command-Line Tools + Platform SDK 34/35.
3. **Windows Application Control (`pip.exe` Blocked):** Direct execution of `pip.exe` is blocked by local Windows policy, while `python -m pip` executes cleanly. All setup scripts and docs must invoke `python -m pip` (or a whitelisted virtual environment/Docker container).
4. **iOS Build Capability (Windows Host):** Building/signing `apps/customer_app` for iOS requires macOS + Xcode (either a Mac build machine or CI macOS runner such as Codemagic / GitHub Actions).
5. **Local Supabase & Docker:** `supabase` CLI and `docker` are not installed; needed in Phase 1 to run local Postgres, RLS tests, and Edge Functions cleanly without touching staging/prod.
6. **`rhino3dm` Python 3.14 Compatibility:** Python 3.14.6 is installed. Check prebuilt `rhino3dm` wheel availability on PyPI for Python 3.14 (otherwise run `services/cad_service` in Python 3.11/3.12 virtual environment or Docker container).

---

## 3. Technical Risks & Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| **Python 3.14 lacking binary wheel for `rhino3dm`** | High | Validate `rhino3dm` installation early in Phase 1; pin `services/cad_service` to Python 3.12 container/venv if 3.14 wheel is unavailable. |
| **MSG91 OTP Provider Credentials and Mobile SDK** | High | Configure the server Authkey locally, generate a fresh widget token, integrate the SDK only in real Flutter apps, and verify access tokens server-side. DLT registration is not required for this login-only widget flow. |
| **Gold/Silver Floating-Point Rounding Drift** | Critical | Enforce PostgreSQL `NUMERIC(14,4)` and Python `Decimal` / Dart integer-milligram or decimal representation everywhere—zero IEEE-754 `double` math in financial/weight calculations. |
| **Concurrent Counter Edits / Duplicate Submissions** | High | Require UUID `Idempotency-Key` on all writes + row-level `SELECT ... FOR UPDATE` locks in Postgres RPCs. |
| **AI Image Generation Cost Spikes / Abuse** | Medium | Enforce `AI_PROCESSING_CONSENT`, per-customer daily generation caps, prompt validation, and hard monthly provider budget caps. |
| **Automated `.3dm` Geometric Clearance Limitations** | Medium | `rhino3dm` (openNURBS) inspects geometry types, layers, metadata, and bounding clearances; flag heuristic limitations honestly and require human Rhino designer verification before `APPROVED_LOCKED`. |

---

## 4. Confirmed Decisions & Unresolved Items Before Phase 1 / Phase 4

### Confirmed & Locked
- **Official Primary Brand Logo:** `assets/brand/atul_molders_primary.png` (latest owner-approved champagne-gold AM monogram & Hindi lettering logo on warm ivory and dark-charcoal accent styling) is the sole approved primary logo across both Customer (Android & iOS) and Shop (Android only) applications.

### Unresolved Decisions Requiring Owner Clarification
Please review and confirm the following remaining items before Phase 1 / Phase 4 implementation:

1. **Fine-Gold-Equivalent Purity & Precision Standard (Needed before Phase 4):**
   - What fineness basis does the shop use for **24K** (`1000‰`, `999‰`, or `995‰`) and **22K** (`916‰` vs `916.67‰`)?
   - Should final customer balances round to **3 decimal places (`0.001 g` / 1 mg)** or **4 decimal places (`0.0001 g`)**?
2. **Minimum Advance Policy Defaults (Needed before Phase 4):**
   - What default rule should apply when confirming an official order (e.g., minimum `%` of estimated metal weight + minimum `%` of making charges, OR minimum fixed cash/value threshold)?
3. **Shop-Counter Payment Methods (Needed before Phase 4):**
   - When the customer pays physically at the shop, should the Cash Ledger record strictly cash notes (`CASH`), or also counter-verified UPI / NEFT / RTGS / Cheque verified in person by the owner?
4. **GST & Tax Configuration (Needed before Phase 4 & Production):**
   - Confirm exact HSN/SAC and GST split (e.g., 3% on gold/jewellery vs 5%/18% job-work making charges) with your Chartered Accountant.
5. **External Rhino Designer File Exchange (Needed before Phase 5):**
   - Should the owner download/upload `.3dm` files on the Shop App (and transfer to the designer's laptop), or should the Shop App issue time-limited scoped designer links for direct browser upload/download by the designer?
6. **Preferred Third-Party Providers (Needed before Phase 1):**
   - Confirm SMS OTP provider (**MSG91** vs **Twilio**) and AI concept generation provider (**Google Gemini / Imagen** vs **OpenAI**).
