# Application Navigation Maps — Customer & Shop Apps

**Document Status:** Phase 0 Baseline  
**Scope:** Route Topology, Guard Rules, and Screen Inventory for Both Flutter Targets

---

## 1. Customer Application Navigation Map (`apps/customer_app`)

### 1.1 Auth & Consent Entry Flow

```mermaid
flowchart TD
    SPLASH["Splash Screen\n(atul_molders_primary.png + Language Check)"] --> LANG{"Language Set?"}
    LANG -->|No| LANG_SEL["Language Selector\n(English / हिन्दी)"]
    LANG -->|Yes| SESSION{"Active Session?"}
    LANG_SEL --> SESSION

    SESSION -->|"No (Guest Mode Allowed)"| SHELL["Customer Main Shell\n(5 Bottom Tabs)"]
    SESSION -->|"Yes — Check Consent"| CONSENT_CHK{"Required Consent\n& Profile Complete?"}
    CONSENT_CHK -->|Yes| SHELL
    CONSENT_CHK -->|No| ONBOARD["Registration & Consent Gate"]

    subgraph AuthGate["OTP & DPDP Gate (Triggered on Protected Action or Login)"]
        LOGIN["Mobile OTP Entry (+91)"] --> OTP["6-Digit OTP Verification\n(Resend Cooldown + Rate Limit)"]
        OTP --> CONSENT["Granular Privacy & Consent Screen\n1. Privacy Policy Ack\n2. Terms Acceptance\n3. Required Data Processing Consent\n4. Optional Marketing Consent"]
        CONSENT -->|"Rejects Required Consent"| GUEST_ONLY["Account Not Created\nReturn to Guest Catalogue"]
        CONSENT -->|"Accepts Required Consent"| SHOP_PROFILE["Shop Profile Form\nName, Shop Name, Shop Address,\nCity, State, PIN, Country (India)"]
        SHOP_PROFILE --> SHELL
    end
```

### 1.2 Customer Main Shell (5 Primary Tabs)

| Tab | Root Route | Child Routes & Screens | Guest Access | Authenticated Customer Access |
|---|---|---|---|---|
| **1. Home** | `/home` | Featured Collections, Owner Banners, Announcements (`/announcements/:id`), Shop Info & Counter Hours (`/shop-info`), Quick Metal Rate Disclaimer | Full Read | Full Read |
| **2. Explore** | `/explore` | Category Grid, Search & Filters (Metal/Purity/Category), Design Detail (`/explore/design/:id` — shows approximate weight range + "Estimate Only"), Compare Selected (`/explore/compare`), Favourites (`/explore/favourites`), Recently Viewed | Browse & Compare | + Save Favourites, Submit Design Enquiry (`/enquiries/new`) |
| **3. AI Studio** | `/ai-studio` | AI Concept Consent Notice (first use), Prompt & Reference Builder, 2–4 Generated Variants (`/ai-studio/session/:id`), Follow-up Edit Instructions, Saved AI Concepts, Submit AI Concept as Custom Request | **Blocked** (prompts OTP login) | Full Access (rate-limited, clearly labelled `AI CONCEPT ONLY`) |
| **4. My Orders** | `/orders` | Tabs: *Requests & Quotes* / *Active Orders* / *History*; Request Detail (`/orders/request/:id`), Quotation Revision Viewer & Accept/Request-Change (`/orders/quote/:revId`), Official Order 21-Stage Tracker (`/orders/order/:id`), CAD Preview & Approval (`/orders/order/:id/cad/:revId`), Pickup & Handover Confirmation (`/orders/order/:id/pickup`), Cancellation Request, Repairs & Warranty (`/orders/repairs`) | **Blocked** | Own Records Only (RLS) |
| **5. Profile** | `/profile` | Shop Profile & Address Edit, Measurement Profiles (`/profile/measurements`), **Gold Balance Statement** (`/profile/ledgers/gold`), **Silver Balance Statement** (`/profile/ledgers/silver`), **Cash Payment History** (`/profile/ledgers/cash`), **Gemstone Custody & Returns** (`/profile/gemstones`), **Invoices & Receipts** (`/profile/invoices`), Notifications (`/profile/notifications`), Language Switch (EN/HI), Mobile Number Change, Consent Management & Withdrawal, Privacy Export & Account Deletion (`/profile/privacy`) | Login CTA + Privacy/Terms/Shop Info only | Own Records Only |

---

## 2. Shop Application Navigation Map (`apps/shop_app` — Android Only)

### 2.1 Owner Security Gate

