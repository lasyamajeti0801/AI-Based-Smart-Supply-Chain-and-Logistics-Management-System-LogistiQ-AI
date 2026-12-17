import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { PurchaseOrdersPage } from "../src/pages/PurchaseOrdersPage";
import { apiClient } from "../src/services/api";

describe("PurchaseOrdersPage", () => {
  it("renders purchase orders list and spend KPI", async () => {
    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/procurement/purchase-orders/") {
        return Promise.resolve({
          data: {
            results: [
              {
                id: "po-1",
                po_number: "PO-2026-099",
                supplier_name: "Global Chips",
                status: "APPROVED",
                total_amount: "450.00",
                created_at: "2026-12-01",
              },
            ],
          },
        });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <PurchaseOrdersPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("PO-2026-099")).toBeInTheDocument();
    });
    expect(screen.getByText("$450.00")).toBeInTheDocument();
  });
});
