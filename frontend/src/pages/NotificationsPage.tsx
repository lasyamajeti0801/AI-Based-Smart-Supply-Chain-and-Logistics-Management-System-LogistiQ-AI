import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, Mail, Settings2, ShieldAlert } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface NotificationDto {
  id: string;
  title: string;
  message: string;
  category: string;
  severity: string;
  action_url: string;
  is_read: boolean;
  email_sent: boolean;
  created_at: string;
}

interface NotificationPreferenceDto {
  id: string;
  in_app_enabled: boolean;
  email_enabled: boolean;
  low_stock_alerts: boolean;
  shipment_delay_alerts: boolean;
  maintenance_alerts: boolean;
  supplier_risk_alerts: boolean;
}

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const [categoryFilter, setCategoryFilter] = useState("");

  const listQuery = useQuery({
    queryKey: ["notifications-list", categoryFilter],
    queryFn: async () => {
      const qs = categoryFilter ? `?category=${encodeURIComponent(categoryFilter)}` : "";
      const res = await apiClient.get<{ results: NotificationDto[] }>(`/notifications/${qs}`);
      return res.data.results;
    },
    retry: false,
  });

  const prefQuery = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: async () => {
      const res = await apiClient.get<NotificationPreferenceDto>("/notifications/preferences/");
      return res.data;
    },
    retry: false,
  });

  const markRead = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`/notifications/${id}/mark-read/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-unread-count"] });
    },
  });

  const markAllRead = useMutation({
    mutationFn: async () => {
      await apiClient.post("/notifications/mark-all-read/");
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-unread-count"] });
    },
  });

  const updatePref = useMutation({
    mutationFn: async (patch: Partial<NotificationPreferenceDto>) => {
      const res = await apiClient.put<NotificationPreferenceDto>("/notifications/preferences/", patch);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notification-preferences"] });
    },
  });

  if (listQuery.isLoading) {
    return <LoadingState message="Loading notification center and alert preferences..." />;
  }
  if (listQuery.isError) {
    return <ErrorAlert message="Failed to load notifications." />;
  }

  const rows = listQuery.data ?? [];
  const unreadCount = rows.filter((n) => !n.is_read).length;
  const criticalCount = rows.filter((n) => n.severity === "CRITICAL").length;
  const emailedCount = rows.filter((n) => n.email_sent).length;
  const prefs = prefQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            Notification Center & Alerts
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Monitor inventory, shipment delay, procurement, and fleet risk alerts across channels
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            aria-label="Filter Notification Category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Categories</option>
            <option value="LOW_STOCK">Low Stock</option>
            <option value="SHIPMENT_DELAY">Shipment Delay</option>
            <option value="PROCUREMENT">Procurement</option>
            <option value="MAINTENANCE">Maintenance</option>
            <option value="SUPPLIER_RISK">Supplier Risk</option>
          </select>
          <button
            type="button"
            onClick={() => markAllRead.mutate()}
            disabled={unreadCount === 0 || markAllRead.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <CheckCheck className="h-4 w-4" />
            Mark All Read
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Alerts" value={rows.length} icon={Bell} />
        <KpiCard label="Unread" value={unreadCount} icon={Bell} tone="amber" />
        <KpiCard label="Critical Severity" value={criticalCount} icon={ShieldAlert} tone="rose" />
        <KpiCard label="Email Dispatched" value={emailedCount} icon={Mail} tone="emerald" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {rows.length === 0 ? (
            <EmptyState
              title="Inbox is clear"
              description="No operational alerts match your current filter criteria."
            />
          ) : (
            rows.map((item) => (
              <div
                key={item.id}
                className={`rounded-xl border p-4 shadow-sm transition ${
                  item.is_read
                    ? "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
                    : "border-indigo-300 bg-indigo-50/40 dark:border-indigo-800 dark:bg-indigo-950/20"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900 dark:text-slate-100">
                        {item.title}
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        {item.category}
                      </span>
                      <span
                        className={`rounded px-2 py-0.5 text-xs font-medium ${
                          item.severity === "CRITICAL"
                            ? "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-200"
                            : item.severity === "WARNING"
                              ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                              : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200"
                        }`}
                      >
                        {item.severity}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{item.message}</p>
                    <p className="mt-1 text-xs text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                  {!item.is_read && (
                    <button
                      type="button"
                      onClick={() => markRead.mutate(item.id)}
                      className="rounded-lg border border-indigo-300 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-700 dark:text-indigo-300"
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold">
            <Settings2 className="h-4 w-4 text-indigo-500" />
            Alert Delivery Preferences
          </h2>
          {prefs ? (
            <div className="space-y-3 text-sm">
              {(
                [
                  ["in_app_enabled", "In-App Notification Center"],
                  ["email_enabled", "Email Digest & Critical Dispatch"],
                  ["low_stock_alerts", "Low-Stock & ROP Threshold Alerts"],
                  ["shipment_delay_alerts", "Shipment ETA Delay Alerts"],
                  ["maintenance_alerts", "Fleet Predictive Maintenance Alerts"],
                  ["supplier_risk_alerts", "Supplier Risk & Anomaly Alerts"],
                ] as const
              ).map(([field, label]) => (
                <label key={field} className="flex items-center justify-between gap-2">
                  <span className="text-slate-700 dark:text-slate-300">{label}</span>
                  <input
                    type="checkbox"
                    checked={Boolean(prefs[field])}
                    onChange={(e) => updatePref.mutate({ [field]: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                  />
                </label>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">Preferences available when signed in.</p>
          )}
        </div>
      </div>
    </div>
  );
}
