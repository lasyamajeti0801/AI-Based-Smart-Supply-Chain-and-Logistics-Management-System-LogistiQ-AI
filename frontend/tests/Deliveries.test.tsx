import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { DeliveriesPage } from "../src/pages/DeliveriesPage";
import { apiClient } from "../src/services/api";

describe("DeliveriesPage", () => {
  it("renders scheduled deliveries, agent assignments, and POD state", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url.includes("/deliveries/agents/")) {
        return { data: [{ id: "ag-1", full_name: "Alex Driver", email: "alex@ship.io" }] };
      }
      return {
        data: {
          results: [
            {
              id: "del-1",
              delivery_number: "DEL-901",
              recipient_name: "Northside Clinic",
              destination_address: "420 Oak St",
              scheduled_window_start: "2026-03-01T10:00:00Z",
              scheduled_window_end: "2026-03-01T14:00:00Z",
              actual_delivered_at: null,
              status: "IN_TRANSIT",
              distance_km: 14.5,
              estimated_cost: "38.00",
              assignments: [
                {
                  id: "as-1",
                  agent: "ag-1",
                  agent_name: "Alex Driver",
                  agent_email: "alex@ship.io",
                  vehicle_label: "VAN-02",
                  is_active: true,
                },
              ],
              proof_of_delivery: null,
            },
          ],
        },
      };
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <DeliveriesPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("DEL-901")).toBeInTheDocument();
    });
    expect(screen.getByText("Alex Driver")).toBeInTheDocument();
    expect(screen.getByText("Capture POD")).toBeInTheDocument();
  });
});
