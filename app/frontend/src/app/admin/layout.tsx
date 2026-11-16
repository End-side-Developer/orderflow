import type { ReactNode } from "react";

import { RequirePermission } from "@/lib/auth/guards";

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <RequirePermission permission="advocate_verify">{children}</RequirePermission>;
}
