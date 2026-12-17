import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertOctagon, ShieldAlert, ShieldCheck } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface ShapAttribution {
  feature: string;
  value: number;
  shap_impact: number;
  direction: string;
}

interface SupplierRiskRow {
  supplier_id: string;
  supplier_name: string;
  high_risk_probability: number;
  risk_tier: string;
  base_value: number;
  attributions: ShapAttribution[];
}

interface AnomalyRow {
  transaction_id: string;
  supplier_id: string;
  is_anomaly: boolean;
  anomaly_score: number;
  severity: string;
  reason: string;
}

interface SupplierRiskResponse {
  evaluation_metrics: {
    model?: string;
    model_basis?: string;
    accuracy?: number;
    f1?: number;
    roc_auc?: number;
  };
  suppliers: SupplierRiskRow[];
  anomalies: AnomalyRow[];
}

export function SupplierRiskPage() {
  const [selectedId, setSelectedId] = useState<string>("");

  const riskQuery = useQuery({
    queryKey: ["supplier-risk-analysis"],
    queryFn: async () => {
      const res = await apiClient.get<SupplierRiskResponse>("/suppliers/risk-analysis/");
      return res.data;
    },
    retry: false,
  });

  if (riskQuery.isLoading) {
    return <LoadingState message="Running Random Forest risk scoring, Isolation Forest anomalies, and SHAP explanations..." />;
  }
  if (riskQuery.isError) {
    return <ErrorAlert message="Failed to compute supplier risk predictions." />;
  }

  const suppliers = riskQuery.data?.suppliers ?? [];
  const anomalies = riskQuery.data?.anomalies ?? [];
  const metrics = riskQuery.data?.evaluation_metrics ?? {};
  const highRiskCount = suppliers.filter((s) => s.risk_tier === "HIGH").length;
  const anomalyCount = anomalies.filter((a) => a.is_anomaly).length;

  const selected =
    suppliers.find((s) => s.supplier_id === selectedId) ?? suppliers[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
          Supplier Risk & Anomaly Intelligence
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Random Forest failure-risk prediction, Isolation Forest invoice anomaly detection, and SHAP feature attributions
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Evaluated Suppliers" value={suppliers.length} icon={ShieldCheck} />
        <KpiCard label="High-Risk Suppliers" value={highRiskCount} icon={ShieldAlert} tone="rose" />
        <KpiCard label="Transaction Anomalies" value={anomalyCount} icon={AlertOctagon} tone="amber" />
        <KpiCard
          label="Model ROC-AUC"
          value={metrics.roc_auc !== undefined ? metrics.roc_auc.toFixed(3) : "N/A"}
          subtitle={metrics.model_basis}
          icon={Activity}
          tone="emerald"
        />
      </div>

      {suppliers.length === 0 ? (
        <EmptyState
          title="No suppliers available"
          description="Register suppliers and scorecards to unlock ML risk scoring and SHAP explainability."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="border-b border-slate-200 px-4 py-3 dark:border-slate-800">
              <h2 className="text-sm font-semibold">Supplier Risk Ranking (click to inspect SHAP)</h2>
            </div>
            <table className="min-w-full divide-y divide-slate-200 text-sm dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-800/60">
                <tr>
                  <th className="px-4 py-2.5 text-left font-semibold">Supplier</th>
                  <th className="px-4 py-2.5 text-right font-semibold">Risk Prob.</th>
                  <th className="px-4 py-2.5 text-left font-semibold">Tier</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {suppliers.map((sup) => (
                  <tr
                    key={sup.supplier_id}
                    onClick={() => setSelectedId(sup.supplier_id)}
                    className={`cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40 ${
                      selected?.supplier_id === sup.supplier_id ? "bg-indigo-50/70 dark:bg-indigo-950/30" : ""
                    }`}
                  >
                    <td className="px-4 py-2.5 font-medium">{sup.supplier_name}</td>
                    <td className="px-4 py-2.5 text-right">{(sup.high_risk_probability * 100).toFixed(1)}%</td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          sup.risk_tier === "HIGH"
                            ? "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200"
                            : sup.risk_tier === "MEDIUM"
                              ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                              : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                        }`}
                      >
                        {sup.risk_tier}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selected && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">
                SHAP Feature Attributions — {selected.supplier_name}
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={selected.attributions} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis dataKey="feature" type="category" width={140} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="shap_impact" name="SHAP Impact" fill="#4f46e5" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}

      {anomalies.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b border-slate-200 px-4 py-3 dark:border-slate-800">
            <h2 className="text-sm font-semibold">Isolation Forest Transaction Anomaly Monitor</h2>
          </div>
          <table className="min-w-full divide-y divide-slate-200 text-sm dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-2.5 text-left font-semibold">Transaction #</th>
                <th className="px-4 py-2.5 text-left font-semibold">Severity</th>
                <th className="px-4 py-2.5 text-right font-semibold">Score</th>
                <th className="px-4 py-2.5 text-left font-semibold">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {anomalies.map((a) => (
                <tr key={a.transaction_id}>
                  <td className="px-4 py-2.5 font-medium">{a.transaction_id}</td>
                  <td className="px-4 py-2.5">{a.severity}</td>
                  <td className="px-4 py-2.5 text-right">{a.anomaly_score}</td>
                  <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{a.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
