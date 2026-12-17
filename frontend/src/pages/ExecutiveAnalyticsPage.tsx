import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Download, Lightbulb, Search, ShieldCheck, TrendingUp, Warehouse } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface RecommendationDto {
  domain: string;
  priority: string;
  title: string;
  detail: string;
  action_path: string;
}

interface RecommendationResponse {
  query: string;
  count: number;
  recommendations: RecommendationDto[];
  grounded_metrics: {
    net_revenue: number;
    total_operating_expense: number;
    low_stock_skus: number;
    underperforming_suppliers: number;
    delayed_shipments: number;
  };
}

export function ExecutiveAnalyticsPage() {
  const [queryInput, setQueryInput] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");

  const recQuery = useQuery({
    queryKey: ["executive-recommendations", submittedQuery],
    queryFn: async () => {
      const qs = submittedQuery.trim() ? `?q=${encodeURIComponent(submittedQuery.trim())}` : "";
      const res = await apiClient.get<RecommendationResponse>(`/analytics/recommendations/${qs}`);
      return res.data;
    },
    retry: false,
  });

  const handleFilter = (e: FormEvent) => {
    e.preventDefault();
    setSubmittedQuery(queryInput);
  };

  const downloadReport = async (format: "pdf" | "xlsx" | "csv") => {
    const res = await apiClient.get(`/analytics/export-report/?file_format=${format}`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.download = `logistiq_executive_report.${format}`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  if (recQuery.isLoading) {
    return <LoadingState message="Synthesizing executive KPIs and AI recommendations..." />;
  }
  if (recQuery.isError) {
    return <ErrorAlert message="Failed to load executive analytics and recommendations." />;
  }

  const data = recQuery.data!;
  const m = data.grounded_metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Executive Command & AI Assistant
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Cross-domain KPI synthesis, downloadable PDF/Excel/CSV briefings, and grounded AI operational guidance
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {(["pdf", "xlsx", "csv"] as const).map((fmt) => (
            <button
              key={fmt}
              type="button"
              onClick={() => downloadReport(fmt)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold uppercase text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <Download className="h-3.5 w-3.5" />
              Export {fmt}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Net Revenue" value={`$${m.net_revenue.toFixed(2)}`} icon={TrendingUp} tone="emerald" />
        <KpiCard
          label="Operating Expense"
          value={`$${m.total_operating_expense.toFixed(2)}`}
          icon={Warehouse}
          tone="indigo"
        />
        <KpiCard label="Low-Stock Alerts" value={m.low_stock_skus} icon={Lightbulb} tone="amber" />
        <KpiCard label="Delayed Shipments" value={m.delayed_shipments} icon={ShieldCheck} tone="rose" />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
          <Lightbulb className="h-4 w-4 text-amber-500" />
          AI Recommendation Assistant (Grounded in Live Records)
        </h2>

        <form onSubmit={handleFilter} className="mb-4 flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input
              placeholder="Ask or filter by domain (inventory, suppliers, warehouses, logistics, costs)..."
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-transparent py-2 pr-3 pl-9 text-sm dark:border-slate-700"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Analyze
          </button>
        </form>

        {data.recommendations.length === 0 ? (
          <EmptyState
            title="All operational indicators nominal"
            description="No critical actions or matching domain alerts detected for your current query."
          />
        ) : (
          <div className="space-y-3">
            {data.recommendations.map((rec, idx) => (
              <div
                key={`${rec.domain}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4 dark:border-slate-800"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-indigo-100 px-2 py-0.5 text-xs font-semibold uppercase text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-200">
                      {rec.domain}
                    </span>
                    <span className="text-xs font-semibold text-slate-500">{rec.priority}</span>
                    <span className="font-semibold text-slate-900 dark:text-slate-100">{rec.title}</span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{rec.detail}</p>
                </div>
                <Link
                  to={rec.action_path}
                  className="rounded-lg border border-indigo-300 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50 dark:border-indigo-700 dark:text-indigo-300"
                >
                  Open Module
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
