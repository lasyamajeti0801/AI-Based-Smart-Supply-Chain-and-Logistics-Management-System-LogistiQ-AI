import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { AlertTriangle, CheckCircle2, Clock, MapPin, PackageCheck, Radio } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface ShipmentEventDto {
  id: string;
  event_type: string;
  location_name: string;
  latitude: number | null;
  longitude: number | null;
  status_after: string;
  occurred_at: string;
}

interface ShipmentDto {
  id: string;
  tracking_number: string;
  carrier_name: string;
  origin_name: string;
  origin_lat: number;
  origin_lng: number;
  destination_name: string;
  destination_lat: number;
  destination_lng: number;
  current_lat: number | null;
  current_lng: number | null;
  total_distance_km: number;
  remaining_distance_km: number;
  status: string;
  scheduled_eta: string;
  predicted_eta: string | null;
  events: ShipmentEventDto[];
}

interface EtaPredictionDto {
  tracking_number: string;
  remaining_distance_km: number;
  effective_speed_kmh: number;
  estimated_remaining_minutes: number;
  predicted_eta: string;
  delay_minutes: number;
  delay_probability: number;
  delay_risk_tier: string;
}

export function ShipmentTrackingPage() {
  const queryClient = useQueryClient();
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedId, setSelectedId] = useState<string>("");
  const [checkpointLoc, setCheckpointLoc] = useState("");
  const [checkpointStatus, setCheckpointStatus] = useState("IN_TRANSIT");
  const [wsConnected, setWsConnected] = useState(false);

  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);

  const shipmentsQuery = useQuery({
    queryKey: ["shipments", searchTerm],
    queryFn: async () => {
      const qs = searchTerm.trim() ? `?search=${encodeURIComponent(searchTerm.trim())}` : "";
      const res = await apiClient.get<{ results: ShipmentDto[] }>(`/shipments/${qs}`);
      return res.data.results;
    },
    retry: false,
  });

  const rows = shipmentsQuery.data ?? [];
  const selected = rows.find((s) => s.id === selectedId) ?? rows[0];

  const etaQuery = useQuery({
    queryKey: ["shipment-eta", selected?.id],
    enabled: Boolean(selected?.id),
    queryFn: async () => {
      const res = await apiClient.get<EtaPredictionDto>(`/shipments/${selected!.id}/eta-prediction/`);
      return res.data;
    },
    retry: false,
  });

  const eventMutation = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      const res = await apiClient.post(`/shipments/${selected.id}/record-event/`, {
        event_type: "CHECKPOINT",
        location_name: checkpointLoc,
        latitude: selected.current_lat ?? selected.origin_lat,
        longitude: selected.current_lng ?? selected.origin_lng,
        status_after: checkpointStatus,
      });
      return res.data;
    },
    onSuccess: () => {
      setCheckpointLoc("");
      queryClient.invalidateQueries({ queryKey: ["shipments"] });
      queryClient.invalidateQueries({ queryKey: ["shipment-eta"] });
    },
  });

  useEffect(() => {
    const tracking = selected?.tracking_number;
    const token = typeof window !== "undefined" ? window.localStorage.getItem("access_token") : null;
    if (!tracking || !token || typeof WebSocket === "undefined") {
      setWsConnected(false);
      return;
    }

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/shipments/${tracking}/?token=${token}`);
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = () => {
      queryClient.invalidateQueries({ queryKey: ["shipments"] });
      queryClient.invalidateQueries({ queryKey: ["shipment-eta"] });
    };
    return () => {
      ws.close();
      setWsConnected(false);
    };
  }, [selected?.tracking_number, queryClient]);

  useEffect(() => {
    const container = mapContainerRef.current;
    if (!container || !selected) return;

    try {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
      const curLat = selected.current_lat ?? selected.origin_lat;
      const curLng = selected.current_lng ?? selected.origin_lng;
      const map = L.map(container).setView([curLat, curLng], 8);
      mapInstanceRef.current = map;

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      L.circleMarker([selected.origin_lat, selected.origin_lng], {
        radius: 7,
        color: "#0f172a",
        fillColor: "#94a3b8",
        fillOpacity: 0.9,
      })
        .bindPopup(`Origin: ${selected.origin_name}`)
        .addTo(map);

      L.circleMarker([curLat, curLng], {
        radius: 8,
        color: "#4338ca",
        fillColor: "#6366f1",
        fillOpacity: 1,
      })
        .bindPopup(`Live Position (${selected.tracking_number})`)
        .addTo(map);

      L.circleMarker([selected.destination_lat, selected.destination_lng], {
        radius: 7,
        color: "#065f46",
        fillColor: "#10b981",
        fillOpacity: 0.9,
      })
        .bindPopup(`Destination: ${selected.destination_name}`)
        .addTo(map);

      L.polyline(
        [
          [selected.origin_lat, selected.origin_lng],
          [curLat, curLng],
          [selected.destination_lat, selected.destination_lng],
        ],
        { color: "#4f46e5", weight: 3 },
      ).addTo(map);
    } catch {
      // JSDOM headless fallback
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, [selected]);

  const handleRecordEvent = (e: FormEvent) => {
    e.preventDefault();
    if (!checkpointLoc.trim()) return;
    eventMutation.mutate();
  };

  if (shipmentsQuery.isLoading) {
    return <LoadingState message="Loading live shipment telemetry and ETA predictions..." />;
  }
  if (shipmentsQuery.isError) {
    return <ErrorAlert message="Failed to load live shipment tracking feed." />;
  }

  const inTransitCount = rows.filter(
    (s) => s.status === "IN_TRANSIT" || s.status === "OUT_FOR_DELIVERY",
  ).length;
  const delayedCount = rows.filter((s) => s.status === "DELAYED").length;
  const deliveredCount = rows.filter((s) => s.status === "DELIVERED").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Real-Time Shipment Tracking
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Live GPS checkpoint streaming, Leaflet corridor map, and AI arrival delay risk prediction
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              wsConnected
                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {wsConnected ? "WebSocket Live" : "HTTP Sync"}
          </span>
          <input
            type="search"
            placeholder="Search tracking #..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Tracked Shipments" value={rows.length} icon={PackageCheck} />
        <KpiCard label="In Transit" value={inTransitCount} icon={MapPin} tone="indigo" />
        <KpiCard label="Delayed Alerts" value={delayedCount} icon={AlertTriangle} tone="rose" />
        <KpiCard label="Delivered" value={deliveredCount} icon={CheckCircle2} tone="emerald" />
      </div>

      {rows.length === 0 ? (
        <EmptyState
          title="No active shipments found"
          description="Create or dispatch a shipment to monitor live corridor telemetry and ETA predictions."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Shipments</h2>
            <div className="space-y-2">
              {rows.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelectedId(s.id)}
                  className={`w-full rounded-lg border p-3 text-left text-sm transition ${
                    selected?.id === s.id
                      ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40"
                      : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/40"
                  }`}
                >
                  <div className="flex items-center justify-between font-semibold">
                    <span>{s.tracking_number}</span>
                    <span className="text-xs text-indigo-600 dark:text-indigo-400">{s.status}</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {s.origin_name} -&gt; {s.destination_name}
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    Remaining: {s.remaining_distance_km} / {s.total_distance_km} km
                  </div>
                </button>
              ))}
            </div>
          </div>

          {selected && (
            <div className="space-y-4 lg:col-span-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold">
                    Corridor Map — {selected.tracking_number}
                  </h2>
                  {etaQuery.data && (
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        etaQuery.data.delay_risk_tier === "DELAYED"
                          ? "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200"
                          : etaQuery.data.delay_risk_tier === "AT_RISK"
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                            : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                      }`}
                    >
                      <Clock className="h-3.5 w-3.5" />
                      {etaQuery.data.delay_risk_tier} ({etaQuery.data.estimated_remaining_minutes} min left)
                    </span>
                  )}
                </div>
                <div
                  ref={mapContainerRef}
                  className="h-64 w-full rounded-lg border border-slate-200 dark:border-slate-700"
                />
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-3 text-sm font-semibold">Log Checkpoint & Update Status</h3>
                <form onSubmit={handleRecordEvent} className="grid gap-2 sm:grid-cols-3">
                  <input
                    placeholder="Checkpoint location..."
                    value={checkpointLoc}
                    onChange={(e) => setCheckpointLoc(e.target.value)}
                    className="rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
                  />
                  <select
                    value={checkpointStatus}
                    onChange={(e) => setCheckpointStatus(e.target.value)}
                    className="rounded-lg border border-slate-300 bg-transparent px-3 py-1.5 text-sm dark:border-slate-700"
                  >
                    <option value="IN_TRANSIT">In Transit</option>
                    <option value="OUT_FOR_DELIVERY">Out for Delivery</option>
                    <option value="DELAYED">Delayed</option>
                    <option value="DELIVERED">Delivered</option>
                  </select>
                  <button
                    type="submit"
                    disabled={eventMutation.isPending}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
                  >
                    Record Checkpoint
                  </button>
                </form>

                {selected.events.length > 0 && (
                  <ul className="mt-4 space-y-2 border-t border-slate-200 pt-3 text-xs dark:border-slate-800">
                    {selected.events.map((evt) => (
                      <li key={evt.id} className="flex justify-between text-slate-600 dark:text-slate-300">
                        <span>
                          <strong>{evt.event_type}</strong> @ {evt.location_name} ({evt.status_after})
                        </span>
                        <span className="text-slate-400">{new Date(evt.occurred_at).toLocaleString()}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
