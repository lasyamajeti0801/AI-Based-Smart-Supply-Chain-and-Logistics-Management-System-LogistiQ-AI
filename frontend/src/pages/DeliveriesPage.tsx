import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ClipboardCheck, Plus, Truck, UserCheck } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface AssignmentRow {
  id: string;
  agent: string;
  agent_name: string;
  agent_email: string;
  vehicle_label: string;
  is_active: boolean;
}

interface PodRecord {
  id: string;
  recipient_name: string;
  signature_code: string;
  captured_at: string;
}

interface DeliveryRow {
  id: string;
  delivery_number: string;
  recipient_name: string;
  destination_address: string;
  scheduled_window_start: string;
  scheduled_window_end: string;
  actual_delivered_at: string | null;
  status: string;
  distance_km: number;
  estimated_cost: string;
  assignments: AssignmentRow[];
  proof_of_delivery: PodRecord | null;
}

interface AgentOption {
  id: string;
  full_name: string;
  email: string;
}

export function DeliveriesPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [recipientName, setRecipientName] = useState("");
  const [destinationAddress, setDestinationAddress] = useState("");
  const [distanceKm, setDistanceKm] = useState(12);
  const [selectedDelivery, setSelectedDelivery] = useState<DeliveryRow | null>(null);
  const [podRecipient, setPodRecipient] = useState("");
  const [podSignature, setPodSignature] = useState("");
  const [assignAgentId, setAssignAgentId] = useState("");
  const [vehicleLabel, setVehicleLabel] = useState("VAN-01");

  const deliveriesQuery = useQuery({
    queryKey: ["deliveries", statusFilter],
    queryFn: async () => {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      const res = await apiClient.get<{ results: DeliveryRow[] }>(`/deliveries/${qs}`);
      return res.data.results;
    },
    retry: false,
  });

  const agentsQuery = useQuery({
    queryKey: ["delivery-agents"],
    queryFn: async () => {
      const res = await apiClient.get<AgentOption[]>("/deliveries/agents/");
      return res.data;
    },
    retry: false,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const start = new Date(Date.now() + 3600 * 1000).toISOString();
      const end = new Date(Date.now() + 4 * 3600 * 1000).toISOString();
      const res = await apiClient.post("/deliveries/", {
        recipient_name: recipientName,
        destination_address: destinationAddress,
        scheduled_window_start: start,
        scheduled_window_end: end,
        distance_km: distanceKm,
      });
      return res.data;
    },
    onSuccess: () => {
      setRecipientName("");
      setDestinationAddress("");
      queryClient.invalidateQueries({ queryKey: ["deliveries"] });
    },
  });

  const assignMutation = useMutation({
    mutationFn: async (deliveryId: string) => {
      const res = await apiClient.post(`/deliveries/${deliveryId}/assign/`, {
        agent: assignAgentId,
        vehicle_label: vehicleLabel,
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deliveries"] });
    },
  });

  const statusMutation = useMutation({
    mutationFn: async ({ id, status }: { id: string; status: string }) => {
      const res = await apiClient.post(`/deliveries/${id}/update-status/`, { status });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deliveries"] });
    },
  });

  const podMutation = useMutation({
    mutationFn: async (deliveryId: string) => {
      const res = await apiClient.post(`/deliveries/${deliveryId}/proof-of-delivery/`, {
        recipient_name: podRecipient,
        signature_code: podSignature,
      });
      return res.data;
    },
    onSuccess: () => {
      setSelectedDelivery(null);
      setPodRecipient("");
      setPodSignature("");
      queryClient.invalidateQueries({ queryKey: ["deliveries"] });
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!recipientName.trim() || !destinationAddress.trim()) return;
    createMutation.mutate();
  };

  if (deliveriesQuery.isLoading) {
    return <LoadingState message="Loading dispatch schedules and Proof of Delivery records..." />;
  }
  if (deliveriesQuery.isError) {
    return <ErrorAlert message="Failed to load delivery schedule data." />;
  }

  const rows = deliveriesQuery.data ?? [];
  const agents = agentsQuery.data ?? [];
  const deliveredCount = rows.filter((r) => r.status === "DELIVERED").length;
  const inTransitCount = rows.filter((r) => r.status === "IN_TRANSIT" || r.status === "PICKED_UP").length;
  const scheduledCount = rows.filter((r) => r.status === "SCHEDULED" || r.status === "ASSIGNED").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Delivery Dispatch & Proof of Delivery
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Schedule delivery windows, assign fleet agents, advance fulfillment status, and capture POD
          </p>
        </div>

        <select
          aria-label="Filter Delivery Status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="SCHEDULED">Scheduled</option>
          <option value="ASSIGNED">Assigned</option>
          <option value="PICKED_UP">Picked Up</option>
          <option value="IN_TRANSIT">In Transit</option>
          <option value="DELIVERED">Delivered</option>
          <option value="FAILED">Failed</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Deliveries" value={rows.length} icon={Truck} />
        <KpiCard label="Pending / Assigned" value={scheduledCount} icon={UserCheck} tone="amber" />
        <KpiCard label="In Transit" value={inTransitCount} icon={Truck} tone="indigo" />
        <KpiCard label="Delivered (POD)" value={deliveredCount} icon={CheckCircle2} tone="emerald" />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
          <Plus className="h-4 w-4 text-indigo-500" />
          Schedule Delivery
        </h2>
        <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-4">
          <input
            placeholder="Recipient name"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
            className="rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
          />
          <input
            placeholder="Destination address"
            value={destinationAddress}
            onChange={(e) => setDestinationAddress(e.target.value)}
            className="rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm md:col-span-2 dark:border-slate-700"
          />
          <div className="flex gap-2">
            <input
              type="number"
              min="1"
              value={distanceKm}
              onChange={(e) => setDistanceKm(Number(e.target.value))}
              className="w-20 rounded-lg border border-slate-300 bg-transparent px-2 py-2 text-sm dark:border-slate-700"
              title="Distance (km)"
            />
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="flex-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Schedule
            </button>
          </div>
        </form>
      </div>

      {rows.length === 0 ? (
        <EmptyState
          title="No deliveries scheduled"
          description="Use the scheduler above to dispatch deliveries and track Proof of Delivery."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <table className="min-w-full divide-y divide-slate-200 text-sm dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3 text-left font-semibold">Delivery #</th>
                <th className="px-4 py-3 text-left font-semibold">Recipient / Address</th>
                <th className="px-4 py-3 text-left font-semibold">Assigned Agent</th>
                <th className="px-4 py-3 text-left font-semibold">Status</th>
                <th className="px-4 py-3 text-left font-semibold">Actions / POD</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {rows.map((row) => {
                const activeAgent = row.assignments.find((a) => a.is_active);
                return (
                  <tr key={row.id}>
                    <td className="px-4 py-3 font-medium">{row.delivery_number}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium">{row.recipient_name}</div>
                      <div className="text-xs text-slate-500">{row.destination_address}</div>
                    </td>
                    <td className="px-4 py-3">
                      {activeAgent ? (
                        <div>
                          <div className="font-medium">{activeAgent.agent_name}</div>
                          <div className="text-xs text-slate-500">{activeAgent.vehicle_label || "Assigned"}</div>
                        </div>
                      ) : (
                        <div className="flex items-center gap-1">
                          <select
                            aria-label={`Assign agent for ${row.delivery_number}`}
                            value={assignAgentId}
                            onChange={(e) => setAssignAgentId(e.target.value)}
                            className="rounded border border-slate-300 bg-transparent px-2 py-1 text-xs dark:border-slate-700"
                          >
                            <option value="">Select agent</option>
                            {agents.map((ag) => (
                              <option key={ag.id} value={ag.id}>
                                {ag.full_name}
                              </option>
                            ))}
                          </select>
                          <input
                            value={vehicleLabel}
                            onChange={(e) => setVehicleLabel(e.target.value)}
                            className="w-16 rounded border border-slate-300 bg-transparent px-1 py-1 text-xs dark:border-slate-700"
                          />
                          <button
                            type="button"
                            disabled={!assignAgentId}
                            onClick={() => assignMutation.mutate(row.id)}
                            className="rounded bg-slate-800 px-2 py-1 text-xs text-white disabled:opacity-40"
                          >
                            Assign
                          </button>
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-medium text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-200">
                        {row.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-2">
                        {row.status === "ASSIGNED" && (
                          <button
                            type="button"
                            onClick={() => statusMutation.mutate({ id: row.id, status: "PICKED_UP" })}
                            className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100 dark:border-slate-700"
                          >
                            Pick Up
                          </button>
                        )}
                        {row.status === "PICKED_UP" && (
                          <button
                            type="button"
                            onClick={() => statusMutation.mutate({ id: row.id, status: "IN_TRANSIT" })}
                            className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100 dark:border-slate-700"
                          >
                            Start Transit
                          </button>
                        )}
                        {row.status !== "DELIVERED" && row.status !== "CANCELLED" && (
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedDelivery(row);
                              setPodRecipient(row.recipient_name);
                            }}
                            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <ClipboardCheck className="h-3.5 w-3.5" />
                            Capture POD
                          </button>
                        )}
                        {row.proof_of_delivery && (
                          <span className="text-xs text-emerald-600 dark:text-emerald-400">
                            Signed: {row.proof_of_delivery.recipient_name} ({row.proof_of_delivery.signature_code || "Verified"})
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {selectedDelivery && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50/60 p-5 dark:border-emerald-800 dark:bg-emerald-950/30">
          <h3 className="text-sm font-semibold">
            Proof of Delivery — {selectedDelivery.delivery_number}
          </h3>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <input
              placeholder="Signed by recipient"
              value={podRecipient}
              onChange={(e) => setPodRecipient(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <input
              placeholder="Signature code / badge"
              value={podSignature}
              onChange={(e) => setPodSignature(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => podMutation.mutate(selectedDelivery.id)}
                className="flex-1 rounded-lg bg-emerald-600 px-3 py-2 text-sm font-medium text-white hover:bg-emerald-700"
              >
                Confirm Delivery
              </button>
              <button
                type="button"
                onClick={() => setSelectedDelivery(null)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
