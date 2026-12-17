import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DollarSign, PackageCheck, TrendingUp, Truck } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface OverviewDto {
  organization: string;
  orders: { total: number; delivered: number; cancelled: number; gross_revenue: number };
  inventory: { sku_locations: number; total_units_on_hand: number; low_stock_count: number };
  warehouses: { active_facilities: number; utilization_pct: number };
  logistics: {
    total_deliveries: number;
    delivered_count: number;
    on_time_delivery_rate_pct: number;
    active_shipments: number;
    delayed_shipments: number;
  };
}

interface FinancialsDto {
  gross_revenue: number;
  net_revenue: number;
  total_operating_expense: number;
  net_operating_margin: number;
  expenditure_breakdown: {
    procurement: number;
    fleet_fuel: number;
    fleet_maintenance: number;
    last_mile_freight: number;
  };
  monthly_trend: Array<{ month: string; revenue: number; expenditure: number }>;
}

const PIE_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444"];

export function LogisticsAnalyticsPage() {
  const overviewQuery = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: async () => (await apiClient.get<OverviewDto>("/analytics/overview/")).data,
    retry: false,
  });

  const financialsQuery = useQuery({
    queryKey: ["analytics-financials"],
    queryFn: async () => (await apiClient.get<FinancialsDto>("/analytics/financials/")).data,
    retry: false,
  });

  if (overviewQuery.isLoading || financialsQuery.isLoading) {
    return <LoadingState message="Rendering inventory and logistics performance charts..." />;
  }
  if (overviewQuery.isError || financialsQuery.isError) {
    return <ErrorAlert message="Failed to load performance visualization metrics." />;
  }

  const ov = overviewQuery.data!;
  const fin = financialsQuery.data!;

  const expenseMix = [
    { name: "Procurement", value: fin.expenditure_breakdown.procurement },
    { name: "Fleet Fuel", value: fin.expenditure_breakdown.fleet_fuel },
    { name: "Maintenance", value: fin.expenditure_breakdown.fleet_maintenance },
    { name: "Freight", value: fin.expenditure_breakdown.last_mile_freight },
  ];

  const opsMix = [
    { metric: "On-Time Del. %", value: ov.logistics.on_time_delivery_rate_pct },
    { metric: "Warehouse Util. %", value: ov.warehouses.utilization_pct },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
          Inventory & Logistics Performance Analytics
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Multi-chart revenue/expenditure trends, cost structure breakdown, and fulfillment SLA visualization
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Net Revenue" value={`$${fin.net_revenue.toFixed(2)}`} icon={DollarSign} tone="emerald" />
        <KpiCard
          label="Net Operating Margin"
          value={`$${fin.net_operating_margin.toFixed(2)}`}
          icon={TrendingUp}
          tone="indigo"
        />
        <KpiCard
          label="On-Time Delivery"
          value={`${ov.logistics.on_time_delivery_rate_pct}%`}
          icon={Truck}
          tone="amber"
        />
        <KpiCard
          label="Low-Stock Alerts"
          value={ov.inventory.low_stock_count}
          subtitle={`${ov.inventory.total_units_on_hand} total units`}
          icon={PackageCheck}
          tone="rose"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Monthly Revenue vs Expenditure</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={fin.monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="revenue" name="Revenue ($)" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                <Area type="monotone" dataKey="expenditure" name="Expenditure ($)" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Operational Cost Breakdown</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={expenseMix} dataKey="value" nameKey="name" outerRadius={85} label>
                  {expenseMix.map((entry, idx) => (
                    <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Warehouse Utilization vs On-Time Delivery SLA (%)</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={opsMix}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" name="Performance (%)" fill="#4f46e5" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
