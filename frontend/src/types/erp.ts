export type UserRole = "ADMIN" | "HQ_MANAGER" | "BRANCH_SALES_REP";

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  role_display: string;
  assigned_location: string | null;
  assigned_location_name: string | null;
  assigned_location_code: string | null;
  phone: string;
  is_active: boolean;
}

export interface Location {
  id: string;
  name: string;
  code: string;
  address: string;
  can_repackage: boolean;
  is_active: boolean;
}

export interface BaseMaterial {
  id: string;
  name: string;
  code: string;
  base_unit: "PIECE" | "ML" | "GRAM";
  base_unit_display: string;
}

export interface ProductSKU {
  id: string;
  name: string;
  sku_code: string;
  base_material: string;
  base_material_name: string;
  base_unit: string;
  base_units_per_sku: string;
  is_salvage: boolean;
  allow_b2b: boolean;
  allow_b2c: boolean;
  retail_price: string;
  wholesale_price: string;
  is_active: boolean;
}

export interface FinishedStock {
  id: string;
  location: string;
  location_name: string;
  location_code: string;
  product_sku: string;
  product_sku_name: string;
  product_sku_code: string;
  quantity_on_hand: string;
  weighted_avg_cogs?: string;
  updated_at: string;
}

export interface BulkBatch {
  id: string;
  batch_code: string;
  source_type: "EXTERNAL_PURCHASE" | "IN_HOUSE_PRODUCTION";
  location: string;
  location_name: string;
  base_material: string;
  base_material_name: string;
  supplier: string | null;
  supplier_name: string | null;
  initial_quantity: string;
  remaining_quantity: string;
  total_cost: string;
  unit_cost: string;
  received_at: string;
}

export interface ProcessingRun {
  id: string;
  run_code: string;
  location: string;
  location_name: string;
  base_material: string;
  base_material_name: string;
  status: "COMPLETED" | "VOIDED";
  spoilage_quantity: string;
  spoilage_cost: string;
  created_by_username: string;
  created_at: string;
}

export interface Customer {
  id: string;
  name: string;
  customer_type: "B2B" | "B2C";
  phone: string;
  email: string;
  address: string;
  payment_terms: "POD" | "BI_WEEKLY" | "MONTHLY" | "PAY_AS_YOU_SELL";
  credit_limit: string | null;
  assigned_location: string | null;
  assigned_location_name: string | null;
  outstanding_balance: string;
  is_active: boolean;
  created_at: string;
}

export interface CustomerLedgerEntry {
  id: string;
  date: string;
  entry_type: "ORDER" | "PAYMENT" | "CREDIT_NOTE" | "REFUND" | "REFUND_PAYOUT";
  reference: string;
  description: string;
  debit: string;
  credit: string;
  running_balance: string;
  status: string;
}

export interface CustomerLedger {
  customer_id: string;
  customer_name: string;
  credit_limit: string | null;
  total_invoiced: string;
  total_credited: string;
  outstanding_balance: string;
  unallocated_credit: string;
  entries: CustomerLedgerEntry[];
}

export interface OrderItem {
  id: string;
  product_sku: string;
  product_sku_code: string;
  product_sku_name: string;
  quantity: string;
  unit_price_snapshot: string;
  unit_cogs_snapshot?: string;
  line_total: string;
}

export interface Order {
  id: string;
  order_number: string;
  location: string;
  location_name: string;
  customer: string;
  customer_name: string;
  channel: "B2B" | "B2C";
  status: "CONFIRMED" | "VOIDED";
  payment_status: "UNPAID" | "PARTIAL" | "PAID";
  total_amount: string;
  amount_allocated: string;
  balance_due: string;
  credit_limit_overridden: boolean;
  created_by_username: string;
  items: OrderItem[];
  created_at: string;
}

export interface CustomerPayment {
  id: string;
  customer: string;
  customer_name: string;
  location: string;
  location_name: string;
  amount: string;
  unallocated_credit: string;
  payment_method: "BANK_TRANSFER" | "POS" | "CASH";
  bank_reference: string;
  sender_name: string;
  receipt_url: string;
  status: "PENDING" | "CONFIRMED" | "REJECTED";
  logged_by_username: string;
  verified_by_username: string | null;
  verified_at: string | null;
  rejection_reason: string;
  created_at: string;
}

