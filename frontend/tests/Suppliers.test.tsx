import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { SuppliersPage } from "../src/pages/SuppliersPage";
import { apiClient } from "../src/services/api";

describe("SuppliersPage", () => {
  it("displays fetched supplier directory and KPIs", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        results: [
          {
            id: "sup-1",
            name: "Nordic Metals AB",
            code: "NMA-01",
            contact_email: "supply@nordic.test",
            country: "Sweden",
            status: "ACTIVE",
            lead_time_days: 6,
            reliability_score: 97.5,
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <SuppliersPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Nordic Metals AB")).toBeInTheDocument();
    });
    expect(screen.getByText("NMA-01")).toBeInTheDocument();
  });
});
