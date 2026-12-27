"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type { Customer, Location, PaginatedResponse } from "@/types/erp";

const customerSchema = z.object({
  name: z.string().min(2, "Customer name is required"),
  customer_type: z.enum(["B2B", "B2C"]),
  phone: z.string().optional(),
  email: z.string().email("Invalid email").or(z.literal("")).optional(),
  address: z.string().optional(),
  payment_terms: z.enum(["POD", "BI_WEEKLY", "MONTHLY", "PAY_AS_YOU_SELL"]),
  credit_limit: z.string().optional(),
  assigned_location: z.string().optional(),
});

type CustomerFormValues = z.infer<typeof customerSchema>;

const PAYMENT_TERMS_LABEL: Record<string, string> = {
  POD: "Pay on Delivery",
  BI_WEEKLY: "Bi-Weekly",
  MONTHLY: "Monthly",
  PAY_AS_YOU_SELL: "Pay-As-You-Sell",
};

export default function CustomersDirectoryPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const queryParams = new URLSearchParams({ page_size: "500" });
  if (search.trim()) queryParams.set("search", search.trim());
  if (typeFilter) queryParams.set("customer_type", typeFilter);
  const qs = queryParams.toString();

  const { data: customers, isLoading } = useQuery({
    queryKey: ["customers", search, typeFilter],
    queryFn: () =>
      apiFetch<PaginatedResponse<Customer>>(`/sales/customers/${qs ? `?${qs}` : ""}`),
    enabled: !!user,
  });

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: !!user,
  });

  const form = useForm<CustomerFormValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: {
      name: "",
      customer_type: "B2B",
      phone: "",
      email: "",
      address: "",
      payment_terms: "POD",
      credit_limit: "",
      assigned_location: user?.assigned_location ?? "",
    },
  });

  const isAdmin = user?.role === "ADMIN";

  const createMutation = useMutation({
    mutationFn: (values: CustomerFormValues) =>
      apiFetch<Customer>("/sales/customers/", {
        method: "POST",
        body: JSON.stringify({
          name: values.name,
          customer_type: values.customer_type,
          phone: values.phone || "",
          email: values.email || "",
          address: values.address || "",
          ...(isAdmin
            ? {
                payment_terms: values.payment_terms,
                credit_limit: values.credit_limit ? values.credit_limit : null,
              }
            : {}),
          assigned_location: values.assigned_location || null,
        }),
      }),
    onSuccess: () => {
      setFormError(null);
      setShowForm(false);
      form.reset();
      void queryClient.invalidateQueries({ queryKey: ["customers"] });
    },
    onError: (err) => setFormError(err instanceof Error ? err.message : "Failed to create customer"),
  });

  return (
    <AppShell title="Customers & Account Profiles">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-stone-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, phone, email..."
                className="w-64 rounded-md border border-stone-300 bg-white py-1.5 pl-8 pr-3 text-sm focus:border-[#14532d] focus:outline-none"
              />
            </div>
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All Types</option>
              <option value="B2B">B2B (Wholesale)</option>
              <option value="B2C">B2C (Retail)</option>
            </select>
          </div>
          <Button onClick={() => setShowForm((v) => !v)}>
            <Plus className="h-4 w-4" />
            {showForm ? "Cancel" : "New Customer"}
          </Button>
        </div>

        {showForm && (
          <Card>
            <CardHeader>
              <CardTitle>Create Customer Profile</CardTitle>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={form.handleSubmit((vals) => createMutation.mutate(vals))}
                className="space-y-4"
              >
                {formError && (
                  <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                    {formError}
                  </div>
                )}
                <div className="grid gap-4 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Name</label>
                    <input
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                      {...form.register("name")}
                    />
                    {form.formState.errors.name && (
                      <p className="mt-1 text-xs text-red-600">
                        {form.formState.errors.name.message}
                      </p>
                    )}
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Type</label>
                    <select
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      {...form.register("customer_type")}
                    >
                      <option value="B2B">B2B (Wholesale)</option>
                      <option value="B2C">B2C (Retail)</option>
                    </select>
                  </div>
                  {isAdmin && (
                    <div>
                      <label className="mb-1 block text-xs font-medium text-stone-700">
                        Payment Terms
                      </label>
                      <select
                        className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                        {...form.register("payment_terms")}
                      >
                        <option value="POD">Pay on Delivery</option>
                        <option value="BI_WEEKLY">Bi-Weekly</option>
                        <option value="MONTHLY">Monthly</option>
                        <option value="PAY_AS_YOU_SELL">Pay-As-You-Sell</option>
                      </select>
                    </div>
                  )}
                </div>

                <div className="grid gap-4 sm:grid-cols-4">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Phone</label>
                    <input
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                      {...form.register("phone")}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Email</label>
                    <input
                      type="email"
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                      {...form.register("email")}
                    />
                  </div>
                  {isAdmin && (
                    <div>
                      <label className="mb-1 block text-xs font-medium text-stone-700">
                        Credit Limit (₦, optional)
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                        {...form.register("credit_limit")}
                      />
                    </div>
                  )}
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Branch</label>
                    <select
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      {...form.register("assigned_location")}
                    >
                      <option value="">All Branches</option>
                      {locations?.results.map((loc) => (
                        <option key={loc.id} value={loc.id}>
                          {loc.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Address</label>
                  <input
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    {...form.register("address")}
                  />
                </div>

                <div className="flex justify-end">
                  <Button type="submit" disabled={createMutation.isPending}>
                    {createMutation.isPending ? "Saving..." : "Save Customer"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Customer Directory ({customers?.count ?? 0})</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Customer</th>
                    <th className="px-4 py-2.5 font-medium">Type</th>
                    <th className="px-4 py-2.5 font-medium">Terms</th>
                    <th className="px-4 py-2.5 font-medium">Branch</th>
                    <th className="px-4 py-2.5 font-medium text-right">Credit Limit</th>
                    <th className="px-4 py-2.5 font-medium text-right">Running Balance</th>
                    <th className="px-4 py-2.5 font-medium text-right">Profile</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {isLoading ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                        Loading customers...
                      </td>
                    </tr>
                  ) : !customers?.results.length ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                        No customers found.
                      </td>
                    </tr>
                  ) : (
                    customers.results.map((c) => {
                      const bal = Number(c.outstanding_balance);
                      const limit = c.credit_limit ? Number(c.credit_limit) : null;
                      const overLimit = limit !== null && bal > limit;
                      return (
                        <tr key={c.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5">
                            <Link
                              href={`/sales/customers/${c.id}`}
                              className="font-medium text-stone-900 hover:text-[#14532d] hover:underline"
                            >
                              {c.name}
                            </Link>
                            <div className="text-xs text-stone-500">{c.phone || "No phone"}</div>
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge variant={c.customer_type === "B2B" ? "info" : "neutral"}>
                              {c.customer_type}
                            </Badge>
                          </td>
                          <td className="px-4 py-2.5 text-xs text-stone-600">
                            {PAYMENT_TERMS_LABEL[c.payment_terms] || c.payment_terms}
                          </td>
                          <td className="px-4 py-2.5 text-xs text-stone-600">
                            {c.assigned_location_name || "All"}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-stone-600">
                            {c.credit_limit ? formatCurrency(c.credit_limit) : "—"}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                            <span
                              className={
                                overLimit
                                  ? "text-red-700"
                                  : bal < 0
                                    ? "text-emerald-700"
                                    : "text-stone-900"
                              }
                            >
                              {formatCurrency(c.outstanding_balance)}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-right">
                            <Link href={`/sales/customers/${c.id}`}>
                              <Button variant="outline" size="sm">
                                View Ledger
                              </Button>
                            </Link>
                          </td>
                        </tr>
                      );
                    })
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
