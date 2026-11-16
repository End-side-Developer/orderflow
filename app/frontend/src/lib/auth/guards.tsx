"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { type Permission, type UserRole, userHasPermission } from "./permissions";
import { useAuthStore } from "./store";

interface RequireRoleProps {
  roles: UserRole[];
  fallback?: ReactNode;
  children: ReactNode;
}

export function RequireRole({ roles, fallback = null, children }: RequireRoleProps) {
  const user = useAuthStore((s) => s.user);
  if (!user || !roles.includes(user.role)) {
    return <>{fallback}</>;
  }
  return <>{children}</>;
}

/**
 * Page-level guard: a signed-in user without the permission is sent to
 * their dashboard instead of seeing a page full of permission errors.
 * Anonymous visitors pass through (demo mode / login redirect handle them).
 */
export function RequirePermission({
  permission,
  children,
}: {
  permission: Permission;
  children: ReactNode;
}) {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const allowed = !user || userHasPermission(user, permission);

  useEffect(() => {
    if (!allowed) router.replace("/dashboard");
  }, [allowed, router]);

  if (!allowed) return null;
  return <>{children}</>;
}
