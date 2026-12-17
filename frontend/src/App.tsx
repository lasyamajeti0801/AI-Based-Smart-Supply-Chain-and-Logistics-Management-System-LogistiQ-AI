import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { AppShell } from "./layouts/AppShell";
import { AnalystDashboardPage } from "./pages/dashboards/AnalystDashboardPage";
import { CustomerDashboardPage } from "./pages/dashboards/CustomerDashboardPage";
import { DeliveryAgentDashboardPage } from "./pages/dashboards/DeliveryAgentDashboardPage";
import { InventoryDashboardPage } from "./pages/dashboards/InventoryDashboardPage";
import { OrgAdminDashboardPage } from "./pages/dashboards/OrgAdminDashboardPage";
import { SuperAdminDashboardPage } from "./pages/dashboards/SuperAdminDashboardPage";
import { SupplierDashboardPage } from "./pages/dashboards/SupplierDashboardPage";
import { WarehouseDashboardPage } from "./pages/dashboards/WarehouseDashboardPage";
import { ForecastingPage } from "./pages/ForecastingPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProductsPage } from "./pages/ProductsPage";
import { PurchaseOrdersPage } from "./pages/PurchaseOrdersPage";
import { StockOptimizationPage } from "./pages/StockOptimizationPage";
import { DeliveriesPage } from "./pages/DeliveriesPage";
import { RouteOptimizationPage } from "./pages/RouteOptimizationPage";
import { FleetPage } from "./pages/FleetPage";
import { SupplierRiskPage } from "./pages/SupplierRiskPage";
import { ShipmentTrackingPage } from "./pages/ShipmentTrackingPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { LogisticsAnalyticsPage } from "./pages/LogisticsAnalyticsPage";
import { ExecutiveAnalyticsPage } from "./pages/ExecutiveAnalyticsPage";
import { SuppliersPage } from "./pages/SuppliersPage";
import { WarehousesPage } from "./pages/WarehousesPage";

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
          <Route path="/dashboard/supplier" element={<SupplierDashboardPage />} />
          <Route path="/dashboard/customer" element={<CustomerDashboardPage />} />
          <Route path="/dashboard/delivery" element={<DeliveryAgentDashboardPage />} />
          <Route path="/dashboard/analyst" element={<AnalystDashboardPage />} />
          <Route path="/suppliers" element={<SuppliersPage />} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/inventory" element={<InventoryPage />} />
          <Route path="/warehouses" element={<WarehousesPage />} />
          <Route path="/purchase-orders" element={<PurchaseOrdersPage />} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/forecasting" element={<ForecastingPage />} />
          <Route path="/stock-optimization" element={<StockOptimizationPage />} />
          <Route path="/deliveries" element={<DeliveriesPage />} />
          <Route path="/route-optimization" element={<RouteOptimizationPage />} />
          <Route path="/fleet" element={<FleetPage />} />
          <Route path="/supplier-risk" element={<SupplierRiskPage />} />
          <Route path="/shipments" element={<ShipmentTrackingPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/analytics/logistics" element={<LogisticsAnalyticsPage />} />
          <Route path="/analytics/executive" element={<ExecutiveAnalyticsPage />} />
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
