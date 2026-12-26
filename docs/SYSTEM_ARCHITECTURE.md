# System Architecture — Atul Molders and Rubber Casting

**Document Status:** Phase 0 Baseline  
**Scope:** End-to-End Application, Backend, AI, CAD, Storage, Notification & Offline Architecture

---

## 1. Architectural Overview & Trust Boundaries

The system follows a **zero-trust client** architecture: neither the public Customer App nor the private Shop App is ever trusted to perform financial calculations, enforce access rules alone, or mutate historical ledger rows. All business invariants execute inside transactional PostgreSQL functions (`SECURITY DEFINER`) and authenticated Supabase Edge Functions.

```mermaid
flowchart TB
    subgraph Clients["Client Applications (Untrusted Edge)"]
        CA["Customer App (Flutter)\nAndroid & iOS — Public\nX-App-Client: customer_app"]
        SA["Shop App (Flutter)\nAndroid Only — Private Owner\nX-App-Client: shop_app"]
        RD["Rhino 3D Designer Laptop\n(External Rhino 7/8 Workstation)"]
    end

    subgraph SecurityEdge["API & Auth Boundary (TLS 1.3)"]
        AUTH["Supabase Auth\nCustomer: Mobile OTP\nOwner: Credentials + TOTP MFA + Device Binding"]
        EF["Supabase Edge Functions (Deno/TS)\nApp-Identity Check, Rate Limit, Input Validation,\nOrder/Ledger Orchestration, QR Signing, FCM Dispatch"]
        PGREST["Supabase PostgREST\nStrict RLS Policies (Read-Focused / Guarded Writes)"]
    end

    subgraph ComputeServices["Specialized Python Microservices (Private Network)"]
        AI["AI Design Service (FastAPI)\nPrompt Filter, Quota Ledger, Third-Party AI API Keys"]
        CAD["CAD Processing Service (FastAPI + rhino3dm)\nSeed .3dm Builder, 7-Layer & NURBS/Brep Validator"]
    end

    subgraph DataLayer["Data & Persistence Tier"]
        PG[("PostgreSQL Primary DB\nAppend-Only Ledgers, Immutable Snapshots,\nRow-Level Security, Triggers, Audit Logs")]
        ST[("Supabase Private Storage\nSigned Short-Lived URLs Only")]
        FCM["Firebase Cloud Messaging\nPrivacy-Safe Push Payloads"]
        EXT_AI["Configured AI Provider\n(Pending API Key)"]
        EXT_OTP["MSG91 Mobile OTP Widget\n(Server Access-Token Verification)"]
    end

    CA -->|"JWT + X-App-Client"| AUTH
    CA -->|"JWT + X-App-Client"| EF
    CA -->|"JWT (Customer RLS)"| PGREST

    SA -->|"JWT + MFA (aal2) + Device Token + X-App-Client"| AUTH
    SA -->|"JWT (Owner Role + aal2)"| EF
    SA -->|"JWT (Owner RLS)"| PGREST

    RD <-->|"Owner-Mediated File Exchange / Signed Upload Link"| SA

    AUTH -->|"SMS Hook"| EXT_OTP
    EF -->|"Transactional RPCs"| PG
    PGREST -->|"RLS Enforced"| PG
    EF -->|"Signed URLs"| ST
    EF -->|"Service Token"| AI
    EF -->|"Service Token"| CAD
    AI -->|"Server API Key"| EXT_AI
    CAD -->|"Read/Validate .3dm"| ST
    EF -->|"Async Push"| FCM
```

---

## 2. Client Application Architecture (Flutter)

Both `apps/customer_app` and `apps/shop_app` follow **Feature-First Clean Architecture**:

- **State Management:** `flutter_riverpod` (`AsyncNotifier` / `Notifier` with strict immutable state classes and server-authoritative refreshes; optimistic UI is forbidden for financial/ledger commits).
- **Navigation:** `go_router` with declarative route guards:
  - Customer App guards: `Guest` (catalogue, shop info, announcements) vs `Authenticated + Required Consent Granted` (orders, AI studio, measurements, ledgers).
  - Shop App guards: `Authenticated + Owner Role + MFA aal2 Verified + Trusted Device Active + App Lock (Biometric/PIN)`.
- **Security Storage:** `flutter_secure_storage` (EncryptedSharedPreferences / Keychain) for session tokens and trusted-device secrets; zero secrets hardcoded in binaries.
- **Localization (`en` & `hi`):** Compile-time checked `.arb` translation files with Devanagari typography scaling (`Noto Sans Devanagari` / `Noto Serif` pairing) and RTL-safe/overflow-tested layouts for longer Hindi labels.
- **App Identity Separation:**
  - Customer App sends `X-App-Client: com.atulmolders.customer` and build signature metadata.
  - Shop App sends `X-App-Client: com.atulmolders.shop` and trusted-device attestation token.
  - Edge Functions reject owner endpoints if called with `customer_app` headers or a customer JWT, even if a payload attempts privilege escalation.

---

## 3. Backend Tier Architecture

### 3.1 Why Supabase + Edge Functions + Dedicated Python Services

This split honours the recommended stack in Section 4:
1. **PostgreSQL + RLS:** Guarantees tenant isolation (customer A can never query customer B even if an API route forgets a filter) and ACID multi-step ledger transactions (`SERIALIZABLE` / row-locked `FOR UPDATE` RPCs).
2. **Supabase Edge Functions:** Handles complex orchestrations (minimum-advance calculation, official order placement, quotation snapshot creation, QR token minting/verification, FCM push sanitization, rate limiting, and service-to-service proxying).
3. **Python FastAPI `services/ai_service`:** Runs in an isolated container/service so AI SDKs, prompt-moderation logic, image post-processing (watermarks/tagging `"AI CONCEPT"`), and API keys stay completely outside client binaries and Deno limits.
4. **Python FastAPI `services/cad_service`:** Runs `rhino3dm` (CPython native C++ bindings around openNURBS) which cannot run natively inside Edge Functions. Performs deterministic `.3dm` inspection, 7-layer enforcement, and NURBS/B-rep/SubD vs Mesh-only classification.

