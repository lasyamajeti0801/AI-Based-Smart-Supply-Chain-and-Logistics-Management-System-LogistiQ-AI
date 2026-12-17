import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { AppShell } from "./layouts/AppShell";
import { InventoryDashboardPage } from "./pages/dashboards/InventoryDashboardPage";
import { OrgAdminDashboardPage } from "./pages/dashboards/OrgAdminDashboardPage";
import { SuperAdminDashboardPage } from "./pages/dashboards/SuperAdminDashboardPage";
import { WarehouseDashboardPage } from "./pages/dashboards/WarehouseDashboardPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";

const queryClient = new QueryClient();

export function AppRoutes() {
  return (
    <AuthProvider>
      <AppShell>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard/super-admin" element={<SuperAdminDashboardPage />} />
          <Route path="/dashboard/org-admin" element={<OrgAdminDashboardPage />} />
          <Route path="/dashboard/warehouse" element={<WarehouseDashboardPage />} />
          <Route path="/dashboard/inventory" element={<InventoryDashboardPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AppShell>
    </AuthProvider>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
