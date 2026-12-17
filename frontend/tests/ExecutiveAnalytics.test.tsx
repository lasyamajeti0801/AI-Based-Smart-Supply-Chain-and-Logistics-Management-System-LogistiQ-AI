import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { ExecutiveAnalyticsPage } from "../src/pages/ExecutiveAnalyticsPage";
import { apiClient } from "../src/services/api";

describe("ExecutiveAnalyticsPage", () => {
  it("renders grounded executive metrics, report export buttons, and AI recommendations", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        query: "",
        count: 1,
        grounded_metrics: {
          net_revenue: 18500,
          total_operating_expense: 9200,
          low_stock_skus: 2,
          underperforming_suppliers: 1,
          delayed_shipments: 0,
        },
        recommendations: [
          {
            domain: "inventory",
            priority: "HIGH",
            title: "Replenish 2 low-stock SKU(s)",
            detail: "Active SKUs below ROP: EXEC-1, EXEC-2.",
            action_path: "/stock-optimization",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={client}>
          <ExecutiveAnalyticsPage />
        </QueryClientProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Replenish 2 low-stock SKU(s)")).toBeInTheDocument();
    });
    expect(screen.getByText("$18500.00")).toBeInTheDocument();
    expect(screen.getByText(/Export pdf/i)).toBeInTheDocument();
  });
});
