import type { ReactNode } from "react";

import { RequirePermission } from "@/lib/auth/guards";

export default function UploadLayout({ children }: { children: ReactNode }) {
  return <RequirePermission permission="document_upload">{children}</RequirePermission>;
}
