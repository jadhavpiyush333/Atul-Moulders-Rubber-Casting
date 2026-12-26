# Role & Permission Matrix — Atul Molders and Rubber Casting

**Document Status:** Phase 0 Baseline  
**Security Principle:** Backend Enforcement via JWT Claims + `X-App-Client` Verification + PostgreSQL Row Level Security (RLS) + Owner MFA (`aal2`) + Trusted Device Binding. Frontend navigation hiding is treated solely as UX, never as security.

---

## 1. Principal Roles & App Identity Rules

| Role | Allowed App Binary | Authentication Requirements | Public Registration? |
|---|---|---|---|
| **Guest** | `customer_app` only | Anonymous / Supabase `anon` key only | N/A |
| **Customer** | `customer_app` only | Verified Mobile OTP + Active `customers` row + Required `CORE_PROCESSING_CONSENT` granted | Yes (Self-service OTP + Consent + Shop Profile) |
| **Owner** | `shop_app` only | Pre-provisioned `owners` record + Password/Auth + TOTP MFA (`aal2`) + Active `owner_trusted_devices` binding | **NEVER** (Prohibited; CLI/seeded setup only) |
| **Service Worker** | Backend Edge / Python (`ai_service`, `cad_service`) | Internal signed service JWT / Supabase service role (never shipped in mobile binaries) | N/A |

### Cross-App Enforcement Rule
- Calling **any** owner endpoint with a Customer JWT **or** `X-App-Client: com.atulmolders.customer` returns `403 Forbidden` and writes a `SECURITY_VIOLATION` event to `audit_logs`.
- Calling **any** customer-private table without an authenticated Customer JWT belonging to `row.customer_id` is blocked by PostgreSQL RLS (`USING (auth.uid() = customer_id)`).

---

## 2. Resource Permission Matrix

Legend: `R` = Read, `C` = Create, `U` = Update, `D` = Delete, `A` = Approve/Execute Transition, `Own` = Restricted to `auth.uid() = customer_id`, `Pub` = Only `PUBLISHED` / `COMING_SOON` / `TEMP_UNAVAILABLE`, `—` = Strictly Forbidden (`403` / RLS Deny).