export interface PnLSnapshot {
  scope: string;
  period_start: string;
  period_end: string;
  pnl: {
    gross_sales: string;
    credit_notes_refunds: string;
    net_revenue: string;
    cogs: string;
    spoilage_writeoff: string;
    gross_profit: string;
    operating_expenses: string;
    payroll_expense: string;
    net_profit: string;
  };
  cash_flow: {
    customer_collections: string;
    refunds_paid_out: string;
    supplier_payouts: string;
    operating_expenses: string;
    payroll_paid: string;
    salary_advances_disbursed: string;
    net_cash_flow: string;
  };
  top_skus: Array<{
    sku_code: string;
    name: string;
    units_sold: string;
    revenue: string;
  }>;
  farm_scorecard: Array<{
    supplier_id: string;
    supplier_name: string;
    total_quantity: string;
    total_cost: string;
    avg_unit_cost: string;
  }>;
}

export interface GeneratedReport {
  id: string;
  period_type: "WEEKLY" | "MONTHLY" | "QUARTERLY" | "ANNUAL";
  period_type_display: string;
  period_start: string;
  period_end: string;
  location: string | null;
  location_name: string;
  snapshot_data: PnLSnapshot;
  generated_at: string;
}

export interface Supplier {
  id: string;
  name: string;
  supplier_type: "FARM" | "COMMODITY" | "PACKAGING" | "OTHER";
  contact_person: string;
  phone: string;
  email: string;
  payable_balance: string;
  is_active: boolean;
}

export interface PackagingMaterial {
  id: string;
  name: string;
  sku_code: string;
  location: string;
  location_name: string;
  unit_of_measure: string;
  quantity_on_hand: string;
  weighted_avg_cost: string;
  reorder_threshold: string;
  is_low_stock: boolean;
}

export interface PackagingPurchase {
  id: string;
  purchase_code: string;
  location: string;
  location_name: string;
  packaging_material: string;
  packaging_material_name: string;
  supplier: string;
  supplier_name: string;
  quantity: string;
  total_cost: string;
  unit_cost: string;
  received_at: string;
}

export interface StockTransfer {
  id: string;
  transfer_code: string;
  from_location: string;
  from_location_name: string;
  to_location: string;
  to_location_name: string;
  product_sku: string;
  product_sku_code: string;
  product_sku_name: string;
  quantity_dispatched: string;
  unit_cost_snapshot: string;
  quantity_received_good: string | null;
  quantity_salvage: string;
  quantity_spoilage: string;
  status: "IN_TRANSIT" | "RECEIVED" | "VOIDED";
  received_at: string | null;
  notes: string;
  created_at: string;
}

export interface OperatingExpense {
  id: string;
  location: string;
  location_name: string;
  category:
    | "FUEL_ENERGY"
    | "TRANSPORT_LOGISTICS"
    | "RENT_UTILITIES"
    | "REPAIRS_MAINTENANCE"
    | "SUPPLIES"
    | "OTHER";
  category_display: string;
  description: string;
  amount: string;
  expense_date: string;
  receipt_url: string;
  status: "RECORDED" | "VOIDED";
  created_by_username: string;
}

export interface StaffProfile {
  id: string;
  location: string;
  location_name: string;
  full_name: string;
  job_title: string;
  phone: string;
  hire_date: string;
  employment_status: "ACTIVE" | "SUSPENDED" | "TERMINATED" | "RESIGNED";
  base_salary: string;
  bank_name: string;
  bank_account_number: string;
}

export interface StaffDeduction {
  id: string;
  staff: string;
  staff_name: string;
  deduction_type: "ABSENCE_FINE" | "DAMAGE_DEDUCTION" | "SALARY_ADVANCE";
  deduction_type_display: string;
  amount: string;
  deduction_date: string;
  payroll_month: string;
  reason: string;
  is_approved: boolean;
  logged_by_username: string;
  approved_by_username: string | null;
}

export interface PayrollRecord {
  id: string;
  staff: string;
  staff_name: string;
  staff_job_title: string;
  location: string;
  location_name: string;
  payroll_month: string;
  base_salary_snapshot: string;
  total_deductions: string;
  net_pay: string;
  status: "DRAFT" | "APPROVED" | "PAID" | "VOIDED";
  approved_by_username: string | null;
  paid_at: string | null;
}

export interface NotificationItem {
  id: string;
  notification_type: "PENDING_TRANSFER" | "REPORT_READY" | "LOW_STOCK" | "SYSTEM";
  title: string;
  message: string;
  reference_id: string | null;
  is_read: boolean;
  created_at: string;
}
