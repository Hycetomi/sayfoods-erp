Software Requirements Document (SRD): Sayfoods Integrated ERP
Version: 1.0
Target Architecture: Django 5.2 LTS + Django REST Framework + PostgreSQL | Next.js (TypeScript)
Scope: Multi-Branch Inventory, Universal Bulk-to-Pack Processing, B2B/B2C Sales, Auto-FIFO Accounting, HR/Payroll & Automated Reporting
1. Executive Summary
The Sayfoods Integrated ERP is a custom, end-to-end enterprise resource planning system engineered to unify Sayfoods' multi-branch B2C and B2B operations. While standard retail products follow a straightforward buy-and-sell flow, Sayfoods' core operational complexity lies in multi-farm egg procurement, multi-tier repackaging (x6, x12, x15, x20, x24, x30 crates into master cartons), breakage/spoilage tracking, packaging material costing, and lump-sum B2B credit settlements.

To future-proof the business as it scales into in-house production (e.g., palm oil) and externally sourced bulk dry goods (e.g., garri, flours), the system abstracts egg sorting into a Universal Bulk-to-Pack Engine backed by a single PostgreSQL ledger. Every transaction is stamped by branch (location_id) to deliver both branch-level and consolidated company Profit & Loss (P&L) reporting without double-counting internal transfers.
2. User Roles & Access Control (RBAC)
Data isolation is enforced server-side in Django REST Framework via custom permission classes and queryset scoping tied to user.role and user.assigned_location_id.

Capability
Branch Sales Rep
HQ Manager
Admin
Data Visibility
Assigned branch only
Both branches
Overall (Consolidated + Per-Branch)
Catalog & Repackaging
View branch-enabled SKUs only
Manage stock, sorting runs & BOMs across both
Full access + branch capability toggles
Sales & Invoicing
Create/view orders for own branch
Create/view orders for both branches
Full access + credit limit overrides & voids
Customer Payments
Log Bank Transfer/POS (Pending)
Log & review payments across both
Confirm/Reject transfers + Cash override
Inter-Branch Transfers
Initiate & receive for own branch
Initiate & receive across both branches
Full access + audit review
Suppliers & Expenses
Log daily branch expenses (optional)
Log farm intake, supplier bills & expenses
Approve supplier payouts & edit locked records
Staff & Payroll
None
Log absence fines, damages & advances
Full HR profiles, approve & mark payroll paid
Financials & Reports
None (no COGS or P&L access)
Operational stock dashboards only
Full P&L, Farm Scorecard & Auto-Reports

3. End-to-End User Flow
3.1 Master Operational User Flow Diagram (Mermaid)
flowchart TD
    subgraph Intake [1. Procurement & Production]
        A1[External Purchase: Farms / Garri / Packaging] -->|Logs Supplier Payable| B1[(Bulk Batch / Packaging Stock)]
        A2[In-House Production: Palm Oil] -->|Inputs + Labor / Yield| B1
    end

    subgraph Processing [2. Universal Bulk-to-Pack Engine - HQ Only]
        B1 --> C1[Processing / Sorting Run]
        C1 -->|Deducts Base Units + BOM Packaging| D1[Finished SKUs: Cartons / Bottles / Pouches]
        C1 --> D2[Salvage Stock: Cracked Eggs]
        C1 --> D3[Spoilage / Spillage Write-Off]
    end

    subgraph Transfers [3. Multi-Branch Logistics]
        D1 <-->|Inter-Branch Transfer at Cost| E1[Branch 2 Stock: Open Crates / Allowed SKUs]
        E1 -.->|In-Transit Breakage| D2
        E1 -.->|In-Transit Spoilage| D3
    end

    subgraph Sales [4. Unified B2B & B2C Sales]
        D1 --> F1[B2B / B2C Order & Invoice]
        E1 --> F1
        D2 --> F1
        F1 -->|B2B Debit| G1[(Customer Running Ledger)]
        F1 -->|Rare Return| R1{Return Resolution}
        R1 -->|Default| R2[Replacement: Deduct Stock + Log Replacement COGS]
        R1 -->|Option| R3[Credit Note / Refund]
        R3 --> G1
    end

    subgraph Payments [5. Anti-Theft Payments & Auto-FIFO]
        G1 --> P1[Rep Logs Transfer + Proof]
        P1 --> P2{Admin Bank Verification}
        P2 -->|Confirmed| P3[Auto-FIFO Allocates Oldest Unpaid Invoices]
        P2 -->|Rejected| P4[Flagged for Audit]
    end

    subgraph Finance [6. Finance, Payroll & Auto-Reports]
        H1[Operating Expenses] --> I1[(Consolidated & Branch P&L)]
        H2[Staff Payroll - Fines/Advances] --> I1
        P3 --> I1
        D3 --> I1
        I1 -->|APScheduler Cron| J1[Frozen Weekly/Monthly/Quarterly/Annual Reports]
        J1 --> J2[Admin Notification + PDF/CSV Export]
    end
