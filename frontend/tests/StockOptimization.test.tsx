import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { StockOptimizationPage } from "../src/pages/StockOptimizationPage";
import { apiClient } from "../src/services/api";

describe("StockOptimizationPage", () => {
  it("renders summary KPIs and inventory optimization table", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        summary: {
          total_skus: 1,
          urgent_reorders: 1,
          overstock_skus: 0,
          total_excess_annual_holding_cost: 0,
          service_level: 0.95,
          seasonality_factor: 1.0,
        },
        results: [
          {
            sku: "OPT-100",
            product_name: "Industrial Bearing",
            warehouse_code: "MAIN",
            current_net_stock: 12,
            avg_daily_demand: 6.0,
            days_of_supply: 2.0,
            reorder_point_units: 45,
            safety_stock_units: 9,
            eoq_units: 210,
            stockout_probability: 0.85,
            stockout_risk_tier: "CRITICAL",
            overstock_units: 0,
            overstock_risk_tier: "NONE",
            estimated_excess_annual_holding_cost: 0,
            recommended_action: "REORDER_URGENT",
            recommended_order_qty: 210,
            rationale: "Net stock covers only 2.0 days.",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <StockOptimizationPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("OPT-100")).toBeInTheDocument();
    });
    expect(screen.getByText(/REORDER_URGENT/)).toBeInTheDocument();
  });
});
