import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../src/App";
import * as api from "../src/services/api";

vi.spyOn(api, "fetchSystemHealth").mockResolvedValue({
  status: "healthy",
  service: "logistiq-ai-backend",
  database: "connected",
});

function renderRoute(initialEntry: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("LogistiQ AI Frontend Routing", () => {
  it("renders the control tower landing page", () => {
    renderRoute("/");
    expect(screen.getByText(/LogistiQ AI — Supply Chain Control Tower/i)).toBeInTheDocument();
  });

  it("renders the sign-in route", () => {
    renderRoute("/login");
    expect(screen.getByText(/Sign in to LogistiQ AI/i)).toBeInTheDocument();
  });
});
