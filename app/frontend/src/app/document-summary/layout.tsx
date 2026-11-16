import type { ReactNode } from "react";

import { RequirePermission } from "@/lib/auth/guards";

export default function DocumentSummaryLayout({ children }: { children: ReactNode }) {
  return <RequirePermission permission="case_read">{children}</RequirePermission>;
}