### 3.2 Request Execution Pattern for Sensitive Mutations

Every sensitive mutation (advance receipt, official order placement, metal allocation, reconciliation, carry-forward, physical return, refund approval, rate update, CAD lock) executes as:

1. Client generates a UUID v4 `idempotency_key` before user taps confirm (persisted locally for safe retry).
2. Edge Function verifies: valid JWT -> `role = 'owner'` -> `aal = 'aal2'` (MFA) -> active `trusted_device_id` -> `X-App-Client = 'com.atulmolders.shop'`.
3. Edge Function validates schema via strict typed validator (rejects unknown fields, negative weights, client-supplied totals, or tampered timestamps).
4. Edge Function calls single PostgreSQL RPC (`BEGIN ... SELECT FOR UPDATE ... verify idempotency_keys ... perform calculations ... append immutable rows ... write audit_logs ... COMMIT`).
5. Edge Function queues sanitized FCM notification and returns server-computed authoritative balances/timestamps.

---

## 4. Storage Bucket Architecture (Private by Default)

All storage buckets enforce private access policies except intentionally published public catalogue images:

| Bucket ID | Visibility | Uploader | Reader | Notes |
|---|---|---|---|---|
| `brand-assets` | Public Read | Admin CLI / Owner | Public | Approved primary logo (`atul_molders_primary.png`) & sized derivatives |
| `catalogue-media` | Public Read (only for `PUBLISHED` / `COMING_SOON` / `TEMP_UNAVAILABLE` designs) | Owner only | Public / Customer | Draft/archived design media kept private until published |
| `customer-references` | **Private** | Authenticated Customer (own folder) / Owner | Owning Customer (signed URL 5 min) + Owner | Reference photos for custom requests & AI |
| `ai-concepts` | **Private** | `ai_service` (service role) | Owning Customer (signed URL) + Owner | Generated concept images |
| `cad-files` | **Private** | Owner (`shop_app`) + `cad_service` | Owner (+ scoped time-limited designer link if enabled) | `.3dm`, `.stl`, `.3mf`, preview PNGs |
| `gemstone-custody-media` | **Private** | Owner only | Owning Customer (signed URL) + Owner | Optional condition photos on receipt/return |
| `invoices-receipts` | **Private** | Backend PDF Generator | Owning Customer (signed URL) + Owner | Immutable generated PDF invoices & advance receipts |
| `policy-documents` | Public Read | Owner only | Public | Archived/current EN & HI legal notices |

---

## 5. Offline Support & Outbox Architecture (Shop App Only)

The Shop App operates in workshop/vault areas where connectivity can drop. Offline mode follows a **strict Read-Cache + Non-Final Draft Outbox** rule:

- **Local Encrypted Store (`SQLite + SQLCipher` / encrypted Drift):** Caches recently synced customers, active orders, published catalogue, CAD previews, and unsent workshop notes.
- **Permitted Offline Actions (Queued as `PENDING_SYNC`):**
  - Workshop production progress notes and checklist drafts
  - Draft customer measurements / inspection observations
  - Draft enquiry review comments
- **Explicitly Blocked While Offline (Disabled in UI + Rejected by Sync Engine if Forged):**
  - Publishing metal rates
  - Confirming physical cash/gold/silver receipts as verified
  - Finalising gold or silver adjustments, carry-forwards, or returns
  - Publishing quotations
  - Confirming official orders (`official_order_at` must come from online server)
  - Approving cancellations or refunds
  - Locking approved CAD revisions
- **Outbox Sync & Conflict Handling:**
  - Every queued record carries `(idempotency_key, entity_type, entity_id, expected_server_version, client_updated_at)`.
  - On reconnect, outbox replays sequentially; if `server_version > expected_server_version`, sync halts that item and surfaces a side-by-side **Conflict Resolution Prompt** to the owner. Newer server records are **never** silently overwritten.

---

## 6. Notification Architecture (Privacy-First Push + In-App Feed)

- **Dual Storage:** Every notification writes to `notifications` table (for Customer App & Shop App in-app inbox, supporting `en`/`hi` localization) AND dispatches via FCM when device tokens are registered.
- **Privacy Rule for Lockscreen Previews:**
  - Push `notification.title` and `notification.body` must contain **zero** sensitive details (no rupee amounts, no gram weights, no customer names, no mobile numbers, no item details).
  - Example Push Payload: `"Atul Molders: Your order #AM-2026-0042 has a new status update. Tap to view."` (or Hindi equivalent based on customer's `preferred_language`).
  - Full details load inside the authenticated app over TLS after session verification.

---

## 7. Backup, Disaster Recovery & Environment Isolation

- **Three Strict Environments:** `dev` (local/sandbox), `staging` (pre-release QA with synthetic test data), `prod` (live business data; separate Supabase project, separate FCM project, separate storage buckets, separate signing keystores).
- **Backup Strategy:**
  - Continuous PostgreSQL Point-in-Time Recovery (PITR) + automated encrypted daily `pg_dump` snapshots.
  - Automated daily object-storage sync for private buckets (`cad-files`, `invoices-receipts`, `gemstone-custody-media`, `customer-references`).
  - Monthly automated/verified restoration drill into an isolated recovery database (logged in `backup_verification_logs` visible in Shop App Settings).
  - **Verification Rule:** A backup is marked `UNVERIFIED` until a restore test passes checksum and ledger-balance invariant checks.
