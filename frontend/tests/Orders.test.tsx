import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { OrdersPage } from "../src/pages/OrdersPage";
import { apiClient } from "../src/services/api";

describe("OrdersPage", () => {
  it("renders sales orders and opens tracking timeline", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        results: [
          {
            id: "ord-1",
            order_number: "SO-2026-88",
            customer_name: "Retail Chain",
            status: "SHIPPED",
            total_amount: "1200.00",
            created_at: "2026-12-01",
            items: [],
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <OrdersPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("SO-2026-88")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Track"));
    expect(screen.getByText("Mark Delivered")).toBeInTheDocument();
  });
});
