import { useQuery } from "@tanstack/react-query";
import { Building2, ShieldAlert, Users, Activity } from "lucide-react";
import { apiClient } from "../../services/api";

interface SuperAdminStats {
  role: string;
  kpis: {
    total_organizations: number;
    active_organizations: number;
    total_users: number;
    active_users: number;
  };
  role_distribution: Array<{ role: string; count: number }>;
  organizations: Array<{
    id: string;
    name: string;
    code: string;
    industry: string;
    is_active: boolean;
    user_count: number;
  }>;
}

export function SuperAdminDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "super-admin"],
    queryFn: async () => {
      const res = await apiClient.get<SuperAdminStats>("/dashboards/super-admin/");
      return res.data;
    },
    retry: false,
  });

  if (isLoading) {
    return <div className="p-6 text-sm text-slate-500">Loading platform metrics...</div>;
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with a Super Admin account to view multi-tenant platform telemetry.
      </div>
    );
  }

  const cards = [
    { label: "Total Organizations", value: data.kpis.total_organizations, icon: Building2 },
    { label: "Active Tenants", value: data.kpis.active_organizations, icon: Activity },
    { label: "Total Users", value: data.kpis.total_users, icon: Users },
    { label: "Active Users", value: data.kpis.active_users, icon: ShieldAlert },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Super Admin Platform Dashboard</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Cross-organization governance, tenant provisioning, and global user metrics.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map(({ label, value, icon: Icon }) => (
          <div
            key={label}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500 uppercase">{label}</span>
              <Icon className="h-5 w-5 text-indigo-600" />
            </div>
            <p className="mt-2 text-2xl font-bold">{value}</p>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold">Tenant Organizations</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase dark:border-slate-800">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Code</th>
                <th className="py-2 pr-4">Industry</th>
                <th className="py-2 pr-4">Users</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {data.organizations.map((org) => (
                <tr key={org.id} className="border-b border-slate-100 dark:border-slate-800/60">
                  <td className="py-2 pr-4 font-medium">{org.name}</td>
                  <td className="py-2 pr-4 text-slate-500">{org.code}</td>
                  <td className="py-2 pr-4">{org.industry}</td>
                  <td className="py-2 pr-4">{org.user_count}</td>
                  <td className="py-2">
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                      {org.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
