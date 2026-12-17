export type UserRole =
  | "SUPER_ADMIN"
  | "ORG_ADMIN"
  | "WAREHOUSE_MANAGER"
  | "SUPPLIER"
  | "INVENTORY_MANAGER"
  | "DELIVERY_AGENT"
  | "CUSTOMER"
  | "ANALYST";

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  code: string;
  industry: string;
  timezone: string;
  currency: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  organization: OrganizationSummary | null;
  is_verified: boolean;
  created_at: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}
