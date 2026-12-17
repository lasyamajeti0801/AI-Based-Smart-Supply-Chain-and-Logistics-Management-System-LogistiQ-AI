import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, ShieldCheck, UserPlus, Users } from "lucide-react";
import { apiClient } from "../../services/api";

interface OrgAdminData {
  organization: {
    id: string;
    name: string;
    code: string;
    industry: string;
    currency: string;
    timezone: string;
  } | null;
  kpis: {
    total_members: number;
    active_members: number;
    verified_members: number;
  };
  members: Array<{
    id: string;
    email: string;
    full_name: string;
    role: string;
    is_active: boolean;
  }>;
}

export function OrgAdminDashboardPage() {
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("INVENTORY_MANAGER");
  const [password, setPassword] = useState("");

  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard", "org-admin"],
    queryFn: async () => {
      const res = await apiClient.get<OrgAdminData>("/dashboards/org-admin/");
      return res.data;
    },
    retry: false,
  });

  const createMember = useMutation({
    mutationFn: async () => {
      await apiClient.post("/auth/users/", {
        email,
        full_name: fullName,
        role,
        password,
      });
    },
    onSuccess: () => {
      setEmail("");
      setFullName("");
      setPassword("");
      queryClient.invalidateQueries({ queryKey: ["dashboard", "org-admin"] });
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    createMember.mutate();
  };

  if (isLoading) {
    return <div className="p-6 text-sm text-slate-500">Loading organization dashboard...</div>;
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
        Sign in as an Organization Admin to manage team members and workspace settings.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Organization Admin Dashboard</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {data.organization
              ? `${data.organization.name} (${data.organization.code}) · ${data.organization.currency} · ${data.organization.timezone}`
              : "No organization assigned"}
          </p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Total Members</span>
            <Users className="h-5 w-5 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.total_members}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Active Accounts</span>
            <ShieldCheck className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold">{data.kpis.active_members}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 uppercase">Organization</span>
            <Building2 className="h-5 w-5 text-indigo-600" />
          </div>
          <p className="mt-2 text-lg font-semibold">{data.organization?.industry ?? "N/A"}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleCreate}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <UserPlus className="h-4 w-4 text-indigo-600" /> Invite Team Member
          </h2>
          <input
            type="text"
            required
            placeholder="Full Name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="email"
            required
            placeholder="Work Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="WAREHOUSE_MANAGER">Warehouse Manager</option>
            <option value="INVENTORY_MANAGER">Inventory Manager</option>
            <option value="SUPPLIER">Supplier</option>
            <option value="DELIVERY_AGENT">Delivery Agent</option>
            <option value="ANALYST">Supply Chain Analyst</option>
            <option value="CUSTOMER">Customer</option>
          </select>
          <input
            type="password"
            required
            minLength={8}
            placeholder="Temporary Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            type="submit"
            disabled={createMember.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createMember.isPending ? "Creating..." : "Add Member"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Organization Members</h2>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {data.members.map((m) => (
                  <tr key={m.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-4 font-medium">{m.full_name}</td>
                    <td className="py-2 pr-4 text-slate-500">{m.email}</td>
                    <td className="py-2 pr-4">{m.role}</td>
                    <td className="py-2">{m.is_active ? "Active" : "Disabled"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