3.2 Step-by-Step Operational Workflows
Procurement & Intake:
External Purchase: Manager logs farm egg deliveries, garri purchases, or packaging restocks (plastic crates, stickers, master cartons, bottles). The system calculates unit cost per base unit (piece, ml, gram) and credits the supplier's Accounts Payable ledger.
In-House Production: Manager logs raw inputs, energy/fuel, and direct labor alongside final yield (e.g., liters of palm oil) to generate a source-agnostic BulkBatch with an exact cost per ml.
Sorting & Repackaging Run (HQ Only):
Manager selects one or more bulk batches (supporting mixed-farm weighted-average costing) and records outputs: Finished SKUs, Salvage (Cracked Eggs), and Spoilage.
The system validates that all input base units are accounted for, automatically deducts packaging materials based on each SKU's Bill of Materials (BOM), and locks in the True COGS per finished unit.
Inter-Branch Transfers:
Either branch can dispatch stock to the other (e.g., Branch 2 sending open crates back to HQ when HQ runs low for packaging).
Stock moves as In-Transit at its original batch cost (zero revenue/profit). Upon arrival, the receiving branch logs good quantity received plus any in-transit cracks or spoilage.
Sales, Invoicing & Credit Controls:
Every SKU has allow_b2b and allow_b2c toggles plus retail/wholesale price tiers. Branch 2 only sees SKUs enabled in BranchSKUConfig.
Confirming an order deducts branch stock, snapshots unit_price and unit_cogs onto each line item, and debits the customer's running ledger. Orders exceeding a B2B client's credit_limit require Admin override.
Anti-Theft Payment Logging & Auto-FIFO:
Sales Reps and Managers can only log Bank Transfer or POS payments (Cash is restricted to Admin override) with mandatory bank reference, sender name, and receipt upload.
Payments start as PENDING. Once Admin confirms the bank alert, the payment status flips to CONFIRMED, the customer's running balance drops, and Auto-FIFO automatically settles the client's oldest unpaid invoices first (storing any overpayment as unallocated_credit).
Customer Returns:
Defaults to Replacement (customer ledger unchanged; replacement stock deducted; COGS logged as Replacement Cost). Optional Credit Note / Refund reduces the customer's ledger balance. Returned goods are routed to Restock, Salvage, or Spoilage.
Expenses, Staff Deductions & Payroll:
Managers log branch-tagged operating expenses and staff deductions (Absence Fine, Damage Deduction, Salary Advance).
At month-end, the system computes Net Pay = Base Salary - Approved Deductions. Admin approves and marks payroll as paid.
Automated Period-End Reporting:
At the close of every Week, Month, Quarter, and Year, a scheduled job compiles a frozen JSON snapshot (P&L, Cash Flow, AR/AP, Farm Scorecard, Top SKUs) and triggers an Admin notification.
4. Functional Requirements
4.1 Core & HR Module (core)
FR-1.1: Support multiple locations with configurable can_repackage flags.
FR-1.2: Enforce 3-tier RBAC (Admin, HQ Manager, Branch Sales Rep) with strict branch-level query isolation for Branch Sales Reps.
FR-1.3: Store full staff profiles (contact, address, DOB, guarantor details, hire date, employment status, base salary, and bank payout details), including non-system staff (drivers, sorters).
4.2 Inventory & BOM Module (inventory)
FR-2.1: Track raw commodities in smallest measurable base units (piece, ml, gram).
FR-2.2: Manage consumable packaging inventory with low-stock reorder thresholds.
FR-2.3: Define multi-item BOM recipes per finished SKU (e.g., 1 Carton of x12 Eggs = 288 eggs + 24 crates + 24 stickers + 1 master carton).
FR-2.4: Control channel availability (allow_b2b, allow_b2c), tiered pricing, and per-branch SKU visibility (BranchSKUConfig).
4.3 Operations Module (operations)
FR-3.1: Support source-agnostic BulkBatch intake for both external supplier purchases and in-house production runs.
FR-3.2: Execute atomic multi-batch ProcessingRun transactions with weighted-average COGS calculation, automatic BOM packaging deduction, and salvage/spoilage tracking.
FR-3.3: Manage two-step StockTransfer workflows (IN_TRANSIT to RECEIVED) with in-transit salvage/spoilage logging and cost continuity.
FR-3.4: Provide Admin-approved StockAdjustment records with mandatory reason codes (Stocktake Variance, Break-Pack, Unlogged Breakage, Suspected Theft).
4.4 Sales & Ledger Module (sales)
FR-4.1: Maintain a unified B2B/B2C customer directory with payment terms (POD, Bi-Weekly, Monthly, Pay-As-You-Sell) and optional credit limits.
FR-4.2: Never hard-delete financial records; support Admin-controlled VOIDED status with automatic inventory and ledger reversal plus mandatory void reason.
FR-4.3: Enforce two-step bank transfer verification (PENDING to CONFIRMED/REJECTED) and automatic FIFO invoice allocation upon confirmation.
FR-4.4: Generate downloadable Customer Account Statements and Invoices (PDF) showing running balances.
4.5 Finance, Payroll & Reporting Module (finance)
FR-5.1: Track Supplier Accounts Payable and payouts (mirroring Customer Ledgers).
FR-5.2: Record branch-tagged operating expenses with receipt uploads.
FR-5.3: Auto-calculate monthly payroll net pay from base salary minus logged fines, damages, and salary advances.
FR-5.4: Automatically generate frozen GeneratedReport snapshots for Weekly, Monthly, Quarterly, and Annual cycles and notify Admin accounts.
5. System Architecture & Technical Stack
5.1 System Architecture Diagram (Mermaid)
flowchart LR
    subgraph Client [Frontend - Vercel]
        Next[Next.js App Router + TypeScript]
        UI[Tailwind CSS + shadcn/ui]
        State[TanStack Query + Table + Zod]
        Next --- UI
        Next --- State
    end

    subgraph Backend [Python API Server - Railway / Render / VPS]
        DRF[Django 5.2 LTS + DRF]
        Services[ERP Service Layer: Auto-FIFO, BOM, COGS]
        Sched[APScheduler: Period-End Cron Jobs]
        PDF[WeasyPrint: HTML-to-PDF Engine]
        DRF --- Services
        DRF --- Sched
        DRF --- PDF
    end

    subgraph Data [Data & External Services]
        PG[(PostgreSQL Database)]
        R2[(Cloudflare R2: Transfer & Expense Receipts)]
        Resend[Resend API: Report & Statement Emails]
    end

    Next <-->|HTTPS / JSON REST + JWT| DRF
    DRF <-->|Django ORM + Atomic Transactions| PG
    Sched -->|Writes Frozen Snapshots| PG
    DRF -->|Pre-signed Uploads| R2
    Sched -->|Triggers Alerts| Resend
    DRF -->|Emails PDFs| Resend
