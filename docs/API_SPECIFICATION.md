# API Specification — Atul Molders and Rubber Casting

**Document Status:** Phase 0 Baseline  
**Transport:** HTTPS (TLS 1.2/1.3), JSON UTF-8, ISO-8601 UTC timestamps (`Z`), decimal strings or exact numeric JSON fields for currency/weights (parsed server-side via Decimal/Numeric to avoid IEEE-754 float drift).

---

## 1. Standard Headers & Error Contract

### Required Headers
- `Authorization: Bearer <supabase_access_jwt>` (omitted only on guest public catalogue routes)
- `X-App-Client: com.atulmolders.customer | com.atulmolders.shop`
- `X-App-Version: <semver+build>`
- `X-Device-Token: <trusted_device_token>` *(Mandatory on all `shop_app` requests)*
- `Idempotency-Key: <uuid-v4>` *(Mandatory on all `POST` / `PATCH` state-changing requests)*
- `Accept-Language: en | hi`

### Standard Error Response
```json
{
  "error": {
    "code": "INSUFFICIENT_MINIMUM_ADVANCE",
    "message": "Minimum advance shortfall detected before official order confirmation.",
    "localized_message_hi": "आधिकारिक ऑर्डर की पुष्टि के लिए न्यूनतम अग्रिम राशि शेष है।",
    "details": {
      "required_cash_inr": "15000.00",
      "verified_cash_inr": "10000.00",
      "shortfall_inr": "5000.00"
    },
    "correlation_id": "req_01J..."
  }
}
```

---

## 2. Public & Customer Authentication Endpoints

| Method & Path | Caller | Purpose & Server Rules |
|---|---|---|
| `GET /v1/public/home` | Guest / Customer | Returns published banners, featured designs, active announcements, shop info, current EN/HI policy metadata. |
| `GET /v1/public/designs` | Guest / Customer | Search & filter (`category`, `metal`, `purity`, `q`). Returns ONLY `PUBLISHED`, `COMING_SOON`, `TEMP_UNAVAILABLE` with approximate weight range (never invented prices). |
| `GET /v1/public/designs/{id}` | Guest / Customer | Detailed published design metadata + signed/public images. |
| `POST /v1/auth/customer/otp/send` | Guest (`customer_app`) | Development-only OTP sink. With `OTP_PROVIDER=msg91`, the customer app sends OTP using the MSG91 mobile SDK instead. |
| `POST /v1/auth/customer/otp/verify` | Guest (`customer_app`) | Development sends `otp`; MSG91 mobile clients send `access_token`. The server verifies the token with MSG91, checks the returned mobile matches, prevents replay, and then returns the application session. |
| `POST /v1/customer/onboarding` | Customer | Requires `PRIVACY_POLICY_ACK`, `TERMS_ACCEPTANCE`, and `CORE_PROCESSING_CONSENT = GRANTED` plus shop address fields; rejects account activation if core consent is declined. |
| `POST /v1/customer/mobile-change/request` & `/verify` | Customer | Dual-step OTP verification on new mobile number + immutable `audit_logs` entry. |
| `POST /v1/customer/consents` | Customer | Append consent grant or withdrawal (`MARKETING_CONSENT`, `AI_PROCESSING_CONSENT`, etc.). |
| `POST /v1/customer/privacy-requests` | Customer | Submit `DATA_EXPORT`, `CORRECTION`, `CONSENT_WITHDRAWAL`, or `ACCOUNT_DELETION`. |

---

## 3. Customer Domain Endpoints (`customer_app` JWT + RLS)

