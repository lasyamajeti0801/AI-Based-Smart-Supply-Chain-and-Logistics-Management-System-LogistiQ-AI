import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building, CheckCircle2, Clock, Plus, Trash2 } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { ConfirmDialog, EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

export interface SupplierRecord extends Record<string, unknown> {
  id: string;
  name: string;
  code: string;
  contact_email: string;
  country: string;
  status: string;
  lead_time_days: number;
  reliability_score: number;
}

export function SuppliersPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [email, setEmail] = useState("");
  const [country, setCountry] = useState("USA");
  const [leadTime, setLeadTime] = useState(7);
  const [statusFilter, setStatusFilter] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<SupplierRecord | null>(null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["suppliers", statusFilter],
    queryFn: async () => {
      const params = statusFilter ? { status: statusFilter } : undefined;
      const res = await apiClient.get<{ results: SupplierRecord[] }>("/suppliers/", { params });
      return res.data.results;
    },
    retry: false,
  });

  const createSupplier = useMutation({
    mutationFn: async () => {
      await apiClient.post("/suppliers/", {
        name,
        code,
        contact_email: email,
        country,
        lead_time_days: leadTime,
      });
    },
    onSuccess: () => {
      setName("");
      setCode("");
      setEmail("");
      queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
  });

  const activateSupplier = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/suppliers/${id}/activate/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["suppliers"] }),
  });

  const deleteSupplier = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`/suppliers/${id}/`);
    },
    onSuccess: () => {
      setDeleteTarget(null);
      queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createSupplier.mutate();
  };

  const suppliers = data ?? [];
  const activeCount = suppliers.filter((s) => s.status === "ACTIVE").length;
  const avgLeadTime = suppliers.length
    ? (suppliers.reduce((acc, s) => acc + s.lead_time_days, 0) / suppliers.length).toFixed(1)
    : "0.0";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Supplier Management</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Onboard suppliers, manage payment terms, and monitor SLA reliability.
          </p>
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="PENDING">Pending</option>
          <option value="ON_HOLD">On Hold</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total Suppliers" value={suppliers.length} icon={Building} />
        <KpiCard label="Active Suppliers" value={activeCount} icon={CheckCircle2} tone="emerald" />
        <KpiCard label="Avg Lead Time (days)" value={avgLeadTime} icon={Clock} tone="amber" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <Plus className="h-4 w-4 text-indigo-600" /> Add Supplier
          </h2>
          <input
            type="text"
            required
            placeholder="Supplier Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="text"
            required
            placeholder="Supplier Code (e.g. SUP-101)"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="email"
            required
            placeholder="Contact Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              placeholder="Country"
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              min={1}
              value={leadTime}
              onChange={(e) => setLeadTime(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            type="submit"
            disabled={createSupplier.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createSupplier.isPending ? "Saving..." : "Register Supplier"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {isLoading ? (
            <LoadingState message="Loading suppliers..." />
          ) : isError ? (
            <ErrorAlert message="Unable to load suppliers. Sign in with supplier read access." />
          ) : suppliers.length === 0 ? (
            <EmptyState
              title="No suppliers registered"
              description="Use the registration form to onboard your first supplier."
            />
          ) : (
            <DataTable
              data={suppliers}
              columns={[
                { key: "code", header: "Code" },
                { key: "name", header: "Supplier" },
                { key: "country", header: "Country" },
                { key: "lead_time_days", header: "Lead Time" },
                { key: "reliability_score", header: "Reliability" },
                { key: "status", header: "Status" },
                {
                  key: "id",
                  header: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-2">
                      {row.status !== "ACTIVE" && (
                        <button
                          type="button"
                          onClick={() => activateSupplier.mutate(row.id)}
                          className="rounded bg-emerald-600 px-2 py-0.5 text-xs text-white"
                        >
                          Activate
                        </button>
                      )}
                      <button
                        type="button"
                        aria-label={`Delete ${row.name}`}
                        onClick={() => setDeleteTarget(row)}
                        className="text-rose-600 hover:text-rose-700"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ),
                },
              ]}
              searchPlaceholder="Search suppliers..."
            />
          )}
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Supplier"
        message={`Remove ${deleteTarget?.name ?? ""} from your organization directory?`}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteSupplier.mutate(deleteTarget.id)}
      />
    </div>
  );
}
