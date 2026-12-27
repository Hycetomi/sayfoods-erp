"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Mail, MapPin, Pencil, Phone } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { cn, formatCurrency } from "@/lib/utils";
import type {
  Customer,
  CustomerLedger,
  CustomerPayment,
  Order,
  PaginatedResponse,
} from "@/types/erp";

const PAYMENT_TERMS_LABEL: Record<string, string> = {
  POD: "Pay on Delivery",
  BI_WEEKLY: "Bi-Weekly",
  MONTHLY: "Monthly",
  PAY_AS_YOU_SELL: "Pay-As-You-Sell",
};

export default function CustomerProfilePage() {
  const params = useParams<{ id: string }>();
  const customerId = params.id;
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<"ledger" | "orders" | "payments">("ledger");
  const [editing, setEditing] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  const [editForm, setEditForm] = useState({
    name: "",
    phone: "",
    email: "",
    address: "",
    payment_terms: "POD" as Customer["payment_terms"],
    credit_limit: "",
  });

  const { data: customer, isLoading } = useQuery({
    queryKey: ["customer", customerId],
    queryFn: () => apiFetch<Customer>(`/sales/customers/${customerId}/`),
    enabled: !!user && !!customerId,
  });

  const { data: ledger } = useQuery({
    queryKey: ["customer-ledger", customerId],
    queryFn: () => apiFetch<CustomerLedger>(`/sales/customers/${customerId}/ledger/`),
    enabled: !!user && !!customerId,
  });

  const { data: orders } = useQuery({
    queryKey: ["customer-orders", customerId],
    queryFn: () => apiFetch<PaginatedResponse<Order>>(`/sales/orders/?customer=${customerId}`),
    enabled: !!user && !!customerId && activeTab === "orders",
  });

  const { data: payments } = useQuery({
    queryKey: ["customer-payments", customerId],
    queryFn: () =>
      apiFetch<PaginatedResponse<CustomerPayment>>(`/sales/payments/?customer=${customerId}`),
    enabled: !!user && !!customerId && activeTab === "payments",
  });

  const startEdit = () => {
    if (!customer) return;
    setEditForm({
      name: customer.name,
      phone: customer.phone || "",
      email: customer.email || "",
      address: customer.address || "",
      payment_terms: customer.payment_terms,
      credit_limit: customer.credit_limit || "",
    });
    setEditError(null);
    setEditing(true);
  };

  const isAdmin = user?.role === "ADMIN";

  const updateMutation = useMutation({
    mutationFn: () =>
      apiFetch<Customer>(`/sales/customers/${customerId}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name: editForm.name,
          phone: editForm.phone,
          email: editForm.email,
          address: editForm.address,
          ...(isAdmin
            ? {
                payment_terms: editForm.payment_terms,
                credit_limit: editForm.credit_limit ? editForm.credit_limit : null,
              }
            : {}),
        }),
      }),
    onSuccess: () => {
      setEditing(false);
      setEditError(null);
      void queryClient.invalidateQueries({ queryKey: ["customer", customerId] });
      void queryClient.invalidateQueries({ queryKey: ["customer-ledger", customerId] });
      void queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (err) => setEditError(err instanceof Error ? err.message : "Update failed"),
  });

  if (isLoading) {
    return (
      <AppShell title="Customer Profile">
        <div className="py-12 text-center text-sm text-stone-500">Loading customer profile...</div>
      </AppShell>
    );
  }

  if (!customer) {
    return (
      <AppShell title="Customer Profile">
        <Card>
          <CardContent className="py-10 text-center text-sm text-stone-600">
            Customer not found.{" "}
            <Link href="/sales/customers" className="text-[#14532d] underline">
              Back to Customers
            </Link>
          </CardContent>
        </Card>
      </AppShell>
    );
  }

  const outstanding = Number(ledger?.outstanding_balance ?? customer.outstanding_balance);
  const creditLimit = customer.credit_limit ? Number(customer.credit_limit) : null;
  const utilizationPct =
    creditLimit && creditLimit > 0 ? Math.min(100, Math.max(0, (outstanding / creditLimit) * 100)) : 0;
  const isOverLimit = creditLimit !== null && outstanding > creditLimit;

  return (
    <AppShell title={`Customer Profile — ${customer.name}`}>
      <div className="space-y-6">
        {/* Top Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/sales/customers"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-stone-600 hover:text-stone-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Customer Directory
          </Link>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={startEdit}>
              <Pencil className="h-3.5 w-3.5" />
              Edit Profile
            </Button>
            <Link href="/sales/orders">
              <Button size="sm">New Order</Button>
            </Link>
          </div>
        </div>

        {/* Profile Details Card */}
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <CardTitle className="text-base">{customer.name}</CardTitle>
              <Badge variant={customer.customer_type === "B2B" ? "info" : "neutral"}>
                {customer.customer_type}
              </Badge>
              <Badge variant="neutral">
                {PAYMENT_TERMS_LABEL[customer.payment_terms] || customer.payment_terms}
              </Badge>
            </div>
            <span className="text-xs text-stone-500">
              Branch: {customer.assigned_location_name || "All Branches"}
            </span>
          </CardHeader>
          <CardContent>
            {editing ? (
              <div className="space-y-4">
                {editError && (
                  <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                    {editError}
                  </div>
                )}
                <div className="grid gap-4 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Name</label>
                    <input
                      value={editForm.name}
                      onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Phone</label>
                    <input
                      value={editForm.phone}
                      onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Email</label>
                    <input
                      type="email"
                      value={editForm.email}
                      onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>
                <div className="grid gap-4 sm:grid-cols-3">
                  {isAdmin && (
                    <div>
                      <label className="mb-1 block text-xs font-medium text-stone-700">
                        Payment Terms
                      </label>
                      <select
                        value={editForm.payment_terms}
                        onChange={(e) =>
                          setEditForm({
                            ...editForm,
                            payment_terms: e.target.value as Customer["payment_terms"],
                          })
                        }
                        className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      >
                        <option value="POD">Pay on Delivery</option>
                        <option value="BI_WEEKLY">Bi-Weekly</option>
                        <option value="MONTHLY">Monthly</option>
                        <option value="PAY_AS_YOU_SELL">Pay-As-You-Sell</option>
                      </select>
                    </div>
                  )}
                  {isAdmin && (
                    <div>
                      <label className="mb-1 block text-xs font-medium text-stone-700">
                        Credit Limit (₦)
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        value={editForm.credit_limit}
                        onChange={(e) => setEditForm({ ...editForm, credit_limit: e.target.value })}
                        className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                      />
                    </div>
                  )}
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Address</label>
                    <input
                      value={editForm.address}
                      onChange={(e) => setEditForm({ ...editForm, address: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <Button variant="outline" size="sm" onClick={() => setEditing(false)}>
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => updateMutation.mutate()}
                    disabled={updateMutation.isPending}
                  >
                    {updateMutation.isPending ? "Saving..." : "Save Changes"}
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap gap-6 text-sm text-stone-700">
                <div className="flex items-center gap-2">
                  <Phone className="h-4 w-4 text-stone-400" />
                  <span>{customer.phone || "No phone on file"}</span>
                </div>
                <div className="flex items-center gap-2">
                  <Mail className="h-4 w-4 text-stone-400" />
                  <span>{customer.email || "No email on file"}</span>
                </div>
                <div className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-stone-400" />
                  <span>{customer.address || "No address on file"}</span>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Financial KPI Summary */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader>
              <CardTitle>Running Balance</CardTitle>
            </CardHeader>
            <CardContent>
              <div
                className={cn(
                  "text-2xl font-semibold tabular-nums",
                  isOverLimit
                    ? "text-red-700"
                    : outstanding < 0
                      ? "text-emerald-700"
                      : "text-stone-950"
                )}
              >
                {formatCurrency(ledger?.outstanding_balance ?? customer.outstanding_balance)}
              </div>
              {Number(ledger?.unallocated_credit ?? 0) > 0 && (
                <p className="mt-1 text-xs text-emerald-700">
                  Unallocated credit: {formatCurrency(ledger?.unallocated_credit)}
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Credit Limit</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-semibold tabular-nums text-stone-950">
                {creditLimit !== null ? formatCurrency(creditLimit) : "No Limit"}
              </div>
              {creditLimit !== null && (
                <div className="mt-2">
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-100">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        isOverLimit ? "bg-red-600" : "bg-[#14532d]"
                      )}
                      style={{ width: `${utilizationPct}%` }}
                    />
                  </div>
                  <p className="mt-1 text-xs text-stone-500">
                    {isOverLimit ? "Credit limit exceeded" : `${utilizationPct.toFixed(0)}% utilized`}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Total Invoiced</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-semibold tabular-nums text-stone-950">
                {formatCurrency(ledger?.total_invoiced ?? "0.00")}
              </div>
              <p className="mt-1 text-xs text-stone-500">Confirmed orders (Debits)</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Total Paid &amp; Credited</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-semibold tabular-nums text-emerald-900">
                {formatCurrency(ledger?.total_credited ?? "0.00")}
              </div>
              <p className="mt-1 text-xs text-stone-500">Confirmed payments &amp; credit notes</p>
            </CardContent>
          </Card>
        </div>

        {/* Tabs */}
        <div className="flex gap-2 border-b border-[#e5e2dc]">
          {(
            [
              ["ledger", "Running Ledger"],
              ["orders", "Orders"],
              ["payments", "Payments"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className={cn(
                "border-b-2 px-4 py-2 text-sm font-medium transition-colors cursor-pointer",
                activeTab === key
                  ? "border-[#14532d] text-[#14532d]"
                  : "border-transparent text-stone-500 hover:text-stone-900"
              )}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        {activeTab === "ledger" && (
          <Card>
            <CardHeader>
              <CardTitle>Chronological Account Statement</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">Date</th>
                      <th className="px-4 py-2.5 font-medium">Type</th>
                      <th className="px-4 py-2.5 font-medium">Reference</th>
                      <th className="px-4 py-2.5 font-medium">Description</th>
                      <th className="px-4 py-2.5 font-medium text-right">Debit</th>
                      <th className="px-4 py-2.5 font-medium text-right">Credit</th>
                      <th className="px-4 py-2.5 font-medium text-right">Balance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#efede8]">
                    {ledger?.entries.map((entry) => (
                      <tr key={`${entry.entry_type}-${entry.id}`} className="hover:bg-stone-50/70">
                        <td className="px-4 py-2.5 text-xs text-stone-600 tabular-nums">
                          {entry.date.slice(0, 10)}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge
                            variant={
                              entry.entry_type === "ORDER"
                                ? "info"
                                : entry.entry_type === "PAYMENT"
                                  ? "success"
                                  : "warning"
                            }
                          >
                            {entry.entry_type}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5 font-mono text-xs text-stone-800">
                          {entry.reference}
                        </td>
                        <td className="px-4 py-2.5 text-stone-700">{entry.description}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-stone-900">
                          {Number(entry.debit) > 0 ? formatCurrency(entry.debit) : "—"}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-emerald-800">
                          {Number(entry.credit) > 0 ? formatCurrency(entry.credit) : "—"}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums font-medium text-stone-950">
                          {formatCurrency(entry.running_balance)}
                        </td>
                      </tr>
                    ))}
                    {!ledger?.entries.length && (
                      <tr>
                        <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                          No ledger transactions yet for this customer.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}

        {activeTab === "orders" && (
          <Card>
            <CardHeader>
              <CardTitle>Customer Orders</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">Order #</th>
                      <th className="px-4 py-2.5 font-medium">Branch</th>
                      <th className="px-4 py-2.5 font-medium text-right">Total</th>
                      <th className="px-4 py-2.5 font-medium text-right">Balance Due</th>
                      <th className="px-4 py-2.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#efede8]">
                    {orders?.results.map((order) => (
                      <tr key={order.id} className="hover:bg-stone-50/70">
                        <td className="px-4 py-2.5 font-medium text-stone-900">
                          {order.order_number}
                        </td>
                        <td className="px-4 py-2.5 text-stone-600">{order.location_name}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {formatCurrency(order.total_amount)}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                          {formatCurrency(order.balance_due)}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge
                            variant={
                              order.status === "VOIDED"
                                ? "danger"
                                : order.payment_status === "PAID"
                                  ? "success"
                                  : order.payment_status === "PARTIAL"
                                    ? "warning"
                                    : "neutral"
                            }
                          >
                            {order.status === "VOIDED" ? "VOIDED" : order.payment_status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                    {!orders?.results.length && (
                      <tr>
                        <td colSpan={5} className="px-4 py-6 text-center text-xs text-stone-500">
                          No orders found.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}

        {activeTab === "payments" && (
          <Card>
            <CardHeader>
              <CardTitle>Customer Payments</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">Date</th>
                      <th className="px-4 py-2.5 font-medium">Method / Ref</th>
                      <th className="px-4 py-2.5 font-medium text-right">Amount</th>
                      <th className="px-4 py-2.5 font-medium text-right">Unallocated</th>
                      <th className="px-4 py-2.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#efede8]">
                    {payments?.results.map((pay) => (
                      <tr key={pay.id} className="hover:bg-stone-50/70">
                        <td className="px-4 py-2.5 text-xs text-stone-600 tabular-nums">
                          {pay.created_at.slice(0, 10)}
                        </td>
                        <td className="px-4 py-2.5 text-xs text-stone-700">
                          <div>{pay.payment_method}</div>
                          <div className="font-mono text-stone-500">
                            {pay.bank_reference || "—"}
                          </div>
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {formatCurrency(pay.amount)}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-stone-600">
                          {formatCurrency(pay.unallocated_credit)}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge
                            variant={
                              pay.status === "CONFIRMED"
                                ? "success"
                                : pay.status === "REJECTED"
                                  ? "danger"
                                  : "warning"
                            }
                          >
                            {pay.status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                    {!payments?.results.length && (
                      <tr>
                        <td colSpan={5} className="px-4 py-6 text-center text-xs text-stone-500">
                          No payments logged yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
