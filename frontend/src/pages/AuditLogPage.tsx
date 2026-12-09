import { GlassSelect } from "@/components/ui/GlassSelect";
import { useEffect, useState } from "react";
import { FileText, KeyRound, Library, Search, ShieldAlert, UserCog } from "lucide-react";
import { insightsApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { AuditEvent } from "@/api/types";
import { cn } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";

const LABELS: Record<string, string> = {
  "auth.login": "Signed in", "auth.login_failed": "Failed sign-in", "auth.login_throttled": "Sign-in throttled",
  "auth.register": "Registered", "kb.create": "Knowledge base created", "kb.update": "Knowledge base updated",
  "kb.delete": "Knowledge base deleted", "document.upload": "Document uploaded", "document.delete": "Document deleted",
  "document.reprocess": "Document reprocessed", "user.role_change": "Role changed", "user.deactivate": "User deactivated",
  "user.reactivate": "User reactivated",
};

function iconFor(action: string) {
  if (action === "auth.login_failed" || action === "auth.login_throttled") return { icon: <ShieldAlert size={15} />, tone: "bg-red-50 text-red-600 ring-red-100" };
  if (action.startsWith("auth.")) return { icon: <KeyRound size={15} />, tone: "bg-slate-100 text-slate-600 ring-slate-200" };
  if (action.startsWith("kb.")) return { icon: <Library size={15} />, tone: "bg-violet-50 text-violet-600 ring-violet-100" };
  if (action.startsWith("document.")) return { icon: <FileText size={15} />, tone: "bg-brand-50 text-brand-600 ring-brand-100" };
  return { icon: <UserCog size={15} />, tone: "bg-amber-50 text-amber-600 ring-amber-100" };
}

export function AuditLogPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [actions, setActions] = useState<string[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [debounced, setDebounced] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();

  useEffect(() => { const t = setTimeout(() => setDebounced(actor.trim()), 300); return () => clearTimeout(t); }, [actor]);

  const load = async (before?: string) => {
    setLoading(true); setError(undefined);
    try {
      const page = await insightsApi.audit({ action: action || undefined, actor: debounced || undefined, before, limit: 50 });
      setEvents((e) => (before ? [...e, ...page.events] : page.events));
      setActions(page.actions);
      setNext(page.next_before);
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { void load(); }, [action, debounced]);

  return (
    <PageContainer wide>
      <PageHeader title="Audit log" description="Every sign-in, content change and permission change in the workspace, newest first." />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
          <GlassSelect value={action} onChange={setAction} label="Filter by action" className="w-44"
            options={[{ value: "", label: "All actions" }, ...actions.map((a) => ({ value: a, label: LABELS[a] ?? a }))]} />
          <div className="relative w-full sm:w-64">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
            <input value={actor} onChange={(e) => setActor(e.target.value)} placeholder="Filter by person (email)" aria-label="Filter by person"
              className="h-9 w-full rounded-lg border-0 bg-white pl-9 pr-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
          </div>
        </div>
        {error ? <div className="p-5"><ErrorState message={error} onRetry={() => load()} /></div>
          : loading && events.length === 0 ? <div className="space-y-3 p-5">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-12" />)}</div>
          : events.length === 0 ? <EmptyState icon={<ShieldAlert size={22} />} title="No matching events" description="Try a different action or person." />
          : (
            <ol className="divide-y divide-slate-100">
              {events.map((e) => {
                const { icon, tone } = iconFor(e.action);
                return (
                  <li key={e.id} className="flex items-start gap-3 px-4 py-3 sm:px-5">
                    <span className={cn("mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1", tone)}>{icon}</span>
                    <div className="min-w-0 flex-1">
                      <p className="break-words text-sm text-slate-900">{e.summary}</p>
                      <p className="mt-0.5 text-xs text-slate-500">
                        <span className="font-medium text-slate-600">{LABELS[e.action] ?? e.action}</span>
                        {e.actor_email && <> · {e.actor_email}</>}
                        {typeof e.details.ip === "string" && <> · IP {e.details.ip}</>}
                      </p>
                    </div>
                    <time dateTime={e.created_at} className="shrink-0 text-right text-xs text-slate-500" title={new Date(e.created_at).toLocaleString()}>
                      {new Date(e.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                      <br />{new Date(e.created_at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}
                    </time>
                  </li>
                );
              })}
            </ol>
          )}
        {next && !error && (
          <div className="border-t border-slate-100 p-3 text-center">
            <Button variant="secondary" size="sm" loading={loading} onClick={() => load(next)}>Load older events</Button>
          </div>
        )}
      </Card>
    </PageContainer>
  );
}
