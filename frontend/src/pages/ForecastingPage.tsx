import { useState, type ChangeEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, Award, TrendingUp, Upload } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface ModelMetrics {
  mae: number | null;
  rmse: number | null;
  mape: number | null;
}

interface ForecastRunRow {
  id: string;
  sku: string;
  horizon_days: number;
  best_model: string;
  metrics_summary: {
    statistical: ModelMetrics;
    xgboost: ModelMetrics;
    lstm: ModelMetrics;
  };
  forecast_series: Array<{
    date: string;
    statistical: number;
    xgboost: number;
    lstm: number;
  }>;
  created_at: string;
}

export function ForecastingPage() {
  const queryClient = useQueryClient();
  const [sku, setSku] = useState("");
  const [horizon, setHorizon] = useState(14);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const runsQuery = useQuery({
    queryKey: ["forecast-runs"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: ForecastRunRow[] }>("/analytics/forecasting/");
      return res.data.results;
    },
    retry: false,
  });

  const runForecast = useMutation({
    mutationFn: async () => {
      if (selectedFile) {
        const form = new FormData();
        form.append("file", selectedFile);
        form.append("sku", sku);
        form.append("horizon_days", String(horizon));
        const res = await apiClient.post<ForecastRunRow>("/analytics/forecasting/run/", form, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        return res.data;
      }
      const res = await apiClient.post<ForecastRunRow>("/analytics/forecasting/run/", {
        sku,
        horizon_days: horizon,
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["forecast-runs"] });
    },
  });

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setSelectedFile(e.target.files?.[0] ?? null);
  };

  const runs = runsQuery.data ?? [];
  const latest = runs[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Demand Forecasting Studio</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Compare Statistical, XGBoost, and LSTM models using chronological MAE, RMSE, and MAPE.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            placeholder="SKU (optional)"
            value={sku}
            onChange={(e) => setSku(e.target.value)}
            className="w-36 rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="number"
            min={1}
            max={60}
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="w-20 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
            <Upload className="h-4 w-4 text-indigo-600" />
            <span>{selectedFile ? selectedFile.name : "Upload Sales CSV"}</span>
            <input type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
          </label>
          <button
            type="button"
            onClick={() => runForecast.mutate()}
            disabled={runForecast.isPending}
            className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {runForecast.isPending ? "Training..." : "Run Forecast"}
          </button>
        </div>
      </div>

      {latest && (
        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Target SKU" value={latest.sku} icon={Activity} />
          <KpiCard
            label="Winning Model (Lowest RMSE)"
            value={latest.best_model.toUpperCase()}
            icon={Award}
            tone="emerald"
          />
          <KpiCard
            label="Forecast Horizon"
            value={`${latest.horizon_days} days`}
            icon={TrendingUp}
            tone="amber"
          />
        </div>
      )}

      {runsQuery.isLoading ? (
        <LoadingState message="Loading forecasting experiments..." />
      ) : runsQuery.isError ? (
        <ErrorAlert message="Sign in with Analyst or Inventory Manager permissions to run forecasts." />
      ) : !latest ? (
        <EmptyState
          title="No forecast runs recorded"
          description="Upload a historical sales CSV or run forecasting on recorded sales orders."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-base font-semibold">Multi-Model Demand Forecast Comparison</h2>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={latest.forecast_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="statistical" stroke="#64748b" strokeWidth={2} />
                  <Line type="monotone" dataKey="xgboost" stroke="#4f46e5" strokeWidth={2} />
                  <Line type="monotone" dataKey="lstm" stroke="#10b981" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-base font-semibold">Chronological Holdout Metrics</h2>
            <table className="mt-3 w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase dark:border-slate-800">
                <tr>
                  <th className="py-2">Model</th>
                  <th className="py-2">MAE</th>
                  <th className="py-2">RMSE</th>
                  <th className="py-2">MAPE%</th>
                </tr>
              </thead>
              <tbody>
                {(["statistical", "xgboost", "lstm"] as const).map((key) => {
                  const m = latest.metrics_summary[key];
                  return (
                    <tr key={key} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 font-medium capitalize">{key}</td>
                      <td className="py-2">{m?.mae ?? "-"}</td>
                      <td className="py-2">{m?.rmse ?? "-"}</td>
                      <td className="py-2">{m?.mape ?? "-"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
