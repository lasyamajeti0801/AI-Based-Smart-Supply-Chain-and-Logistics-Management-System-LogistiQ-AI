import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Boxes, Gauge, Plus, Warehouse } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface FacilityUtilization extends Record<string, unknown> {
  id: string;
  name: string;
  code: string;
  capacity: number;
  occupied_units: number;
  utilization_pct: number;
  completed_picking_tasks: number;
}

interface UtilizationResponse {
  summary: {
    total_warehouses: number;
    total_capacity: number;
    total_occupied: number;
    overall_utilization_pct: number;
  };
  facilities: FacilityUtilization[];
}

export function WarehousesPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [city, setCity] = useState("");
  const [capacity, setCapacity] = useState(5000);

  const utilQuery = useQuery({
    queryKey: ["warehouse-utilization"],
    queryFn: async () => (await apiClient.get<UtilizationResponse>("/warehouses/utilization/")).data,
    retry: false,
  });

  const createWarehouse = useMutation({
    mutationFn: async () => {
      await apiClient.post("/warehouses/", { name, code, city, capacity });
    },
    onSuccess: () => {
      setName("");
      setCode("");
      setCity("");
      queryClient.invalidateQueries({ queryKey: ["warehouse-utilization"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createWarehouse.mutate();
  };

  const summary = utilQuery.data?.summary;
  const facilities = utilQuery.data?.facilities ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Warehouse & Utilization Analytics</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Monitor facility capacity, storage zone load, and picking throughput.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Warehouses" value={summary?.total_warehouses ?? 0} icon={Warehouse} />
        <KpiCard label="Total Capacity" value={summary?.total_capacity ?? 0} icon={Boxes} />
        <KpiCard
          label="Overall Utilization"
          value={`${summary?.overall_utilization_pct ?? 0}%`}
          icon={Gauge}
          tone="emerald"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <Plus className="h-4 w-4 text-indigo-600" /> Register Warehouse
          </h2>
          <input
            type="text"
            required
            placeholder="Facility Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="text"
            required
            placeholder="Code (e.g. WH-CHI)"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              placeholder="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              min={1}
              required
              value={capacity}
              onChange={(e) => setCapacity(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            type="submit"
            disabled={createWarehouse.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createWarehouse.isPending ? "Creating..." : "Create Warehouse"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {utilQuery.isLoading ? (
            <LoadingState message="Loading warehouse utilization..." />
          ) : utilQuery.isError ? (
            <ErrorAlert message="Sign in with warehouse permissions to inspect facility utilization." />
          ) : facilities.length === 0 ? (
            <EmptyState
              title="No warehouses configured"
              description="Register your first distribution center to track bin utilization."
            />
          ) : (
            <div className="space-y-6">
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={facilities}>
                    <XAxis dataKey="code" tick={{ fontSize: 12 }} />
                    <YAxis domain={[0, 100]} unit="%" />
                    <Tooltip />
                    <Bar dataKey="utilization_pct" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <DataTable
                data={facilities}
                columns={[
                  { key: "code", header: "Code" },
                  { key: "name", header: "Facility" },
                  { key: "occupied_units", header: "Occupied" },
                  { key: "capacity", header: "Capacity" },
                  { key: "utilization_pct", header: "Utilization %" },
                  { key: "completed_picking_tasks", header: "Picks Done" },
                ]}
                searchPlaceholder="Filter warehouses..."
              />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