5.2 Technical Stack Breakdown
Layer
Selected Tool
Rationale
Frontend Framework
Next.js (App Router + TypeScript)
Strong routing, middleware for role-based redirects, and seamless Vercel deployment.
UI & Data Tables
Tailwind CSS + shadcn/ui + TanStack Table/Query
Editorial minimalist UI with full control over dense ledger tables, filtering, and live cache invalidation.
Form Validation
React Hook Form + Zod
Enforces strict client-side validation on multi-line sorting runs (inputs must equal outputs) before submission.
Backend Framework
Django 5.2 LTS + Django REST Framework (DRF)
ModelViewSet eliminates repetitive CRUD boilerplate across ~15 supporting tables; custom APIView + service functions handle complex accounting cleanly.
Database
PostgreSQL
Strict ACID compliance, Decimal precision, and relational integrity required for financial ledgers.
File Storage
Cloudflare R2
S3-compatible object storage with zero egress fees for bank transfer screenshots and expense receipts.
Scheduled Jobs
APScheduler
Runs Weekly/Monthly/Quarterly/Annual report generation directly inside the Python environment with zero extra infrastructure.
PDF Generation
WeasyPrint
Renders clean HTML/CSS templates directly into vector PDFs on the Python server for B2B invoices, statements, and reports.
Email & Alerts
In-App Notifications + Resend
Instant Admin notification badges for ready reports and pending transfers, backed by reliable transactional email.

