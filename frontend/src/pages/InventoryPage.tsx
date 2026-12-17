import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeftRight, Boxes, Layers } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface InventoryRow extends Record<string, unknown> {
  id: string;
  product: string;
  sku: string;
  product_name: string;
  warehouse_code: string;
  quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  reorder_level: number;
  is_low_stock: boolean;
}

interface LowStockAlertRow {
  id: string;
  sku: string;
  warehouse_code: string;
  severity: string;
  recommended_order_qty: number;
}

export function InventoryPage() {
  const queryClient = useQueryClient();
  const [productId, setProductId] = useState("");
  const [warehouseCode, setWarehouseCode] = useState("MAIN");
  const [quantity, setQuantity] = useState(10);
  const [operation, setOperation] = useState<"stock-in" | "stock-out">("stock-in");

  const itemsQuery = useQuery({
    queryKey: ["inventory-items"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: InventoryRow[] }>("/inventory/");
      return res.data.results;
    },
    retry: false,
  });

  const alertsQuery = useQuery({
    queryKey: ["inventory-alerts"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: LowStockAlertRow[] }>(
        "/inventory/alerts/?is_resolved=false",
      );
      return res.data.results;
    },
    retry: false,
  });

  const mutateStock = useMutation({
    mutationFn: async () => {
      await apiClient.post(`/inventory/${operation}/`, {
        product_id: productId,
        warehouse_code: warehouseCode,
        quantity,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory-items"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-alerts"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    mutateStock.mutate();
  };

  const items = itemsQuery.data ?? [];
  const alerts = alertsQuery.data ?? [];
  const totalAvailable = items.reduce((sum, i) => sum + i.available_quantity, 0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Inventory Operations & Stock Ledger</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Real-time warehouse stock levels, stock-in/out operations, and threshold alerts.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Stocked Locations" value={items.length} icon={Boxes} />
        <KpiCard label="Available Units" value={totalAvailable} icon={Layers} tone="emerald" />
        <KpiCard label="Open Low-Stock Alerts" value={alerts.length} icon={AlertTriangle} tone="rose" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <ArrowLeftRight className="h-4 w-4 text-indigo-600" /> Record Stock Operation
          </h2>
          <select
            aria-label="Operation Type"
            value={operation}
            onChange={(e) => setOperation(e.target.value as "stock-in" | "stock-out")}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="stock-in">Stock In (+)</option>
            <option value="stock-out">Stock Out (-)</option>
          </select>
          <input
            type="text"
            required
            placeholder="Product UUID"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              required
              placeholder="Warehouse Code"
              value={warehouseCode}
              onChange={(e) => setWarehouseCode(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              min={1}
              required
              value={quantity}
              onChange={(e) => setQuantity(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            type="submit"
            disabled={mutateStock.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {mutateStock.isPending ? "Recording..." : "Execute Operation"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {itemsQuery.isLoading ? (
            <LoadingState message="Loading inventory balances..." />
          ) : itemsQuery.isError ? (
            <ErrorAlert message="Sign in with inventory permissions to view stock balances." />
          ) : items.length === 0 ? (
            <EmptyState
              title="No stock balances found"
              description="Record a Stock In operation to initialize warehouse inventory."
            />
          ) : (
            <DataTable
              data={items}
              columns={[
                { key: "sku", header: "SKU" },
                { key: "product_name", header: "Product" },
                { key: "warehouse_code", header: "Warehouse" },
                { key: "quantity", header: "On Hand" },
                { key: "available_quantity", header: "Available" },
                { key: "reorder_level", header: "Reorder" },
              ]}
              searchPlaceholder="Filter SKU or warehouse..."
            />
          )}
        </div>
      </div>
    </div>
  );
}
