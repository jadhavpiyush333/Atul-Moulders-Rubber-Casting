# Security, Privacy & Compliance Plan — Atul Molders and Rubber Casting

**Document Status:** Phase 0 Baseline  
**Release Rule:** Phase 8 security tests and backup restoration tests are release-blocking.

---

## 1. Threat Model & Control Architecture

| Threat Vector | Mitigation & Architectural Control | Verification Test |
|---|---|---|
| **Broken Object Level Auth / IDOR** (Customer A views Customer B's orders, gold balance, gemstones, or invoices) | PostgreSQL RLS (`USING (customer_id = auth.uid())`) on every customer table + private storage RLS folder checks + signed URLs capped at 5 minutes. | Automated cross-tenant API & SQL test suite with 2 customer JWTs. |
| **Privilege Escalation** (Customer JWT calls Shop App endpoint) | Separate app targets (`customer_app` contains zero admin endpoints/UI); Edge Functions validate `owners` table membership + `aal2` MFA + `X-App-Client = com.atulmolders.shop` + active `trusted_device_id`. | Automated test attempting every `/v1/shop/*` route with Customer JWT -> must return `403`. |
| **Public Owner Signup Abuse** | No owner signup flow exists. `owners` table writes blocked for all API roles; provisioning requires direct CLI/database admin step. | Attempt Auth signup + privilege claim injection -> blocked. |
| **OTP Brute Force / SMS Pumping** | Per-phone cooldown (60s), hourly cap (e.g., 5 OTPs/hr), per-IP rate limit via Edge rate limiter, short OTP TTL (5 min), lock after 5 wrong guesses. | Automated rate-limit & expired-OTP tests. |
| **Owner Credential Compromise** | Mandatory TOTP MFA (`aal2`), trusted-device key binding, login event audit log (`owner_login_events`), device revocation UI, local biometric/PIN gate. | Attempt `/v1/shop/*` with `aal1` JWT or unverified device -> `403`. |
| **Ledger Tampering & Race Conditions** (Double spend, negative balance, dual return + carry-forward) | `BEFORE UPDATE OR DELETE` immutability triggers; `SELECT ... FOR UPDATE` locks on `customer_metal_accounts`; `CHECK` constraints (`>= 0`, `carried_forward + returned <= recovered_unused`); mandatory `Idempotency-Key`. | Concurrent parallel integration tests firing duplicate/competing RPCs. |
| **Client-Side Price/Weight Forgery** | All fine-gold math, GST, quotation snapshots, and min-advance checks execute strictly inside PostgreSQL / Edge Functions; client totals ignored/rejected. | Fuzz payload test sending tampered totals -> ignored/rejected. |
| **Malicious File Uploads** | Magic-byte MIME verification (PNG/JPEG/WebP for images; `.3dm` openNURBS validation via `rhino3dm`), 10 MB image cap / 100 MB CAD cap, EXIF stripping on customer uploads, non-executable storage headers (`Content-Disposition: attachment` for CAD/PDF). | Upload disguised executable / oversized file -> rejected `415`/`413`. |
| **Notification Data Leakage** | FCM push payloads omit names, weights, INR amounts, and item details; only generic order/status deep-links appear on lockscreens. | Inspect FCM JSON payload builder in unit/integration tests. |
| **QR Code Information Exposure** | QR encodes only opaque random token (`AM-QR-...`); resolution requires authenticated Owner `aal2` session. | Unauthenticated / Customer scan attempt -> `403`. |
| **AI Key Exposure & Prompt/Data Abuse** | AI keys stay in `services/ai_service` env vars; daily per-customer quotas + monthly budget cap; explicit `AI_PROCESSING_CONSENT` gate; non-training provider configuration. | Static binary scan of Flutter APKs/IPAs for zero secret keys. |

---

## 2. Transport, Storage & Secrets Security

- **In Transit:** Strict HTTPS/TLS 1.2+ enforced across Supabase, Edge Functions, and internal services; HSTS enabled; no cleartext HTTP endpoints permitted in staging/prod Android `network_security_config.xml` or iOS ATS.
- **At Rest:** PostgreSQL disk encryption & Supabase encrypted object storage; Shop App offline SQLite cache encrypted at rest (`SQLCipher`); tokens stored in Keychain (iOS) / EncryptedSharedPreferences (Android).
- **Secrets Hygiene:** `.env*` files gitignored; CI/CD injects environment-specific secrets (`dev`, `staging`, `prod`); separate Android signing keystores for `customer_app` and `shop_app`.
- **Dependency & Static Hygiene:** Automated `flutter analyze`, `dart pub audit` / dependency checks, Python `pip-audit`, and secret scanning before release.

---

## 3. Privacy & DPDP Act Readiness (India)

Under India's Digital Personal Data Protection (DPDP) framework and store policies:

1. **Clear Separation of Notices vs. Consent:**
   - Viewing/acknowledging the Privacy Policy (`PRIVACY_POLICY_ACK`) and Terms (`TERMS_ACCEPTANCE`) are stored distinctly from `CORE_PROCESSING_CONSENT` (affirmative consent for account/order management).
   - Declining `CORE_PROCESSING_CONSENT` blocks account creation while leaving Guest Catalogue Browsing operational.
   - `MARKETING_CONSENT` and `AI_PROCESSING_CONSENT` are strictly optional and unbundled.
2. **Bilingual Accessibility:** All privacy notices, consent screens, withdrawal controls, and grievance officer details are published in both **English** and **Hindi** (`policy_versions`).
3. **Data Principal Rights Workflows (`privacy_requests`):**
   - **Access & Correction:** Customers can view all stored profile, measurement, consent, and ledger history and update profile fields (with audited verification resets on measurements).
   - **Consent Withdrawal:** One-tap withdrawal for optional consents (`MARKETING_CONSENT`, `AI_PROCESSING_CONSENT`); withdrawing core processing initiates account closure review.
   - **Account Deletion vs. Statutory Retention:** Account deletion (`ACCOUNT_DELETION`) disables login, removes FCM tokens, purges AI/reference images no longer linked to active disputes, and anonymizes non-statutory profile PII (`customers.status = 'ANONYMIZED_DELETED'`), while **retaining immutable financial ledgers, tax invoices, and audit trails** under statutory Indian accounting/tax retention mandates—disclosed clearly in the Privacy Policy.
4. **Grievance Redressal & Legal Review:** Privacy Policy includes a named Grievance Officer contact and escalation email/shop address. **Business must obtain formal legal counsel review of final EN/HI policy texts prior to public launch.**

---

## 4. App Store & Play Store Compliance Alignment

- **Google Play Data Safety & Apple App Privacy:** Every collected field (Mobile number, Shop Name/Address, Optional Email/Photo, Measurements, Reference Images, FCM Device Token, Crash Logs) maps 1:1 to a documented table and retention purpose; zero third-party ad SDKs or behavioral tracking SDKs will be bundled.
- **In-App Account Deletion:** Accessible directly in Customer App (`Profile -> Privacy & Data -> Delete Account`), plus a public privacy-request web URL for Play/App Store compliance.
- **Shop App Distribution:** Distributed **privately** (e.g., signed private APK / managed enterprise or internal distribution) — **never** listed on public Google Play or App Store.

---

## 5. Backup, Retention & Disaster Recovery Plan

- **Database:** Daily encrypted automated backups + continuous WAL/PITR archiving (retained per legal/operational policy, e.g., 30 days PITR + 7-year archived financial snapshots).
- **Private Storage:** Scheduled replication/backup of `cad-files`, `invoices-receipts`, `gemstone-custody-media`, and `customer-references`.
- **Mandatory Restoration Verification:**
  - Run automated restore script into an isolated verification Postgres instance on a scheduled cadence (and before every major production migration).
  - Run SQL invariant suite (`available_fine_g >= 0`, `ledger_sum == account_summary`, `quotation_revisions` checksums, row counts) and log result in `backup_verification_logs`.
  - Any backup without a passing restore test displays `UNVERIFIED` in the Shop App Settings dashboard.
