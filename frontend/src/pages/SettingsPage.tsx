import { CheckCircle2, Cpu, Database, LogOut, Server, ShieldCheck, XCircle } from "lucide-react";
import { dashboardApi } from "@/api/endpoints";
import { getReadiness } from "@/api/health";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/lib/useAsync";
import { formatDate, initials } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { RoleBadge } from "@/components/ui/RoleBadge";
import { ROLE_META } from "@/lib/permissions";
import { useTheme } from "@/lib/theme";
import { Monitor, Moon, Sun } from "lucide-react";
import { Skeleton } from "@/components/ui/Spinner";
import { ErrorState } from "@/components/ui/EmptyState";

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3 text-sm">
      <dt className="shrink-0 whitespace-nowrap text-slate-500">{label}</dt>
      <dd className="min-w-0 break-all text-right font-medium text-slate-900 sm:break-words">{value}</dd>
    </div>
  );
}

function Health({ ok, label }: { ok?: boolean; label: string }) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-3">
      <span className="whitespace-nowrap text-sm font-medium text-slate-700">{label}</span>
      {ok === undefined ? <Skeleton className="h-5 w-20" />
        : ok ? <Badge tone="green"><CheckCircle2 size={12} />Operational</Badge>
        : <Badge tone="red"><XCircle size={12} />Unavailable</Badge>}
    </div>
  );
}

export function SettingsPage() {
  const { user, logout } = useAuth();
  const info = useAsync(dashboardApi.system);
  const ready = useAsync(getReadiness);
  const s = info.data;

  return (
    <PageContainer>
      <PageHeader title="Settings" description="Your account and the assistant's current configuration." />
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-1 xl:content-start">
          <Card className="p-5">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-full bg-ink text-lg font-semibold text-white">{initials(user?.full_name ?? "")}</div>
              <div className="min-w-0">
                <p className="truncate text-base font-semibold text-slate-900">{user?.full_name}</p>
                <p className="truncate text-sm text-slate-500">{user?.email}</p>
              </div>
            </div>
            <dl className="mt-4 divide-y divide-slate-100 border-t border-slate-100">
              <Row label="Role" value={user ? <RoleBadge role={user.role} /> : "—"} />
              <Row label="Status" value={<Badge tone="green">Active</Badge>} />
              <Row label="Member since" value={user ? formatDate(user.created_at) : "—"} />
            </dl>
            {user && (
              <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-600 ring-1 ring-slate-200">
                <p className="font-medium text-slate-800">What your role can do</p>
                <p className="mt-1">{ROLE_META[user.role].summary}. Roles are assigned by an admin.</p>
              </div>
            )}
            <Button variant="secondary" className="mt-4 w-full" icon={<LogOut size={16} />} onClick={logout}>Sign out</Button>
          </Card>

          <Appearance />
          <Card>
            <CardHeader title="System status" />
            <div className="space-y-2 p-5">
              <Health label="API server" ok={ready.data ? true : ready.error ? false : undefined} />
              <Health label="Database" ok={ready.data ? ready.data.database === "ok" : ready.error ? false : undefined} />
              <Health label="AI provider" ok={s ? s.ai_configured : info.error ? false : undefined} />
            </div>
          </Card>
        </div>

        <div className="space-y-6 xl:col-span-2">
          {info.error && <ErrorState message={info.error} onRetry={() => info.reload()} />}
          <Card>
            <CardHeader title="AI configuration" description="Set on the server through environment variables. Keys are never shown." />
            <div className="grid gap-x-8 px-5 sm:grid-cols-2">
              <dl className="divide-y divide-slate-100">
                <p className="flex items-center gap-2 pt-4 text-xs font-semibold uppercase tracking-wider text-slate-500"><Cpu size={14} />Generation</p>
                <Row label="Provider" value={s ? `${s.llm_provider} · ${s.api_base_host}` : <Skeleton className="h-4 w-28" />} />
                <Row label="Model" value={s?.llm_model ?? <Skeleton className="h-4 w-24" />} />
                <Row label="Sources per answer" value={s ? `up to ${s.retrieval_top_k}` : <Skeleton className="h-4 w-12" />} />
                <Row label="Relevance threshold" value={s ? s.retrieval_min_score.toFixed(2) : <Skeleton className="h-4 w-10" />} />
              </dl>
              <dl className="divide-y divide-slate-100">
                <p className="flex items-center gap-2 pt-4 text-xs font-semibold uppercase tracking-wider text-slate-500"><Database size={14} />Retrieval</p>
                <Row label="Embedding model" value={s?.embedding_model ?? <Skeleton className="h-4 w-32" />} />
                <Row label="Vector dimensions" value={s?.embedding_dimensions ?? <Skeleton className="h-4 w-10" />} />
                <Row label="Chunk size" value={s ? `${s.chunk_size_tokens} tokens` : <Skeleton className="h-4 w-16" />} />
                <Row label="Chunk overlap" value={s ? `${s.chunk_overlap_tokens} tokens` : <Skeleton className="h-4 w-16" />} />
              </dl>
            </div>
            <div className="h-5" />
          </Card>

          <Card>
            <CardHeader title="Uploads & security" />
            <dl className="divide-y divide-slate-100 px-5">
              <Row label="Accepted file types" value={s?.allowed_file_types.join(", ") ?? "—"} />
              <Row label="Maximum file size" value={s ? `${s.max_upload_size_mb} MB` : "—"} />
              <Row label="Access model" value={<span className="inline-flex items-center gap-1.5"><ShieldCheck size={15} className="shrink-0 text-emerald-600" />Shared documents, private chats, role-based permissions</span>} />
              <Row label="Answer grounding" value={<span className="inline-flex items-center gap-1.5"><Server size={15} className="text-slate-500" />Citations verified server-side</span>} />
            </dl>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}

function Appearance() {
  const { theme, setTheme } = useTheme();
  const options = [
    { value: "light" as const, label: "Light", icon: <Sun size={16} /> },
    { value: "dark" as const, label: "Dark", icon: <Moon size={16} /> },
    { value: "system" as const, label: "System", icon: <Monitor size={16} /> },
  ];
  return (
    <Card>
      <CardHeader title="Appearance" description="Saved on this device" />
      <div className="grid grid-cols-3 gap-2 p-5" role="radiogroup" aria-label="Theme">
        {options.map((o) => (
          <button key={o.value} role="radio" aria-checked={theme === o.value} onClick={() => setTheme(o.value)}
            className={`flex flex-col items-center gap-1.5 rounded-lg border px-2 py-3 text-sm font-medium transition-colors ${
              theme === o.value ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"}`}>
            {o.icon}{o.label}
          </button>
        ))}
      </div>
    </Card>
  );
}
