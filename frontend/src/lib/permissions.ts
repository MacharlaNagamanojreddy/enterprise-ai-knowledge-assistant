import type { DocumentItem, Permission, Role, User } from "@/api/types";

/** Mirrors backend app/core/permissions.py. The server always re-checks; this only
 *  decides what the UI offers. */
export const ROLE_ORDER: Role[] = ["viewer", "member", "manager", "admin"];

export const ROLE_META: Record<Role, { label: string; tone: string; dot: string; summary: string }> = {
  admin: { label: "Admin", tone: "bg-violet-50 text-violet-700 ring-violet-600/20", dot: "bg-violet-500", summary: "Full access, including users and roles" },
  manager: { label: "Manager", tone: "bg-brand-50 text-brand-700 ring-brand-600/20", dot: "bg-brand-500", summary: "Manages knowledge bases and all documents" },
  member: { label: "Member", tone: "bg-emerald-50 text-emerald-700 ring-emerald-600/20", dot: "bg-emerald-500", summary: "Uploads documents and manages own uploads" },
  viewer: { label: "Viewer", tone: "bg-slate-100 text-slate-600 ring-slate-500/20", dot: "bg-slate-400", summary: "Browses content and asks questions" },
};

export function can(user: User | null | undefined, permission: Permission): boolean {
  return !!user?.permissions.includes(permission);
}

export function canManageDocument(user: User | null | undefined, doc: DocumentItem): boolean {
  if (can(user, "manage_all_documents")) return true;
  return can(user, "upload_documents") && doc.uploaded_by_id === user?.id;
}
