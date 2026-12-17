import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { RouteOptimizationPage } from "../src/pages/RouteOptimizationPage";
import { apiClient } from "../src/services/api";

describe("RouteOptimizationPage", () => {
  it("runs route optimization and displays algorithm comparison", async () => {
    vi.spyOn(apiClient, "post").mockResolvedValueOnce({
      data: {
        best_algorithm: "ortools_cvrp",
        waypoints: [
          { id: "DEPOT", name: "Central Hub", lat: 30.2672, lng: -97.7431, demand_units: 0 },
          { id: "STOP-1", name: "North Retail", lat: 30.39, lng: -97.72, demand_units: 18 },
        ],
        solutions: [
          {
            algorithm: "shortest_path_2opt",
            total_distance_km: 54.2,
            estimated_cost: 97.56,
            total_duration_min: 90,
            unassigned_stops: [],
            savings_vs_baseline_pct: 0,
            routes: [{ vehicle_index: 0, stop_ids: ["DEPOT", "STOP-1", "DEPOT"], coordinates: [[30.2672, -97.7431], [30.39, -97.72]], total_load: 18, distance_km: 54.2, duration_min: 90 }],
          },
          {
            algorithm: "ortools_cvrp",
            total_distance_km: 48.1,
            estimated_cost: 86.58,
            total_duration_min: 80,
            unassigned_stops: [],
            savings_vs_baseline_pct: 11.25,
            routes: [{ vehicle_index: 0, stop_ids: ["DEPOT", "STOP-1", "DEPOT"], coordinates: [[30.2672, -97.7431], [30.39, -97.72]], total_load: 18, distance_km: 48.1, duration_min: 80 }],
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <RouteOptimizationPage />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByText("Optimize Routes"));

    await waitFor(() => {
      expect(screen.getByText("ORTOOLS_CVRP")).toBeInTheDocument();
    });
    expect(screen.getByText("48.10 km")).toBeInTheDocument();
  });
});