```mermaid
flowchart TD
    SA_SPLASH["Shop Splash\n(atul_molders_primary.png)"] --> DEV_CHK{"Trusted Device\nRegistered?"}
    DEV_CHK -->|No| OWNER_LOGIN["Owner Credentials Login\n(No Public Signup)"]
    OWNER_LOGIN --> MFA["TOTP MFA Challenge (aal2)"]
    MFA --> BIND_DEV["Register / Verify Trusted Device\n+ Set Local Biometric/PIN Lock"]
    DEV_CHK -->|Yes| BIO_LOCK["Local App Unlock\n(Biometric / PIN)"]
    BIO_LOCK --> SESSION_CHK{"Valid Owner JWT\n+ Active Device?"}
    SESSION_CHK -->|No| OWNER_LOGIN
    SESSION_CHK -->|Yes| SHOP_SHELL["Shop Control Centre\n(Responsive Rail / Bottom Bar + Module Drawer)"]
```

### 2.2 Shop Control Centre (All 13 Required Modules)

For Android phone & tablet ergonomics, the Shop App uses a **5-item Quick Bottom Bar** (*Dashboard*, *Orders*, *Customers*, *Workshop*, *More/Modules*) paired with a persistent **13-Module Navigation Drawer** (or permanent Navigation Rail on 10" shop tablets) giving 1-tap access to all 13 modules:

| # | Module | Root Route | Core Operational Screens |
|---|---|---|---|
| 1 | **Dashboard** | `/dashboard` | Action queues (New Requests, Pending Quotes, Pending Physical Advance Verification, Pending Gemstone Reconciliation, Ready for Pickup), Real Gold/Silver/Cash Daily Summaries, Alerts, Offline Outbox Indicator |
| 2 | **Orders** | `/orders` | Requests Inbox (`/orders/requests/:id`), Quotation Revision Builder (`/orders/quote-builder/:reqId`), **Official Order Confirmation Desk** (`/orders/confirm/:reqId`), Active Orders List, QR Scanner (`/orders/scan`), Final Settlement & Pickup Handover (`/orders/handover/:id`), Cancellation & Refund Approval (`/orders/refunds/:id`) |
| 3 | **Customers** | `/customers` | Customer Search, Customer 360° Profile (`/customers/:id` — Shop details, Orders, Quotes, Gold/Silver/Cash Balances, Gemstone Custody, Invoices, Repairs, Consent Audit Trail, Privacy Requests) |
| 4 | **Catalogue** | `/catalogue` | Design CRUD & Multi-Image Upload, Status Workflow (`Draft -> Published / Coming Soon / Temp Unavailable / Archived`), Categories Manager, Homepage Banners, Featured Collections, Customer Announcements |
| 5 | **Workshop** | `/workshop` | 21-Stage Production Board, Stage Transition & Skip Justification (`/workshop/job/:orderId`), Issue Material to Bench, Final Weight & Wastage Entry, Repairs/Alterations & Warranty Manager (`/workshop/repairs`) |
| 6 | **CAD Studio** | `/cad` | CAD Jobs Queue, Create CAD Job from Request/AI Concept, Download Reference / Seed `.3dm` for Rhino Laptop, Upload Revised `.3dm`, `.3dm` Automated Validation Report (7-Layer / NURBS vs Mesh Check), Revision History, Owner Lock & Customer Approval Dispatch |
| 7 | **Gold Ledger** | `/ledgers/gold` | Customer Gold Accounts, Verify Physical Gold Receipt (Weight + Tested Purity -> Fine-Gold Calc), Allocate to Order, Reconcile Surplus (Carry-Forward vs Physical Return), Reversal/Adjustment Entry (Audited Reason) |
| 8 | **Silver Ledger** | `/ledgers/silver` | Independent Silver Accounts, Verify Physical Silver Receipt, Allocate to Order, Reconcile Surplus (Carry-Forward vs Physical Return), Reversal/Adjustment Entry |
| 9 | **Gemstones** | `/gemstones` | Customer-Owned Gemstone Custody Intake, Condition Photos, Issue to Setting, Actual Consumption vs Unused, **Non-AD Deduction Calculator** (AD stones excluded from weight deduction), Physical Return & Customer Ack |
| 10 | **Payments** | `/payments` | Verify Physical Shop Cash Payment, Sequential Receipt Generator, Outstanding Balances Queue, Refund Disbursement Records, Invoice Generator |
| 11 | **Inventory** | `/inventory` | Shop-Owned Casting Alloy, Fine Metal Stock, Packaging, Wax/Rubber Mould Inventory (strictly separated from customer-owned custody & customer metal balances) |
| 12 | **Reports** | `/reports` | Order Metrics, Revenue vs Material Liability Statement, Gold/Silver Flow & Carry-Forward Summary, Advance & Receivables Report, Production Workload, Estimated vs Actual Profitability (explicitly labelled) |
| 13 | **Settings** | `/settings` | **Metal Rates Manager** (24K/22K/18K/Silver + Rate History), **Minimum Advance Policy & GST Config**, Customer-Visible Stage Labels, Policy/Terms EN+HI Versioning, Notification Templates, Trusted Devices & Login Activity, Security Audit Log Viewer, Backup & Restoration Verification Status, Offline Outbox Queue |