| Method & Path | Purpose & Invariants |
|---|---|
| `GET / PUT /v1/customer/profile` & `/measurements` | Manage shop address and measurement profiles (customer edits mark `is_verified_by_shop = false`). |
| `GET / POST / DELETE /v1/customer/favourites/{designId}` | Manage personal saved designs. |
| `POST /v1/customer/enquiries` & `GET /v1/customer/enquiries` | Create/view design enquiries. |
| `POST /v1/customer/ai-studio/sessions` | Checks `AI_PROCESSING_CONSENT`, daily quota, file validation -> calls `ai_service` -> returns 2–4 variants tagged `is_ai_concept_only = true`. |
| `POST /v1/customer/ai-studio/sessions/{id}/iterate` | Submit follow-up edit instructions against parent session. |
| `POST /v1/customer/custom-requests` & `GET /v1/customer/custom-requests` | Create custom design request (optionally linking AI concept + reference image signed upload). |
| `POST /v1/customer/order-requests` & `GET /v1/customer/order-requests` | Submit order request (Stage 1 `REQUEST_SUBMITTED`; never creates official order). |
| `GET /v1/customer/quotations/{revisionId}` | View immutable quotation snapshot & breakdown. |
| `POST /v1/customer/quotations/{revisionId}/accept` | Records `customer_accepted_at` tied strictly to `revisionId` (returns `409` if superseded). |
| `POST /v1/customer/quotations/{revisionId}/request-change` | Records customer feedback and transitions status to `CHANGE_REQUESTED`. |
| `GET /v1/customer/orders` & `/v1/customer/orders/{id}` | View own official orders, 21-stage timeline, `official_order_at`, advance verification status, pickup readiness. |
| `POST /v1/customer/orders/{id}/cad-revisions/{revId}/approve` | Records traceable customer approval on exact CAD revision ID. |
| `POST /v1/customer/orders/{id}/pickup-ack` | Records customer handover acknowledgement at shop counter. |
| `POST /v1/customer/orders/{id}/cancellation-request` | Submits cancellation request (`PENDING_OWNER_REVIEW`); never auto-refunds. |
| `GET /v1/customer/ledgers/gold`, `/silver`, `/cash`, `/gemstones`, `/invoices` | Read-only views of own verified ledger transactions, derived balances, gemstone custody/returns, and PDFs (signed URL). |
| `POST /v1/customer/ledgers/acknowledgements` | Customer acknowledges surplus carry-forward or physical return at counter. |
| `POST / GET /v1/customer/repairs` & `GET /v1/customer/warranties` | Submit repair/alteration requests and view warranty terms/coverage. |
| `GET / PATCH /v1/customer/notifications` | View in-app notification feed and mark read. |

---

## 4. Owner Shop App Endpoints (`shop_app` + Owner JWT + `aal2` + Trusted Device)

### 4.1 Auth, Admin, Catalogue & Rates
- `POST /v1/shop/auth/device/register` & `POST /v1/shop/auth/device/revoke/{id}` — Trusted device lifecycle.
- `GET /v1/shop/dashboard` — Live non-fabricated queue counts and ledger summaries.
- `GET /v1/shop/customers` & `GET /v1/shop/customers/{id}/summary` — Full customer 360° view, consent trail, privacy requests.
- `POST / PATCH /v1/shop/catalogue/designs`, `/banners`, `/categories`, `/announcements` — Publication status transitions (`DRAFT -> PUBLISHED / COMING_SOON / TEMP_UNAVAILABLE / ARCHIVED`).
- `POST /v1/shop/rates` & `GET /v1/shop/rates` — Publish new audited shop metal rate (`24K/22K/18K/Silver`); immutable history.
- `POST /v1/shop/policies` & `PATCH /v1/shop/settings/advance-policy`, `/gst-config` — Policy versioning and business rules.

### 4.2 Enquiries, Quotations & Official Order Creation
- `POST /v1/shop/order-requests/{id}/verify-specs` — Owner verifies measurements & specs (`MEASUREMENTS_SPECS_VERIFICATION`).
- `POST /v1/shop/quotations/{reqId}/revisions` — Creates draft revision capturing current `metal_rates` snapshot & GST rules.
- `POST /v1/shop/quotations/revisions/{revId}/publish` — Freezes snapshot and notifies customer.
- `POST /v1/shop/orders/confirm` — **Critical Atomic RPC:**
  - Payload: `{ order_request_id, accepted_quotation_revision_id, requires_cad, requires_stone_setting, advance_override: { enabled, reason }, idempotency_key }`
  - Server verifies customer accepted that exact revision, sums verified gold/silver/cash advances, evaluates `min_advance_policy_snapshot` (unless authorized override + reason), creates `orders` row with server `official_order_at`, reserves allocations, generates opaque `qr_token`, writes `audit_logs`. Returns `422 INSUFFICIENT_MINIMUM_ADVANCE` with exact shortfall if unmet.
- `POST /v1/shop/orders/qr-resolve` — Scans opaque QR token -> verifies owner `aal2` session -> returns order summary & current stage.

