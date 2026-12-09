import { Link } from "react-router-dom";
import { ArrowRight, Boxes, FileText, Library, MessageSquareText, Plus, Upload, Users } from "lucide-react";
import { dashboardApi } from "@/api/endpoints";
import type { DashboardStats } from "@/api/types";
import { useAsync, usePolling } from "@/lib/useAsync";
import { useAuth } from "@/auth/AuthContext";
import { can } from "@/lib/permissions";
import { usePageTitle } from "@/lib/usePageTitle";
import { PageContainer } from "@/components/layout/AppLayout";
import { Card, CardHeader } from "@/components/ui/Card";
import { FileTypeIcon, StatusBadge } from "@/components/ui/Badge";
import { RoleBadge } from "@/components/ui/RoleBadge";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";
import { ButtonLink } from "@/components/ui/Button";
import { cn, formatBytes, timeAgo } from "@/lib/format";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

const statTones = {
  blue: "bg-brand-50 text-brand-600 ring-brand-100",
  violet: "bg-violet-50 text-violet-600 ring-violet-100",
  emerald: "bg-emerald-50 text-emerald-600 ring-emerald-100",
  amber: "bg-amber-50 text-amber-600 ring-amber-100",
};

function Stat({ label, value, icon, tone, to, hint }: {
  label: string; value?: number; icon: React.ReactNode; tone: keyof typeof statTones; to?: string; hint?: string;
}) {
  const body = (
    <Card className="group h-full p-5 card-lift">
      <div className="flex items-start justify-between gap-3">
        <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ring-1", statTones[tone])}>{icon}</span>
        {to && <ArrowRight size={16} className="text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:text-slate-500" />}
      </div>
      {value === undefined ? <Skeleton className="mt-4 h-8 w-16" />
        : <p className="mt-4 text-3xl font-semibold tracking-tight text-slate-900 tabular-nums">{value.toLocaleString()}</p>}
      <p className="mt-0.5 truncate text-sm font-medium text-slate-500">{label}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </Card>
  );
  return to ? <Link to={to} className="block h-full">{body}</Link> : body;
}

