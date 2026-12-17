import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Building2, Package, ShoppingCart, Truck, Users } from "lucide-react";
import { DataTable } from "../../components/DataTable";
import { KpiCard } from "../../components/KpiCard";
import { ErrorAlert, LoadingState } from "../../components/StateFeedback";
import { apiClient } from "../../services/api";

interface AnalystDashboardData {
  organization_name: string;
  kpis: {
    active_users: number;
    suppliers: number;
    products: number;
    warehouses: number;
    orders: number;
  };
  domain_summary: Array<{ domain: string; records: number }>;
}

export function AnalystDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "analyst"],
    queryFn: async () => (await apiClient.get<AnalystDashboardData>("/dashboards/analyst/")).data,
    retry: false,
  });

  if (isLoading) return <LoadingState message="Loading supply chain KPI analytics..." />;
  if (isError || !data) {
    return (
      <ErrorAlert message="Sign in with Supply Chain Analyst permissions to access KPI dashboards." />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Supply Chain Analyst KPI Dashboard</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{data.organization_name}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard label="Active Staff" value={data.kpis.active_users} icon={Users} />
        <KpiCard label="Suppliers" value={data.kpis.suppliers} icon={Truck} tone="emerald" />
        <KpiCard label="Products" value={data.kpis.products} icon={Package} />
        <KpiCard label="Warehouses" value={data.kpis.warehouses} icon={Building2} tone="amber" />
        <KpiCard label="Sales Orders" value={data.kpis.orders} icon={ShoppingCart} tone="emerald" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Operational Record Volume by Domain</h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.domain_summary}>
                <XAxis dataKey="domain" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="records" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-base font-semibold">Domain Telemetry Table</h2>
          <DataTable
            data={data.domain_summary}
            columns={[
              { key: "domain", header: "Supply Chain Domain" },
              { key: "records", header: "Active Records" },
            ]}
            searchPlaceholder="Filter domain..."
          />
        </div>
      </div>
    </div>
  );
}
