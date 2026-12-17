import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Award, MapPin, Navigation, Route } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { apiClient } from "../services/api";

interface RouteStop {
  id: string;
  name: string;
  lat: number;
  lng: number;
  demand_units: number;
}

interface VehicleRouteDto {
  vehicle_index: number;
  stop_ids: string[];
  coordinates: [number, number][];
  total_load: number;
  distance_km: number;
  duration_min: number;
}

interface SolverSolutionDto {
  algorithm: string;
  total_distance_km: number;
  estimated_cost: number;
  total_duration_min: number;
  unassigned_stops: string[];
  savings_vs_baseline_pct: number;
  routes: VehicleRouteDto[];
}

interface OptimizationResponse {
  waypoints: RouteStop[];
  best_algorithm: string;
  solutions: SolverSolutionDto[];
}

const DEFAULT_WAYPOINTS: RouteStop[] = [
  { id: "DEPOT", name: "Central Hub (Austin)", lat: 30.2672, lng: -97.7431, demand_units: 0 },
  { id: "STOP-1", name: "North Retail", lat: 30.39, lng: -97.72, demand_units: 18 },
  { id: "STOP-2", name: "East Warehouse", lat: 30.28, lng: -97.62, demand_units: 22 },
  { id: "STOP-3", name: "South Clinic", lat: 30.18, lng: -97.79, demand_units: 15 },
  { id: "STOP-4", name: "West Campus", lat: 30.31, lng: -97.86, demand_units: 20 },
];

const ROUTE_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444"];

export function RouteOptimizationPage() {
  const [numVehicles, setNumVehicles] = useState(2);
  const [capacity, setCapacity] = useState(45);
  const [costPerKm, setCostPerKm] = useState(1.8);
  const [selectedAlgo, setSelectedAlgo] = useState<string>("ortools_cvrp");
  const [waypoints] = useState<RouteStop[]>(DEFAULT_WAYPOINTS);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);

  const optimizeMutation = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<OptimizationResponse>("/deliveries/optimize-route/", {
        num_vehicles: numVehicles,
        vehicle_capacity: capacity,
        cost_per_km: costPerKm,
        waypoints,
      });
      return res.data;
    },
    onSuccess: (data) => {
      setSelectedAlgo(data.best_algorithm);
    },
  });

  const activeSolution =
    optimizeMutation.data?.solutions.find((s) => s.algorithm === selectedAlgo) ??
    optimizeMutation.data?.solutions[0];

  useEffect(() => {
    const container = mapContainerRef.current;
    if (!container) return;

    try {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
      const map = L.map(container).setView([waypoints[0].lat, waypoints[0].lng], 11);
      mapInstanceRef.current = map;

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      waypoints.forEach((wp, idx) => {
        L.circleMarker([wp.lat, wp.lng], {
          radius: idx === 0 ? 8 : 6,
          color: idx === 0 ? "#111827" : "#4f46e5",
          fillColor: idx === 0 ? "#f59e0b" : "#6366f1",
          fillOpacity: 0.9,
        })
          .bindPopup(`${wp.id}: ${wp.name} (Load: ${wp.demand_units})`)
          .addTo(map);
      });

      if (activeSolution) {
        activeSolution.routes.forEach((r, idx) => {
          if (r.coordinates.length > 1) {
            L.polyline(r.coordinates, {
              color: ROUTE_COLORS[idx % ROUTE_COLORS.length],
              weight: 4,
              opacity: 0.85,
            }).addTo(map);
          }
        });
      }
    } catch {
      // Headless / JSDOM fallback ignores Leaflet canvas sizing errors
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, [waypoints, activeSolution]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Intelligent Route Optimization
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Compare Shortest-Path (2-opt), Genetic Algorithm, and Google OR-Tools CVRPTW routes on live Leaflet maps
          </p>
        </div>

        <button
          type="button"
          onClick={() => optimizeMutation.mutate()}
          disabled={optimizeMutation.isPending}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Navigation className="h-4 w-4" />
          {optimizeMutation.isPending ? "Optimizing..." : "Optimize Routes"}
        </button>
      </div>

      <div className="grid gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3 dark:border-slate-800 dark:bg-slate-900">
        <label className="text-xs font-medium text-slate-600 dark:text-slate-400">
          Vehicles Available
          <input
            type="number"
            min="1"
            max="10"
            value={numVehicles}
            onChange={(e) => setNumVehicles(Number(e.target.value) || 1)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
          />
        </label>
        <label className="text-xs font-medium text-slate-600 dark:text-slate-400">
          Vehicle Capacity (units)
          <input
            type="number"
            min="10"
            value={capacity}
            onChange={(e) => setCapacity(Number(e.target.value) || 40)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
          />
        </label>
        <label className="text-xs font-medium text-slate-600 dark:text-slate-400">
          Freight Cost ($ / km)
          <input
            type="number"
            step="0.1"
            min="0.5"
            value={costPerKm}
            onChange={(e) => setCostPerKm(Number(e.target.value) || 1.8)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
          />
        </label>
      </div>

      {optimizeMutation.data && activeSolution && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <KpiCard
              label="Best Algorithm"
              value={optimizeMutation.data.best_algorithm.toUpperCase()}
              icon={Award}
              tone="emerald"
            />
            <KpiCard
              label="Selected Distance"
              value={`${activeSolution.total_distance_km.toFixed(2)} km`}
              icon={Route}
            />
            <KpiCard
              label="Estimated Cost"
              value={`$${activeSolution.estimated_cost.toFixed(2)}`}
              subtitle={`Savings vs baseline: ${activeSolution.savings_vs_baseline_pct}%`}
              icon={MapPin}
              tone="amber"
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">Algorithm Distance & Cost Comparison</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={optimizeMutation.data.solutions}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="algorithm" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="total_distance_km" name="Distance (km)" fill="#4f46e5" />
                    <Bar dataKey="estimated_cost" name="Est. Cost ($)" fill="#10b981" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {optimizeMutation.data.solutions.map((sol) => (
                  <button
                    key={sol.algorithm}
                    type="button"
                    onClick={() => setSelectedAlgo(sol.algorithm)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                      selectedAlgo === sol.algorithm
                        ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-200"
                        : "border-slate-300 dark:border-slate-700"
                    }`}
                  >
                    {sol.algorithm}: {sol.total_distance_km} km
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">Interactive Route Map ({activeSolution.algorithm})</h2>
              <div ref={mapContainerRef} className="h-72 w-full rounded-lg border border-slate-200 dark:border-slate-700" />
              <div className="mt-3 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                {activeSolution.routes.map((r) => (
                  <div key={r.vehicle_index}>
                    <span className="font-semibold">Vehicle {r.vehicle_index + 1}:</span>{" "}
                    {r.stop_ids.join(" -> ")} ({r.distance_km} km, Load {r.total_load})
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
