import type { Role } from "@/api/types";
import { ROLE_META } from "@/lib/permissions";
import { cn } from "@/lib/format";

export function RoleBadge({ role, className }: { role: Role; className?: string }) {
  const m = ROLE_META[role];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", m.tone, className)}>
      <span className={cn("h-1.5 w-1.5 rounded-full", m.dot)} />
      {m.label}
    </span>
  );
}
