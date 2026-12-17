import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { InventoryPage } from "../src/pages/InventoryPage";
import { apiClient } from "../src/services/api";

describe("InventoryPage", () => {
  it("renders inventory balances and open alert KPIs", async () => {
    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url.startsWith("/inventory/alerts/")) {
        return Promise.resolve({
          data: {
            results: [
              { id: "a1", sku: "SKU-1", warehouse_code: "MAIN", severity: "LOW", recommended_order_qty: 40 },
            ],
          },
        });
      }
      return Promise.resolve({
        data: {
          results: [
            {
              id: "inv-1",
              product: "p1",
              sku: "SKU-1",
              product_name: "Hydraulic Pump",
              warehouse_code: "MAIN",
              quantity: 18,
              reserved_quantity: 2,
              available_quantity: 16,
              reorder_level: 20,
              is_low_stock: true,
            },
          ],
        },
      });
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <InventoryPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Hydraulic Pump")).toBeInTheDocument();
    });
    expect(screen.getAllByText("16").length).toBeGreaterThanOrEqual(2);
  });
});
