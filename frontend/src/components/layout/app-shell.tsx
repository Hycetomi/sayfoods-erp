"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeftRight,
  BarChart3,
  Bell,
  Boxes,
  CheckCircle2,
  ClipboardList,
  Factory,
  LayoutDashboard,
  LogOut,
  Menu,
  PackagePlus,
  Receipt,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { NotificationItem, PaginatedResponse, UserRole } from "@/types/erp";

interface NavItem {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  {
    href: "/",
    label: "Overview",
    icon: LayoutDashboard,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/inventory",
    label: "Inventory & SKUs",
    icon: Boxes,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/operations/procurement",
    label: "Procurement & Intake",
    icon: PackagePlus,
    roles: ["ADMIN", "HQ_MANAGER"],
  },
  {
    href: "/operations/processing",
    label: "Sorting & Processing",
    icon: Factory,
    roles: ["ADMIN", "HQ_MANAGER"],
  },
  {
    href: "/operations/transfers",
    label: "Branch Transfers",
    icon: ArrowLeftRight,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/sales/customers",
    label: "Customers",
    icon: Users,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/sales/orders",
    label: "Orders & Invoices",
    icon: ClipboardList,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/sales/payments",
    label: "Payments & FIFO",
    icon: CheckCircle2,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/finance/expenses",
    label: "Operating Expenses",
    icon: Receipt,
    roles: ["ADMIN", "HQ_MANAGER", "BRANCH_SALES_REP"],
  },
  {
    href: "/finance/payroll",
    label: "HR & Payroll",
    icon: UserCheck,
    roles: ["ADMIN", "HQ_MANAGER"],
  },
  {
    href: "/finance/reports",
    label: "P&L & Reports",
    icon: BarChart3,
    roles: ["ADMIN"],
  },
];

export function AppShell({ children, title }: { children: ReactNode; title: string }) {
  const { user, isLoading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifications } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<PaginatedResponse<NotificationItem>>("/core/notifications/"),
    enabled: !!user,
    refetchInterval: 60_000,
  });

  // Server-side count so the badge is right even with more than one page of notifications
  const { data: unreadData } = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: () =>
      apiFetch<PaginatedResponse<NotificationItem>>("/core/notifications/?is_read=false&page_size=1"),
    enabled: !!user,
    refetchInterval: 60_000,
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<NotificationItem>(`/core/notifications/${id}/mark-read/`, { method: "POST" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ marked_read: number }>("/core/notifications/mark-all-read/", { method: "POST" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace("/login");
    }
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f8f7f4] text-sm text-stone-500">
        Loading Sayfoods ERP...
      </div>
    );
  }

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));
  const unreadCount = unreadData?.count ?? 0;

  return (
    <div className="flex min-h-screen bg-[#f8f7f4]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[#e5e2dc] bg-white lg:flex">
        <div className="border-b border-[#efede8] px-6 py-5">
          <div className="text-base font-semibold tracking-tight text-stone-950">Sayfoods ERP</div>
          <div className="mt-1 text-xs text-stone-500">
            {user.assigned_location_name || "All Branches (HQ)"}
          </div>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-[#14532d]/10 text-[#14532d]"
                    : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-[#efede8] p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="truncate text-xs font-medium text-stone-800">{user.username}</span>
            <Badge variant="neutral">{user.role_display}</Badge>
          </div>
          <Button variant="outline" size="sm" className="w-full" onClick={logout}>
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </Button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/30" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-[#efede8] px-5 py-4">
              <span className="font-semibold text-stone-950">Sayfoods ERP</span>
              <button onClick={() => setMobileOpen(false)} aria-label="Close menu">
                <X className="h-5 w-5 text-stone-600" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 overflow-y-auto p-3">
              {visibleNav.map((item) => {
                const Icon = item.icon;
                const active =
                  item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={cn(
                      "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium",
                      active ? "bg-[#14532d]/10 text-[#14532d]" : "text-stone-700"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
            <div className="border-t border-[#efede8] p-4">
              <Button variant="outline" size="sm" className="w-full" onClick={logout}>
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </Button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-[#e5e2dc] bg-white/95 px-4 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              className="rounded-md p-1.5 text-stone-600 hover:bg-stone-100 lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-base font-semibold tracking-tight text-stone-900">{title}</h1>
          </div>
          <div className="relative flex items-center gap-3 text-xs text-stone-500">
            {/* Notification Bell */}
            <button
              onClick={() => setNotifOpen((v) => !v)}
              className="relative rounded-md p-1.5 text-stone-600 hover:bg-stone-100 cursor-pointer"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">
                  {unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-10 z-50 w-80 rounded-lg border border-[#e5e2dc] bg-white shadow-lg">
                <div className="flex items-center justify-between border-b border-[#efede8] px-3 py-2.5">
                  <span className="text-xs font-semibold text-stone-900">
                    Notifications ({unreadCount} unread)
                  </span>
                  {unreadCount > 0 && (
                    <button
                      onClick={() => markAllMutation.mutate()}
                      className="text-xs font-medium text-[#14532d] hover:underline cursor-pointer"
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 divide-y divide-[#efede8] overflow-y-auto">
                  {notifications?.results.length ? (
                    notifications.results.slice(0, 10).map((n) => (
                      <div
                        key={n.id}
                        className={cn("p-3 text-left", !n.is_read && "bg-emerald-50/40")}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-xs font-semibold text-stone-900">{n.title}</span>
                          {!n.is_read && (
                            <button
                              onClick={() => markReadMutation.mutate(n.id)}
                              className="shrink-0 text-[11px] text-[#14532d] hover:underline cursor-pointer"
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                        <p className="mt-0.5 text-xs text-stone-600">{n.message}</p>
                      </div>
                    ))
                  ) : (
                    <div className="p-4 text-center text-xs text-stone-500">
                      No notifications yet.
                    </div>
                  )}
                </div>
              </div>
            )}

            <span className="hidden sm:inline">{user.assigned_location_code || "CONSOLIDATED"}</span>
            <Badge variant="success">{user.role_display}</Badge>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
