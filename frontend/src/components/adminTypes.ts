export type Option = { id: string; name: string; user_count: number };

export type AdminUser = {
  id: string;
  email: string;
  full_name: string;
  system_role: "admin" | "user";
  auth_provider: string;
  department: { id: string; name: string } | null;
  role: { id: string; name: string } | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
};
