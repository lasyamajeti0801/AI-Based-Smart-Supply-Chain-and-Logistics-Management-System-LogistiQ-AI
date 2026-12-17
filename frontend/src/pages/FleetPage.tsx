import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, DollarSign, Fuel, Plus, Truck, Wrench } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface VehicleRow {
  id: string;
  registration_number: string;
  make_model: string;
  vehicle_type: string;
  capacity_kg: number;
  odometer_km: number;
  status: string;
}

interface MaintenancePredictionRow {
  vehicle_id: string;
  registration_number: string;
  failure_probability: number;
  risk_tier: string;
  recommended_action: string;
  recommended_service_window_days: number;
  confidence: number;
  model_basis: string;
  limitations: string;
}

interface CostAnalyticsDto {
  total_liters: number;
  total_fuel_cost: number;
  total_maintenance_cost: number;
  total_operational_cost: number;
  avg_km_per_liter: number;
  cost_per_km: number;
}

export function FleetPage() {
  const queryClient = useQueryClient();
  const [regNo, setRegNo] = useState("");
  const [makeModel, setMakeModel] = useState("");
  const [odometerKm, setOdometerKm] = useState(15000);

  const vehiclesQuery = useQuery({
    queryKey: ["fleet-vehicles"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: VehicleRow[] }>("/fleet/vehicles/");
      return res.data.results;
    },
    retry: false,
  });

  const analyticsQuery = useQuery({
    queryKey: ["fleet-cost-analytics"],
    queryFn: async () => {
      const res = await apiClient.get<CostAnalyticsDto>("/fleet/fuel-logs/cost-analytics/");
      return res.data;
    },
    retry: false,
  });

  const predictiveQuery = useQuery({
    queryKey: ["fleet-predictive-maintenance"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: MaintenancePredictionRow[] }>(
        "/fleet/vehicles/predictive-maintenance/",
      );
      return res.data.results;
    },
    retry: false,
  });

  const addVehicle = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post("/fleet/vehicles/", {
        registration_number: regNo,
        make_model: makeModel,
        odometer_km: odometerKm,
      });
      return res.data;
    },
    onSuccess: () => {
      setRegNo("");
      setMakeModel("");
      queryClient.invalidateQueries({ queryKey: ["fleet-vehicles"] });
      queryClient.invalidateQueries({ queryKey: ["fleet-predictive-maintenance"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!regNo.trim() || !makeModel.trim()) return;
    addVehicle.mutate();
  };

  if (vehiclesQuery.isLoading) {
    return <LoadingState message="Loading fleet vehicles, fuel TCO, and predictive maintenance..." />;
  }
  if (vehiclesQuery.isError) {
    return <ErrorAlert message="Failed to load fleet management dashboard." />;
  }

  const vehicles = vehiclesQuery.data ?? [];
  const analytics = analyticsQuery.data;
  const predictions = predictiveQuery.data ?? [];
  const highRiskCount = predictions.filter((p) => p.risk_tier === "HIGH").length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
          Fleet Management & Predictive Maintenance
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Vehicle registry, operational fuel/TCO analytics, and Random Forest maintenance risk scoring
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Active Fleet Vehicles" value={vehicles.length} icon={Truck} />
        <KpiCard
          label="High Maint. Risk"
          value={highRiskCount}
          icon={AlertTriangle}
          tone="rose"
        />
        <KpiCard
          label="Total Fleet Cost"
          value={`$${(analytics?.total_operational_cost ?? 0).toFixed(2)}`}
          icon={DollarSign}
          tone="amber"
        />
        <KpiCard
          label="Avg Efficiency"
          value={`${(analytics?.avg_km_per_liter ?? 0).toFixed(2)} km/L`}
          icon={Fuel}
          tone="emerald"
        />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
          <Plus className="h-4 w-4 text-indigo-500" />
          Register Fleet Vehicle
        </h2>
        <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4">
          <input
            placeholder="Plate / Registration #"
            value={regNo}
            onChange={(e) => setRegNo(e.target.value)}
            className="rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
          />
          <input
            placeholder="Make & Model"
            value={makeModel}
            onChange={(e) => setMakeModel(e.target.value)}
            className="rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm md:col-span-2 dark:border-slate-700"
          />
          <div className="flex gap-2">
            <input
              type="number"
              min="0"
              value={odometerKm}
              onChange={(e) => setOdometerKm(Number(e.target.value))}
              className="w-24 rounded-lg border border-slate-300 bg-transparent px-2 py-2 text-sm dark:border-slate-700"
            />
            <button
              type="submit"
              disabled={addVehicle.isPending}
              className="flex-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Add Vehicle
            </button>
          </div>
        </form>
      </div>

      {predictions.length === 0 ? (
        <EmptyState
          title="No fleet vehicles registered"
          description="Register a vehicle above to compute mileage, operational costs, and predictive maintenance risk."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b border-slate-200 px-4 py-3 dark:border-slate-800">
            <h2 className="flex items-center gap-2 text-sm font-semibold">
              <Wrench className="h-4 w-4 text-indigo-500" />
              Predictive Maintenance Recommendations
            </h2>
          </div>
          <table className="min-w-full divide-y divide-slate-200 text-sm dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3 text-left font-semibold">Registration</th>
                <th className="px-4 py-3 text-right font-semibold">Failure Prob.</th>
                <th className="px-4 py-3 text-left font-semibold">Risk Tier</th>
                <th className="px-4 py-3 text-right font-semibold">Service Window</th>
                <th className="px-4 py-3 text-left font-semibold">Recommendation & Model Basis</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {predictions.map((p) => (
                <tr key={p.vehicle_id}>
                  <td className="px-4 py-3 font-medium">{p.registration_number}</td>
                  <td className="px-4 py-3 text-right">{(p.failure_probability * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        p.risk_tier === "HIGH"
                          ? "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200"
                          : p.risk_tier === "MEDIUM"
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                            : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                      }`}
                    >
                      {p.risk_tier} (Conf: {Math.round(p.confidence * 100)}%)
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">{p.recommended_service_window_days}d</td>
                  <td className="px-4 py-3">
                    <div>{p.recommended_action}</div>
                    <div className="text-xs text-slate-500">
                      {p.model_basis} — {p.limitations}
                    </div>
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
