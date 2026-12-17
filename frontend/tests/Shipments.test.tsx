import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { ShipmentTrackingPage } from "../src/pages/ShipmentTrackingPage";
import { apiClient } from "../src/services/api";

describe("ShipmentTrackingPage", () => {
  it("renders tracked shipments, live ETA badge, and checkpoint timeline", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url.includes("eta-prediction")) {
        return {
          data: {
            tracking_number: "TRK-8821",
            remaining_distance_km: 120.5,
            effective_speed_kmh: 60.0,
            estimated_remaining_minutes: 121,
            predicted_eta: "2026-04-10T16:00:00Z",
            delay_minutes: 45,
            delay_probability: 0.72,
            delay_risk_tier: "DELAYED",
          },
        };
      }
      return {
        data: {
          results: [
            {
              id: "shp-1",
              tracking_number: "TRK-8821",
              carrier_name: "LogistiQ Express",
              origin_name: "Austin Hub",
              origin_lat: 30.2672,
              origin_lng: -97.7431,
              destination_name: "Dallas DC",
              destination_lat: 32.7767,
              destination_lng: -96.797,
              current_lat: 31.55,
              current_lng: -97.14,
              total_distance_km: 300,
              remaining_distance_km: 120.5,
              status: "IN_TRANSIT",
              scheduled_eta: "2026-04-10T15:15:00Z",
              predicted_eta: "2026-04-10T16:00:00Z",
              events: [
                {
                  id: "ev-1",
                  event_type: "CHECKPOINT",
                  location_name: "Waco Corridor",
                  latitude: 31.55,
                  longitude: -97.14,
                  status_after: "IN_TRANSIT",
                  occurred_at: "2026-04-10T12:30:00Z",
                },
              ],
            },
          ],
        },
      };
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ShipmentTrackingPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("TRK-8821")).toBeInTheDocument();
    });
    expect(screen.getByText(/Waco Corridor/)).toBeInTheDocument();
    expect(screen.getByText(/121 min left/)).toBeInTheDocument();
  });
});
