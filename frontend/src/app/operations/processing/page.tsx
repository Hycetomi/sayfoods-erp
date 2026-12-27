"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { z } from "zod";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency, formatQty } from "@/lib/utils";
import type {
  BaseMaterial,
  BulkBatch,
  Location,
  PaginatedResponse,
  ProcessingRun,
  ProductSKU,
} from "@/types/erp";

const processingRunSchema = z.object({
  run_code: z.string().min(2, "Run code is required"),
  location: z.string().min(1, "Select HQ location"),
  base_material: z.string().min(1, "Select base material"),
  spoilage_quantity: z.coerce.number().min(0, "Spoilage cannot be negative"),
  notes: z.string().optional(),
  inputs: z
    .array(
      z.object({
        bulk_batch_id: z.string().min(1, "Select batch"),
        quantity_used: z.coerce.number().positive("Must be > 0"),
      })
    )
    .min(1, "Add at least one input batch"),
  outputs: z
    .array(
      z.object({
        product_sku_id: z.string().min(1, "Select SKU"),
        quantity_produced: z.coerce.number().positive("Must be > 0"),
        is_salvage: z.boolean(),
      })
    )
    .min(1, "Add at least one output SKU"),
});

type ProcessingFormValues = z.infer<typeof processingRunSchema>;

