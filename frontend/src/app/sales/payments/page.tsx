"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type { Customer, CustomerPayment, Location, PaginatedResponse } from "@/types/erp";

const paymentSchema = z.object({
  customer: z.string().min(1, "Select customer"),
  location: z.string().min(1, "Select branch"),
  amount: z.coerce.number().positive("Amount must be > 0"),
  payment_method: z.enum(["BANK_TRANSFER", "POS", "CASH"]),
  bank_reference: z.string().optional(),
  sender_name: z.string().optional(),
  receipt_url: z.string().optional(),
});

type PaymentFormValues = z.infer<typeof paymentSchema>;

export default function PaymentsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const { data: payments } = useQuery({
    queryKey: ["payments"],
    queryFn: () => apiFetch<PaginatedResponse<CustomerPayment>>("/sales/payments/"),
    enabled: !!user,
  });

  const { data: customers } = useQuery({
    queryKey: ["customers"],
    queryFn: () => apiFetch<PaginatedResponse<Customer>>("/sales/customers/?page_size=500"),
    enabled: !!user,
  });

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: !!user,
  });

  const form = useForm<PaymentFormValues>({
    resolver: zodResolver(paymentSchema),
    defaultValues: {
      customer: "",
      location: user?.assigned_location ?? "",
      amount: 0,
      payment_method: "BANK_TRANSFER",
      bank_reference: "",
      sender_name: "",
      receipt_url: "",
    },
  });

  useEffect(() => {
    if (user?.assigned_location && !form.getValues("location")) {
      form.setValue("location", user.assigned_location);
    }
  }, [user?.assigned_location, form]);

  const logMutation = useMutation({
    mutationFn: (payload: PaymentFormValues) =>
      apiFetch<CustomerPayment>("/sales/payments/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
      form.reset();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to log payment"),
  });

  const verifyMutation = useMutation({
    mutationFn: ({
      id,
      action,
      rejection_reason,
    }: {
      id: string;
      action: "CONFIRM" | "REJECT";
      rejection_reason?: string;
    }) =>
      apiFetch<CustomerPayment>(`/sales/payments/${id}/verify/`, {
        method: "POST",
        body: JSON.stringify({ action, rejection_reason: rejection_reason || "" }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
      void queryClient.invalidateQueries({ queryKey: ["orders"] });
      void queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
  });

  const isAdmin = user?.role === "ADMIN";

  return (
    <AppShell title="Anti-Theft Payments & Auto-FIFO Verification">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Log Customer Payment</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={form.handleSubmit((vals) => logMutation.mutate(vals))}
              className="space-y-4"
            >
              {error && (
                <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Customer</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("customer")}
                  >
                    <option value="">Select customer...</option>
                    {customers?.results.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} (Bal: {formatCurrency(c.outstanding_balance)})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Branch</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("location")}
                  >
                    <option value="">Select branch...</option>
                    {locations?.results.map((loc) => (
                      <option key={loc.id} value={loc.id}>
                        {loc.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Amount (₦)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    {...form.register("amount")}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Method</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("payment_method")}
                  >
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                    <option value="POS">POS</option>
                    {isAdmin && <option value="CASH">Cash (Admin Override)</option>}
                  </select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    Bank Reference
                  </label>
                  <input
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    placeholder="e.g. GTB-998877"
                    {...form.register("bank_reference")}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    Sender Name
                  </label>
                  <input
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    {...form.register("sender_name")}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    Receipt URL (R2)
                  </label>
                  <input
                    type="url"
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    placeholder="https://..."
                    {...form.register("receipt_url")}
                  />
                </div>
              </div>

              <div className="flex justify-end">
                <Button type="submit" disabled={logMutation.isPending}>
                  {logMutation.isPending ? "Submitting..." : "Submit for Admin Verification"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Payment Verification & Allocation History</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Customer</th>
                    <th className="px-4 py-2.5 font-medium">Method / Ref</th>
                    <th className="px-4 py-2.5 font-medium text-right">Amount</th>
                    <th className="px-4 py-2.5 font-medium text-right">Unallocated</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    {isAdmin && <th className="px-4 py-2.5 font-medium text-right">Admin Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {payments?.results.map((pay) => (
                    <tr key={pay.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-medium text-stone-900">
                        {pay.customer_name}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-stone-600">
                        <div>{pay.payment_method}</div>
                        <div className="font-mono text-stone-500">{pay.bank_reference || "—"}</div>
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
                      {isAdmin && (
                        <td className="px-4 py-2.5 text-right space-x-2">
                          {pay.status === "PENDING" && (
                            <>
                              <Button
                                size="sm"
                                onClick={() =>
                                  verifyMutation.mutate({ id: pay.id, action: "CONFIRM" })
                                }
                                disabled={verifyMutation.isPending}
                              >
                                Confirm (FIFO)
                              </Button>
                              <Button
                                size="sm"
                                variant="danger"
                                onClick={() => {
                                  const reason = window.prompt(
                                    "Enter reason for rejecting this payment:"
                                  );
                                  if (!reason || !reason.trim()) return;
                                  verifyMutation.mutate({
                                    id: pay.id,
                                    action: "REJECT",
                                    rejection_reason: reason.trim(),
                                  });
                                }}
                                disabled={verifyMutation.isPending}
                              >
                                Reject
                              </Button>
                            </>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                  {!payments?.results.length && (
                    <tr>
                      <td
                        colSpan={isAdmin ? 6 : 5}
                        className="px-4 py-6 text-center text-xs text-stone-500"
                      >
                        No payments logged yet.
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
