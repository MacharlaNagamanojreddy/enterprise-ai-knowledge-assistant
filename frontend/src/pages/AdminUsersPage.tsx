import { GlassSelect } from "@/components/ui/GlassSelect";
import { useMemo, useState } from "react";
import { Check, Minus, Search, ShieldCheck, UserCheck, UserX } from "lucide-react";
import { adminApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { AdminUser, Permission, Role } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/lib/useAsync";
import { cn, formatDate, initials, plural } from "@/lib/format";
import { ROLE_META, ROLE_ORDER } from "@/lib/permissions";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { RoleBadge } from "@/components/ui/RoleBadge";
import { ConfirmDialog } from "@/components/ui/Modal";
import { ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";

const PERMISSION_LABELS: Record<Permission, string> = {
  view_content: "Browse knowledge bases & documents",
  chat: "Ask questions (private chats)",
  upload_documents: "Upload documents, manage own uploads",
  manage_all_documents: "Manage anyone's documents",
  manage_knowledge_bases: "Create, rename, delete knowledge bases",
  view_insights: "View usage insights & knowledge gaps",
  manage_users: "Manage users and roles",
};

type Pending =
  | { kind: "role"; user: AdminUser; role: Role }
  | { kind: "deactivate"; user: AdminUser };

function Avatar({ name }: { name: string }) {
  return <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#334155] to-[#0f172a] text-xs font-semibold text-white">{initials(name)}</div>;
}

export function AdminUsersPage() {
  const toast = useToast();
  const { user: me } = useAuth();
  const users = useAsync(adminApi.users);
  const roles = useAsync(adminApi.roles);
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<Role | "">("");
  const [busyId, setBusyId] = useState<string>();
  const [pending, setPending] = useState<Pending>();

  const shown = useMemo(() => (users.data ?? []).filter((u) =>
    (!roleFilter || u.role === roleFilter) &&
    (u.full_name + u.email).toLowerCase().includes(query.toLowerCase())), [users.data, query, roleFilter]);

  const apply = async (u: AdminUser, body: { role?: Role; is_active?: boolean }, message: string) => {
    setBusyId(u.id);
    try {
      const updated = await adminApi.update(u.id, body);
      users.setData((list) => list?.map((x) => (x.id === u.id ? updated : x)));
      roles.reload(true);
      toast.success(message);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusyId(undefined);
      setPending(undefined);
    }
  };

  const confirmPending = () => {
    if (!pending) return;
    if (pending.kind === "role") {
      void apply(pending.user, { role: pending.role }, `${pending.user.full_name} is now ${ROLE_META[pending.role].label}`);
    } else {
      void apply(pending.user, { is_active: false }, `${pending.user.full_name} deactivated`);
    }
  };

  const RoleControl = ({ u }: { u: AdminUser }) =>
    u.id === me?.id ? <RoleBadge role={u.role} /> : (
      <GlassSelect value={u.role} disabled={busyId === u.id || !u.is_active} label={`Role for ${u.full_name}`} className="w-36"
        onChange={(v) => setPending({ kind: "role", user: u, role: v as Role })}
        options={ROLE_ORDER.slice().reverse().map((r) => ({ value: r, label: ROLE_META[r].label }))} />
    );

  const StatusAction = ({ u }: { u: AdminUser }) => u.id === me?.id ? null : u.is_active ? (
    <button onClick={() => setPending({ kind: "deactivate", user: u })} disabled={busyId === u.id}
      className="inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-md px-2 text-xs font-medium text-slate-600 hover:bg-red-50 hover:text-red-600">
      <UserX size={14} /> Deactivate
    </button>
  ) : (
    <button onClick={() => apply(u, { is_active: true }, `${u.full_name} reactivated`)} disabled={busyId === u.id}
      className="inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-md px-2 text-xs font-medium text-emerald-700 hover:bg-emerald-50">
      <UserCheck size={14} /> Reactivate
    </button>
  );

  const activeCount = (users.data ?? []).filter((u) => u.is_active).length;
  const pendingAdmin = pending?.kind === "role" && pending.role === "admin";

  return (
    <PageContainer wide>
      <PageHeader title="Users & roles"
        description="Everyone in the workspace shares knowledge bases. Roles decide what each person can change." />

      <div className="mb-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {(roles.data ?? ROLE_ORDER.slice().reverse().map((r) => ({ role: r, user_count: undefined as number | null | undefined }))).map((r) => (
          <button key={r.role} onClick={() => setRoleFilter((f) => (f === r.role ? "" : r.role))} aria-pressed={roleFilter === r.role}
            className={cn("flex h-full flex-col glass rounded-2xl border p-4 text-left transition-all hover:shadow-md",
              roleFilter === r.role ? "border-brand-400 ring-2 ring-brand-100" : "border-slate-200")}>
            <div className="flex w-full items-center justify-between">
              <RoleBadge role={r.role} />
              {r.user_count === undefined ? <Skeleton className="h-6 w-6" />
                : <span className="text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{r.user_count ?? "—"}</span>}
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">{ROLE_META[r.role].summary}</p>
          </button>
        ))}
      </div>

      {users.error && <div className="mb-4"><ErrorState message={users.error} onRetry={() => users.reload()} /></div>}

      {!users.error && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
            <p className="text-sm text-slate-600">
              <span className="font-semibold text-slate-900">{activeCount}</span> active of {users.data?.length ?? "—"} users
              {roleFilter && <> · <span className="font-medium text-slate-700">{ROLE_META[roleFilter].label}s</span>
                <button className="ml-1 text-brand-600 hover:underline" onClick={() => setRoleFilter("")}>clear</button></>}
            </p>
            <div className="relative w-full sm:w-64">
              <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search people" aria-label="Search users"
                className="h-9 w-full rounded-lg border-0 glass-input pl-9 pr-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
            </div>
          </div>

          {users.loading ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}</div> : (
            <>
              {/* Phones: one card per person */}
              <ul className="divide-y divide-slate-100 md:hidden">
                {shown.map((u) => (
                  <li key={u.id} className={cn("px-4 py-3", !u.is_active && "opacity-60")}>
                    <div className="flex items-center gap-3">
                      <Avatar name={u.full_name} />
                      <div className="min-w-0 flex-1">
                        <p className="break-words text-sm font-medium text-slate-900">{u.full_name}{u.id === me?.id && <span className="ml-1.5 text-xs font-normal text-slate-500">(you)</span>}</p>
                        <p className="break-all text-xs text-slate-500">{u.email}</p>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <RoleControl u={u} />
                      {u.is_active ? <Badge tone="green">Active</Badge> : <Badge tone="slate">Deactivated</Badge>}
                      <span className="text-xs text-slate-500">{plural(u.documents_uploaded, "upload")} · {plural(u.conversations, "chat")}</span>
                      <span className="ml-auto"><StatusAction u={u} /></span>
                    </div>
                  </li>
                ))}
              </ul>

              {/* Tablet and up: table */}
              <div className="relative hidden overflow-x-auto md:block">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-medium uppercase tracking-wide text-slate-500">
                      <th className="px-5 py-3 font-medium">Person</th>
                      <th className="px-3 py-3 font-medium">Role</th>
                      <th className="px-3 py-3 font-medium">Status</th>
                      <th className="hidden px-3 py-3 text-right font-medium xl:table-cell">Uploads</th>
                      <th className="hidden px-3 py-3 text-right font-medium xl:table-cell">Chats</th>
                      <th className="hidden px-3 py-3 font-medium lg:table-cell">Joined</th>
                      <th className="px-4 py-3"><span className="sr-only">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {shown.map((u) => (
                      <tr key={u.id} className={cn("group transition-colors hover:bg-slate-50/70", !u.is_active && "opacity-60")}>
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-3">
                            <Avatar name={u.full_name} />
                            <div className="min-w-0">
                              <p className="max-w-[16rem] truncate font-medium text-slate-900">{u.full_name}{u.id === me?.id && <span className="ml-2 text-xs font-normal text-slate-500">(you)</span>}</p>
                              <p className="max-w-[16rem] truncate text-xs text-slate-500">{u.email}</p>
                            </div>
                          </div>
                        </td>
                        <td className="px-3 py-3"><RoleControl u={u} /></td>
                        <td className="px-3 py-3">{u.is_active ? <Badge tone="green">Active</Badge> : <Badge tone="slate">Deactivated</Badge>}</td>
                        <td className="hidden px-3 py-3 text-right tabular-nums text-slate-600 xl:table-cell">{u.documents_uploaded}</td>
                        <td className="hidden px-3 py-3 text-right tabular-nums text-slate-600 xl:table-cell">{u.conversations}</td>
                        <td className="hidden whitespace-nowrap px-3 py-3 text-slate-500 lg:table-cell">{formatDate(u.created_at)}</td>
                        <td className="px-4 py-3 text-right"><StatusAction u={u} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {shown.length === 0 && <p className="py-10 text-center text-sm text-slate-500">No users match these filters.</p>}
            </>
          )}
        </Card>
      )}

      <Card className="mt-6">
        <CardHeader title="Permission matrix" description="Roles are cumulative: each level includes everything below it. New sign-ups start as Viewer." />
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-500 sm:px-5">Capability</th>
                {ROLE_ORDER.map((r) => <th key={r} className="px-2 py-3 text-center"><RoleBadge role={r} /></th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(Object.keys(PERMISSION_LABELS) as Permission[]).map((p) => (
                <tr key={p}>
                  <td className="px-4 py-2.5 text-slate-700 sm:px-5">{PERMISSION_LABELS[p]}</td>
                  {ROLE_ORDER.map((r) => {
                    const has = roles.data?.find((x) => x.role === r)?.permissions.includes(p);
                    return (
                      <td key={r} className="px-2 py-2.5 text-center">
                        {has === undefined ? <Skeleton className="mx-auto h-4 w-4" />
                          : has ? <Check size={16} className="mx-auto text-emerald-600" aria-label="Allowed" />
                          : <Minus size={16} className="mx-auto text-slate-300" aria-label="Not allowed" />}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="flex items-start gap-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-600">
          <ShieldCheck size={14} className="mt-px shrink-0 text-emerald-600" />
          Enforced on the server for every request. Admins can't change their own role, and the workspace always keeps an active admin.
        </p>
      </Card>

      <ConfirmDialog open={!!pending} loading={!!pending && busyId === pending.user.id}
        onClose={() => setPending(undefined)} onConfirm={confirmPending}
        tone={pending?.kind === "deactivate" || pendingAdmin ? "danger" : "primary"}
        confirmLabel={pending?.kind === "deactivate" ? "Deactivate" : pendingAdmin ? "Make admin" : "Change role"}
        title={pending?.kind === "deactivate" ? `Deactivate ${pending.user.full_name}?`
          : pending ? `Make ${pending.user.full_name} ${ROLE_META[pending.role].label}?` : ""}
        description={pending?.kind === "deactivate"
          ? "They will be signed out and can't sign in until reactivated. Their uploads and chats are kept."
          : pendingAdmin ? "Admins have full access, including managing every user's role. Only grant this to people you trust."
          : pending ? `${ROLE_META[pending.role].summary}. The change applies immediately.` : ""} />
    </PageContainer>
  );
}