function UploadActivity({ s }: { s: DashboardStats }) {
  const days = s.uploads_last_14_days;
  const max = Math.max(1, ...days.map((d) => d.count));
  const total = days.reduce((n, d) => n + d.count, 0);
  return (
    <Card>
      <CardHeader title="Upload activity" description={`${total} document${total === 1 ? "" : "s"} added in the last 14 days`} />
      <div className="px-5 pb-4 pt-5">
        <div className="mb-1 flex justify-between text-[11px] text-slate-500"><span>Uploads per day</span><span>max {max}</span></div>
        <div className="flex h-32 items-end gap-1 sm:gap-1.5" role="img" aria-label={`Uploads per day, last 14 days: ${days.map((d) => d.count).join(", ")}`}>
          {days.map((d, i) => {
            const today = i === days.length - 1;
            return (
              <div key={d.date} className="group relative flex h-full flex-1 flex-col justify-end">
                {d.count > 0 && <span className="mb-0.5 text-center text-[11px] font-semibold text-slate-600 tabular-nums">{d.count}</span>}
                <div className={cn("w-full rounded-t-md transition-colors",
                  d.count === 0 ? "bg-slate-100" : today ? "bg-brand-600" : "bg-brand-300 group-hover:bg-brand-500")}
                  style={{ height: d.count === 0 ? "4px" : `${Math.max(8, (d.count / max) * 100)}%` }} />
                <span className="pointer-events-none absolute -top-8 left-1/2 z-10 hidden -translate-x-1/2 whitespace-nowrap rounded-md bg-ink px-2 py-0.5 text-[11px] font-medium text-white group-hover:block">
                  {d.count} · {new Date(d.date + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                </span>
              </div>
            );
          })}
        </div>
        <div className="mt-2 flex justify-between text-[11px] text-slate-500">
          <span>{new Date(days[0]!.date + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })}</span>
          <span>Today</span>
        </div>
      </div>
    </Card>
  );
}

function Composition({ s }: { s: DashboardStats }) {
  const total = s.total_documents || 1;
  const status = [
    { label: "Ready", color: "bg-emerald-500", n: s.documents_by_status.ready },
    { label: "Processing", color: "bg-brand-500", n: s.documents_by_status.processing + s.documents_by_status.pending },
    { label: "Failed", color: "bg-red-500", n: s.documents_by_status.failed },
  ];
  const types = [
    { label: "PDF", color: "bg-red-400", n: s.documents_by_type.PDF },
    { label: "DOCX", color: "bg-blue-500", n: s.documents_by_type.DOCX },
    { label: "TXT", color: "bg-slate-400", n: s.documents_by_type.TXT },
  ];
  const Bar = ({ parts }: { parts: typeof status }) => (
    <div className="flex h-2 overflow-hidden rounded-full bg-slate-100">
      {parts.map((p) => p.n > 0 && <div key={p.label} className={p.color} style={{ width: `${(p.n / total) * 100}%` }} />)}
    </div>
  );
  const Legend = ({ parts }: { parts: typeof status }) => (
    <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
      {parts.map((p) => (
        <div key={p.label} className="min-w-[4.5rem]">
          <div className="flex items-center gap-1.5 whitespace-nowrap text-xs text-slate-500"><span className={`h-2 w-2 shrink-0 rounded-full ${p.color}`} />{p.label}</div>
          <p className="mt-0.5 text-base font-semibold text-slate-900 tabular-nums">{p.n}</p>
        </div>
      ))}
    </div>
  );
  return (
    <Card>
      <CardHeader title="Library health" description="Processing status and file types" />
      <div className="space-y-6 p-5">
        <div><p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">Status</p><Bar parts={status} /><Legend parts={status} /></div>
        <div><p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">File types</p><Bar parts={types} /><Legend parts={types} /></div>
      </div>
    </Card>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const { data, error, reload } = useAsync(dashboardApi.stats);
  const busy = !!data && data.documents_by_status.pending + data.documents_by_status.processing > 0;
  usePolling(() => reload(true), busy);
  const firstName = user?.full_name.split(" ")[0];
  usePageTitle("Dashboard");
  const canUpload = can(user, "upload_documents");

  return (
    <PageContainer>
      <section className="theme-fixed surface-dark relative mb-8 overflow-hidden rounded-3xl px-6 py-8 text-white shadow-lg shadow-slate-900/10 sm:px-8">
        <div className="pointer-events-none absolute -right-16 -top-24 h-72 w-72 rounded-full bg-brand-600/40 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 left-1/3 h-64 w-64 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="relative flex flex-wrap items-end justify-between gap-6">
          <div>
            <p className="text-sm font-medium text-brand-200">{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">{greeting()}, {firstName}</h1>
            <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-slate-300">
              Signed in as {user && <RoleBadge role={user.role} className="bg-white/10 text-white ring-white/20" />}
              <span className="hidden sm:inline">· your company's knowledge, answered with sources.</span>
            </p>
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
            {canUpload && (
              <ButtonLink to="/knowledge-bases" variant="inverseGhost" className="w-full sm:w-auto" icon={<Upload size={16} />}>Upload documents</ButtonLink>
            )}
            <ButtonLink to="/chat" variant="inverse" className="w-full sm:w-auto" icon={<MessageSquareText size={16} />}>Ask a question</ButtonLink>
          </div>
        </div>
      </section>

      {error && <div className="mb-6"><ErrorState message={error} onRetry={() => reload()} /></div>}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Documents" value={data?.total_documents} icon={<FileText size={19} />} tone="blue" to="/documents"
          hint={data ? `${data.documents_by_status.ready} ready to answer` : undefined} />
        <Stat label="Knowledge bases" value={data?.total_knowledge_bases} icon={<Library size={19} />} tone="violet" to="/knowledge-bases" />
        <Stat label="Conversations" value={data?.total_conversations} icon={<MessageSquareText size={19} />} tone="emerald" to="/history" hint="Private to you" />
        {can(user, "manage_users")
          ? <Stat label="Active users" value={data?.total_users ?? undefined} icon={<Users size={19} />} tone="amber" to="/admin/users" />
          : <Stat label="Indexed passages" value={data?.total_chunks} icon={<Boxes size={19} />} tone="amber" />}
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          {data ? <UploadActivity s={data} /> : <Skeleton className="h-56 rounded-xl" />}
          <Card>
            <CardHeader title="Recent documents" description="Latest uploads across the workspace"
              action={<Link to="/documents" className="inline-flex items-center gap-1 text-sm font-medium text-brand-600 hover:text-brand-700">View all <ArrowRight size={14} /></Link>} />
            {!data ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}</div>
              : data.recent_documents.length === 0 ? (
                <EmptyState icon={<Upload size={22} />} title="No documents yet"
                  description={canUpload ? "Upload PDF, DOCX or TXT files to a knowledge base to start asking questions." : "Documents uploaded by your team will appear here."}
                  action={canUpload ? <ButtonLink to="/knowledge-bases" icon={<Plus size={16} />}>Add documents</ButtonLink> : undefined} />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.recent_documents.map((d) => (
                    <li key={d.id} className="flex items-center gap-3 px-5 py-3 transition-colors hover:bg-slate-50/70">
                      <FileTypeIcon name={d.filename} />
                      <div className="min-w-0 flex-1">
                        <Link to={`/knowledge-bases/${d.knowledge_base_id}`} className="block truncate text-sm font-medium text-slate-900 hover:text-brand-700">{d.filename}</Link>
                        <p className="truncate text-xs text-slate-500">{formatBytes(d.size_bytes)} · {timeAgo(d.created_at)}{d.uploaded_by && ` · ${d.uploaded_by}`}</p>
                      </div>
                      <StatusBadge status={d.status} />
                    </li>
                  ))}
                </ul>
              )}
          </Card>
        </div>

        <div className="min-w-0 space-y-6">
          {data ? (data.total_documents > 0 && <Composition s={data} />) : <Skeleton className="h-64 rounded-xl" />}
          <Card>
            <CardHeader title="Your recent conversations"
              action={<Link to="/history" className="text-sm font-medium text-brand-600 hover:text-brand-700">All</Link>} />
            {!data ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12" />)}</div>
              : data.recent_conversations.length === 0 ? (
                <EmptyState icon={<MessageSquareText size={22} />} title="No conversations"
                  description="Ask your first question about your documents."
                  action={<ButtonLink to="/chat" size="sm">Start a chat</ButtonLink>} />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.recent_conversations.map((c) => (
                    <li key={c.id}>
                      <Link to={`/chat/${c.id}`} className="block px-5 py-3 transition-colors hover:bg-slate-50">
                        <p className="truncate text-sm font-medium text-slate-900">{c.title}</p>
                        <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{c.last_message_preview ?? "No messages yet"}</p>
                        <p className="mt-1 text-[11px] text-slate-500">{timeAgo(c.updated_at)}{c.knowledge_base_name && ` · ${c.knowledge_base_name}`}</p>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
