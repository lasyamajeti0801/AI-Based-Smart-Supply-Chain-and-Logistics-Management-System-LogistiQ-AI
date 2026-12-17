import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, PackageCheck, ShoppingBag, Truck } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface SalesOrderItemRow {
  id: string;
  sku: string;
  product_name: string;
  quantity: number;
  line_total: string;
}

interface SalesOrderRow extends Record<string, unknown> {
  id: string;
  order_number: string;
  customer_name: string;
  status: string;
  total_amount: string;
  created_at: string;
  items: SalesOrderItemRow[];
}

const TRACKING_STEPS = ["PENDING", "RESERVED", "SHIPPED", "DELIVERED"];

export function OrdersPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedOrder, setSelectedOrder] = useState<SalesOrderRow | null>(null);

  const ordersQuery = useQuery({
    queryKey: ["sales-orders", statusFilter],
    queryFn: async () => {
      const params = statusFilter ? { status: statusFilter } : undefined;
      const res = await apiClient.get<{ results: SalesOrderRow[] }>("/orders/sales-orders/", {
        params,
      });
      return res.data.results;
    },
    retry: false,
  });

  const transitionOrder = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "reserve" | "ship" | "deliver" }) => {
      const res = await apiClient.post<SalesOrderRow>(`/orders/sales-orders/${id}/${action}/`);
      return res.data;
    },
    onSuccess: (updated) => {
      setSelectedOrder(updated);
      queryClient.invalidateQueries({ queryKey: ["sales-orders"] });
    },
  });

  const orders = ordersQuery.data ?? [];
  const inProgressCount = orders.filter((o) =>
    ["RESERVED", "PACKED", "SHIPPED"].includes(o.status),
  ).length;
  const deliveredCount = orders.filter((o) => o.status === "DELIVERED").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Customer Orders & Tracking</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Track order fulfillment stages from stock reservation through final delivery.
          </p>
        </div>
        <select
          aria-label="Filter order status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="RESERVED">Stock Reserved</option>
          <option value="SHIPPED">Shipped</option>
          <option value="DELIVERED">Delivered</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total Orders" value={orders.length} icon={ShoppingBag} />
        <KpiCard label="Active Fulfillment" value={inProgressCount} icon={Truck} tone="amber" />
        <KpiCard label="Delivered" value={deliveredCount} icon={CheckCircle2} tone="emerald" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {ordersQuery.isLoading ? (
            <LoadingState message="Loading customer orders..." />
          ) : ordersQuery.isError ? (
            <ErrorAlert message="Sign in with order permissions to view sales order history." />
          ) : orders.length === 0 ? (
            <EmptyState
              title="No customer orders found"
              description="Orders placed through the portal or API will appear here."
            />
          ) : (
            <DataTable
              data={orders}
              columns={[
                { key: "order_number", header: "Order #" },
                { key: "customer_name", header: "Customer" },
                { key: "status", header: "Status" },
                { key: "total_amount", header: "Total ($)" },
                {
                  key: "id",
                  header: "Details",
                  render: (row) => (
                    <button
                      type="button"
                      onClick={() => setSelectedOrder(row)}
                      className="text-xs font-medium text-indigo-600 hover:underline"
                    >
                      Track
                    </button>
                  ),
                },
              ]}
              searchPlaceholder="Search order # or customer..."
            />
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <PackageCheck className="h-4 w-4 text-indigo-600" /> Order Tracking Timeline
          </h2>
          {!selectedOrder ? (
            <p className="mt-3 text-sm text-slate-500">
              Select an order from the table to inspect fulfillment milestones.
            </p>
          ) : (
            <div className="mt-4 space-y-4">
              <div className="text-sm">
                <p className="font-semibold">{selectedOrder.order_number}</p>
                <p className="text-slate-500">{selectedOrder.customer_name}</p>
              </div>
              <ol className="space-y-2">
                {TRACKING_STEPS.map((step) => {
                  const activeIdx = TRACKING_STEPS.indexOf(selectedOrder.status);
                  const stepIdx = TRACKING_STEPS.indexOf(step);
                  const done = activeIdx >= stepIdx;
                  return (
                    <li
                      key={step}
                      className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                        done
                          ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
                          : "border-slate-200 text-slate-400 dark:border-slate-800"
                      }`}
                    >
                      {step}
                    </li>
                  );
                })}
              </ol>
              <div className="flex flex-wrap gap-2">
                {selectedOrder.status === "PENDING" && (
                  <button
                    type="button"
                    onClick={() =>
                      transitionOrder.mutate({ id: selectedOrder.id, action: "reserve" })
                    }
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Reserve Stock
                  </button>
                )}
                {selectedOrder.status === "RESERVED" && (
                  <button
                    type="button"
                    onClick={() => transitionOrder.mutate({ id: selectedOrder.id, action: "ship" })}
                    className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Ship Order
                  </button>
                )}
                {selectedOrder.status === "SHIPPED" && (
                  <button
                    type="button"
                    onClick={() =>
                      transitionOrder.mutate({ id: selectedOrder.id, action: "deliver" })
                    }
                    className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Mark Delivered
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
