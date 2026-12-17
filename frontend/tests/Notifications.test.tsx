import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { NotificationsPage } from "../src/pages/NotificationsPage";
import { apiClient } from "../src/services/api";

describe("NotificationsPage", () => {
  it("renders alert feed and delivery preference toggles", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url.includes("preferences")) {
        return {
          data: {
            id: "pref-1",
            in_app_enabled: true,
            email_enabled: true,
            low_stock_alerts: true,
            shipment_delay_alerts: true,
            maintenance_alerts: false,
            supplier_risk_alerts: true,
          },
        };
      }
      return {
        data: {
          results: [
            {
              id: "n-1",
              title: "Shipment TRK-8821 Delayed",
              message: "Predicted arrival exceeded scheduled SLA by 45 minutes.",
              category: "SHIPMENT_DELAY",
              severity: "CRITICAL",
              action_url: "/shipments",
              is_read: false,
              email_sent: true,
              created_at: "2026-04-10T14:00:00Z",
            },
          ],
        },
      };
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <NotificationsPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Shipment TRK-8821 Delayed")).toBeInTheDocument();
    });
    expect(screen.getByText("Mark Read")).toBeInTheDocument();
    expect(screen.getByText("Email Digest & Critical Dispatch")).toBeInTheDocument();

    const putSpy = vi.spyOn(apiClient, "put").mockResolvedValueOnce({ data: {} });
    const checkbox = screen.getByLabelText("Email Digest & Critical Dispatch");
    fireEvent.click(checkbox);
    await waitFor(() => {
      expect(putSpy).toHaveBeenCalledWith("/notifications/preferences/", { email_enabled: false });
    });
  });
});
