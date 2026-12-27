"use client";

import { useQuery } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { useMemo } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency, formatQty } from "@/lib/utils";
import type { FinishedStock, PaginatedResponse, ProductSKU } from "@/types/erp";

const columnHelper = createColumnHelper<FinishedStock>();

export default function InventoryPage() {
  const { user } = useAuth();
  const showCogs = user?.role !== "BRANCH_SALES_REP";

  const { data: stockData, isLoading: stockLoading } = useQuery({
    queryKey: ["finished-stock"],
    queryFn: () => apiFetch<PaginatedResponse<FinishedStock>>("/inventory/finished-stock/?page_size=500"),
    enabled: !!user,
  });

  const { data: skusData } = useQuery({
    queryKey: ["product-skus"],
    queryFn: () => apiFetch<PaginatedResponse<ProductSKU>>("/inventory/skus/?page_size=500"),
    enabled: !!user,
  });

  const columns = useMemo(() => {
    const baseCols = [
      columnHelper.accessor("location_code", {
        header: "Branch",
        cell: (info) => <Badge variant="neutral">{info.getValue()}</Badge>,
      }),
      columnHelper.accessor("product_sku_code", {
        header: "SKU Code",
        cell: (info) => <span className="font-mono text-xs">{info.getValue()}</span>,
      }),
      columnHelper.accessor("product_sku_name", {
        header: "Product",
        cell: (info) => <span className="font-medium text-stone-900">{info.getValue()}</span>,
      }),
      columnHelper.accessor("quantity_on_hand", {
        header: "On Hand",
        cell: (info) => <span className="tabular-nums font-medium">{formatQty(info.getValue())}</span>,
      }),
    ];

    if (showCogs) {
      baseCols.push(
        columnHelper.accessor("weighted_avg_cogs", {
          header: "Avg COGS",
          cell: (info) => (
            <span className="tabular-nums text-stone-700">{formatCurrency(info.getValue())}</span>
          ),
        })
      );
    }
    return baseCols;
  }, [showCogs]);

  const table = useReactTable({
    data: stockData?.results ?? [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <AppShell title="Inventory & SKU Catalog">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Finished Stock by Branch</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  {table.getHeaderGroups().map((hg) => (
                    <tr key={hg.id}>
                      {hg.headers.map((header) => (
                        <th key={header.id} className="px-4 py-2.5 font-medium">
                          {flexRender(header.column.columnDef.header, header.getContext())}
                        </th>
                      ))}
                    </tr>
                  ))}
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {stockLoading ? (
                    <tr>
                      <td colSpan={columns.length} className="px-4 py-6 text-center text-xs text-stone-500">
                        Loading stock...
                      </td>
                    </tr>
                  ) : table.getRowModel().rows.length === 0 ? (
                    <tr>
                      <td colSpan={columns.length} className="px-4 py-6 text-center text-xs text-stone-500">
                        No finished stock records found.
                      </td>
                    </tr>
                  ) : (
                    table.getRowModel().rows.map((row) => (
                      <tr key={row.id} className="hover:bg-stone-50/70">
                        {row.getVisibleCells().map((cell) => (
                          <td key={cell.id} className="px-4 py-2.5">
                            {flexRender(cell.column.columnDef.cell, cell.getContext())}
                          </td>
                        ))}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Enabled Product SKUs & Price Tiers</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">SKU</th>
                    <th className="px-4 py-2.5 font-medium">Base Material</th>
                    <th className="px-4 py-2.5 font-medium text-right">Units / SKU</th>
                    <th className="px-4 py-2.5 font-medium text-right">B2C Retail</th>
                    <th className="px-4 py-2.5 font-medium text-right">B2B Wholesale</th>
                    <th className="px-4 py-2.5 font-medium">Channels</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {skusData?.results.map((sku) => (
                    <tr key={sku.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5">
                        <div className="font-medium text-stone-900">{sku.name}</div>
                        <div className="font-mono text-xs text-stone-500">{sku.sku_code}</div>
                      </td>
                      <td className="px-4 py-2.5 text-stone-700">{sku.base_material_name}</td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatQty(sku.base_units_per_sku)} {sku.base_unit}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(sku.retail_price)}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(sku.wholesale_price)}
                      </td>
                      <td className="px-4 py-2.5 space-x-1">
                        {sku.allow_b2b && <Badge variant="info">B2B</Badge>}
                        {sku.allow_b2c && <Badge variant="success">B2C</Badge>}
                        {sku.is_salvage && <Badge variant="warning">Salvage</Badge>}
                      </td>
                    </tr>
                  ))}
                  {!skusData?.results.length && (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-xs text-stone-500">
                        No SKUs enabled for your branch.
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
