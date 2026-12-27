"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { z } from "zod";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type {
  Customer,
  Location,
  Order,
  PaginatedResponse,
  ProductSKU,
} from "@/types/erp";

const orderSchema = z.object({
  order_number: z.string().min(2, "Order number is required"),
  location: z.string().min(1, "Select branch"),
  customer: z.string().min(1, "Select customer"),
  channel: z.enum(["B2B", "B2C"]),
  override_credit_limit: z.boolean(),
  notes: z.string().optional(),
  items: z
    .array(
      z.object({
        product_sku_id: z.string().min(1, "Select SKU"),
        quantity: z.coerce.number().positive("Qty must be > 0"),
      })
    )
    .min(1, "Add at least one item"),
});

type OrderFormValues = z.infer<typeof orderSchema>;

export default function OrdersPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const { data: orders } = useQuery({
    queryKey: ["orders"],
    queryFn: () => apiFetch<PaginatedResponse<Order>>("/sales/orders/"),
    enabled: !!user,
  });

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: !!user,
  });

  const { data: customers } = useQuery({
    queryKey: ["customers"],
    queryFn: () => apiFetch<PaginatedResponse<Customer>>("/sales/customers/?page_size=500"),
    enabled: !!user,
  });

  const { data: skus } = useQuery({
    queryKey: ["product-skus"],
    queryFn: () => apiFetch<PaginatedResponse<ProductSKU>>("/inventory/skus/?page_size=500"),
    enabled: !!user,
  });

  const form = useForm<OrderFormValues>({
    resolver: zodResolver(orderSchema),
    defaultValues: {
      order_number: `ORD-${Date.now().toString().slice(-6)}`,
      location: user?.assigned_location ?? "",
      customer: "",
      channel: "B2C",
      override_credit_limit: false,
      notes: "",
      items: [{ product_sku_id: "", quantity: 1 }],
    },
  });

  const itemFields = useFieldArray({ control: form.control, name: "items" });

  useEffect(() => {
    if (user?.assigned_location && !form.getValues("location")) {
      form.setValue("location", user.assigned_location);
    }
  }, [user?.assigned_location, form]);

  const createMutation = useMutation({
    mutationFn: (payload: OrderFormValues) =>
      apiFetch<Order>("/sales/orders/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["orders"] });
      void queryClient.invalidateQueries({ queryKey: ["finished-stock"] });
      void queryClient.invalidateQueries({ queryKey: ["customers"] });
      form.reset({
        order_number: `ORD-${Date.now().toString().slice(-6)}`,
        location: user?.assigned_location ?? "",
        customer: "",
        channel: "B2C",
        override_credit_limit: false,
        notes: "",
        items: [{ product_sku_id: "", quantity: 1 }],
      });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Order failed"),
  });

  return (
    <AppShell title="Orders & Invoicing">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Create & Confirm Order</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={form.handleSubmit((vals) => createMutation.mutate(vals))}
              className="space-y-4"
            >
              {error && (
                <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Order #</label>
                  <input
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    {...form.register("order_number")}
                  />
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
                  <label className="mb-1 block text-xs font-medium text-stone-700">Customer</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("customer")}
                  >
                    <option value="">Select customer...</option>
                    {customers?.results.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.customer_type})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Channel</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("channel")}
                  >
                    <option value="B2C">B2C (Retail)</option>
                    <option value="B2B">B2B (Wholesale)</option>
                  </select>
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-stone-600">
                    Line Items
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => itemFields.append({ product_sku_id: "", quantity: 1 })}
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Item
                  </Button>
                </div>
                {itemFields.fields.map((field, index) => (
                  <div key={field.id} className="grid grid-cols-12 gap-2">
                    <select
                      className="col-span-8 rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      {...form.register(`items.${index}.product_sku_id`)}
                    >
                      <option value="">Select SKU...</option>
                      {skus?.results.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} — Retail {formatCurrency(s.retail_price)} / B2B{" "}
                          {formatCurrency(s.wholesale_price)}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      className="col-span-3 rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                      {...form.register(`items.${index}.quantity`)}
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="col-span-1"
                      onClick={() => itemFields.remove(index)}
                      disabled={itemFields.fields.length === 1}
                    >
                      <Trash2 className="h-4 w-4 text-stone-500" />
                    </Button>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between pt-2">
                {user?.role === "ADMIN" ? (
                  <label className="flex items-center gap-2 text-xs text-stone-700">
                    <input type="checkbox" {...form.register("override_credit_limit")} />
                    Admin Credit Limit Override
                  </label>
                ) : (
                  <span />
                )}
                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Confirming..." : "Confirm Order"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Order Ledger</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Order #</th>
                    <th className="px-4 py-2.5 font-medium">Branch</th>
                    <th className="px-4 py-2.5 font-medium">Customer</th>
                    <th className="px-4 py-2.5 font-medium">Channel</th>
                    <th className="px-4 py-2.5 font-medium text-right">Total</th>
                    <th className="px-4 py-2.5 font-medium text-right">Balance Due</th>
                    <th className="px-4 py-2.5 font-medium">Payment</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {orders?.results.map((order) => (
                    <tr key={order.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-medium text-stone-900">
                        {order.order_number}
                      </td>
                      <td className="px-4 py-2.5 text-stone-600">{order.location_name}</td>
                      <td className="px-4 py-2.5 text-stone-800">{order.customer_name}</td>
                      <td className="px-4 py-2.5">
                        <Badge variant="info">{order.channel}</Badge>
                      </td>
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
                      <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                        No orders found.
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
