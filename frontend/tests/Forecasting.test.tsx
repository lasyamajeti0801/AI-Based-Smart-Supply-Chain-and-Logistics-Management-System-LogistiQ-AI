import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { ForecastingPage } from "../src/pages/ForecastingPage";
import { apiClient } from "../src/services/api";

describe("ForecastingPage", () => {
  it("renders model comparison metrics and forecast chart", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        results: [
          {
            id: "fc-1",
            sku: "FC-100",
            horizon_days: 7,
            best_model: "xgboost",
            metrics_summary: {
              statistical: { mae: 4.1, rmse: 5.2, mape: 11.4 },
              xgboost: { mae: 2.3, rmse: 3.1, mape: 6.8 },
              lstm: { mae: 2.9, rmse: 3.8, mape: 8.1 },
            },
            forecast_series: [
              { date: "2026-02-01", statistical: 32, xgboost: 34, lstm: 33 },
            ],
            created_at: "2026-02-01",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ForecastingPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("FC-100")).toBeInTheDocument();
    });
    expect(screen.getByText("XGBOOST")).toBeInTheDocument();
  });
});
