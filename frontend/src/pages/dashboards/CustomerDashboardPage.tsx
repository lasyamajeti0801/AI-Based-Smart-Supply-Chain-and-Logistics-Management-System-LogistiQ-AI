import { useQuery } from "@tanstack/react-query";
import { ShoppingBag, Truck } from "lucide-react";
import { apiClient } from "../../services/api";

interface CustomerDashboardData {
  organization_name: string;
  kpis: {
    total_orders: number;
    in_transit_orders: number;
  };
}

export function CustomerDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "customer"],
    queryFn: async () => (await apiClient.get<CustomerDashboardData>("/dashboards/customer/")).data,
    retry: false,
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading customer orders...</div>;
  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with a Customer account to track orders and shipments.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Customer Orders & Tracking</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{data.organization_name}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Total Orders</span>
            <ShoppingBag className="h-5 w-5 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.total_orders}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">In Transit</span>
            <Truck className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.in_transit_orders}</p>
        </div>
      </div>
    </div>
  );
}