### 4.3 Gold, Silver, Cash & Gemstone Ledger Operations
- `POST /v1/shop/ledgers/gold/receipts` — Records physical weight, tested purity (`ppt`), computes `fine_gold_equiv_g`, posts `RECEIVED_VERIFIED` -> `AVAILABLE`.
- `POST /v1/shop/ledgers/gold/allocate` — Allocates available fine gold to an order (`AVAILABLE` -> `RESERVED_ALLOCATED`). Fails if `amount > available_fine_g`.
- `POST /v1/shop/ledgers/gold/issue` — Moves `RESERVED_ALLOCATED` -> `ISSUED_TO_PRODUCTION`.
- `POST /v1/shop/ledgers/gold/reconcile` — Records `CONSUMED` + `RECOVERED_UNUSED` (must sum to `issued_fine_g`).
- `POST /v1/shop/ledgers/gold/resolve-unused` — Atomically resolves `RECOVERED_UNUSED` into **either** `CARRIED_FORWARD` (+ customer ack) **or** `RETURNED_TO_CUSTOMER` (+ recipient ack), preventing double resolution.
- `POST /v1/shop/ledgers/gold/reverse` — Posts audited reversal referencing `reversal_of_entry_id`.
- `POST /v1/shop/ledgers/silver/*` — Identical endpoints operating strictly on independent `silver_ledger_entries` & `order_silver_allocations`.
- `POST /v1/shop/ledgers/cash/receipts` & `/reverse` — Records owner-verified shop payment with sequential receipt number.
- `POST /v1/shop/gemstones/lots` — Intake customer gemstones (forces `is_weight_deductible = false` when `stone_category = 'AD_DIAMOND'`).
- `POST /v1/shop/gemstones/lots/{id}/events` — Issue / Consume / Recover Unused / Physical Return.
- `POST /v1/shop/gemstones/deduction-preview` — Server-side Gemstone Deduction Calculator: sums `total_weight_g` ONLY where `is_weight_deductible = true` (`stone_category != 'AD_DIAMOND'`) and returns net metal weight.

### 4.4 Workshop, CAD, Refunds, Reports & Sync
- `POST /v1/shop/orders/{id}/advance-stage` — Validates 21-stage transition (and mandatory `skip_reason` if skipping CAD or Stone Setting).
- `POST /v1/shop/orders/{id}/handover` — Records final physical settlement check + handover timestamp + customer ack -> Stage 20/21.
- `POST /v1/shop/refunds/{reqId}/decide` — Owner approves/rejects cancellation; on approval atomically posts audited reversal entries across Gold, Silver, Cash & Gemstones.
- `POST /v1/shop/cad/jobs` & `/jobs/{id}/generate-seed` & `/jobs/{id}/upload-revision` & `/revisions/{revId}/lock` — Manages CAD workflow and calls `cad_service`.
- `GET /v1/shop/reports/{reportType}` — `orders_summary`, `revenue_vs_liability`, `gold_flow`, `silver_flow`, `profitability_estimates` (strictly separating material liabilities from cash revenue).
- `POST /v1/shop/sync/outbox` — Accepts **only** permitted offline drafts (`workshop_note`, `draft_measurement`, `enquiry_draft`); rejects financial/rate/order commits with `400 OFFLINE_COMMIT_FORBIDDEN`; returns `409 CONFLICT` if server version advanced.

---

## 5. Internal Python Microservice APIs (Private Network Only)

### `services/ai_service` (FastAPI)
- `POST /internal/v1/concepts/generate` — Validates prompt & reference image, calls configured AI provider, overlays `"AI CONCEPT — NOT MANUFACTURING CAD"` label metadata, uploads to `ai-concepts` bucket, returns storage paths + token/cost usage.
- `GET /internal/v1/health` — Returns provider configuration status (`CONFIGURED` vs `PENDING_API_KEY`).

### `services/cad_service` (FastAPI + `rhino3dm`)
- `POST /internal/v1/cad/seed-3dm` — Attempts parametric NURBS/B-rep `.3dm` creation with the 7 canonical layers & Rhino UserText metadata; returns `{ status: "GENERATED", storage_path }` or `{ status: "MANUAL_CAD_REQUIRED", reason }`.
- `POST /internal/v1/cad/validate-3dm` — Parses `.3dm` via `rhino3dm.File3dm.Read`, verifies header integrity, units, bounding-box dimensions, 7-layer presence, metadata attributes, and inspects object geometry types; **rejects mesh-only `.3dm` files** (`MESH_ONLY_NOT_EDITABLE`).
