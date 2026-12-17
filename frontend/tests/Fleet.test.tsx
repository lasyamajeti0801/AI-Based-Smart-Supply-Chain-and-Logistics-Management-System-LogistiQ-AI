import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { FleetPage } from "../src/pages/FleetPage";
import { apiClient } from "../src/services/api";

describe("FleetPage", () => {
  it("renders fleet KPIs and predictive maintenance risk rows", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url.includes("cost-analytics")) {
        return {
          data: {
            total_liters: 120,
            total_fuel_cost: 210,
            total_maintenance_cost: 350,
            total_operational_cost: 560,
            avg_km_per_liter: 11.5,
            cost_per_km: 0.41,
          },
        };
      }
      if (url.includes("predictive-maintenance")) {
        return {
          data: {
            results: [
              {
                vehicle_id: "veh-1",
                registration_number: "TX-909",
                failure_probability: 0.78,
                risk_tier: "HIGH",
                recommended_action: "Schedule immediate diagnostic for TX-909 within 3 days.",
                recommended_service_window_days: 3,
                confidence: 0.68,
                model_basis: "synthetic_bootstrap_calibration",
                limitations: "Limited breakdown logs.",
              },
            ],
          },
        };
      }
      return {
        data: {
          results: [
            {
              id: "veh-1",
              registration_number: "TX-909",
              make_model: "Ford E-Transit",
              vehicle_type: "VAN",
              capacity_kg: 1800,
              odometer_km: 185000,
              status: "AVAILABLE",
            },
          ],
        },
      };
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <FleetPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("TX-909")).toBeInTheDocument();
    });
    expect(screen.getByText(/HIGH/)).toBeInTheDocument();
    expect(screen.getByText("$560.00")).toBeInTheDocument();
  });
});
