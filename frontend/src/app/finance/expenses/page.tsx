"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type { Location, OperatingExpense, PaginatedResponse } from "@/types/erp";

export default function ExpensesPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    location: "",
    category: "FUEL_ENERGY" as OperatingExpense["category"],
    description: "",
    amount: "",
    expense_date: new Date().toISOString().slice(0, 10),
    receipt_url: "",
  });

  useEffect(() => {
    if (user?.assigned_location && !form.location) {
      setForm((f) => ({ ...f, location: user.assigned_location || "" }));
    }
  }, [user?.assigned_location, form.location]);

  const { data: expenses } = useQuery({
    queryKey: ["operating-expenses"],
    queryFn: () => apiFetch<PaginatedResponse<OperatingExpense>>("/finance/expenses/"),
    enabled: !!user,
  });

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: !!user,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<OperatingExpense>("/finance/expenses/", {
        method: "POST",
        body: JSON.stringify(form),
      }),
    onSuccess: () => {
      setError(null);
      setForm((f) => ({ ...f, description: "", amount: "", receipt_url: "" }));
      void queryClient.invalidateQueries({ queryKey: ["operating-expenses"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to log expense"),
  });

  const voidMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      apiFetch<OperatingExpense>(`/finance/expenses/${id}/void/`, {
        method: "POST",
        body: JSON.stringify({ void_reason: reason }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["operating-expenses"] }),
  });

  const isAdmin = user?.role === "ADMIN";

  return (
    <AppShell title="Branch Operating Expenses">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Log Operating Expense</CardTitle>
          </CardHeader>
          <CardContent>
            {error && (
              <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                {error}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">Branch</label>
                <select
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                  className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                >
                  <option value="">Select branch...</option>
                  {locations?.results.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">Category</label>
                <select
                  value={form.category}
                  onChange={(e) =>
                    setForm({ ...form, category: e.target.value as OperatingExpense["category"] })
                  }
                  className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                >
                  <option value="FUEL_ENERGY">Fuel &amp; Energy</option>
                  <option value="TRANSPORT_LOGISTICS">Transport &amp; Logistics</option>
                  <option value="RENT_UTILITIES">Rent &amp; Utilities</option>
                  <option value="REPAIRS_MAINTENANCE">Repairs &amp; Maintenance</option>
                  <option value="SUPPLIES">Operational Supplies</option>
                  <option value="OTHER">Other</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">Amount (₦)</label>
                <input
                  type="number"
                  step="0.01"
                  value={form.amount}
                  onChange={(e) => setForm({ ...form, amount: e.target.value })}
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">Date</label>
                <input
                  type="date"
                  value={form.expense_date}
                  onChange={(e) => setForm({ ...form, expense_date: e.target.value })}
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-stone-700">Description</label>
                <input
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="e.g. Generator diesel refill"
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">
                  Receipt URL (optional)
                </label>
                <input
                  type="url"
                  value={form.receipt_url}
                  onChange={(e) => setForm({ ...form, receipt_url: e.target.value })}
                  placeholder="https://..."
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>
            <div className="mt-4 flex justify-end">
              <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>
                {createMutation.isPending ? "Saving..." : "Record Expense"}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Operating Expense Ledger</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Date</th>
                    <th className="px-4 py-2.5 font-medium">Branch</th>
                    <th className="px-4 py-2.5 font-medium">Category</th>
                    <th className="px-4 py-2.5 font-medium">Description</th>
                    <th className="px-4 py-2.5 font-medium text-right">Amount</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    {isAdmin && <th className="px-4 py-2.5 font-medium text-right">Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {expenses?.results.map((exp) => (
                    <tr key={exp.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 text-xs text-stone-600 tabular-nums">
                        {exp.expense_date}
                      </td>
                      <td className="px-4 py-2.5 text-stone-700">{exp.location_name}</td>
                      <td className="px-4 py-2.5">
                        <Badge variant="neutral">{exp.category_display}</Badge>
                      </td>
                      <td className="px-4 py-2.5 text-stone-800">{exp.description}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                        {formatCurrency(exp.amount)}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={exp.status === "RECORDED" ? "success" : "danger"}>
                          {exp.status}
                        </Badge>
                      </td>
                      {isAdmin && (
                        <td className="px-4 py-2.5 text-right">
                          {exp.status === "RECORDED" && (
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() => {
                                const reason = window.prompt("Enter void reason:");
                                if (!reason || !reason.trim()) return;
                                voidMutation.mutate({ id: exp.id, reason: reason.trim() });
                              }}
                            >
                              Void
                            </Button>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                  {!expenses?.results.length && (
                    <tr>
                      <td
                        colSpan={isAdmin ? 7 : 6}
                        className="px-4 py-6 text-center text-xs text-stone-500"
                      >
                        No operating expenses recorded yet.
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
