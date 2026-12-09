import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";
import type { Permission } from "@/api/types";
import { can } from "@/lib/permissions";
import { FullPageSpinner } from "@/components/ui/Spinner";

export function ProtectedRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullPageSpinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}

export function GuestRoute() {
  const { user, loading } = useAuth();
  if (loading) return <FullPageSpinner />;
  if (user) return <Navigate to="/" replace />;
  return <Outlet />;
}

/** Renders children only for users with the permission; otherwise back to the dashboard. */
export function RequirePermission({ permission }: { permission: Permission }) {
  const { user } = useAuth();
  if (!can(user, permission)) return <Navigate to="/" replace />;
  return <Outlet />;
}
