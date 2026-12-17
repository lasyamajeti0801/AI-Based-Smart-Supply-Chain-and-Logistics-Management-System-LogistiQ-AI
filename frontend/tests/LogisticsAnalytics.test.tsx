import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { LogisticsAnalyticsPage } from "../src/pages/LogisticsAnalyticsPage";
import { apiClient } from "../src/services/api";

describe("LogisticsAnalyticsPage", () => {
  it("renders financial KPIs and multi-chart logistics performance panels", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url.includes("/analytics/financials/")) {
        return {
          data: {
            gross_revenue: 12500,
            net_revenue: 12200,
            total_operating_expense: 7100,
            net_operating_margin: 5100,
            expenditure_breakdown: {
              procurement: 5000,
              fleet_fuel: 800,
              fleet_maintenance: 600,
              last_mile_freight: 700,
            },
            monthly_trend: [{ month: "2026-04", revenue: 12500, expenditure: 5000 }],
          },
        };
      }
      return {
        data: {
          organization: "LogistiQ Corp",
          orders: { total: 42, delivered: 39, cancelled: 1, gross_revenue: 12500 },
          inventory: { sku_locations: 18, total_units_on_hand: 1450, low_stock_count: 3 },
          warehouses: { active_facilities: 2, utilization_pct: 68.5 },
          logistics: {
            total_deliveries: 30,
            delivered_count: 28,
            on_time_delivery_rate_pct: 92.8,
            active_shipments: 5,
            delayed_shipments: 1,
          },
        },
      };
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <LogisticsAnalyticsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("$12200.00")).toBeInTheDocument();
    });
    expect(screen.getByText("92.8%")).toBeInTheDocument();
    expect(screen.getByText("Monthly Revenue vs Expenditure")).toBeInTheDocument();
  });
});
