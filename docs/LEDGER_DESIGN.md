# Gold, Silver, Cash, Gemstone & Quotation Ledger Design

**Document Status:** Phase 0 Baseline — **CRITICAL REVIEW REQUIRED BEFORE PHASE 4**  
**Core Invariant:** Every financial and material movement is an immutable, idempotent, server-timestamped ledger event. Balances are derived on the backend inside locked database transactions. Historical transactions can **never** be edited or deleted.

---

## 1. Strict Separation of Accounting Books

| Book / Ledger | Unit & Type | Storage Tables | Mergeable With Other Ledgers? |
|---|---|---|---|
| **Gold Ledger** | Weight in grams (`NUMERIC(14,4)`) normalized to fine-gold equivalent | `gold_ledger_entries`, `order_gold_allocations` | **NEVER** (separate from silver and cash) |
| **Silver Ledger** | Weight in grams (`NUMERIC(14,4)`) | `silver_ledger_entries`, `order_silver_allocations` | **NEVER** (separate from gold and cash) |
| **Cash Ledger** | Monetary INR (`NUMERIC(14,2)`) | `cash_ledger_entries` | **NEVER** (grams never subtracted directly from INR) |
| **Customer Gemstones** | Count + Carats/Grams (`NUMERIC(12,4)`) | `customer_gemstone_lots`, `gemstone_custody_events` | **NEVER** (not shop inventory; never added to metal balance) |
| **Shop Inventory** | Shop-owned raw stock & supplies | `shop_inventory_items`, `shop_inventory_movements` | **NEVER** (isolated from customer holdings) |

---

## 2. Gold Fine-Gold-Equivalent Ledger Specification

### 2.1 Formula & Precision Policy
Every physical gold movement stores **both** raw physical measurements and normalized fine-gold equivalent:

$$\text{fine\_gold\_equiv\_g} = \text{round}\left(\text{physical\_weight\_g} \times \frac{\text{tested\_purity\_ppt}}{1000.0}, \; \text{scale}\right)$$

