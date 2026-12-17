import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { WarehousesPage } from "../src/pages/WarehousesPage";
import { apiClient } from "../src/services/api";

describe("WarehousesPage", () => {
  it("renders facility utilization summary and table", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        summary: {
          total_warehouses: 1,
          total_capacity: 1000,
          total_occupied: 450,
          overall_utilization_pct: 45,
        },
        facilities: [
          {
            id: "wh-1",
            name: "Midwest Hub",
            code: "MWH-1",
            capacity: 1000,
            occupied_units: 450,
            utilization_pct: 45,
            completed_picking_tasks: 12,
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <WarehousesPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Midwest Hub")).toBeInTheDocument();
    });
    expect(screen.getByText("45%")).toBeInTheDocument();
  });
});
