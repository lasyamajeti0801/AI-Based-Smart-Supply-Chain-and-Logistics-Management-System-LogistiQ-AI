import { useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, CheckCircle2, DollarSign, Layers, Sliders } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface OptimizationRow {
  product_id?: string;
  product_name?: string;
  warehouse_code?: string;
  sku: string;
  current_net_stock: number;
  avg_daily_demand: number;
  days_of_supply: number;
  reorder_point_units: number;
  safety_stock_units: number;
  eoq_units: number;
  stockout_probability: number;
  stockout_risk_tier: string;
  overstock_units: number;
  overstock_risk_tier: string;
  estimated_excess_annual_holding_cost: number;
  recommended_action: string;
  recommended_order_qty: number;
  rationale: string;
  demand_source?: string;
}

interface StockOptimizationResponse {
  summary: {
    total_skus: number;
    urgent_reorders: number;
    standard_reorders?: number;
    overstock_skus: number;
    total_excess_annual_holding_cost: number;
    service_level: number;
    seasonality_factor: number;
  };
  results: OptimizationRow[];
}

export function StockOptimizationPage() {
  const [serviceLevel, setServiceLevel] = useState(0.95);
  const [seasonality, setSeasonality] = useState(1.0);
  const [simSku, setSimSku] = useState("SIM-SKU-01");
  const [simStock, setSimStock] = useState(40);
  const [simDemand, setSimDemand] = useState(12);
  const [simLeadTime, setSimLeadTime] = useState(7);

  const optQuery = useQuery({
    queryKey: ["stock-optimization", serviceLevel, seasonality],
    queryFn: async () => {
      const res = await apiClient.get<StockOptimizationResponse>(
        `/analytics/stock-optimization/?service_level=${serviceLevel}&seasonality_factor=${seasonality}`,
      );
      return res.data;
    },
    retry: false,
  });

  const simMutation = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<OptimizationRow>("/analytics/stock-optimization/", {
        sku: simSku,
        current_net_stock: simStock,
        avg_daily_demand: simDemand,
        demand_std: Math.max(1, simDemand * 0.25),
        avg_lead_time_days: simLeadTime,
        lead_time_std_days: 1.0,
        service_level: serviceLevel,
        seasonality_factor: seasonality,
      });
      return res.data;
    },
  });

  const handleSimulate = (e: FormEvent) => {
    e.preventDefault();
    simMutation.mutate();
  };

  if (optQuery.isLoading) {
    return <LoadingState message="Computing EOQ, safety stock, dynamic ROP, and risk recommendations..." />;
  }
  if (optQuery.isError) {
    return <ErrorAlert message="Failed to load AI inventory optimization recommendations." />;
  }

  const summary = optQuery.data?.summary ?? {
    total_skus: 0,
    urgent_reorders: 0,
    overstock_skus: 0,
    total_excess_annual_holding_cost: 0,
  };
  const rows = optQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            AI Inventory Optimization
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            EOQ, stochastic safety stock, dynamic reorder points, and stockout/overstock risk alerts
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2 dark:border-slate-800 dark:bg-slate-900">
          <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
            Service Level
            <select
              aria-label="Service Level"
              value={serviceLevel}
              onChange={(e) => setServiceLevel(Number(e.target.value))}
              className="ml-2 rounded border border-slate-300 bg-transparent px-2 py-1 text-xs dark:border-slate-700"
            >
              <option value={0.9}>90%</option>
              <option value={0.95}>95%</option>
              <option value={0.98}>98%</option>
              <option value={0.99}>99%</option>
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
            Seasonality
            <input
              aria-label="Seasonality Factor"
              type="number"
              step="0.1"
              min="0.5"
              max="2.5"
              value={seasonality}
              onChange={(e) => setSeasonality(Number(e.target.value) || 1.0)}
              className="ml-2 w-16 rounded border border-slate-300 bg-transparent px-2 py-1 text-xs dark:border-slate-700"
            />
          </label>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Evaluated SKUs" value={summary.total_skus} icon={Layers} />
        <KpiCard label="Urgent Reorders" value={summary.urgent_reorders} icon={AlertTriangle} tone="rose" />
        <KpiCard label="Overstock SKUs" value={summary.overstock_skus} icon={CheckCircle2} tone="amber" />
        <KpiCard
          label="Excess Holding Cost/yr"
          value={`$${summary.total_excess_annual_holding_cost.toFixed(2)}`}
          icon={DollarSign}
          tone="emerald"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
            <Sliders className="h-4 w-4 text-indigo-500" />
            What-If Replenishment Simulator
          </div>
          <form onSubmit={handleSimulate} className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">SKU</label>
              <input
                value={simSku}
                onChange={(e) => setSimSku(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
              />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Stock</label>
                <input
                  type="number"
                  value={simStock}
                  onChange={(e) => setSimStock(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-2 py-1.5 text-sm dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Daily Dem.</label>
                <input
                  type="number"
                  value={simDemand}
                  onChange={(e) => setSimDemand(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-2 py-1.5 text-sm dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Lead (d)</label>
                <input
                  type="number"
                  value={simLeadTime}
                  onChange={(e) => setSimLeadTime(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-2 py-1.5 text-sm dark:border-slate-700"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={simMutation.isPending}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {simMutation.isPending ? "Calculating..." : "Simulate Risk & EOQ"}
            </button>
          </form>

          {simMutation.data && (
            <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/70">
              <div className="flex justify-between font-semibold">
                <span>Action: {simMutation.data.recommended_action}</span>
                <span>Order: {simMutation.data.recommended_order_qty} units</span>
              </div>
              <p className="mt-1 text-slate-600 dark:text-slate-300">
                ROP: {simMutation.data.reorder_point_units} | Safety Stock: {simMutation.data.safety_stock_units} | EOQ:{" "}
                {simMutation.data.eoq_units}
              </p>
              <p className="mt-1 text-slate-500 dark:text-slate-400">{simMutation.data.rationale}</p>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-slate-100">
            Net Stock vs Dynamic Reorder Point & EOQ
          </h2>
          {rows.length === 0 ? (
            <EmptyState
              title="No inventory records yet"
              description="Add products and stock balances to generate automated replenishment recommendations."
            />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rows.slice(0, 12)}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="sku" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="current_net_stock" name="Net Stock" fill="#4f46e5" />
                  <Bar dataKey="reorder_point_units" name="Dynamic ROP" fill="#f59e0b" />
                  <Bar dataKey="eoq_units" name="EOQ" fill="#10b981" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {rows.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <table className="min-w-full divide-y divide-slate-200 text-sm dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3 text-left font-semibold">SKU / Warehouse</th>
                <th className="px-4 py-3 text-right font-semibold">Net Stock</th>
                <th className="px-4 py-3 text-right font-semibold">Dynamic ROP</th>
                <th className="px-4 py-3 text-right font-semibold">Safety Stock</th>
                <th className="px-4 py-3 text-right font-semibold">EOQ</th>
                <th className="px-4 py-3 text-left font-semibold">Risk Tier</th>
                <th className="px-4 py-3 text-left font-semibold">Recommendation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {rows.map((row) => (
                <tr key={`${row.sku}-${row.warehouse_code ?? "default"}`}>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900 dark:text-slate-100">{row.sku}</div>
                    <div className="text-xs text-slate-500">
                      {row.product_name ?? "SKU"} {row.warehouse_code ? `@ ${row.warehouse_code}` : ""}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right">{row.current_net_stock}</td>
                  <td className="px-4 py-3 text-right font-medium">{row.reorder_point_units}</td>
                  <td className="px-4 py-3 text-right">{row.safety_stock_units}</td>
                  <td className="px-4 py-3 text-right">{row.eoq_units}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        row.stockout_risk_tier === "CRITICAL"
                          ? "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200"
                          : row.stockout_risk_tier === "HIGH"
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                            : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                      }`}
                    >
                      {row.stockout_risk_tier} ({Math.round(row.stockout_probability * 100)}%)
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">
                      {row.recommended_action}
                      {row.recommended_order_qty > 0 ? ` (+${row.recommended_order_qty})` : ""}
                    </div>
                    <div className="text-xs text-slate-500">{row.rationale}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