6. Database Schema & Entity-Relationship Diagram (ERD)
6.1 Core Entity-Relationship Diagram (Mermaid)
erDiagram
    Location ||--o{ User : "scopes"
    Location ||--o{ StaffProfile : "employs"
    Location ||--o{ BulkBatch : "stores"
    Location ||--o{ FinishedStock : "holds"
    Location ||--o{ Order : "fulfills"
    Location ||--o{ OperatingExpense : "incurs"

    BaseMaterial ||--o{ ProductSKU : "measured_in"
    BaseMaterial ||--o{ BulkBatch : "tracks"
    ProductSKU ||--o{ SKUPackagingRecipe : "consumes"
    PackagingMaterial ||--o{ SKUPackagingRecipe : "used_in"

    Supplier ||--o{ BulkBatch : "supplies"
    Supplier ||--o{ SupplierPayment : "receives"

    ProcessingRun ||--|{ ProcessingRunInput : "draws_from"
    BulkBatch ||--o{ ProcessingRunInput : "consumed_by"
    ProcessingRun ||--|{ ProcessingRunOutput : "produces"
    ProductSKU ||--o{ ProcessingRunOutput : "output_sku"

    Customer ||--o{ Order : "places"
    Order ||--|{ OrderItem : "contains"
    Order ||--o{ CustomerReturn : "has"
    Customer ||--o{ CustomerPayment : "submits"
    CustomerPayment ||--o{ PaymentAllocation : "auto_fifo"
    Order ||--o{ PaymentAllocation : "settled_by"

    StaffProfile ||--o{ StaffDeduction : "incurs"
    StaffProfile ||--o{ PayrollRecord : "paid_via"
6.2 Key Data Integrity & Accounting Rules
UUID Primary Keys: All tables use UUIDField to prevent ID enumeration and simplify API payloads.
Exact Decimal Precision: All monetary values use DecimalField(max_digits=14, decimal_places=2) and unit costs use DecimalField(max_digits=12, decimal_places=4). Floating-point arithmetic is strictly prohibited.
Protected Foreign Keys: All financial and inventory foreign keys use on_delete=models.PROTECT to prevent accidental cascade deletion of historical accounting records.
Immutable Snapshots: OrderItem snapshots unit_price_snapshot and unit_cogs_snapshot at checkout; ProcessingRunInput snapshots unit_cost_snapshot. Subsequent catalog price updates never alter historical invoices or past P&L reports.
Atomic Transactions: Every multi-table mutation (Sorting Run, Inter-Branch Receipt, Order Confirmation, Payment Verification + Auto-FIFO) executes inside django.db.transaction.atomic() with select_for_update() row locking on stock and ledger rows to prevent race conditions.
7. Key Sequence Diagram: Anti-Theft Payment & Auto-FIFO (Mermaid)
sequenceDiagram
    actor Rep as Branch Sales Rep
    participant API as Django DRF API
    participant DB as PostgreSQL
    actor Admin as Admin

    Rep->>API: POST /payments (Amount, Bank Ref, Sender, Receipt URL)
    API->>DB: Save CustomerPayment (status=PENDING)
    API-->>Admin: Trigger Notification ("Pending Transfer Verification")

    Admin->>API: Review Bank Alert & Receipt Screenshot
    Admin->>API: POST /payments/{id}/verify (action=CONFIRM)

    rect rgb(240, 248, 255)
        Note over API,DB: transaction.atomic() + select_for_update()
        API->>DB: Mark CustomerPayment CONFIRMED
        API->>DB: Fetch Customer's UNPAID/PARTIAL Orders (ORDER BY created_at ASC)
        loop While payment_remaining > 0 and unpaid orders exist
            API->>DB: Create PaymentAllocation record
            API->>DB: Update Order.amount_allocated & payment_status (PARTIAL/PAID)
        end
        API->>DB: Store any leftover amount in CustomerPayment.unallocated_credit
    end

    API-->>Admin: 200 OK (Updated Customer Running Balance & Aging)
8. Non-Functional Requirements (NFRs)
Security & Authentication: JWT-based authentication (access + refresh tokens) with role and branch claims validated on every request. All API traffic encrypted via HTTPS/TLS; receipt uploads use short-lived pre-signed Cloudflare R2 URLs.
Auditability: Every financial record logs created_by, created_at, verified_by, or voided_by with mandatory reason fields for voids and stock adjustments.
Performance: Standard CRUD endpoints respond in under 200ms. Period-end reports are pre-computed asynchronously into GeneratedReport.snapshot_data so Admin dashboard loads remain instantaneous regardless of historical transaction volume.
Reliability & Backups: Automated daily PostgreSQL backups with point-in-time recovery (PITR) enabled on the database host.
Usability: Responsive web interface optimized for desktop use at HQ and mobile/tablet use for Branch 2 Sales Reps logging orders and uploading transfer receipts on the floor.

9. Deployment, Containerization & Scaling Strategy (Docker & Kubernetes)
Docker is used from Day 1 for both local development and production deployment. Kubernetes is intentionally deferred until major multi-tenant or enterprise scale is reached.
9.1 When to Use Docker: Immediately (Day 1)
Docker packages the application and its OS-level dependencies into a single portable container so it runs identically across development laptops and production servers.
Local Development (Docker Compose): Spin up the Django API and PostgreSQL database together with a single docker compose up command.
WeasyPrint & System Libraries: Because the ERP uses WeasyPrint for PDF generation (which relies on Linux C libraries such as Pango and Cairo), Docker eliminates OS-specific installation issues across Windows, macOS, and Linux.
Production Deployment: Ship the exact same Docker image to Railway, Render, or a single Ubuntu VPS running Docker Compose. For production accounting data, pair the app container with a managed PostgreSQL host (or configure persistent Docker volumes, shm_size, and automated pg_dump backups to Cloudflare R2).
9.2 When to Use Kubernetes: Major Scale Only (Not at Launch)
Kubernetes is a container orchestrator designed to manage dozens or hundreds of containers across multiple servers with automated failover, load balancing, and horizontal auto-scaling. For an internal ERP serving 2 branches, Kubernetes introduces unnecessary DevOps overhead.
Kubernetes should only be introduced if the system reaches one of the following milestones:
Multi-Tenant SaaS Expansion: Productizing the ERP for hundreds of external agro/food businesses with unpredictable traffic spikes requiring horizontal auto-scaling across multiple servers.
Microservices Split: Breaking the Django monolith into independently scaled services (e.g., a dedicated PDF-rendering farm, real-time POS ingestion, and background analytics workers).
Strict High-Availability SLAs: Business requirements where even brief deployment downtime is unacceptable, requiring multi-node self-healing and zero-downtime rolling clusters.
9.3 Practical Scaling Roadmap for Sayfoods
Phase 1 — Launch & 2–10 Branches: Docker + Docker Compose (on a VPS) or Docker on Railway/Render + Managed PostgreSQL.
Phase 2 — Mid-Scale (Heavy B2B/POS Load): Vertically scale the primary server and move background jobs (reports and PDFs) into a separate Docker container running Celery + Redis.
Phase 3 — Enterprise / SaaS Scale: Migrate the existing Docker containers into a managed Kubernetes cluster (e.g., EKS, GKE, or DigitalOcean Kubernetes) without rewriting application code.
