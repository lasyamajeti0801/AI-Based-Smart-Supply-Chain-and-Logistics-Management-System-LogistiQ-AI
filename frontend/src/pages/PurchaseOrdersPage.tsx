import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, DollarSign, FilePlus2, Plus, Trash2 } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface PurchaseOrderRow extends Record<string, unknown> {
  id: string;
  po_number: string;
  supplier_name: string;
  status: string;
  total_amount: string;
  created_at: string;
}

interface LineItemDraft {
  product: string;
  quantity_ordered: number;
  unit_cost: string;
}

export function PurchaseOrdersPage() {
  const queryClient = useQueryClient();
  const [poNumber, setPoNumber] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [lines, setLines] = useState<LineItemDraft[]>([
    { product: "", quantity_ordered: 10, unit_cost: "25.00" },
  ]);

  const posQuery = useQuery({
    queryKey: ["purchase-orders"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: PurchaseOrderRow[] }>(
        "/procurement/purchase-orders/",
      );
      return res.data.results;
    },
    retry: false,
  });

  const suppliersQuery = useQuery({
    queryKey: ["suppliers-select"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: Array<{ id: string; name: string }> }>(
        "/suppliers/",
      );
      return res.data.results;
    },
    retry: false,
  });

  const productsQuery = useQuery({
    queryKey: ["products-select"],
    queryFn: async () => {
      const res = await apiClient.get<{
        results: Array<{ id: string; sku: string; name: string; unit_cost: string }>;
      }>("/products/");
      return res.data.results;
    },
    retry: false,
  });

  const createPO = useMutation({
    mutationFn: async () => {
      await apiClient.post("/procurement/purchase-orders/", {
        po_number: poNumber,
        supplier: supplierId,
        items: lines,
      });
    },
    onSuccess: () => {
      setPoNumber("");
      setLines([{ product: "", quantity_ordered: 10, unit_cost: "25.00" }]);
      queryClient.invalidateQueries({ queryKey: ["purchase-orders"] });
    },
  });

  const orders = posQuery.data ?? [];
  const suppliers = suppliersQuery.data ?? [];
  const products = productsQuery.data ?? [];
  const draftTotal = lines.reduce(
    (sum, line) => sum + line.quantity_ordered * (parseFloat(line.unit_cost) || 0),
    0,
  );
  const totalSpend = orders.reduce((sum, po) => sum + (parseFloat(po.total_amount) || 0), 0);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createPO.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Purchase Orders & Procurement</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Draft multi-line supplier purchase orders, submit for approval, and monitor spend.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total POs" value={orders.length} icon={ClipboardList} />
        <KpiCard
          label="Pending Approval"
          value={orders.filter((o) => o.status === "PENDING_APPROVAL").length}
          icon={FilePlus2}
          tone="amber"
        />
        <KpiCard
          label="Total Spend"
          value={`$${totalSpend.toFixed(2)}`}
          icon={DollarSign}
          tone="emerald"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="text-base font-semibold">Create Purchase Order</h2>
          <input
            type="text"
            required
            placeholder="PO Number (e.g. PO-2026-101)"
            value={poNumber}
            onChange={(e) => setPoNumber(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <select
            aria-label="Supplier"
            required
            value={supplierId}
            onChange={(e) => setSupplierId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">Select Supplier...</option>
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Line Items</span>
              <button
                type="button"
                onClick={() =>
                  setLines((prev) => [...prev, { product: "", quantity_ordered: 1, unit_cost: "10.00" }])
                }
                className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
              >
                <Plus className="h-3.5 w-3.5" /> Add Line
              </button>
            </div>
            {lines.map((line, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-1.5">
                <select
                  aria-label={`Line ${idx + 1} Product`}
                  required
                  value={line.product}
                  onChange={(e) => {
                    const prod = products.find((p) => p.id === e.target.value);
                    setLines((prev) =>
                      prev.map((item, i) =>
                        i === idx
                          ? {
                              ...item,
                              product: e.target.value,
                              unit_cost: prod ? prod.unit_cost : item.unit_cost,
                            }
                          : item,
                      ),
                    );
                  }}
                  className="col-span-6 rounded border border-slate-300 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="">SKU...</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.sku} — {p.name}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  required
                  value={line.quantity_ordered}
                  onChange={(e) =>
                    setLines((prev) =>
                      prev.map((item, i) =>
                        i === idx ? { ...item, quantity_ordered: Number(e.target.value) } : item,
                      ),
                    )
                  }
                  className="col-span-2 rounded border border-slate-300 px-1.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
                <input
                  type="number"
                  step="0.01"
                  min={0}
                  required
                  value={line.unit_cost}
                  onChange={(e) =>
                    setLines((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, unit_cost: e.target.value } : item)),
                    )
                  }
                  className="col-span-3 rounded border border-slate-300 px-1.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
                {lines.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 flex items-center justify-center text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 pt-2 text-sm font-semibold dark:border-slate-800">
            <span>Estimated Total</span>
            <span>${draftTotal.toFixed(2)}</span>
          </div>

          <button
            type="submit"
            disabled={createPO.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createPO.isPending ? "Creating PO..." : "Create Draft PO"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {posQuery.isLoading ? (
            <LoadingState message="Loading purchase orders..." />
          ) : posQuery.isError ? (
            <ErrorAlert message="Sign in with procurement permissions to view purchase orders." />
          ) : orders.length === 0 ? (
            <EmptyState
              title="No purchase orders yet"
              description="Draft your first supplier purchase order using the form."
            />
          ) : (
            <DataTable
              data={orders}
              columns={[
                { key: "po_number", header: "PO Number" },
                { key: "supplier_name", header: "Supplier" },
                { key: "status", header: "Status" },
                { key: "total_amount", header: "Total ($)" },
              ]}
              searchPlaceholder="Search PO number or supplier..."
            />
          )}
        </div>
      </div>
    </div>
  );
}
