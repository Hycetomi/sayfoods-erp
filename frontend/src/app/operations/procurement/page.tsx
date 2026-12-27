"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { cn, formatCurrency, formatQty } from "@/lib/utils";
import type {
  BaseMaterial,
  BulkBatch,
  Location,
  PackagingMaterial,
  PackagingPurchase,
  PaginatedResponse,
  Supplier,
} from "@/types/erp";

export default function ProcurementPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"bulk" | "packaging" | "suppliers">("bulk");
  const [error, setError] = useState<string | null>(null);

  const canAccess = user?.role === "ADMIN" || user?.role === "HQ_MANAGER";

  const { data: locations } = useQuery({
    queryKey: ["locations"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?page_size=500"),
    enabled: canAccess,
  });

  const { data: materials } = useQuery({
    queryKey: ["base-materials"],
    queryFn: () => apiFetch<PaginatedResponse<BaseMaterial>>("/inventory/base-materials/?page_size=500"),
    enabled: canAccess,
  });

  const { data: suppliers } = useQuery({
    queryKey: ["suppliers"],
    queryFn: () => apiFetch<PaginatedResponse<Supplier>>("/operations/suppliers/?page_size=500"),
    enabled: canAccess,
  });

  const { data: batches } = useQuery({
    queryKey: ["bulk-batches"],
    queryFn: () => apiFetch<PaginatedResponse<BulkBatch>>("/operations/bulk-batches/"),
    enabled: canAccess,
  });

  const { data: packaging } = useQuery({
    queryKey: ["packaging-materials"],
    queryFn: () => apiFetch<PaginatedResponse<PackagingMaterial>>("/inventory/packaging-materials/?page_size=500"),
    enabled: canAccess,
  });

  const { data: pkgPurchases } = useQuery({
    queryKey: ["packaging-purchases"],
    queryFn: () =>
      apiFetch<PaginatedResponse<PackagingPurchase>>("/operations/packaging-purchases/"),
    enabled: canAccess && tab === "packaging",
  });

  // Bulk Batch Form State
  const [batchForm, setBatchForm] = useState({
    batch_code: `BATCH-${Date.now().toString().slice(-6)}`,
    source_type: "EXTERNAL_PURCHASE" as "EXTERNAL_PURCHASE" | "IN_HOUSE_PRODUCTION",
    location: "",
    base_material: "",
    supplier: "",
    initial_quantity: "",
    purchase_cost: "",
    labor_cost: "0",
    energy_cost: "0",
    notes: "",
  });

  const createBatchMutation = useMutation({
    mutationFn: () =>
      apiFetch<BulkBatch>("/operations/bulk-batches/", {
        method: "POST",
        body: JSON.stringify({
          ...batchForm,
          supplier: batchForm.source_type === "EXTERNAL_PURCHASE" ? batchForm.supplier || null : null,
        }),
      }),
    onSuccess: () => {
      setError(null);
      setBatchForm((f) => ({
        ...f,
        batch_code: `BATCH-${Date.now().toString().slice(-6)}`,
        initial_quantity: "",
        purchase_cost: "",
        labor_cost: "0",
        energy_cost: "0",
        notes: "",
      }));
      void queryClient.invalidateQueries({ queryKey: ["bulk-batches"] });
      void queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to log bulk batch"),
  });

  // Packaging Purchase Form State
  const [pkgForm, setPkgForm] = useState({
    purchase_code: `PKG-PO-${Date.now().toString().slice(-6)}`,
    location: "",
    packaging_material: "",
    supplier: "",
    quantity: "",
    total_cost: "",
    notes: "",
  });

  const createPkgPurchaseMutation = useMutation({
    mutationFn: () =>
      apiFetch<PackagingPurchase>("/operations/packaging-purchases/", {
        method: "POST",
        body: JSON.stringify(pkgForm),
      }),
    onSuccess: () => {
      setError(null);
      setPkgForm((f) => ({
        ...f,
        purchase_code: `PKG-PO-${Date.now().toString().slice(-6)}`,
        quantity: "",
        total_cost: "",
        notes: "",
      }));
      void queryClient.invalidateQueries({ queryKey: ["packaging-materials"] });
      void queryClient.invalidateQueries({ queryKey: ["packaging-purchases"] });
      void queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
    onError: (err) =>
      setError(err instanceof Error ? err.message : "Failed to record packaging purchase"),
  });

  // Supplier Form State
  const [supForm, setSupForm] = useState({
    name: "",
    supplier_type: "FARM" as Supplier["supplier_type"],
    contact_person: "",
    phone: "",
    email: "",
  });

  const createSupplierMutation = useMutation({
    mutationFn: () =>
      apiFetch<Supplier>("/operations/suppliers/", {
        method: "POST",
        body: JSON.stringify(supForm),
      }),
    onSuccess: () => {
      setError(null);
      setSupForm({ name: "", supplier_type: "FARM", contact_person: "", phone: "", email: "" });
      void queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to create supplier"),
  });

  if (!canAccess) {
    return (
      <AppShell title="Procurement & Intake">
        <Card>
          <CardContent className="py-10 text-center text-sm text-stone-600">
            Procurement and intake are restricted to HQ Managers and Admins.
          </CardContent>
        </Card>
      </AppShell>
    );
  }

  return (
    <AppShell title="Procurement, Packaging Restock & Suppliers">
      <div className="space-y-6">
        <div className="flex gap-2 border-b border-[#e5e2dc]">
          {(
            [
              ["bulk", "Bulk Intake"],
              ["packaging", "Packaging Restock"],
              ["suppliers", "Suppliers & AP"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => {
                setTab(key);
                setError(null);
              }}
              className={cn(
                "border-b-2 px-4 py-2 text-sm font-medium transition-colors cursor-pointer",
                tab === key
                  ? "border-[#14532d] text-[#14532d]"
                  : "border-transparent text-stone-500 hover:text-stone-900"
              )}
            >
              {label}
            </button>
          ))}
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        {tab === "bulk" && (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Log Bulk Batch Intake (Farm Purchase or In-House Production)</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 sm:grid-cols-4">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Batch Code
                    </label>
                    <input
                      value={batchForm.batch_code}
                      onChange={(e) => setBatchForm({ ...batchForm, batch_code: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">Source</label>
                    <select
                      value={batchForm.source_type}
                      onChange={(e) =>
                        setBatchForm({
                          ...batchForm,
                          source_type: e.target.value as BulkBatch["source_type"],
                        })
                      }
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="EXTERNAL_PURCHASE">External Purchase</option>
                      <option value="IN_HOUSE_PRODUCTION">In-House Production</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Location
                    </label>
                    <select
                      value={batchForm.location}
                      onChange={(e) => setBatchForm({ ...batchForm, location: e.target.value })}
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select location...</option>
                      {locations?.results.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Base Material
                    </label>
                    <select
                      value={batchForm.base_material}
                      onChange={(e) =>
                        setBatchForm({ ...batchForm, base_material: e.target.value })
                      }
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select material...</option>
                      {materials?.results.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} ({m.base_unit})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="mt-4 grid gap-4 sm:grid-cols-5">
                  {batchForm.source_type === "EXTERNAL_PURCHASE" && (
                    <div>
                      <label className="mb-1 block text-xs font-medium text-stone-700">
                        Supplier
                      </label>
                      <select
                        value={batchForm.supplier}
                        onChange={(e) => setBatchForm({ ...batchForm, supplier: e.target.value })}
                        className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      >
                        <option value="">Select supplier...</option>
                        {suppliers?.results.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Quantity (Base Units)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={batchForm.initial_quantity}
                      onChange={(e) =>
                        setBatchForm({ ...batchForm, initial_quantity: e.target.value })
                      }
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Purchase / Input Cost (₦)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={batchForm.purchase_cost}
                      onChange={(e) =>
                        setBatchForm({ ...batchForm, purchase_cost: e.target.value })
                      }
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Labor Cost (₦)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={batchForm.labor_cost}
                      onChange={(e) => setBatchForm({ ...batchForm, labor_cost: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Energy Cost (₦)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={batchForm.energy_cost}
                      onChange={(e) => setBatchForm({ ...batchForm, energy_cost: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                </div>

                <div className="mt-4 flex justify-end">
                  <Button
                    onClick={() => createBatchMutation.mutate()}
                    disabled={createBatchMutation.isPending}
                  >
                    {createBatchMutation.isPending ? "Recording..." : "Record Bulk Batch"}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Active Bulk Batches</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                      <tr>
                        <th className="px-4 py-2.5 font-medium">Batch</th>
                        <th className="px-4 py-2.5 font-medium">Material</th>
                        <th className="px-4 py-2.5 font-medium">Supplier / Source</th>
                        <th className="px-4 py-2.5 font-medium text-right">Remaining</th>
                        <th className="px-4 py-2.5 font-medium text-right">Unit Cost</th>
                        <th className="px-4 py-2.5 font-medium text-right">Total Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#efede8]">
                      {batches?.results.map((b) => (
                        <tr key={b.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5 font-mono text-xs font-medium text-stone-900">
                            {b.batch_code}
                          </td>
                          <td className="px-4 py-2.5 text-stone-700">{b.base_material_name}</td>
                          <td className="px-4 py-2.5 text-stone-600">
                            {b.supplier_name || "In-House Production"}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                            {formatQty(b.remaining_quantity)} / {formatQty(b.initial_quantity)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatCurrency(b.unit_cost)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatCurrency(b.total_cost)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {tab === "packaging" && (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Record Packaging Material Restock (Updates Avg Cost &amp; AP)</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Purchase Code
                    </label>
                    <input
                      value={pkgForm.purchase_code}
                      onChange={(e) => setPkgForm({ ...pkgForm, purchase_code: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Location
                    </label>
                    <select
                      value={pkgForm.location}
                      onChange={(e) => setPkgForm({ ...pkgForm, location: e.target.value })}
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select location...</option>
                      {locations?.results.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Packaging Material
                    </label>
                    <select
                      value={pkgForm.packaging_material}
                      onChange={(e) =>
                        setPkgForm({ ...pkgForm, packaging_material: e.target.value })
                      }
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select packaging...</option>
                      {packaging?.results.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.location_name})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Supplier
                    </label>
                    <select
                      value={pkgForm.supplier}
                      onChange={(e) => setPkgForm({ ...pkgForm, supplier: e.target.value })}
                      className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="">Select supplier...</option>
                      {suppliers?.results.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Quantity Received
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={pkgForm.quantity}
                      onChange={(e) => setPkgForm({ ...pkgForm, quantity: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-stone-700">
                      Total Cost (₦)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={pkgForm.total_cost}
                      onChange={(e) => setPkgForm({ ...pkgForm, total_cost: e.target.value })}
                      className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                </div>
                <div className="mt-4 flex justify-end">
                  <Button
                    onClick={() => createPkgPurchaseMutation.mutate()}
                    disabled={createPkgPurchaseMutation.isPending}
                  >
                    {createPkgPurchaseMutation.isPending
                      ? "Saving..."
                      : "Record Packaging Restock"}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Packaging Inventory Levels</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                      <tr>
                        <th className="px-4 py-2.5 font-medium">Material</th>
                        <th className="px-4 py-2.5 font-medium">Branch</th>
                        <th className="px-4 py-2.5 font-medium text-right">On Hand</th>
                        <th className="px-4 py-2.5 font-medium text-right">Reorder At</th>
                        <th className="px-4 py-2.5 font-medium text-right">Weighted Avg Cost</th>
                        <th className="px-4 py-2.5 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#efede8]">
                      {packaging?.results.map((p) => (
                        <tr key={p.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5 font-medium text-stone-900">
                            {p.name}{" "}
                            <span className="font-mono text-xs text-stone-500">({p.sku_code})</span>
                          </td>
                          <td className="px-4 py-2.5 text-stone-600">{p.location_name}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                            {formatQty(p.quantity_on_hand)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-stone-600">
                            {formatQty(p.reorder_threshold)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatCurrency(p.weighted_avg_cost)}
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge variant={p.is_low_stock ? "danger" : "success"}>
                              {p.is_low_stock ? "Low Stock" : "Healthy"}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            {!!pkgPurchases?.results.length && (
              <Card>
                <CardHeader>
                  <CardTitle>Recent Packaging Purchases</CardTitle>
                </CardHeader>
                <CardContent className="p-0">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">PO Code</th>
                          <th className="px-4 py-2.5 font-medium">Material</th>
                          <th className="px-4 py-2.5 font-medium">Supplier</th>
                          <th className="px-4 py-2.5 font-medium text-right">Qty</th>
                          <th className="px-4 py-2.5 font-medium text-right">Total Cost</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#efede8]">
                        {pkgPurchases.results.map((pp) => (
                          <tr key={pp.id}>
                            <td className="px-4 py-2.5 font-mono text-xs">{pp.purchase_code}</td>
                            <td className="px-4 py-2.5">{pp.packaging_material_name}</td>
                            <td className="px-4 py-2.5 text-stone-600">{pp.supplier_name}</td>
                            <td className="px-4 py-2.5 text-right tabular-nums">
                              {formatQty(pp.quantity)}
                            </td>
                            <td className="px-4 py-2.5 text-right tabular-nums">
                              {formatCurrency(pp.total_cost)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {tab === "suppliers" && (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Add Supplier</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 sm:grid-cols-4">
                  <input
                    placeholder="Supplier Name"
                    value={supForm.name}
                    onChange={(e) => setSupForm({ ...supForm, name: e.target.value })}
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                  />
                  <select
                    value={supForm.supplier_type}
                    onChange={(e) =>
                      setSupForm({
                        ...supForm,
                        supplier_type: e.target.value as Supplier["supplier_type"],
                      })
                    }
                    className="rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                  >
                    <option value="FARM">Farm</option>
                    <option value="COMMODITY">Bulk Commodity</option>
                    <option value="PACKAGING">Packaging</option>
                    <option value="OTHER">Other</option>
                  </select>
                  <input
                    placeholder="Contact Person"
                    value={supForm.contact_person}
                    onChange={(e) => setSupForm({ ...supForm, contact_person: e.target.value })}
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                  />
                  <input
                    placeholder="Phone"
                    value={supForm.phone}
                    onChange={(e) => setSupForm({ ...supForm, phone: e.target.value })}
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="mt-4 flex justify-end">
                  <Button
                    onClick={() => createSupplierMutation.mutate()}
                    disabled={createSupplierMutation.isPending}
                  >
                    {createSupplierMutation.isPending ? "Saving..." : "Save Supplier"}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Suppliers &amp; Accounts Payable</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                      <tr>
                        <th className="px-4 py-2.5 font-medium">Supplier</th>
                        <th className="px-4 py-2.5 font-medium">Type</th>
                        <th className="px-4 py-2.5 font-medium">Contact</th>
                        <th className="px-4 py-2.5 font-medium text-right">Payable Balance (AP)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#efede8]">
                      {suppliers?.results.map((s) => (
                        <tr key={s.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5 font-medium text-stone-900">{s.name}</td>
                          <td className="px-4 py-2.5">
                            <Badge variant="neutral">{s.supplier_type}</Badge>
                          </td>
                          <td className="px-4 py-2.5 text-xs text-stone-600">
                            {s.contact_person || "—"} {s.phone ? `(${s.phone})` : ""}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-medium text-stone-950">
                            {formatCurrency(s.payable_balance)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
