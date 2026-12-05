import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";

type ProtectedRouteProps = {
  staffOnly?: boolean;
};

/**
 * Keeps account-specific and staff-only pages out of the client route tree
 * until the currently stored session has been validated by /auth/me.
 */
export function ProtectedRoute({ staffOnly = false }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, isStaff } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <div className="min-h-48 grid place-items-center text-sm text-slate-500">Checking your session…</div>;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (staffOnly && !isStaff) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
