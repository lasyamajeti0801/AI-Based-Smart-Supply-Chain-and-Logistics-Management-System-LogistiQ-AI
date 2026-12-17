import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Navigation } from "lucide-react";
import { apiClient } from "../../services/api";

interface DeliveryAgentDashboardData {
  organization_name: string;
  kpis: {
    assigned_deliveries: number;
    completed_deliveries: number;
  };
}

export function DeliveryAgentDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "delivery-agent"],
    queryFn: async () =>
      (await apiClient.get<DeliveryAgentDashboardData>("/dashboards/delivery-agent/")).data,
    retry: false,
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading delivery schedule...</div>;
  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with a Delivery Agent account to view assigned routes and proof of delivery.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Delivery Agent Route Console</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{data.organization_name}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Assigned Deliveries</span>
            <Navigation className="h-5 w-5 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.assigned_deliveries}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Completed PODs</span>
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.completed_deliveries}</p>
        </div>
      </div>
    </div>
  );
}
