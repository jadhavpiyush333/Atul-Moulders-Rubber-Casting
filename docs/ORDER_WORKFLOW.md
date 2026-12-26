# Order Lifecycle, Production, Pickup, Refunds & Service Workflows

**Document Status:** Phase 0 Baseline  
**Business:** Atul Molders and Rubber Casting  
**Critical Rule:** An order request or quotation acceptance is **never** an official order. Official order creation happens exclusively at Stage 8 after owner physical verification of qualifying advances and backend minimum-advance validation.

---

## 1. End-to-End 21-Stage Order Lifecycle Diagram

```mermaid
flowchart TD
    subgraph PreOrder["Pre-Order Phase (order_requests — NOT an Official Order)"]
        S1["1. Request Submitted\n(request_submitted_at recorded)"]
        S2["2. Under Shop Review"]
        S3["3. Measurements & Specs Verification\n(specs_verified_at recorded)"]
        S4["4. Quotation Prepared\n(immutable snapshot draft -> published)"]
        S5["5. Awaiting Customer Approval"]
        S6["6. Awaiting Advance\n(customer accepted exact revision_id)"]
        S7["7. Advance Verification\n(counter gold/silver/cash/gemstone verification)"]
        RC["Request Closed / Rejected\n(owner reason recorded)"]

        S1 --> S2 --> S3 --> S4 --> S5
        S5 -->|"Request Change"| S4
        S5 -->|"Customer Accepts Revision"| S6 --> S7
        S7 -->|"Advance Shortfall"| S6
        S2 -->|"Rejected / Withdrawn"| RC
        S5 -->|"Rejected / Expired"| RC
    end

    S7 -->|"Backend Min-Advance Validated\n(or Authorized Override + Reason)\nAtomic RPC confirm_official_order"| S8

    subgraph OfficialOrder["Official Order Phase (orders — Server official_order_at Locked)"]
        S8["8. Official Order Confirmed\n(official_order_at & QR token minted)"]
        S9["9. CAD Preparation\n(if requires_cad = true)"]
        S10["10. CAD Approval\n(owner lock + customer rev ack)"]
        S11["11. Material Preparation\n(allocate verified gold/silver/gemstones)"]
        S12["12. Material Issued\n(RESERVED -> ISSUED_TO_PRODUCTION)"]
        S13["13. Manufacturing\n(moulding, rubber casting, filing)"]
        S14["14. Stone Setting\n(if requires_stone_setting = true)"]
        S15["15. Polishing"]
        S16["16. Quality Inspection"]
        S17["17. Final Weight & Material Reconciliation\n(non-AD deduction & surplus resolution)"]
        S18["18. Final Settlement\n(counter balance verified + invoice PDF)"]
        S19["19. Ready for Pickup\n(customer notified; shop pickup only)"]
        S20["20. Physically Handed Over\n(customer counter ack + handover_at)"]
        S21["21. Completed"]

        S8 -->|"requires_cad = true"| S9 --> S10 --> S11
        S8 -->|"requires_cad = false (audited skip)"| S11
        S11 --> S12 --> S13
        S13 -->|"requires_stone_setting = true"| S14 --> S15
        S13 -->|"requires_stone_setting = false (audited skip)"| S15
        S15 --> S16 --> S17 --> S18 --> S19 --> S20 --> S21
    end

    subgraph CancelFlow["Cancellation & Refund Branch (Owner Approval Mandatory)"]
        CREQ["Customer Cancellation Request"] --> OREV["Owner Review\n(Stage, Issued/Consumed Material, CAD/Labour Cost)"]
        OREV -->|"Owner Approves"| REXEC["Post Audited Ledger Reversals\n(Gold/Silver Return or Carry-Fwd + Cash Refund)\n-> Order CANCELLED"]
        OREV -->|"Owner Rejects"| RESUME["Continue Active Order Stage\n(logged with reason)"]
    end

    S8 -.-> CREQ
    S13 -.-> CREQ
```

---

## 2. Six Mandatory Separate Timestamps

The backend strictly preserves all six milestone timestamps separately and forbids overwriting `official_order_at` with `request_submitted_at`:

| Milestone | Table & Column | Who Triggers |
|---|---|---|
| 1. Request Submission Date | `order_requests.request_submitted_at` | Server clock on customer submission |
| 2. Quotation Date | `quotation_revisions.published_at` | Server clock when owner publishes snapshot |
| 3. Customer Acceptance Date | `quotation_revisions.customer_accepted_at` | Server clock when customer accepts exact `revision_id` |
| 4. Physical Receipt Date | `gold/silver/cash_ledger_entries.physical_received_at` & `customer_gemstone_lots.received_at` | Recorded on physical shop receipt |
| 5. Owner Verification Date | `*_ledger_entries.owner_confirmed_at` / `owner_verified_at` | Server clock when owner verifies receipt |
| 6. Official Order Date | `orders.official_order_at` | Server clock inside `confirm_official_order` RPC at Stage 8 |

