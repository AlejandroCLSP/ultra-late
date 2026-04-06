/**
 * components/shared/RouteGuard.tsx — RBAC-based route protection component.
 *
 * Wraps protected routes to:
 * - Redirect unauthenticated users to /login
 * - Show 403 for users without sufficient role
 * - Render children for authorised users
 */

import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuthStore } from "../../store/authStore";
import type { UserRole } from "../../types/enums";

interface RouteGuardProps {
  /** Allowed roles. If empty, any authenticated user is allowed. */
  allowedRoles?: UserRole[];
  children: React.ReactNode;
  redirectTo?: string;
}

export function RouteGuard({
  allowedRoles = [],
  children,
  redirectTo = "/login",
}: RouteGuardProps) {
  const { isAuthenticated, user, isLoading } = useAuthStore();
  const location = useLocation();

  // Wait for checkSession to finish before deciding
  if (isLoading || (isAuthenticated && !user)) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-gray-400 text-sm">Loading...</div>
      </div>
    );
  }

  // Not authenticated — redirect to login with required roles info
  if (!isAuthenticated || !user) {
    return (
      <Navigate
        to={redirectTo}
        state={{ from: location, requiredRoles: allowedRoles }}
        replace
      />
    );
  }

  // Role check — Administrator always passes
  if (allowedRoles.length > 0) {
    const hasRole =
      user.role === "Administrator" ||
      allowedRoles.includes(user.role as UserRole);

    if (!hasRole) {
      return (
        <div className="flex items-center justify-center min-h-screen">
          <div className="text-center max-w-md p-8">
            <div className="text-6xl mb-4">403</div>
            <h1 className="text-2xl font-bold text-gray-900 mb-2">Access Denied</h1>
            <p className="text-gray-600">
              Your account role ({user.role}) does not have permission to access this page.
            </p>
          </div>
        </div>
      );
    }
  }

  return <>{children}</>;
}