- **Internal Storage Precision:** `NUMERIC(14, 4)` (0.1 mg internal storage).
- **Standard Purity Fineness (`tested_purity_ppt`, parts per thousand):**
  - Default proposed standard (subject to **Owner Sign-Off #2**):
    - `24K` = `999.00` (or `995.00` / `1000.00` per shop convention — must be explicitly locked before Phase 4!)
    - `22K` = `916.00` (BIS 916 hallmark standard, vs exact `916.67`)
    - `18K` = `750.00`
    - `14K` = `585.00`
  - **Custom Tested Purity:** When old gold/customer bullion is assayed at the shop (e.g., touchstone/XRF reading `904.50‰`), `tested_purity_ppt = 904.50` is recorded alongside the physical weight, preventing `5g of 22K` from ever being miscounted as `5g of 24K`.
- **Rounding Mode:** `ROUND_HALF_UP` at calculation boundary (pending owner confirmation between `0.001 g` display/ledger settlement vs `0.0001 g`).

### 2.2 Gold Transaction State Machine (Allocation != Consumption)

```mermaid
stateDiagram-v2
    [*] --> RECEIVED_VERIFIED : "Owner verifies physical gold\n(weight + tested purity)"
    RECEIVED_VERIFIED --> AVAILABLE : "Posted to customer gold credit"

    AVAILABLE --> RESERVED_ALLOCATED : "allocate_gold_to_order\n(Deducts available; NOT consumed)"
    RESERVED_ALLOCATED --> AVAILABLE : "release_allocation\n(Before production issue)"

    RESERVED_ALLOCATED --> ISSUED_TO_PRODUCTION : "issue_gold_to_production\n(Handed to caster/artisan)"

    ISSUED_TO_PRODUCTION --> CONSUMED : "reconcile_production\n(Actual piece + verified wastage)"
    ISSUED_TO_PRODUCTION --> RECOVERED_UNUSED : "reconcile_production\n(Remaining surplus > 0)"

    RECOVERED_UNUSED --> CARRIED_FORWARD : "Option A: Customer Ack + Owner Confirm\n-> Credits new AVAILABLE balance"
    RECOVERED_UNUSED --> RETURNED_TO_CUSTOMER : "Option B: Recipient Ack + Owner Confirm\n-> Leaves shop custody"

    AVAILABLE --> RETURNED_TO_CUSTOMER : "Direct balance withdrawal at shop"
    CARRIED_FORWARD --> AVAILABLE : "Atomic credit entry posted"

    RECEIVED_VERIFIED --> REVERSED_ADJUSTED : "Audited Reversal Entry"
    AVAILABLE --> REVERSED_ADJUSTED : "Audited Reversal Entry"
```

### 2.3 Canonical Workflow Walkthroughs (Backend Proof)

#### Example A: Multi-Source Allocation (5g Existing + 7g New = 12g Required)
1. Customer has `5.0000 g` fine-gold-equivalent in `customer_metal_accounts.available_fine_g`.
2. New order requires `12.0000 g` fine-gold-equivalent. Shortfall shown by backend: `7.0000 g`.
3. Customer deposits physical gold (say `7.642 g` at `916.00‰` = `7.0001 g` fine gold). Owner verifies receipt -> `RECEIPT_VERIFIED` (+`7.0001 g` -> `available_fine_g = 12.0001 g`).
4. On `confirm_official_order`, backend acquires row lock `FOR UPDATE` on `customer_metal_accounts` and posts `ALLOCATE_TO_ORDER` (`12.0000 g`):
   - `available_fine_g` becomes `0.0001 g`
   - `allocated_fine_g` becomes `12.0000 g` (`order_gold_allocations.allocated_fine_g = 12.0000 g`)
   - Note: `consumed_fine_g` remains `0.0000 g` until production reconciliation!

#### Example B: Production Surplus Exclusivity (5.0000g Allocated -> 4.5000g Consumed -> 0.5000g Surplus)
1. `order_gold_allocations` has `allocated_fine_g = 5.0000`, `issued_fine_g = 5.0000`.
2. At reconciliation (`reconcile_gold_production`), owner records `4.5000 g` actual consumed + `0.5000 g` recovered unused.
   - Backend enforces: `consumed (4.5000) + recovered_unused (0.5000) == issued (5.0000)`.
   - `unreconciled_unused_fine_g` on the order allocation = `0.5000 g`.
3. Customer chooses **exactly one** outcome at the shop:
   - **Option A — Carry Forward (`CARRIED_FORWARD`):** Backend locks allocation row, checks `unreconciled_unused_fine_g >= 0.5000`, verifies customer acknowledgement + owner confirmation, atomically sets `carried_forward_fine_g += 0.5000`, reduces `unreconciled_unused_fine_g` to `0.0000`, and appends `CARRY_FORWARD_CREDIT` (+`0.5000 g`) to `available_fine_g`.
   - **Option B — Physical Return (`RETURNED_TO_CUSTOMER`):** Backend locks allocation row, checks `unreconciled_unused_fine_g >= 0.5000`, records return date, weight, recipient ack, and owner confirmation, sets `returned_fine_g += 0.5000`, reduces `unreconciled_unused_fine_g` to `0.0000`, and posts `PHYSICAL_RETURN`.
4. **Mutual Exclusion Proof:** Because `unreconciled_unused_fine_g` drops to `0.0000` inside a `FOR UPDATE` transaction and `CHECK (carried_forward_fine_g + returned_fine_g <= recovered_unused_fine_g)` holds at PostgreSQL constraint level, the same `0.5000 g` can **never** be both carried forward and physically returned, even under duplicate API requests (`idempotency_key` + DB constraint).

---

## 3. Silver Carry-Forward Ledger (Strictly Independent)

- Mirror architecture in dedicated tables (`silver_ledger_entries`, `order_silver_allocations`) and `customer_metal_accounts` row with `metal_type = 'SILVER'`.
- Tracks physical weight, tested purity (`999.00‰`, `925.00‰`, etc.), fine-silver equivalent, receipt, order allocation, production issue, consumption, recovered unused, carry-forward, physical return, owner verification, and customer acknowledgement.
- Displayed on its own dedicated screen in both Customer App and Shop App; SQL constraints forbid any cross-posting between Gold and Silver rows.

---

## 4. Cash & Payment Ledger

- Separate `cash_ledger_entries` table storing INR (`NUMERIC(14, 2)`).
- Only physical shop payments verified by the owner (`owner_verified_by`, `owner_verified_at`) are valid.
- Customer-uploaded screenshots or declarations are **rejected** by design—no endpoint exists for a customer to mark a payment verified.
- Every receipt receives a gap-free or monotonic server-generated sequential `receipt_number` (e.g., `AMR-2026-0001`).
- Refund disbursements are recorded as new `REFUND_DISBURSEMENT` rows referencing `cancellation_refund_requests.id` and the original payment `reversal_of_entry_id`.

---

## 5. Customer-Owned Gemstone Custody & Non-AD Deduction Rule

1. **Ownership Separation:** Customer gemstones are held in custody (`customer_gemstone_lots`), never added to `shop_inventory_items` and never summed with gold/silver weights.
2. **Lifecycle Events:** `RECEIVED` -> `ISSUED` -> `CONSUMED` + `UNUSED_RECOVERED` -> `RETURNED` (with customer acknowledgement).
3. **Mandatory Non-AD Diamond Weight Deduction Rule:**
   - Each lot carries `stone_category`: `NATURAL_PRECIOUS`, `SEMI_PRECIOUS`, `AD_DIAMOND`, `SYNTHETIC_OTHER`.
   - A database constraint enforces: `CHECK (stone_category <> 'AD_DIAMOND' OR is_weight_deductible = FALSE)`.
   - The backend **Gemstone Deduction Calculator** computes:
     $$\text{net\_metal\_weight\_g} = \text{gross\_weight\_g} - \sum_{\substack{i \in \text{lots} \\ \text{is\_weight\_deductible}_i = \text{TRUE}}} \text{consumed\_weight\_g}_i$$
   - Consequently, **AD diamond stone weight is never deducted** from metal weight, while AD diamond counts, weights, and `ad_diamond_charges_inr` remain separately tracked for transparency.
4. **Explicit Exclusions:** Zero certificate management and zero gemstone quality-grading document uploads/fields exist in schema or UI.

---

## 6. Immutable Quotation Snapshots & Minimum Advance Validation

### 6.1 Snapshot Freeze Rule
When a `quotation_revisions` row transitions to `PUBLISHED`:
- Trigger freezes all pricing fields: `metal_rate_id`, `gold_rate_snapshot_inr`, `silver_rate_snapshot_inr`, `metal_type`, `metal_purity_ppt`, `estimated_metal_weight_g`, `wastage_percent/weight/amount`, `making_charge_type/amount`, `gemstone_charges_inr`, `ad_diamond_charges_inr`, `other_labour_charges_inr`, `discount_inr`, `gst_config_snapshot`, `gst_amount_inr`, `gross_total_inr`, `gold_advance_applied_fine_g`, `silver_advance_applied_fine_g`, `cash_advance_applied_inr`, `net_payable_inr`, and `min_advance_policy_snapshot`.
- Publishing a new `metal_rates` row **never** recalculates or mutates any previously published quotation revision.
- Revising a quote inserts `revision_number + 1` and marks the old one `SUPERSEDED` (preserving the historical snapshot intact).

### 6.2 Minimum Advance Validation (Official Order Gate)
Before `confirm_official_order` promotes Stage 7 -> Stage 8:
1. Inspect `min_advance_policy_snapshot` locked on the accepted quotation revision.
2. Sum **only** owner-verified physical receipts & available customer balances eligible for this order (gold fine g, silver fine g, cash INR).
3. **No Implicit Rupee Conversion:** Gold/silver are material credits; they are never silently valued as INR unless an explicit owner-configured policy (`allow_combined_metal_cash_eval = true`) references the quotation's locked `gold_rate_snapshot_inr` / `silver_rate_snapshot_inr`.
4. If threshold is not met and `advance_override.enabled = false`: abort transaction, keep request in `AWAITING_ADVANCE` / `ADVANCE_VERIFICATION`, and return `422 INSUFFICIENT_MINIMUM_ADVANCE` detailing exact cash/metal shortfall.
5. If `advance_override.enabled = true`: require non-empty `advance_override_reason` (min 10 chars) logged permanently on `orders` and `audit_logs`.
