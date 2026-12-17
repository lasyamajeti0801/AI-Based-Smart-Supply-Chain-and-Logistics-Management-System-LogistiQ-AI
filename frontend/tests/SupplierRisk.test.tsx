import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { SupplierRiskPage } from "../src/pages/SupplierRiskPage";
import { apiClient } from "../src/services/api";

describe("SupplierRiskPage", () => {
  it("renders supplier risk scores, SHAP attributions, and transaction anomalies", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        evaluation_metrics: {
          model: "RandomForestClassifier",
          model_basis: "synthetic_prior_calibration",
          roc_auc: 0.912,
        },
        suppliers: [
          {
            supplier_id: "s-1",
            supplier_name: "Omega Delayed",
            high_risk_probability: 0.84,
            risk_tier: "HIGH",
            base_value: 0.45,
            attributions: [
              { feature: "on_time_delivery_rate", value: 55, shap_impact: 0.24, direction: "INCREASES_RISK" },
            ],
          },
        ],
        anomalies: [
          {
            transaction_id: "INV-SPIKE-1",
            supplier_id: "s-1",
            is_anomaly: true,
            anomaly_score: -0.14,
            severity: "HIGH",
            reason: "invoice discrepancy 40.0%",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <SupplierRiskPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Omega Delayed")).toBeInTheDocument();
    });
    expect(screen.getByText("INV-SPIKE-1")).toBeInTheDocument();
    expect(screen.getByText("0.912")).toBeInTheDocument();
  });
});
