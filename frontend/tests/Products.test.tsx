import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { ProductsPage } from "../src/pages/ProductsPage";
import { apiClient } from "../src/services/api";

describe("ProductsPage", () => {
  it("renders fetched product catalog and categories", async () => {
    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/products/categories/") {
        return Promise.resolve({
          data: { results: [{ id: "cat-1", name: "Electronics", code: "ELEC" }] },
        });
      }
      return Promise.resolve({
        data: {
          results: [
            {
              id: "prod-1",
              sku: "ELEC-SENS-01",
              barcode: "8901234567893",
              name: "RFID Pallet Tag",
              category: "cat-1",
              unit_cost: "4.50",
              selling_price: "9.00",
              reorder_level: 100,
              is_active: true,
            },
          ],
        },
      });
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ProductsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("RFID Pallet Tag")).toBeInTheDocument();
    });
    expect(screen.getByText("ELEC-SENS-01")).toBeInTheDocument();
  });
});
