"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import type { GeneratedReport, PaginatedResponse, PnLSnapshot } from "@/types/erp";

export default function FinanceReportsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const today = new Date().toISOString().slice(0, 10);
  const monthStart = `${today.slice(0, 8)}01`;
  const [periodStart, setPeriodStart] = useState(monthStart);
  const [periodEnd, setPeriodEnd] = useState(today);

  const isAdmin = user?.role === "ADMIN";

  const { data: livePnl } = useQuery({
    queryKey: ["live-pnl", periodStart, periodEnd],
    queryFn: () =>
      apiFetch<PnLSnapshot>(
        `/finance/reports/live-pnl/?period_start=${periodStart}&period_end=${periodEnd}`
      ),
    enabled: isAdmin,
  });

  const { data: reports } = useQuery({
    queryKey: ["generated-reports"],
    queryFn: () => apiFetch<PaginatedResponse<GeneratedReport>>("/finance/reports/"),
    enabled: isAdmin,
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiFetch<GeneratedReport>("/finance/reports/generate/", {
        method: "POST",
        body: JSON.stringify({
          period_type: "MONTHLY",
          period_start: periodStart,
          period_end: periodEnd,
        }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["generated-reports"] });
    },
  });

  if (!isAdmin) {
    return (
      <AppShell title="P&L & Financial Reports">
        <Card>
          <CardContent className="py-10 text-center text-sm text-stone-600">
            Financial P&amp;L reports are restricted to Admin accounts.
          </CardContent>
        </Card>
      </AppShell>
    );
  }

  return (
    <AppShell title="Consolidated P&L & Frozen Reports">
      <div className="space-y-6">
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle>Live Consolidated P&amp;L Preview</CardTitle>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="date"
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
                className="rounded-md border border-stone-300 px-2.5 py-1 text-xs"
              />
              <span className="text-xs text-stone-500">to</span>
              <input
                type="date"
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
                className="rounded-md border border-stone-300 px-2.5 py-1 text-xs"
              />
              <Button
                size="sm"
                onClick={() => generateMutation.mutate()}
                disabled={generateMutation.isPending}
              >
                {generateMutation.isPending ? "Freezing..." : "Freeze Monthly Snapshot"}
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {livePnl ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-md border border-[#efede8] p-4">
                  <div className="text-xs text-stone-500">Net Revenue</div>
                  <div className="mt-1 text-xl font-semibold tabular-nums text-stone-950">
                    {formatCurrency(livePnl.pnl.net_revenue)}
                  </div>
                </div>
                <div className="rounded-md border border-[#efede8] p-4">
                  <div className="text-xs text-stone-500">COGS + Spoilage</div>
                  <div className="mt-1 text-xl font-semibold tabular-nums text-stone-950">
                    {formatCurrency(
                      Number(livePnl.pnl.cogs) + Number(livePnl.pnl.spoilage_writeoff)
                    )}
                  </div>
                </div>
                <div className="rounded-md border border-[#efede8] p-4">
                  <div className="text-xs text-stone-500">Gross Profit</div>
                  <div className="mt-1 text-xl font-semibold tabular-nums text-emerald-900">
                    {formatCurrency(livePnl.pnl.gross_profit)}
                  </div>
                </div>
                <div className="rounded-md border border-[#efede8] p-4">
                  <div className="text-xs text-stone-500">Net Profit</div>
                  <div className="mt-1 text-xl font-semibold tabular-nums text-stone-950">
                    {formatCurrency(livePnl.pnl.net_profit)}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-xs text-stone-500">Loading P&amp;L metrics...</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Frozen Period-End Snapshots</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Period</th>
                    <th className="px-4 py-2.5 font-medium">Scope</th>
                    <th className="px-4 py-2.5 font-medium">Date Range</th>
                    <th className="px-4 py-2.5 font-medium text-right">Net Revenue</th>
                    <th className="px-4 py-2.5 font-medium text-right">Net Profit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efede8]">
                  {reports?.results.map((r) => (
                    <tr key={r.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-2.5">
                        <Badge variant="info">{r.period_type_display}</Badge>
                      </td>
                      <td className="px-4 py-2.5 text-stone-700">{r.location_name}</td>
                      <td className="px-4 py-2.5 text-xs text-stone-600 tabular-nums">
                        {r.period_start} → {r.period_end}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums">
                        {formatCurrency(r.snapshot_data?.pnl?.net_revenue)}
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums font-medium">
                        {formatCurrency(r.snapshot_data?.pnl?.net_profit)}
                      </td>
                    </tr>
                  ))}
                  {!reports?.results.length && (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-xs text-stone-500">
                        No frozen reports generated yet.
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
