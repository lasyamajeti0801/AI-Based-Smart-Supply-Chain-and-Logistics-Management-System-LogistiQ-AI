import type { UserRole } from "../types/auth";

export const ROLE_DEFAULT_ROUTE: Record<UserRole, string> = {
  SUPER_ADMIN: "/dashboard/super-admin",
  ORG_ADMIN: "/dashboard/org-admin",
  WAREHOUSE_MANAGER: "/dashboard/warehouse",
  INVENTORY_MANAGER: "/dashboard/inventory",
  SUPPLIER: "/dashboard/supplier",
  DELIVERY_AGENT: "/dashboard/delivery",
  CUSTOMER: "/dashboard/customer",
  ANALYST: "/dashboard/analyst",
};

export interface NavItem {
  to: string;
  label: string;
  roles: UserRole[] | "ALL";
}

export const ROLE_NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Control Tower", roles: "ALL" },
  { to: "/dashboard/super-admin", label: "Platform Admin", roles: ["SUPER_ADMIN"] },
  { to: "/dashboard/org-admin", label: "Organization", roles: ["SUPER_ADMIN", "ORG_ADMIN"] },
  {
    to: "/dashboard/warehouse",
    label: "Warehouses",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER"],
  },
  {
    to: "/dashboard/inventory",
    label: "Inventory",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "WAREHOUSE_MANAGER"],
  },
  { to: "/dashboard/supplier", label: "Supplier Portal", roles: ["SUPER_ADMIN", "ORG_ADMIN", "SUPPLIER"] },
  {
    to: "/suppliers",
    label: "Suppliers",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "SUPPLIER", "ANALYST"],
  },
  {
    to: "/products",
    label: "Products",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "WAREHOUSE_MANAGER", "ANALYST"],
  },
  {
    to: "/inventory",
    label: "Stock Control",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "WAREHOUSE_MANAGER", "ANALYST"],
  },
  {
    to: "/warehouses",
    label: "Facilities",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER", "INVENTORY_MANAGER", "ANALYST"],
  },
  {
    to: "/purchase-orders",
    label: "Procurement",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "SUPPLIER", "ANALYST"],
  },
  {
    to: "/orders",
    label: "Orders",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER", "CUSTOMER", "ANALYST"],
  },
  {
    to: "/forecasting",
    label: "AI Forecasting",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "ANALYST"],
  },
  {
    to: "/stock-optimization",
    label: "Stock Optimization",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "ANALYST"],
  },
  {
    to: "/dashboard/delivery",
    label: "Deliveries",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "DELIVERY_AGENT"],
  },
  {
    to: "/deliveries",
    label: "Dispatch & POD",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER", "DELIVERY_AGENT", "ANALYST"],
  },
  {
    to: "/route-optimization",
    label: "Route Optimization",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER", "DELIVERY_AGENT", "ANALYST"],
  },
  {
    to: "/fleet",
    label: "Fleet & Maintenance",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "DELIVERY_AGENT", "ANALYST"],
  },
  {
    to: "/supplier-risk",
    label: "Supplier Risk AI",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "INVENTORY_MANAGER", "ANALYST"],
  },
  {
    to: "/shipments",
    label: "Shipment Tracking",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "WAREHOUSE_MANAGER", "DELIVERY_AGENT", "CUSTOMER", "ANALYST"],
  },
  {
    to: "/notifications",
    label: "Notifications",
    roles: "ALL",
  },
  {
    to: "/analytics/logistics",
    label: "Logistics Analytics",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "ANALYST"],
  },
  {
    to: "/analytics/executive",
    label: "Executive AI",
    roles: ["SUPER_ADMIN", "ORG_ADMIN", "ANALYST"],
  },
  { to: "/dashboard/customer", label: "My Orders", roles: ["SUPER_ADMIN", "ORG_ADMIN", "CUSTOMER"] },
  { to: "/dashboard/analyst", label: "Analytics", roles: ["SUPER_ADMIN", "ORG_ADMIN", "ANALYST"] },
];
