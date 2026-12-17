import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Layers, Package, Sliders } from "lucide-react";
import { apiClient } from "../../services/api";

interface InventoryDashboardData {
  organization_name: string;
  kpis: {
    total_skus: number;
    total_units_on_hand: number;
    low_stock_count: number;
    default_reorder_threshold: number;
  };
  low_stock_items: Array<{
    id: string;
    sku: string;
    name: string;
    quantity: number;
    reorder_level: number;
  }>;
}

export function InventoryDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "inventory-manager"],
    queryFn: async () => {
      const res = await apiClient.get<InventoryDashboardData>("/dashboards/inventory-manager/");
      return res.data;
    },
    retry: false,
  });

  if (isLoading) return <div className="p-6 text-sm text-slate-500">Loading inventory telemetry...</div>;
  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in with Inventory Manager permissions to view stock levels and alerts.
      </div>
    );
  }

  const cards = [
    { label: "Catalog SKUs", value: data.kpis.total_skus, icon: Package },
    { label: "Units On Hand", value: data.kpis.total_units_on_hand, icon: Layers },
    { label: "Low Stock Alerts", value: data.kpis.low_stock_count, icon: AlertTriangle },
    { label: "Default Reorder Threshold", value: data.kpis.default_reorder_threshold, icon: Sliders },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Inventory Manager Dashboard</h1>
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
        <h2 className="text-base font-semibold">Low Stock Replenishment Watchlist</h2>
        {data.low_stock_items.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No SKU shortages detected in current stock.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100 text-sm dark:divide-slate-800">
            {data.low_stock_items.map((item) => (
              <li key={item.id} className="flex justify-between py-2">
                <span className="font-medium">
                  {item.sku} — {item.name}
                </span>
                <span className="text-rose-600">
                  {item.quantity} / {item.reorder_level}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
