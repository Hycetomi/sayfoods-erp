"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";
import { cn, formatCurrency } from "@/lib/utils";
import type {
  PaginatedResponse,
  PayrollRecord,
  StaffDeduction,
  StaffProfile,
} from "@/types/erp";

export default function PayrollPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMIN";
  const canAccess = isAdmin || user?.role === "HQ_MANAGER";

  const [tab, setTab] = useState<"deductions" | "payroll" | "staff">(
    isAdmin ? "payroll" : "deductions"
  );
  const [error, setError] = useState<string | null>(null);
  const [payrollMonth, setPayrollMonth] = useState(`${new Date().toISOString().slice(0, 7)}-01`);

  const [deductionForm, setDeductionForm] = useState({
    staff: "",
    deduction_type: "ABSENCE_FINE" as StaffDeduction["deduction_type"],
    amount: "",
    deduction_date: new Date().toISOString().slice(0, 10),
    payroll_month: `${new Date().toISOString().slice(0, 7)}-01`,
    reason: "",
  });

  const { data: staffList } = useQuery({
    queryKey: ["staff-profiles"],
    queryFn: () => apiFetch<PaginatedResponse<StaffProfile>>("/core/staff/?page_size=500"),
    enabled: canAccess,
  });

  const { data: deductions } = useQuery({
    queryKey: ["staff-deductions"],
    queryFn: () => apiFetch<PaginatedResponse<StaffDeduction>>("/finance/staff-deductions/"),
    enabled: canAccess,
  });

  const { data: payrolls } = useQuery({
    queryKey: ["payroll-records"],
    queryFn: () => apiFetch<PaginatedResponse<PayrollRecord>>("/finance/payroll/"),
    enabled: isAdmin,
  });

  const logDeductionMutation = useMutation({
    mutationFn: () =>
      apiFetch<StaffDeduction>("/finance/staff-deductions/", {
        method: "POST",
        body: JSON.stringify(deductionForm),
      }),
    onSuccess: () => {
      setError(null);
      setDeductionForm((f) => ({ ...f, amount: "", reason: "" }));
      void queryClient.invalidateQueries({ queryKey: ["staff-deductions"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to log deduction"),
  });

  const approveDeductionMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<StaffDeduction>(`/finance/staff-deductions/${id}/approve/`, { method: "POST" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["staff-deductions"] }),
  });

  const generatePayrollMutation = useMutation({
    mutationFn: () =>
      apiFetch<PayrollRecord[]>("/finance/payroll/generate/", {
        method: "POST",
        body: JSON.stringify({ payroll_month: payrollMonth }),
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["payroll-records"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to generate payroll"),
  });

  const approvePayrollMutation = useMutation({
    mutationFn: ({ id, mark_paid }: { id: string; mark_paid: boolean }) =>
      apiFetch<PayrollRecord>(`/finance/payroll/${id}/approve/`, {
        method: "POST",
        body: JSON.stringify({ mark_paid }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["payroll-records"] }),
  });

  if (!canAccess) {
    return (
      <AppShell title="HR & Payroll">
        <Card>
          <CardContent className="py-10 text-center text-sm text-stone-600">
            HR &amp; Payroll tools are restricted to HQ Managers and Admins.
          </CardContent>
        </Card>
      </AppShell>
    );
  }

  return (
    <AppShell title="HR, Staff Deductions & Monthly Payroll">
      <div className="space-y-6">
        <div className="flex gap-2 border-b border-[#e5e2dc]">
          {isAdmin && (
            <button
              onClick={() => setTab("payroll")}
              className={cn(
                "border-b-2 px-4 py-2 text-sm font-medium cursor-pointer",
                tab === "payroll"
                  ? "border-[#14532d] text-[#14532d]"
                  : "border-transparent text-stone-500 hover:text-stone-900"
              )}
            >
              Monthly Payroll
            </button>
          )}
          <button
            onClick={() => setTab("deductions")}
            className={cn(
              "border-b-2 px-4 py-2 text-sm font-medium cursor-pointer",
              tab === "deductions"
                ? "border-[#14532d] text-[#14532d]"
                : "border-transparent text-stone-500 hover:text-stone-900"
            )}
          >
            Fines, Damages &amp; Advances
          </button>
          <button
            onClick={() => setTab("staff")}
            className={cn(
              "border-b-2 px-4 py-2 text-sm font-medium cursor-pointer",
              tab === "staff"
                ? "border-[#14532d] text-[#14532d]"
                : "border-transparent text-stone-500 hover:text-stone-900"
            )}
          >
            Staff Directory
          </button>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        {tab === "payroll" && isAdmin && (
          <div className="space-y-6">
            <Card>
              <CardHeader className="flex flex-wrap items-center justify-between gap-3">
                <CardTitle>Generate Monthly Payroll (Base Salary − Approved Deductions)</CardTitle>
                <div className="flex items-center gap-2">
                  <input
                    type="date"
                    value={payrollMonth}
                    onChange={(e) => setPayrollMonth(e.target.value)}
                    className="rounded-md border border-stone-300 px-2.5 py-1 text-xs"
                  />
                  <Button
                    size="sm"
                    onClick={() => generatePayrollMutation.mutate()}
                    disabled={generatePayrollMutation.isPending}
                  >
                    {generatePayrollMutation.isPending ? "Calculating..." : "Generate Payroll"}
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                      <tr>
                        <th className="px-4 py-2.5 font-medium">Staff</th>
                        <th className="px-4 py-2.5 font-medium">Month</th>
                        <th className="px-4 py-2.5 font-medium text-right">Base Salary</th>
                        <th className="px-4 py-2.5 font-medium text-right">Deductions</th>
                        <th className="px-4 py-2.5 font-medium text-right">Net Pay</th>
                        <th className="px-4 py-2.5 font-medium">Status</th>
                        <th className="px-4 py-2.5 font-medium text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#efede8]">
                      {payrolls?.results.map((pr) => (
                        <tr key={pr.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5">
                            <div className="font-medium text-stone-900">{pr.staff_name}</div>
                            <div className="text-xs text-stone-500">
                              {pr.staff_job_title} · {pr.location_name}
                            </div>
                          </td>
                          <td className="px-4 py-2.5 text-xs tabular-nums text-stone-600">
                            {pr.payroll_month.slice(0, 7)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatCurrency(pr.base_salary_snapshot)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-red-700">
                            −{formatCurrency(pr.total_deductions)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-semibold text-stone-950">
                            {formatCurrency(pr.net_pay)}
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge
                              variant={
                                pr.status === "PAID"
                                  ? "success"
                                  : pr.status === "APPROVED"
                                    ? "info"
                                    : "warning"
                              }
                            >
                              {pr.status}
                            </Badge>
                          </td>
                          <td className="px-4 py-2.5 text-right space-x-2">
                            {pr.status === "DRAFT" && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() =>
                                  approvePayrollMutation.mutate({ id: pr.id, mark_paid: false })
                                }
                              >
                                Approve
                              </Button>
                            )}
                            {(pr.status === "DRAFT" || pr.status === "APPROVED") && (
                              <Button
                                size="sm"
                                onClick={() =>
                                  approvePayrollMutation.mutate({ id: pr.id, mark_paid: true })
                                }
                              >
                                Mark Paid
                              </Button>
                            )}
                          </td>
                        </tr>
                      ))}
                      {!payrolls?.results.length && (
                        <tr>
                          <td colSpan={7} className="px-4 py-6 text-center text-xs text-stone-500">
                            Click &ldquo;Generate Payroll&rdquo; to calculate monthly net pay.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {tab === "deductions" && (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Log Staff Deduction or Salary Advance</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 sm:grid-cols-4">
                  <select
                    value={deductionForm.staff}
                    onChange={(e) => setDeductionForm({ ...deductionForm, staff: e.target.value })}
                    className="rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                  >
                    <option value="">Select staff member...</option>
                    {staffList?.results.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.full_name} ({s.job_title})
                      </option>
                    ))}
                  </select>
                  <select
                    value={deductionForm.deduction_type}
                    onChange={(e) =>
                      setDeductionForm({
                        ...deductionForm,
                        deduction_type: e.target.value as StaffDeduction["deduction_type"],
                      })
                    }
                    className="rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm"
                  >
                    <option value="ABSENCE_FINE">Absence Fine</option>
                    <option value="DAMAGE_DEDUCTION">Damage Deduction</option>
                    <option value="SALARY_ADVANCE">Salary Advance</option>
                  </select>
                  <input
                    type="number"
                    step="0.01"
                    placeholder="Amount (₦)"
                    value={deductionForm.amount}
                    onChange={(e) => setDeductionForm({ ...deductionForm, amount: e.target.value })}
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm tabular-nums"
                  />
                  <input
                    placeholder="Reason"
                    value={deductionForm.reason}
                    onChange={(e) => setDeductionForm({ ...deductionForm, reason: e.target.value })}
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="mt-4 flex justify-end">
                  <Button
                    onClick={() => logDeductionMutation.mutate()}
                    disabled={logDeductionMutation.isPending}
                  >
                    {logDeductionMutation.isPending ? "Saving..." : "Log Deduction"}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Logged Deductions &amp; Advances</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                      <tr>
                        <th className="px-4 py-2.5 font-medium">Staff</th>
                        <th className="px-4 py-2.5 font-medium">Type</th>
                        <th className="px-4 py-2.5 font-medium">Reason</th>
                        <th className="px-4 py-2.5 font-medium text-right">Amount</th>
                        <th className="px-4 py-2.5 font-medium">Approval</th>
                        {isAdmin && <th className="px-4 py-2.5 font-medium text-right">Action</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#efede8]">
                      {deductions?.results.map((d) => (
                        <tr key={d.id} className="hover:bg-stone-50/70">
                          <td className="px-4 py-2.5 font-medium text-stone-900">{d.staff_name}</td>
                          <td className="px-4 py-2.5">
                            <Badge variant="neutral">{d.deduction_type_display}</Badge>
                          </td>
                          <td className="px-4 py-2.5 text-stone-600">{d.reason}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatCurrency(d.amount)}
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge variant={d.is_approved ? "success" : "warning"}>
                              {d.is_approved ? "Approved" : "Pending"}
                            </Badge>
                          </td>
                          {isAdmin && (
                            <td className="px-4 py-2.5 text-right">
                              {!d.is_approved && (
                                <Button
                                  size="sm"
                                  onClick={() => approveDeductionMutation.mutate(d.id)}
                                >
                                  Approve
                                </Button>
                              )}
                            </td>
                          )}
                        </tr>
                      ))}
                      {!deductions?.results.length && (
                        <tr>
                          <td
                            colSpan={isAdmin ? 6 : 5}
                            className="px-4 py-6 text-center text-xs text-stone-500"
                          >
                            No staff deductions logged yet.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {tab === "staff" && (
          <Card>
            <CardHeader>
              <CardTitle>Staff Profiles (Including Non-System Staff)</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#efede8] bg-stone-50 text-xs text-stone-500">
                    <tr>
                      <th className="px-4 py-2.5 font-medium">Name</th>
                      <th className="px-4 py-2.5 font-medium">Role / Title</th>
                      <th className="px-4 py-2.5 font-medium">Branch</th>
                      <th className="px-4 py-2.5 font-medium text-right">Base Salary</th>
                      <th className="px-4 py-2.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#efede8]">
                    {staffList?.results.map((s) => (
                      <tr key={s.id} className="hover:bg-stone-50/70">
                        <td className="px-4 py-2.5 font-medium text-stone-900">
                          {s.full_name}
                          <div className="text-xs font-normal text-stone-500">{s.phone}</div>
                        </td>
                        <td className="px-4 py-2.5 text-stone-700">{s.job_title}</td>
                        <td className="px-4 py-2.5 text-stone-600">{s.location_name}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {formatCurrency(s.base_salary)}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={s.employment_status === "ACTIVE" ? "success" : "neutral"}>
                            {s.employment_status}
                          </Badge>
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
    </AppShell>
  );
}
