"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency, formatQty } from "@/lib/utils";
import type {
  CustomerPayment,
  Order,
  PaginatedResponse,
} from "@/types/erp";

interface DashboardSummary {
  total_units_on_hand: string;
  active_stock_lines: number;
  total_orders_count: number;
  pending_payments_count: number;
}

export default function DashboardPage() {
  const { user } = useAuth();

  const { data: summary } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiFetch<DashboardSummary>("/core/dashboard-summary/"),
    enabled: !!user,
  });

  const { data: ordersData } = useQuery({
    queryKey: ["orders"],
    queryFn: () => apiFetch<PaginatedResponse<Order>>("/sales/orders/"),
    enabled: !!user,
  });

  const { data: pendingPayments } = useQuery({
    queryKey: ["payments", "PENDING"],
    queryFn: () =>
      apiFetch<PaginatedResponse<CustomerPayment>>("/sales/payments/?status=PENDING"),
    enabled: !!user,
  });

  const totalUnitsOnHand = summary?.total_units_on_hand ?? "0";
  const activeStockLines = summary?.active_stock_lines ?? 0;
  const pendingCount = summary?.pending_payments_count ?? pendingPayments?.count ?? 0;
  const totalOrdersCount = summary?.total_orders_count ?? ordersData?.count ?? 0;

  return (
    <AppShell title="Operations Overview">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Finished Stock Units</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums text-stone-950">
              {formatQty(totalUnitsOnHand)}
            </div>
            <p className="mt-1 text-xs text-stone-500">
              Across {activeStockLines} active SKU stock lines
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Orders</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums text-stone-950">
              {totalOrdersCount}
            </div>
            <p className="mt-1 text-xs text-stone-500">Branch-scoped B2B & B2C invoices</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Pending Bank Transfers</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-baseline justify-between">
              <span className="text-2xl font-semibold tabular-nums text-stone-950">
                {pendingCount}
              </span>
              {pendingCount > 0 ? (
                <Badge variant="warning">Awaiting Admin</Badge>
              ) : (
                <Badge variant="success">All Clear</Badge>
              )}
            </div>
            <p className="mt-1 text-xs text-stone-500">
              Verified transfers auto-allocate via FIFO
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Latest Orders</CardTitle>
            <Link href="/sales/orders">
              <Button variant="outline" size="sm">
                View all
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Order #</th>
                    <th className="px-4 py-2.5 font-medium">Customer</th>
                    <th className="px-4 py-2.5 font-medium text-right">Total</th>
                    <th className="px-4 py-2.5 font-medium">Payment</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {ordersData?.results.slice(0, 5).map((order) => (
                    <tr key={order.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-medium text-stone-900">
                        {order.order_number}
                      </td>
                      <td className="px-4 py-2.5 text-stone-700">{order.customer_name}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(order.total_amount)}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge
                          variant={
                            order.payment_status === "PAID"
                              ? "success"
                              : order.payment_status === "PARTIAL"
                                ? "warning"
                                : "neutral"
                          }
                        >
                          {order.payment_status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {!ordersData?.results.length && (
                    <tr>
                      <td colSpan={4} className="px-4 py-6 text-center text-xs text-stone-500">
                        No orders recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Pending Verification Queue</CardTitle>
            <Link href="/sales/payments">
              <Button variant="outline" size="sm">
                Open Queue
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Customer</th>
                    <th className="px-4 py-2.5 font-medium">Ref</th>
                    <th className="px-4 py-2.5 font-medium text-right">Amount</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {pendingPayments?.results.slice(0, 5).map((pay) => (
                    <tr key={pay.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-medium text-stone-900">
                        {pay.customer_name}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-stone-600">
                        {pay.bank_reference || "—"}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(pay.amount)}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant="warning">{pay.status}</Badge>
                      </td>
                    </tr>
                  ))}
                  {!pendingPayments?.results.length && (
                    <tr>
                      <td colSpan={4} className="px-4 py-6 text-center text-xs text-stone-500">
                        No pending bank transfers.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