---

## 3. Conditional Stage Skipping & Traceability

- Not every piece needs custom CAD (e.g., existing catalogue mould re-cast) or stone setting (e.g., plain gold bangle).
- `orders.requires_cad` and `orders.requires_stone_setting` are configured by the owner at confirmation time.
- Skipping Stages 9–10 (`CAD_PREPARATION`, `CAD_APPROVAL`) or Stage 14 (`STONE_SETTING`) is recorded explicitly in `order_stage_history` with `is_skipped = true` and `skip_reason` so the audit trail never has unexplained gaps.
- **Design-to-Production Traceability Link:**
  `order_requests` -> `designs` / `custom_design_requests` / `ai_design_variants` -> `quotation_revisions` -> `orders` -> `cad_jobs` (`locked_revision_id`) -> `order_gold_allocations` / `order_silver_allocations` / `customer_gemstone_lots` -> `production_jobs` -> `invoices` -> `handover_customer_ack_at`.

---

## 4. QR-Coded Order Identification

- Upon reaching Stage 8 (`OFFICIAL_ORDER_CONFIRMED`), the backend generates a cryptographically random 128-bit opaque `qr_token` (`AM-QR-<random_url_safe>`), stores its SHA-256 hash in `orders.qr_token_hash`, and renders the QR code on job bags, receipts, and owner screens.
- **Privacy Guarantee:** The QR payload contains **zero** customer names, phone numbers, weights, or rupee values.
- **Auth-Gated Scanning:** Scanning the QR code with any generic camera reveals only an opaque token. Resolving it via `POST /v1/shop/orders/qr-resolve` succeeds **only** with a valid `shop_app` Owner JWT + `aal2` MFA + active trusted device.

---

## 5. Final Settlement & Shop-Pickup Handover (Stages 18–21)

1. At Stage 17 (`FINAL_RECONCILIATION`), final gross weight, deductible stone weights (excluding AD diamonds), wastage, unused gold/silver (carry-forward vs return), and unused customer gemstones are reconciled.
2. At Stage 18 (`FINAL_SETTLEMENT`), the backend calculates the final invoice from the accepted quotation snapshot + actual final net metal weight adjustment (subject to agreed rate rules) minus verified cash/metal credits. The owner verifies remaining physical counter payment and issues an immutable PDF invoice.
3. Stage 19 (`READY_FOR_PICKUP`) dispatches a privacy-safe notification (no rupee/weight amounts in lockscreen preview).
4. At counter collection (`Stage 20: PHYSICALLY_HANDED_OVER`), the owner records handover and the customer confirms collection acknowledgement (`handover_customer_ack_at`), advancing to `Stage 21: COMPLETED`. No shipping or courier flows exist.

---

## 6. Cancellation & Refund Workflow (Owner Approval Required)

1. Customer submits cancellation request via `POST /v1/customer/orders/{id}/cancellation-request` with reason.
2. Backend captures a snapshot of current stage (`order_stage_at_request`), gold/silver already issued or consumed, and gemstones held/set.
3. **No Automatic Refunds:** Balances remain locked until owner review.
4. Owner computes any applicable CAD/labour deductions, decides gold/silver disposition (`CARRY_FORWARD` or `PHYSICAL_RETURN`) and cash refund (`cash_refund_inr`), and captures customer acknowledgement.
5. On owner approval (`POST /v1/shop/refunds/{reqId}/decide`), the backend atomically:
   - Posts new audited `REVERSAL_ADJUSTMENT` / `REFUND_DISBURSEMENT` / `CARRY_FORWARD_CREDIT` / `PHYSICAL_RETURN` entries referencing original entries (never deletes or edits originals).
   - Returns unconsumed customer gemstones via `gemstone_custody_events`.
   - Transitions order to `CANCELLED`.

---

## 7. Repair, Alteration & Warranty Workflow

- **Warranty Record (`warranties`):** Optionally issued upon `COMPLETED` handover, linked to `order_id`, defining `starts_at`, `ends_at`, bilingual `service_terms_en`/`hi`, `covered_services`, and `exclusions`.
- **Repair / Alteration Request (`repairs_alterations`):** Customer or owner opens a request referencing `original_order_id` (if applicable) and item description. Lifecycle: `REQUESTED` -> `RECEIVED_AT_SHOP` -> `IN_PROGRESS` -> `READY_FOR_PICKUP` -> `HANDED_OVER` -> `CLOSED` (with owner notes and handover acknowledgement).
- Customers have strictly isolated read access to their own repair and warranty history.