| Domain / Resource | Guest | Customer (`customer_app`) | Owner (`shop_app`, MFA + Device) | Immutability / Backend Guard Notes |
|---|---|---|---|---|
| **Published Catalogue & Banners & Announcements** | `R (Pub)` | `R (Pub)` | `C / R / U` (Archive, never hard-delete used designs) | Draft & Archived hidden from Guest/Customer via RLS |
| **Shop Info & Legal Policy Versions (EN/HI)** | `R (Current)` | `R (All own-relevant)` | `C / R` (New versions) | Published policies cannot be altered retroactively |
| **Customer Profile & Shop Address** | `—` | `C (Self), R (Own), U (Own non-verified fields)` | `R (All), U (Support)` | Mobile number change requires fresh OTP + audit log |
| **Customer Measurements** | `—` | `C (Own), R (Own), U (Own)` | `R (All), U/Verify` | Customer edits reset `is_verified_by_shop = false` |
| **Consent Records** | `—` | `C (Grant/Withdraw Own), R (Own)` | `R (All)` | Append-only; `PRIVACY_POLICY_ACK != CORE_PROCESSING_CONSENT` |
| **Privacy / Account Deletion Requests** | `—` | `C (Own), R (Own)` | `R (All), A (Process)` | Deletion anonymizes PII; preserves legal ledger history |
| **Favourites & Design Comparisons** | Compare (local) | `C / R / D (Own)` | `R (Aggregated/Own)` | Strictly isolated per customer |
| **AI Design Studio (Sessions & Variants)** | `—` | `C (Own, Quota-Limited), R (Own)` | `R (All)` | Requires `AI_PROCESSING_CONSENT`; labelled AI Concept Only |
| **Enquiries & Custom Design Requests** | `—` | `C (Own), R (Own)` | `R (All), U (Respond/Close)` | Does NOT create an official order |
| **Order Requests (Stages 1–7)** | `—` | `C (Own), R (Own)` | `R (All), U (Review/Verify Specs)` | Distinct from `orders` table |
| **Metal Rates (`24K/22K/18K/Silver`)** | `—` | `—` (Only seen inside own quotation snapshot) | `C (New Rate), R (History)` | Append-only; never auto-overwritten by external feed |
| **Quotation Revisions** | `—` | `R (Own Published+), A (Accept / Request Change on Own)` | `C (Draft/Publish), R (All)` | Published snapshots immutable; acceptance locks exact revision ID |
| **Official Orders (`orders`)** | `—` | `R (Own), A (Pickup Ack)` | `C (via Confirm RPC), R (All), A (Stage Transitions)` | Created ONLY after physical advance verification + backend min-advance check |
| **CAD Jobs & `.3dm` Revisions** | `—` | `R (Own Approved Preview), A (Approve Exact Rev)` | `C, R, U (Upload/Notes), A (Lock Rev)` | Mesh-only `.3dm` cannot be marked `EDITABLE_CAD_VERIFIED` |
| **Gold Ledger & Allocations** | `—` | `R (Own Statement), A (Carry-Fwd / Return Ack)` | `C (Verified Entry / Reversal), R (All)` | Append-only; no negative balances; no direct edit/delete |
| **Silver Ledger & Allocations** | `—` | `R (Own Statement), A (Carry-Fwd / Return Ack)` | `C (Verified Entry / Reversal), R (All)` | Separate from Gold; append-only |
| **Cash Ledger & Receipts** | `—` | `R (Own Verified History)` | `C (Verified Counter Payment / Reversal), R (All)` | Customer screenshots NEVER verify payment |
| **Customer Gemstone Custody** | `—` | `R (Own Custody & Returns), A (Return Ack)` | `C (Intake/Issue/Reconcile/Return), R (All)` | AD diamonds excluded from weight deduction calculator |
| **Invoices & PDF Receipts** | `—` | `R (Own)` | `C (Generate), R (All)` | Immutable once issued |
| **Cancellations & Refunds** | `—` | `C (Request Own), A (Settlement Ack)` | `R (All), A (Approve/Reject & Post Reversals)` | Owner approval mandatory; zero auto-refunds |
| **Repairs, Alterations & Warranties** | `—` | `C (Repair/Alt Req Own), R (Own), A (Handover Ack)` | `C, R, U, A (Complete)` | Scoped to owning customer |
| **Shop Inventory & Business Reports** | `—` | `—` | `C / R / U` (Inventory), `R` (Reports) | 100% hidden from Customer App & Customer RLS |
| **Audit Logs, Backups, App Settings** | `—` | `—` | `R` (Audit/Backups), `U` (Settings) | Audit logs immutable even for Owner |

---

## 3. PostgreSQL Row Level Security (RLS) Policy Template

Every table has `ALTER TABLE ... ENABLE ROW LEVEL SECURITY; ALTER TABLE ... FORCE ROW LEVEL SECURITY;` with zero default permissive rules:

- **Helper SQL Security Functions (in `security` schema, `STABLE`):**
  - `security.is_owner()`: checks `EXISTS (SELECT 1 FROM public.owners WHERE id = auth.uid() AND is_active = TRUE)` AND `(auth.jwt()->>'aal') = 'aal2'`.
  - `security.is_active_customer()`: checks `EXISTS (SELECT 1 FROM public.customers WHERE id = auth.uid() AND status = 'ACTIVE')`.
- **Example Table Enforcement (`gold_ledger_entries`):**
  - `SELECT`: `USING (security.is_owner() OR customer_id = auth.uid())`
  - `INSERT` / `UPDATE` / `DELETE` via PostgREST direct table API: **DENIED FOR ALL ROLES** (`WITH CHECK (FALSE)`). Inserts occur exclusively inside `SECURITY DEFINER` PostgreSQL RPCs invoked by verified Edge Functions after `idempotency_key`, MFA, trusted-device, and balance-invariant checks.
