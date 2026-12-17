import { useQuery } from "@tanstack/react-query";
import { ClipboardCheck, PackageCheck, Users } from "lucide-react";
import { apiClient } from "../../services/api";

interface SupplierDashboardData {
  organization_name: string;
  kpis: {
    total_purchase_orders: number;
    open_purchase_orders: number;
    supplier_contacts: number;
  };
}

export function SupplierDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "supplier"],
    queryFn: async () => (await apiClient.get<SupplierDashboardData>("/dashboards/supplier/")).data,
    retry: false,
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading supplier portal...</div>;
  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with a Supplier account to view purchase orders and fulfillment scorecards.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Supplier Collaboration Portal</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{data.organization_name}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Total POs</span>
            <ClipboardCheck className="h-5 w-5 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.total_purchase_orders}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Open POs</span>
            <PackageCheck className="h-5 w-5 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.open_purchase_orders}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Active Contacts</span>
            <Users className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.supplier_contacts}</p>
        </div>
      </div>
    </div>
  );
}
