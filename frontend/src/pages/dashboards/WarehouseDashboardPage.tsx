import { useQuery } from "@tanstack/react-query";
import { Boxes, ClipboardList, Users, Warehouse } from "lucide-react";
import { apiClient } from "../../services/api";

interface WarehouseDashboardData {
  organization_name: string;
  kpis: {
    total_warehouses: number;
    total_capacity_units: number;
    pending_picking_tasks: number;
    warehouse_staff: number;
  };
  warehouses: Array<{ id: string; name: string; code: string; capacity: number }>;
}

export function WarehouseDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "warehouse-manager"],
    queryFn: async () => {
      const res = await apiClient.get<WarehouseDashboardData>("/dashboards/warehouse-manager/");
      return res.data;
    },
    retry: false,
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading warehouse metrics...</div>;
  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with Warehouse Manager permissions to access warehouse operations.
      </div>
    );
  }

  const cards = [
    { label: "Active Warehouses", value: data.kpis.total_warehouses, icon: Warehouse },
    { label: "Total Capacity Units", value: data.kpis.total_capacity_units, icon: Boxes },
    { label: "Pending Pick Tasks", value: data.kpis.pending_picking_tasks, icon: ClipboardList },
    { label: "Warehouse Managers", value: data.kpis.warehouse_staff, icon: Users },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Warehouse Operations Dashboard</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">{data.organization_name}</p>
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
        <h2 className="text-base font-semibold">Facilities Overview</h2>
        {data.warehouses.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No warehouses registered yet. Add facilities in Module 7 Warehouse Management.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100 text-sm dark:divide-slate-800">
            {data.warehouses.map((wh) => (
              <li key={wh.id} className="flex justify-between py-2">
                <span className="font-medium">{wh.name}</span>
                <span className="text-slate-500">Capacity: {wh.capacity}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
