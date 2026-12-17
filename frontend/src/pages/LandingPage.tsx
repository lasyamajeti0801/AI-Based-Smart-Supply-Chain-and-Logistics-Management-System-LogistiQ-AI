import { useQuery } from "@tanstack/react-query";
import { Activity, Boxes, Route, ShieldCheck } from "lucide-react";
import { fetchSystemHealth } from "../services/api";

const HIGHLIGHTS = [
  {
    title: "AI Demand Forecasting",
    description: "Compare statistical, XGBoost, and LSTM demand pipelines with MAE/RMSE/MAPE metrics.",
    icon: Activity,
  },
  {
    title: "Intelligent Stock Optimization",
    description: "Automated EOQ, safety stock, dynamic reorder points, and stockout risk detection.",
    icon: Boxes,
  },
  {
    title: "Route & Fleet Optimization",
    description: "Genetic Algorithm and OR-Tools vehicle routing paired with predictive maintenance.",
    icon: Route,
  },
  {
    title: "Multi-Tenant Security",
    description: "Strict organization isolation, 8 role-based dashboards, and comprehensive audit logs.",
    icon: ShieldCheck,
  },
];

export function LandingPage() {
  const { data: health, isLoading, isError } = useQuery({
    queryKey: ["system-health"],
    queryFn: fetchSystemHealth,
    retry: false,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            LogistiQ AI — Supply Chain Control Tower
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Centralized AI-powered visibility across inventory, procurement, warehouses, and fleet.
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium dark:border-slate-700">
          API Status:{" "}
          {isLoading
            ? "Checking..."
            : isError
              ? "Offline (standalone mode)"
              : `${health?.status ?? "healthy"} (${health?.database ?? "connected"})`}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {HIGHLIGHTS.map(({ title, description, icon: Icon }) => (
          <div
            key={title}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <Icon className="h-6 w-6 text-indigo-600" />
            <h2 className="mt-3 text-base font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
