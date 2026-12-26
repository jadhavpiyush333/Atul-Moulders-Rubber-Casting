# Database Design & Entity Relationship Model — Atul Molders and Rubber Casting

**Document Status:** Phase 0 Baseline  
**Engine:** PostgreSQL 15+ (Supabase) with Row Level Security (RLS), `NUMERIC` fixed-point arithmetic, `TIMESTAMPTZ` UTC timestamps, and database-enforced immutability triggers.

---

## 1. Core Database Design Rules

1. **Domain Separation:** Customers, designs, enquiries, quotations, official orders, gold ledger, silver ledger, cash ledger, customer gemstone custody, shop inventory, CAD, production, repairs/warranties, consent, notifications, and audit logs live in dedicated normalized tables.
2. **Immutability Enforcement:** Database `BEFORE UPDATE OR DELETE` triggers block modifications or deletions on:
   - `gold_ledger_entries`, `silver_ledger_entries`, `cash_ledger_entries`, `gemstone_custody_events`
   - `quotation_revisions` (once `status != 'DRAFT'`)
   - `order_stage_history`, `consent_records`, `audit_logs`, `metal_rates` (once effective), `invoices` (once issued)
3. **Derived Balances (Never Frontend-Supplied):** All balances are computed server-side from posted ledger rows inside row-locked (`SELECT ... FOR UPDATE`) transactions.
4. **Numeric Precision Policy:**
   - Monetary amounts (INR): `NUMERIC(14, 2)` (paise precision)
   - Metal weights (grams): `NUMERIC(14, 4)` (0.1 mg internal storage precision; display/rounding policy documented in [`LEDGER_DESIGN.md`](file:///d:/projects/Atul%20Moulders/docs/LEDGER_DESIGN.md))
   - Purity (fineness parts per thousand, e.g., `916.00`, `750.00`, `999.00`): `NUMERIC(6, 2)`
   - Gemstone weights (carats / grams): `NUMERIC(12, 4)`
5. **Idempotency:** Every financial, material, or state-transition RPC requires a UUID `idempotency_key` recorded in `idempotency_keys`.

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    OWNERS ||--o{ OWNER_TRUSTED_DEVICES : "registers"
    OWNERS ||--o{ OWNER_LOGIN_EVENTS : "audits"
    OWNERS ||--o{ METAL_RATES : "publishes"

    CUSTOMERS ||--|| CUSTOMER_PROFILES : "has"
    CUSTOMERS ||--o{ CUSTOMER_MEASUREMENTS : "saves"
    CUSTOMERS ||--o{ CONSENT_RECORDS : "grants_or_withdraws"
    CUSTOMERS ||--o{ PRIVACY_REQUESTS : "submits"
    POLICY_VERSIONS ||--o{ CONSENT_RECORDS : "governs"

    CATEGORIES ||--o{ DESIGNS : "classifies"
    DESIGNS ||--o{ DESIGN_IMAGES : "has"
    CUSTOMERS ||--o{ CUSTOMER_FAVOURITES : "saves"
    DESIGNS ||--o{ CUSTOMER_FAVOURITES : "bookmarked_in"

    CUSTOMERS ||--o{ ENQUIRIES : "submits"
    DESIGNS ||--o{ ENQUIRIES : "references"
    CUSTOMERS ||--o{ AI_DESIGN_SESSIONS : "creates"
    AI_DESIGN_SESSIONS ||--o{ AI_DESIGN_VARIANTS : "produces"
    CUSTOMERS ||--o{ CUSTOM_DESIGN_REQUESTS : "submits"
    AI_DESIGN_VARIANTS ||--o{ CUSTOM_DESIGN_REQUESTS : "inspires"

    CUSTOMERS ||--o{ ORDER_REQUESTS : "submits"
    CUSTOM_DESIGN_REQUESTS ||--o| ORDER_REQUESTS : "converts_to"
    DESIGNS ||--o{ ORDER_REQUESTS : "based_on"

    ORDER_REQUESTS ||--o{ QUOTATIONS : "has"
    QUOTATIONS ||--o{ QUOTATION_REVISIONS : "contains"
    METAL_RATES ||--o{ QUOTATION_REVISIONS : "snapshotted_in"

    ORDER_REQUESTS ||--o| ORDERS : "confirmed_as"
    QUOTATION_REVISIONS ||--o| ORDERS : "accepted_terms_for"
    CUSTOMERS ||--o{ ORDERS : "owns"
    ORDERS ||--o{ ORDER_STAGE_HISTORY : "tracks"
    ORDERS ||--o{ PRODUCTION_JOBS : "executes"

    ORDERS ||--o{ CAD_JOBS : "requires"
    AI_DESIGN_VARIANTS ||--o{ CAD_JOBS : "referenced_by"
    CAD_JOBS ||--o{ CAD_REVISIONS : "versions"

    CUSTOMERS ||--o{ CUSTOMER_METAL_ACCOUNTS : "holds"
    CUSTOMERS ||--o{ GOLD_LEDGER_ENTRIES : "records"
    ORDERS ||--o{ ORDER_GOLD_ALLOCATIONS : "allocates"
    GOLD_LEDGER_ENTRIES ||--o{ ORDER_GOLD_ALLOCATIONS : "backs"

    CUSTOMERS ||--o{ SILVER_LEDGER_ENTRIES : "records"
    ORDERS ||--o{ ORDER_SILVER_ALLOCATIONS : "allocates"
    SILVER_LEDGER_ENTRIES ||--o{ ORDER_SILVER_ALLOCATIONS : "backs"

    CUSTOMERS ||--o{ CASH_LEDGER_ENTRIES : "records"
    ORDERS ||--o{ CASH_LEDGER_ENTRIES : "applied_to"
    ORDERS ||--o{ INVOICES : "billed_by"

    CUSTOMERS ||--o{ CUSTOMER_GEMSTONE_LOTS : "deposits"
    ORDERS ||--o{ CUSTOMER_GEMSTONE_LOTS : "assigned_to"
    CUSTOMER_GEMSTONE_LOTS ||--o{ GEMSTONE_CUSTODY_EVENTS : "tracks"

    ORDERS ||--o{ CANCELLATION_REFUND_REQUESTS : "may_request"
    ORDERS ||--o{ REPAIRS_ALTERATIONS : "serviced_by"
    ORDERS ||--o| WARRANTIES : "covered_by"

    CUSTOMERS ||--o{ NOTIFICATIONS : "receives"
    SHOP_INVENTORY_ITEMS ||--o{ SHOP_INVENTORY_MOVEMENTS : "logs"
```

---

## 3. Domain Table Specifications

### 3.1 Identity, Authentication & Customer Profiles

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `owners` | `id (PK, uuid -> auth.users)`, `full_name`, `email`, `mfa_enabled (bool)`, `is_active (bool)`, `created_at` | Single/strictly provisioned owner account; no public signup trigger inserts here. |
| `owner_trusted_devices` | `id (PK)`, `owner_id (FK)`, `device_fingerprint_hash`, `device_label`, `public_key_or_token_hash`, `status ('PENDING','ACTIVE','REVOKED')`, `last_seen_at`, `created_at` | Enforced on every Shop App sensitive API call. |
| `owner_login_events` | `id (PK)`, `owner_id (FK)`, `device_id`, `ip_address`, `event_type ('LOGIN_OK','MFA_OK','LOGIN_FAIL','DEVICE_REVOKED')`, `created_at` | Append-only login monitoring. |
| `customers` | `id (PK, uuid -> auth.users)`, `customer_code (unique)`, `mobile_e164 (unique)`, `status ('ACTIVE','SUSPENDED','ANONYMIZED_DELETED')`, `preferred_language ('en','hi')`, `created_at` | Account deletion preserves financial ledger integrity by switching `status='ANONYMIZED_DELETED'` and scrubbing PII. |
| `customer_profiles` | `customer_id (PK, FK)`, `full_name`, `shop_name`, `shop_address_line1`, `shop_address_line2`, `landmark`, `city`, `state`, `pin_code`, `country (default 'India')`, `email`, `profile_photo_path`, `updated_at` | Address explicitly models the customer's **jewellery/business shop address**, never residential shipping. |
| `customer_measurements` | `id (PK)`, `customer_id (FK)`, `profile_label`, `ring_size`, `bangle_size`, `bracelet_size`, `chain_length`, `custom_metrics (jsonb)`, `measurement_unit`, `is_verified_by_shop (bool)`, `verified_at`, `verified_by`, `updated_at` | Customer-provided until `is_verified_by_shop = true` by owner. |
| `customer_devices` | `id (PK)`, `customer_id (FK)`, `fcm_token`, `platform ('android','ios')`, `app_version`, `updated_at` | Token registration for privacy-safe push. |

### 3.2 Consent, Legal Notices & Privacy Requests (DPDP Readiness)

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `policy_versions` | `id (PK)`, `doc_type ('PRIVACY_POLICY','TERMS','CORE_PROCESSING_NOTICE','MARKETING_NOTICE','AI_NOTICE')`, `version_tag`, `title_en`, `title_hi`, `body_en`, `body_hi`, `content_sha256`, `effective_from`, `is_current (bool)`, `published_by (FK owners)` | Immutable once published (`is_current` flips only via controlled publication RPC). |
| `consent_records` | `id (PK)`, `customer_id (FK)`, `policy_version_id (FK)`, `consent_type ('PRIVACY_POLICY_ACK','TERMS_ACCEPTANCE','CORE_PROCESSING_CONSENT','MARKETING_CONSENT','AI_PROCESSING_CONSENT')`, `action ('GRANTED','WITHDRAWN')`, `language_shown ('en','hi')`, `captured_at`, `client_meta (jsonb)` | Append-only! Privacy Policy acknowledgement (`PRIVACY_POLICY_ACK`) is stored separately from `CORE_PROCESSING_CONSENT`. |
| `privacy_requests` | `id (PK)`, `customer_id (FK)`, `request_type ('DATA_EXPORT','CORRECTION','CONSENT_WITHDRAWAL','ACCOUNT_DELETION')`, `status ('SUBMITTED','IN_REVIEW','COMPLETED','REJECTED')`, `details`, `owner_resolution_notes`, `requested_at`, `resolved_at`, `resolved_by` | Tracks statutory response workflow. |

### 3.3 Catalogue, Favourites & CMS

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `categories` | `id (PK)`, `slug (unique)`, `name_en`, `name_hi`, `sort_order`, `is_active` | Rings, Necklaces, Earrings, Bangles, Bracelets, Chains, Pendants, Anklets, Nose pins, etc. |
| `designs` | `id (PK)`, `design_code (unique)`, `category_id (FK)`, `title_en`, `title_hi`, `description_en`, `description_hi`, `metal_type ('GOLD','SILVER','PLATINUM_OTHER')`, `default_purity_label`, `approx_min_weight_g (numeric(10,3))`, `approx_max_weight_g (numeric(10,3))`, `gemstone_summary`, `publication_status ('DRAFT','PENDING_APPROVAL','PUBLISHED','COMING_SOON','TEMP_UNAVAILABLE','ARCHIVED')`, `availability_note`, `is_featured`, `metadata (jsonb)`, `created_at`, `updated_at` | `CHECK (approx_min_weight_g <= approx_max_weight_g)`. Public/Guest RLS allows ONLY `PUBLISHED`, `COMING_SOON`, `TEMP_UNAVAILABLE`. Never stores invented final price! |
| `design_images` | `id (PK)`, `design_id (FK)`, `storage_path`, `sort_order`, `is_primary` | Media managed solely by owner. |
| `customer_favourites` | `customer_id (FK)`, `design_id (FK)`, `created_at`, `PK(customer_id, design_id)` | Isolated to owning customer. |
| `homepage_banners` | `id (PK)`, `title_en`, `title_hi`, `image_path`, `target_route`, `is_active`, `sort_order`, `starts_at`, `ends_at` | Managed from Shop App. |
| `announcements` | `id (PK)`, `title_en`, `title_hi`, `body_en`, `body_hi`, `is_published`, `published_at` | Managed from Shop App; visible to guests when published. |

### 3.4 Enquiries, AI Design Studio & Custom Requests

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `enquiries` | `id (PK)`, `customer_id (FK)`, `design_id (FK, nullable)`, `message`, `status ('OPEN','INFO_REQUESTED','RESPONDED','CONVERTED','CLOSED')`, `owner_response`, `close_reason`, `created_at`, `updated_at` | Design-specific questions before custom/order request. |
| `ai_design_sessions` | `id (PK)`, `customer_id (FK)`, `jewellery_type`, `metal_preference`, `purity_preference`, `style_notes`, `gemstone_notes`, `approx_size`, `prompt_text`, `reference_image_path`, `parent_session_id (FK self)`, `provider_name`, `job_status ('QUEUED','COMPLETED','FAILED','BLOCKED')`, `cost_micros`, `created_at` | Requires `AI_PROCESSING_CONSENT`. Prompt/cost tracked per customer quota. |
| `ai_design_variants` | `id (PK)`, `session_id (FK)`, `variant_index (1..4)`, `image_path`, `is_ai_concept_only (bool NOT NULL DEFAULT TRUE CHECK (is_ai_concept_only = TRUE))`, `is_saved (bool)`, `created_at` | Hard DB check ensures AI variants can never be labelled manufacturing CAD. |
| `custom_design_requests` | `id (PK)`, `customer_id (FK)`, `category_id (FK)`, `ai_variant_id (FK, nullable)`, `metal_preference`, `purity_preference`, `measurement_profile_id (FK, nullable)`, `gemstone_notes`, `instructions`, `reference_paths (jsonb)`, `status ('SUBMITTED','UNDER_REVIEW','INFO_REQUESTED','QUOTED','CLOSED')`, `owner_notes`, `created_at`, `updated_at` | Not an official order. |

### 3.5 Metal Rates, Order Requests, Quotations & Official Orders

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `metal_rates` | `id (PK)`, `rate_unit ('PER_1_GRAM','PER_10_GRAMS')`, `gold_24k_inr`, `gold_22k_inr`, `gold_18k_inr`, `other_rates (jsonb)`, `silver_inr`, `effective_at (timestamptz)`, `published_by (FK owners)`, `notes`, `created_at` | Append-only audited history; external market feeds never auto-overwrite shop rates. |
| `advance_policies` | `id (PK)`, `policy_name`, `min_cash_percent`, `min_cash_fixed_inr`, `min_metal_percent`, `allow_combined_metal_cash_eval (bool)`, `eligible_metal_types (text[])`, `is_default (bool)`, `updated_by`, `updated_at` | Owner-configurable minimum advance policy. |
| `order_requests` | `id (PK)`, `request_number (unique)`, `customer_id (FK)`, `design_id (FK, nullable)`, `custom_request_id (FK, nullable)`, `measurement_snapshot (jsonb)`, `customer_notes`, `status ('REQUEST_SUBMITTED','UNDER_SHOP_REVIEW','SPECS_VERIFICATION','QUOTATION_PREPARED','AWAITING_CUSTOMER_APPROVAL','AWAITING_ADVANCE','ADVANCE_VERIFICATION','CONVERTED_TO_ORDER','REJECTED_CLOSED')`, `request_submitted_at (timestamptz NOT NULL DEFAULT now())`, `specs_verified_at`, `specs_verified_by`, `rejection_reason` | Holds Stages 1–7. `request_submitted_at` is permanently distinct from `orders.official_order_at`. |
| `quotations` | `id (PK)`, `order_request_id (FK)`, `customer_id (FK)`, `current_revision_id (FK nullable)`, `created_at` | Header grouping revisions for a request. |
| `quotation_revisions` | `id (PK)`, `quotation_id (FK)`, `revision_number (int)`, `status ('DRAFT','PUBLISHED','ACCEPTED','CHANGE_REQUESTED','SUPERSEDED','REJECTED')`, `metal_rate_id (FK metal_rates)`, `gold_rate_snapshot_inr`, `silver_rate_snapshot_inr`, `metal_type`, `metal_purity_ppt`, `estimated_metal_weight_g`, `wastage_percent`, `wastage_weight_g`, `wastage_amount_inr`, `making_charge_type`, `making_charges_inr`, `gemstone_charges_inr`, `ad_diamond_charges_inr`, `other_labour_charges_inr`, `discount_inr`, `gst_config_snapshot (jsonb)`, `gst_amount_inr`, `gross_total_inr`, `gold_advance_applied_fine_g`, `gold_advance_valuation_inr`, `silver_advance_applied_fine_g`, `silver_advance_valuation_inr`, `cash_advance_applied_inr`, `net_payable_inr`, `min_advance_policy_snapshot (jsonb)`, `change_request_note`, `published_at`, `customer_accepted_at`, `created_by`, `created_at` | `UNIQUE(quotation_id, revision_number)`. Trigger locks all financial/rate columns once `status != 'DRAFT'`. |
| `orders` | `id (PK)`, `order_number (unique)`, `order_request_id (FK UNIQUE)`, `accepted_quotation_revision_id (FK UNIQUE)`, `customer_id (FK)`, `current_stage (enum order_stage_21)`, `requires_cad (bool)`, `requires_stone_setting (bool)`, `advance_override_used (bool)`, `advance_override_reason`, `qr_token_hash (unique)`, `official_order_at (timestamptz NOT NULL DEFAULT now())`, `ready_for_pickup_at`, `handed_over_at`, `handover_customer_ack_at`, `completed_at`, `created_by_owner (FK)` | Created **only** by `confirm_official_order` RPC after advance validation. `official_order_at` is immutable. |
| `order_stage_history` | `id (PK)`, `order_id (FK)`, `from_stage`, `to_stage`, `is_skipped (bool)`, `skip_reason`, `notes`, `actor_id`, `transitioned_at (timestamptz NOT NULL DEFAULT now())` | Append-only history across the 21 stages. |
| `production_jobs` | `id (PK)`, `order_id (FK UNIQUE)`, `artisan_notes`, `expected_gross_weight_g`, `final_gross_weight_g`, `final_deductible_stone_weight_g`, `final_ad_stone_weight_g`, `final_net_metal_weight_g`, `actual_wastage_g`, `reconciled_at`, `reconciled_by` | `final_net_metal_weight_g` never deducts `final_ad_stone_weight_g`. |

### 3.6 CAD Management

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `cad_jobs` | `id (PK)`, `cad_job_code (unique)`, `order_id (FK nullable)`, `order_request_id (FK nullable)`, `ai_variant_id (FK nullable)`, `designer_name_label`, `requirements_json (jsonb)`, `generation_mode ('ALGORITHMIC_3DM','MANUAL_CAD_REQUIRED')`, `status ('CREATED','SEED_READY','WITH_DESIGNER','UNDER_OWNER_REVIEW','AWAITING_CUSTOMER_APPROVAL','APPROVED_LOCKED')`, `locked_revision_id (FK nullable)`, `created_at` | Operational assignment to external Rhino designer; no staff login required. |
| `cad_revisions` | `id (PK)`, `cad_job_id (FK)`, `revision_number (int)`, `file_3dm_path`, `file_3dm_sha256`, `preview_images (jsonb)`, `secondary_exports (jsonb)`, `validation_status ('PENDING','EDITABLE_CAD_VERIFIED','MESH_ONLY_NOT_EDITABLE','VALIDATION_FAILED')`, `validation_report (jsonb)`, `designer_notes`, `owner_notes`, `customer_approved_at`, `is_locked (bool)`, `locked_at`, `uploaded_at` | `UNIQUE(cad_job_id, revision_number)`. Locked revision cannot be overwritten. |

### 3.7 Separated Gold, Silver, Cash & Gemstone Ledgers

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `customer_metal_accounts` | `id (PK)`, `customer_id (FK)`, `metal_type ('GOLD','SILVER')`, `available_fine_g (numeric(14,4) CHECK >= 0)`, `allocated_fine_g (numeric(14,4) CHECK >= 0)`, `issued_fine_g (numeric(14,4) CHECK >= 0)`, `unreconciled_unused_fine_g (numeric(14,4) CHECK >= 0)`, `updated_at` | `UNIQUE(customer_id, metal_type)`. Updated **only** inside ledger RPCs with `SELECT ... FOR UPDATE`; direct updates rejected by trigger. |
| `gold_ledger_entries` | `id (PK)`, `entry_number (unique)`, `customer_id (FK)`, `order_id (FK nullable)`, `entry_type`, `state_tag`, `physical_weight_g (numeric(14,4))`, `karat_label`, `tested_purity_ppt (numeric(6,2))`, `fine_gold_equiv_g (numeric(14,4))`, `signed_available_delta_g (numeric(14,4))`, `owner_confirmed_by (FK owners)`, `owner_confirmed_at`, `customer_ack_at`, `customer_ack_method`, `reason`, `notes`, `reversal_of_entry_id (FK self)`, `idempotency_key (unique)`, `recorded_at (timestamptz NOT NULL DEFAULT now())` | Strictly immutable (`BEFORE UPDATE OR DELETE` trigger fails). |
| `order_gold_allocations` | `id (PK)`, `order_id (FK)`, `customer_id (FK)`, `allocated_fine_g`, `issued_fine_g`, `consumed_fine_g`, `recovered_unused_fine_g`, `carried_forward_fine_g`, `returned_fine_g`, `updated_at` | Check constraints enforce `consumed + recovered_unused <= issued <= allocated` and `carried_forward + returned <= recovered_unused`. |
| `silver_ledger_entries` | Mirror of `gold_ledger_entries` for silver (`fine_silver_equiv_g`, `silver_purity_ppt`). | Completely separate table; never merged with gold. |
| `order_silver_allocations` | Mirror of `order_gold_allocations` for silver. | Completely separate allocation tracking. |
| `cash_ledger_entries` | `id (PK)`, `receipt_number (unique)`, `customer_id (FK)`, `order_id (FK nullable)`, `order_request_id (FK nullable)`, `entry_type ('ADVANCE_RECEIPT','INSTALLMENT_RECEIPT','FINAL_SETTLEMENT','REFUND_DISBURSEMENT','REVERSAL_ADJUSTMENT')`, `payment_method ('CASH','SHOP_COUNTER_UPI','SHOP_BANK_TRANSFER','CHEQUE')`, `amount_inr (numeric(14,2) CHECK (amount_inr > 0))`, `signed_balance_delta_inr (numeric(14,2))`, `physical_received_at`, `owner_verified_by (FK owners)`, `owner_verified_at`, `reversal_of_entry_id (FK self)`, `notes`, `idempotency_key (unique)`, `recorded_at` | Strictly immutable. Physical verification by owner mandatory. |
| `invoices` | `id (PK)`, `invoice_number (unique)`, `order_id (FK)`, `customer_id (FK)`, `quotation_revision_id (FK)`, `reconciliation_snapshot (jsonb)`, `tax_breakdown (jsonb)`, `total_payable_inr`, `total_paid_inr`, `balance_due_inr`, `pdf_storage_path`, `issued_at`, `issued_by` | Immutable once issued; corrections issue a credit/debit note. |
| `customer_gemstone_lots` | `id (PK)`, `lot_code (unique)`, `customer_id (FK)`, `order_id (FK nullable)`, `order_request_id (FK nullable)`, `stone_category ('NATURAL_PRECIOUS','SEMI_PRECIOUS','AD_DIAMOND','SYNTHETIC_OTHER')`, `stone_name`, `is_weight_deductible (bool NOT NULL)`, `received_count (int)`, `individual_weights_note`, `total_weight_ct (numeric(12,4))`, `total_weight_g (numeric(12,4))`, `condition_on_receipt`, `photo_paths (jsonb)`, `received_at`, `owner_verified_by`, `owner_verified_at`, `issued_qty (int)`, `issued_weight_g`, `consumed_qty (int)`, `consumed_weight_g`, `unused_qty (int)`, `unused_weight_g`, `returned_qty (int)`, `returned_weight_g` | `CHECK (stone_category <> 'AD_DIAMOND' OR is_weight_deductible = FALSE)`. No certificate/quality document fields! |
| `gemstone_custody_events` | `id (PK)`, `lot_id (FK)`, `event_type ('RECEIVED','ISSUED','CONSUMED','UNUSED_RECOVERED','RETURNED','REVERSED')`, `qty_delta (int)`, `weight_g_delta (numeric(12,4))`, `actor_id`, `customer_ack_at`, `notes`, `idempotency_key (unique)`, `recorded_at` | Append-only custody movement log. |

### 3.8 Refunds, Inventory, Repairs, Warranties, Notifications & Audit

| Table | Key Columns | Constraints & Notes |
|---|---|---|
| `cancellation_refund_requests` | `id (PK)`, `order_id (FK)`, `requested_by_customer_id (FK)`, `reason`, `order_stage_at_request`, `issued_consumed_summary (jsonb)`, `cad_labour_deduction_inr`, `gold_disposition ('CARRY_FORWARD','PHYSICAL_RETURN','NONE')`, `silver_disposition`, `cash_refund_inr`, `status ('PENDING_OWNER_REVIEW','APPROVED_EXECUTED','REJECTED')`, `customer_ack_at`, `owner_decided_by`, `owner_decided_at`, `decision_notes` | Never auto-refunds; execution triggers audited reversal ledger entries. |
| `shop_inventory_items` / `shop_inventory_movements` | `id`, `sku`, `item_type ('FINE_GOLD_STOCK','FINE_SILVER_STOCK','ALLOY','WAX_MOULD','CONSUMABLE')`, `qty`, `weight_g`, `updated_at` | Strictly shop-owned material; isolated from customer custody & customer metal balances. |
| `repairs_alterations` | `id (PK)`, `service_number (unique)`, `customer_id (FK)`, `original_order_id (FK nullable)`, `item_description`, `service_type ('REPAIR','ALTERATION','WARRANTY_CLAIM')`, `status ('REQUESTED','RECEIVED_AT_SHOP','IN_PROGRESS','READY_FOR_PICKUP','HANDED_OVER','CLOSED')`, `owner_notes`, `requested_at`, `handed_over_at`, `customer_ack_at` | Linked to original order where applicable. |
| `warranties` | `id (PK)`, `order_id (FK UNIQUE)`, `customer_id (FK)`, `starts_at`, `ends_at`, `service_terms_en`, `service_terms_hi`, `covered_services`, `exclusions`, `issued_by`, `created_at` | Read-only to owning customer. |
| `notifications` | `id (PK)`, `recipient_role ('CUSTOMER','OWNER')`, `customer_id (FK nullable)`, `title_en`, `title_hi`, `body_en`, `body_hi`, `deep_link`, `is_read (bool)`, `push_dispatched_at`, `created_at` | In-app history stores localized details; FCM push omits PII/balances. |
| `audit_logs` | `id (PK)`, `actor_id`, `actor_role ('OWNER','CUSTOMER','SYSTEM')`, `app_client`, `action`, `resource_type`, `resource_id`, `before_state (jsonb)`, `after_state (jsonb)`, `ip_address`, `correlation_id`, `created_at` | Append-only immutable security & business audit trail. |
| `idempotency_keys` | `key (PK uuid)`, `actor_id`, `endpoint`, `request_hash`, `response_json (jsonb)`, `created_at` | Prevents duplicate execution on retries. |
| `backup_verification_logs` | `id (PK)`, `backup_id`, `backup_type ('DB_SNAPSHOT','STORAGE_SYNC')`, `backup_at`, `restore_tested_at`, `restore_status ('UNVERIFIED','PASSED','FAILED')`, `checksum_verified (bool)`, `notes` | Surfaceable in Shop App Settings -> Backups. |

---

## 4. Essential Indexes & Triggers (Summary)

- **Indexes:** Composite B-Tree indexes on `(customer_id, recorded_at DESC)` across all ledger tables; `(order_id)` across allocations and history; partial index on `designs (category_id, sort_order) WHERE publication_status IN ('PUBLISHED', 'COMING_SOON')`; unique `idempotency_key` indexes.
- **Immutability Triggers:** Shared PL/pgSQL trigger function `fn_reject_immutable_mutation()` attached `BEFORE UPDATE OR DELETE` on ledger, custody, audit, stage-history, and consent tables.
- **Concurrency Locks:** All ledger & official-order RPCs acquire `SELECT * FROM customer_metal_accounts WHERE customer_id = $1 FOR UPDATE` in canonical order `(GOLD, SILVER)` to eliminate deadlocks and race conditions.
