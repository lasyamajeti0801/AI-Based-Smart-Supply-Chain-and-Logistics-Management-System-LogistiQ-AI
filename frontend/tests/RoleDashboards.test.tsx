import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppShell } from "../src/layouts/AppShell";
import { AuthProvider } from "../src/context/AuthContext";
import { SuperAdminDashboardPage } from "../src/pages/dashboards/SuperAdminDashboardPage";
import { AnalystDashboardPage } from "../src/pages/dashboards/AnalystDashboardPage";
import { apiClient } from "../src/services/api";

describe("Role Dashboards and AppShell UI", () => {
  it("renders SuperAdminDashboardPage KPIs from API", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        role: "SUPER_ADMIN",
        kpis: {
          total_organizations: 4,
          active_organizations: 4,
          total_users: 28,
          suspended_users: 1,
        },
        organizations: [
          { id: "o-1", name: "Acme Freight", plan: "ENTERPRISE", is_active: true },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <SuperAdminDashboardPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Acme Freight")).toBeInTheDocument();
    });
    expect(screen.getByText("28")).toBeInTheDocument();
  });

  it("renders AnalystDashboardPage and toggles AppShell dark theme", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        organization_name: "Global Analytics Hub",
        kpis: {
          active_users: 14,
          suppliers: 9,
          products: 120,
          warehouses: 3,
          orders: 45,
        },
        domain_summary: [{ domain: "Orders", records: 45 }],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={client}>
          <AuthProvider>
            <AppShell>
              <AnalystDashboardPage />
            </AppShell>
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Global Analytics Hub")).toBeInTheDocument();
    });
    expect(screen.getByText("120")).toBeInTheDocument();

    const themeBtn = screen.getByLabelText("Toggle theme");
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});
