import { fireEvent, render, screen } from "@testing-library/react";
import { Package } from "lucide-react";
import { DataTable } from "../src/components/DataTable";
import { KpiCard } from "../src/components/KpiCard";

describe("Reusable KPI and DataTable components", () => {
  it("renders KpiCard label, value, and subtitle", () => {
    render(<KpiCard label="Total SKUs" value={128} subtitle="Across 4 warehouses" icon={Package} />);
    expect(screen.getByText("Total SKUs")).toBeInTheDocument();
    expect(screen.getByText("128")).toBeInTheDocument();
    expect(screen.getByText("Across 4 warehouses")).toBeInTheDocument();
  });

  it("filters rows in DataTable", () => {
    render(
      <DataTable
        data={[
          { domain: "Suppliers", records: 12 },
          { domain: "Warehouses", records: 4 },
        ]}
        columns={[
          { key: "domain", header: "Domain" },
          { key: "records", header: "Records" },
        ]}
      />,
    );
    expect(screen.getByText("Suppliers")).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText("Filter rows..."), {
      target: { value: "Warehouses" },
    });
    expect(screen.queryByText("Suppliers")).not.toBeInTheDocument();
    expect(screen.getByText("Warehouses")).toBeInTheDocument();
  });
});