export default function ProcessingRunsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);

  const { data: locations } = useQuery({
    queryKey: ["locations", "repackage"],
    queryFn: () => apiFetch<PaginatedResponse<Location>>("/core/locations/?can_repackage=true&page_size=500"),
    enabled: !!user,
  });

  const { data: materials } = useQuery({
    queryKey: ["base-materials"],
    queryFn: () => apiFetch<PaginatedResponse<BaseMaterial>>("/inventory/base-materials/?page_size=500"),
    enabled: !!user,
  });

  const { data: batches } = useQuery({
    queryKey: ["bulk-batches"],
    queryFn: () => apiFetch<PaginatedResponse<BulkBatch>>("/operations/bulk-batches/?page_size=500"),
    enabled: !!user,
  });

  const { data: skus } = useQuery({
    queryKey: ["product-skus"],
    queryFn: () => apiFetch<PaginatedResponse<ProductSKU>>("/inventory/skus/?page_size=500"),
    enabled: !!user,
  });

  const { data: runs } = useQuery({
    queryKey: ["processing-runs"],
    queryFn: () => apiFetch<PaginatedResponse<ProcessingRun>>("/operations/processing-runs/"),
    enabled: !!user,
  });

  const form = useForm<ProcessingFormValues>({
    resolver: zodResolver(processingRunSchema),
    defaultValues: {
      run_code: `RUN-${Date.now().toString().slice(-6)}`,
      location: "",
      base_material: "",
      spoilage_quantity: 0,
      notes: "",
      inputs: [{ bulk_batch_id: "", quantity_used: 0 }],
      outputs: [{ product_sku_id: "", quantity_produced: 0, is_salvage: false }],
    },
  });

  const inputFields = useFieldArray({ control: form.control, name: "inputs" });
  const outputFields = useFieldArray({ control: form.control, name: "outputs" });

  const watchInputs = form.watch("inputs");
  const watchOutputs = form.watch("outputs");
  const watchSpoilage = Number(form.watch("spoilage_quantity") || 0);

  const skuMap = new Map(skus?.results.map((s) => [s.id, s]) ?? []);
  const totalInputUnits = watchInputs.reduce((sum, i) => sum + Number(i.quantity_used || 0), 0);
  const totalOutputBaseUnits = watchOutputs.reduce((sum, o) => {
    const sku = skuMap.get(o.product_sku_id);
    const factor = sku ? Number(sku.base_units_per_sku) : 0;
    return sum + Number(o.quantity_produced || 0) * factor;
  }, 0);
  const accountedUnits = totalOutputBaseUnits + watchSpoilage;
  const variance = totalInputUnits - accountedUnits;
  const isBalanced = totalInputUnits > 0 && Math.abs(variance) < 0.0001;

  const mutation = useMutation({
    mutationFn: (payload: ProcessingFormValues) =>
      apiFetch<ProcessingRun>("/operations/processing-runs/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setFormError(null);
      void queryClient.invalidateQueries({ queryKey: ["processing-runs"] });
      void queryClient.invalidateQueries({ queryKey: ["bulk-batches"] });
      void queryClient.invalidateQueries({ queryKey: ["finished-stock"] });
      form.reset({
        run_code: `RUN-${Date.now().toString().slice(-6)}`,
        location: "",
        base_material: "",
        spoilage_quantity: 0,
        notes: "",
        inputs: [{ bulk_batch_id: "", quantity_used: 0 }],
        outputs: [{ product_sku_id: "", quantity_produced: 0, is_salvage: false }],
      });
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : "Failed to execute processing run");
    },
  });

  const onSubmit = (values: ProcessingFormValues) => {
    if (!isBalanced) {
      setFormError(
        `Mass balance mismatch: inputs (${totalInputUnits}) must equal outputs (${totalOutputBaseUnits}) + spoilage (${watchSpoilage}).`
      );
      return;
    }
    setFormError(null);
    mutation.mutate(values);
  };

  return (
    <AppShell title="Universal Bulk-to-Pack Processing (HQ)">
      <div className="space-y-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Execute Sorting / Repackaging Run</CardTitle>
            <Badge variant={isBalanced ? "success" : "warning"}>
              {isBalanced
                ? `Balanced (${formatQty(totalInputUnits)} units)`
                : `Variance: ${formatQty(variance)} base units`}
            </Badge>
          </CardHeader>
          <CardContent>
            <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-5">
              {formError && (
                <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {formError}
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Run Code</label>
                  <input
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                    {...form.register("run_code")}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">HQ Location</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("location")}
                  >
                    <option value="">Select location...</option>
                    {locations?.results.map((loc) => (
                      <option key={loc.id} value={loc.id}>
                        {loc.name} ({loc.code})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">Base Material</label>
                  <select
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                    {...form.register("base_material")}
                  >
                    <option value="">Select material...</option>
                    {materials?.results.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} ({m.base_unit})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-stone-700">
                    Spoilage (Base Units)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                    {...form.register("spoilage_quantity")}
                  />
                </div>
              </div>

              {/* Inputs */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-stone-600">
                    Input Bulk Batches ({formatQty(totalInputUnits)} base units)
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => inputFields.append({ bulk_batch_id: "", quantity_used: 0 })}
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Batch
                  </Button>
                </div>
                {inputFields.fields.map((field, index) => (
                  <div key={field.id} className="grid grid-cols-12 gap-2">
                    <select
                      className="col-span-7 rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      {...form.register(`inputs.${index}.bulk_batch_id`)}
                    >
                      <option value="">Select bulk batch...</option>
                      {batches?.results.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.batch_code} — {b.base_material_name} (avail: {formatQty(b.remaining_quantity)})
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      placeholder="Base units"
                      className="col-span-4 rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                      {...form.register(`inputs.${index}.quantity_used`)}
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="col-span-1"
                      onClick={() => inputFields.remove(index)}
                      disabled={inputFields.fields.length === 1}
                    >
                      <Trash2 className="h-4 w-4 text-stone-500" />
                    </Button>
                  </div>
                ))}
              </div>

              {/* Outputs */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-stone-600">
                    Finished & Salvage Outputs ({formatQty(totalOutputBaseUnits)} base units)
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      outputFields.append({
                        product_sku_id: "",
                        quantity_produced: 0,
                        is_salvage: false,
                      })
                    }
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Output
                  </Button>
                </div>
                {outputFields.fields.map((field, index) => (
                  <div key={field.id} className="grid grid-cols-12 items-center gap-2">
                    <select
                      className="col-span-6 rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                      {...form.register(`outputs.${index}.product_sku_id`)}
                    >
                      <option value="">Select SKU...</option>
                      {skus?.results.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({formatQty(s.base_units_per_sku)} {s.base_unit}/SKU)
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      placeholder="Qty produced"
                      className="col-span-3 rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                      {...form.register(`outputs.${index}.quantity_produced`)}
                    />
                    <label className="col-span-2 flex items-center gap-1.5 text-xs text-stone-700">
                      <input type="checkbox" {...form.register(`outputs.${index}.is_salvage`)} />
                      Salvage
                    </label>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="col-span-1"
                      onClick={() => outputFields.remove(index)}
                      disabled={outputFields.fields.length === 1}
                    >
                      <Trash2 className="h-4 w-4 text-stone-500" />
                    </Button>
                  </div>
                ))}
              </div>

              <div className="flex justify-end">
                <Button type="submit" disabled={mutation.isPending || !isBalanced}>
                  {mutation.isPending ? "Executing Run..." : "Commit Processing Run"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Processing Runs</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Run Code</th>
                    <th className="px-4 py-2.5 font-medium">Material</th>
                    <th className="px-4 py-2.5 font-medium text-right">Spoilage Qty</th>
                    <th className="px-4 py-2.5 font-medium text-right">Spoilage Write-Off</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {runs?.results.map((run) => (
                    <tr key={run.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5 font-medium text-stone-900">{run.run_code}</td>
                      <td className="px-4 py-2.5 text-stone-700">{run.base_material_name}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatQty(run.spoilage_quantity)}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(run.spoilage_cost)}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={run.status === "COMPLETED" ? "success" : "danger"}>
                          {run.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {!runs?.results.length && (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-xs text-stone-500">
                        No processing runs recorded yet.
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
