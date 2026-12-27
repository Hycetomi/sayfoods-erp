"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatQty } from "@/lib/utils";
import type { Location, PaginatedResponse, ProductSKU, StockTransfer } from "@/types/erp";

export default function TransfersPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const [dispatchForm, setDispatchForm] = useState({
    transfer_code: `TRF-${Date.now().toString().slice(-6)}`,
    from_location: "",
    to_location: "",
    product_sku: "",
    quantity_dispatched: "",
    notes: "",
  });

  const [receivingTransfer, setReceivingTransfer] = useState<StockTransfer | null>(null);
  const [receiveForm, setReceiveForm] = useState({
    quantity_received_good: "",
    quantity_salvage: "0",
    quantity_spoilage: "0",
    salvage_sku: "",
    notes: "",
  });

  useEffect(() => {
    if (user?.assigned_location && !dispatchForm.from_location) {
      setDispatchForm((f) => ({ ...f, from_location: user.assigned_location || "" }));
    }
  }, [user?.assigned_location, dispatchForm.from_location]);

  const { data: transfers } = useQuery({
    queryKey: ["stock-transfers"],
    queryFn: () => apiFetch<PaginatedResponse<StockTransfer>>("/operations/transfers/"),
    enabled: !!user,
  });

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: !!user,
  });

  const { data: skus } = useQuery({
    queryKey: ["product-skus"],
    queryFn: () => apiFetch<PaginatedResponse<ProductSKU>>("/inventory/skus/?page_size=500"),
    enabled: !!user,
  });

  const dispatchMutation = useMutation({
    mutationFn: () =>
      apiFetch<StockTransfer>("/operations/transfers/", {
        method: "POST",
        body: JSON.stringify(dispatchForm),
      }),
    onSuccess: () => {
      setError(null);
      setDispatchForm((f) => ({
        ...f,
        transfer_code: `TRF-${Date.now().toString().slice(-6)}`,
        quantity_dispatched: "",
        notes: "",
      }));
      void queryClient.invalidateQueries({ queryKey: ["stock-transfers"] });
      void queryClient.invalidateQueries({ queryKey: ["finished-stock"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Dispatch failed"),
  });

  const receiveMutation = useMutation({
    mutationFn: (transferId: string) =>
      apiFetch<StockTransfer>(`/operations/transfers/${transferId}/receive/`, {
        method: "POST",
        body: JSON.stringify({
          quantity_received_good: receiveForm.quantity_received_good,
          quantity_salvage: receiveForm.quantity_salvage || "0",
          quantity_spoilage: receiveForm.quantity_spoilage || "0",
          salvage_sku: Number(receiveForm.quantity_salvage) > 0 ? receiveForm.salvage_sku || null : null,
          notes: receiveForm.notes,
        }),
      }),
    onSuccess: () => {
      setError(null);
      setReceivingTransfer(null);
      void queryClient.invalidateQueries({ queryKey: ["stock-transfers"] });
      void queryClient.invalidateQueries({ queryKey: ["finished-stock"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Receive failed"),
  });

  const startReceive = (t: StockTransfer) => {
    setReceivingTransfer(t);
    setReceiveForm({
      quantity_received_good: t.quantity_dispatched,
      quantity_salvage: "0",
      quantity_spoilage: "0",
      salvage_sku: "",
      notes: "",
    });
    setError(null);
  };

  return (
    <AppShell title="Inter-Branch Stock Transfers (At Cost)">
      <div className="space-y-6">
        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Dispatch Stock Transfer</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 sm:grid-cols-5">
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">
                  Transfer Code
                </label>
                <input
                  value={dispatchForm.transfer_code}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, transfer_code: e.target.value })
                  }
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">From Branch</label>
                <select
                  value={dispatchForm.from_location}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, from_location: e.target.value })
                  }
                  className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                >
                  <option value="">Select source...</option>
                  {locations?.results.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">To Branch</label>
                <select
                  value={dispatchForm.to_location}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, to_location: e.target.value })
                  }
                  className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                >
                  <option value="">Select destination...</option>
                  {locations?.results.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">Product SKU</label>
                <select
                  value={dispatchForm.product_sku}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, product_sku: e.target.value })
                  }
                  className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                >
                  <option value="">Select SKU...</option>
                  {skus?.results.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.sku_code})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700">
                  Qty Dispatched
                </label>
                <input
                  type="number"
                  step="0.01"
                  value={dispatchForm.quantity_dispatched}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, quantity_dispatched: e.target.value })
                  }
                  className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                />
              </div>
            </div>
            <div className="mt-4 flex justify-end">
              <Button
                onClick={() => dispatchMutation.mutate()}
                disabled={dispatchMutation.isPending}
              >
                {dispatchMutation.isPending ? "Dispatching..." : "Dispatch Transfer"}
              </Button>
            </div>
          </CardContent>
        </Card>

        {receivingTransfer && (
          <Card className="border-emerald-700/40">
            <CardHeader>
              <CardTitle>
                Receive Transfer {receivingTransfer.transfer_code} —{" "}
                {receivingTransfer.product_sku_name} (Dispatched:{" "}
                {formatQty(receivingTransfer.quantity_dispatched)})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    Good Qty Received
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={receiveForm.quantity_received_good}
                    onChange={(e) =>
                      setReceiveForm({ ...receiveForm, quantity_received_good: e.target.value })
                    }
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    In-Transit Salvage
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={receiveForm.quantity_salvage}
                    onChange={(e) =>
                      setReceiveForm({ ...receiveForm, quantity_salvage: e.target.value })
                    }
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    In-Transit Spoilage
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={receiveForm.quantity_spoilage}
                    onChange={(e) =>
                      setReceiveForm({ ...receiveForm, quantity_spoilage: e.target.value })
                    }
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                  />
                </div>
                {Number(receiveForm.quantity_salvage) > 0 && (
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Salvage SKU (Required)
                    </label>
                    <select
                      value={receiveForm.salvage_sku}
                      onChange={(e) =>
                        setReceiveForm({ ...receiveForm, salvage_sku: e.target.value })
                      }
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select salvage SKU...</option>
                      {skus?.results
                        .filter((s) => s.is_salvage)
                        .map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                    </select>
                  </div>
                )}
              </div>
              <div className="mt-4 flex justify-end gap-2">
                <Button variant="outline" size="sm" onClick={() => setReceivingTransfer(null)}>
                  Cancel
                </Button>
                <Button
                  size="sm"
                  onClick={() => receiveMutation.mutate(receivingTransfer.id)}
                  disabled={receiveMutation.isPending}
                >
                  {receiveMutation.isPending ? "Confirming..." : "Confirm Receipt"}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Transfer Log</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Code</th>
                    <th className="px-4 py-2.5 font-medium">Route</th>
                    <th className="px-4 py-2.5 font-medium">SKU</th>
                    <th className="px-4 py-2.5 font-medium text-right">Dispatched</th>
                    <th className="px-4 py-2.5 font-medium text-right">Received Good</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 font-medium text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {transfers?.results.map((t) => (
                    <tr key={t.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-mono text-xs font-medium text-stone-900">
                        {t.transfer_code}
                      </td>
                      <td className="px-4 py-2.5 text-stone-700">
                        {t.from_location_name} → {t.to_location_name}
                      </td>
                      <td className="px-4 py-2.5 text-stone-800">{t.product_sku_name}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatQty(t.quantity_dispatched)}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {t.quantity_received_good !== null ? formatQty(t.quantity_received_good) : "—"}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge
                          variant={
                            t.status === "RECEIVED"
                              ? "success"
                              : t.status === "VOIDED"
                                ? "danger"
                                : "warning"
                          }
                        >
                          {t.status}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        {t.status === "IN_TRANSIT" && (
                          <Button size="sm" variant="outline" onClick={() => startReceive(t)}>
                            Receive
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {!transfers?.results.length && (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                        No inter-branch transfers recorded yet.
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
