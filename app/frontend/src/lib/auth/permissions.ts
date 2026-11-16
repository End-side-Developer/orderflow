export type UserRole = "citizen" | "advocate" | "judge" | "government";

export type Permission =
  | "self_read"
  | "self_write"
  | "proof_submit"
  | "advocate_directory_read"
  | "public_obligations_read"
  | "advocate_self_profile_write"
  | "case_read"
  | "inquiries_read"
  | "obligation_write"
  | "document_upload"
  | "audit_read"
  | "advocate_verify"
  | "department_manage"
  | "extraction_run"
  | "case_client_manage"
  | "user_manage";

const CITIZEN_PERMS = new Set<Permission>([
  "self_read",
  "self_write",
  "proof_submit",
  "advocate_directory_read",
  "public_obligations_read",
]);

// Working a case end to end. Advocates and judges share it.
const CASE_WORK_PERMS = new Set<Permission>([
  "case_read",
  "document_upload",
  "extraction_run",
  "obligation_write",
  "audit_read",
  "department_manage",
  "inquiries_read",
]);

const ADVOCATE_PERMS = new Set<Permission>([
  ...CITIZEN_PERMS,
  ...CASE_WORK_PERMS,
  "advocate_self_profile_write",
  "case_client_manage",
]);

const JUDGE_PERMS = new Set<Permission>([...CITIZEN_PERMS, ...CASE_WORK_PERMS, "advocate_verify"]);

const GOVERNMENT_PERMS = new Set<Permission>([...JUDGE_PERMS, "user_manage"]);

// Advocates awaiting judge approval: citizen access plus their own profile.
const PENDING_ADVOCATE_PERMS = new Set<Permission>([
  ...CITIZEN_PERMS,
  "advocate_self_profile_write",
]);

export const ROLE_PERMISSIONS: Record<UserRole, Set<Permission>> = {
  citizen: CITIZEN_PERMS,
  advocate: ADVOCATE_PERMS,
  judge: JUDGE_PERMS,
  government: GOVERNMENT_PERMS,
};

export function hasPermission(role: UserRole, permission: Permission): boolean {
  return ROLE_PERMISSIONS[role]?.has(permission) ?? false;
}

type PermissionSubject = {
  role: UserRole;
  status: string;
  permissions?: Permission[];
};

/**
 * Prefers the server-computed list from the session; falls back to the
 * role map for sessions persisted before the server started sending it.
 */
export function userHasPermission(
  user: PermissionSubject | null | undefined,
  permission: Permission,
): boolean {
  if (!user) return false;
  if (user.permissions) return user.permissions.includes(permission);
  if (user.role === "advocate" && user.status !== "active") {
    return PENDING_ADVOCATE_PERMS.has(permission);
  }
  return hasPermission(user.role, permission);
}

/** API error codes meaning "not allowed": hide the UI rather than show these. */
export function isPermissionError(code: string | undefined): boolean {
  return code === "permission_denied" || code === "advocate_not_verified" || code === "role_denied";
}

export function hasRole(userRole: UserRole, ...allowedRoles: UserRole[]): boolean {
  return allowedRoles.includes(userRole);
}

export const ROLE_LABELS: Record<UserRole, string> = {
  citizen: "Citizen",
  advocate: "Advocate",
  judge: "Judge",
  government: "Government",
};

export const ROLE_BADGE_VARIANT: Record<
  UserRole,
  "default" | "secondary" | "destructive" | "outline"
> = {
  citizen: "secondary",
  advocate: "outline",
  judge: "default",
  government: "destructive",
};
