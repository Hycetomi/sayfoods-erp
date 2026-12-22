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
  entry_type: "ORDER" | "PAYMENT" | "CREDIT_NOTE" | "REFUND";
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
    supplier_payouts: string;
    operating_expenses: string;
    payroll_paid: string;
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
