import { useState } from "react";
import { Activity, CheckCircle2, Clock, FileText, Lightbulb, MessageSquareWarning, ShieldCheck, ThumbsUp, Upload } from "lucide-react";
import { insightsApi } from "@/api/endpoints";
import type { Insights } from "@/api/types";
import { useAsync } from "@/lib/useAsync";
import { cn, plural, timeAgo } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card, CardHeader } from "@/components/ui/Card";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";

const pct = (v: number | null) => (v == null ? "—" : `${Math.round(v * 100)}%`);
const secs = (ms: number | null) => (ms == null ? "—" : `${(ms / 1000).toFixed(1)}s`);

function Kpi({ label, value, hint, icon, tone }: { label: string; value: string; hint: string; icon: React.ReactNode; tone: string }) {
  return (
    <Card className="p-5">
      <div className="flex items-center gap-3">
        <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ring-1", tone)}>{icon}</span>
        <p className="text-sm font-medium text-slate-600">{label}</p>
      </div>
      <p className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 tabular-nums">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{hint}</p>
    </Card>
  );
}

function QuestionsChart({ d }: { d: Insights }) {
  const max = Math.max(1, ...d.per_day.map((p) => p.questions));
  return (
    <Card>
      <CardHeader title="Questions per day" description={`${plural(d.questions, "question")} in the last ${d.days} days`} />
      <div className="px-5 pb-4 pt-5">
        <div className="mb-2 flex gap-4 text-xs text-slate-600">
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-brand-500" />Answered</span>
          <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-amber-400" />No answer in documents</span>
        </div>
        <div className="flex h-40 items-end gap-[3px]" role="img"
          aria-label={`Questions per day: ${d.per_day.map((p) => `${p.date} ${p.questions}`).join(", ")}`}>
          {d.per_day.map((p) => {
            const answered = p.questions - p.unanswered;
            return (
              <div key={p.date} className="group relative flex h-full flex-1 flex-col justify-end">
                {p.questions === 0 ? <div className="h-1 rounded-sm bg-slate-100" /> : (
                  <div className="flex flex-col overflow-hidden rounded-t-md" style={{ height: `${Math.max(6, (p.questions / max) * 100)}%` }}>
                    {p.unanswered > 0 && <div className="bg-amber-400" style={{ flex: p.unanswered }} />}
                    {answered > 0 && <div className="bg-brand-500 group-hover:bg-brand-600" style={{ flex: answered }} />}
                  </div>
                )}
                <span className="pointer-events-none absolute -top-9 left-1/2 z-10 hidden -translate-x-1/2 whitespace-nowrap rounded-md bg-ink px-2 py-1 text-[11px] text-white group-hover:block">
                  {new Date(p.date + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })}: {p.questions} ({p.unanswered} unanswered)
                </span>
              </div>
            );
          })}
        </div>
        <div className="mt-2 flex justify-between text-[11px] text-slate-500">
          <span>{new Date(d.per_day[0]!.date + "T00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })}</span>
          <span>Today</span>
        </div>
      </div>
    </Card>
  );
}

export function InsightsPage() {
  const [days, setDays] = useState(30);
  const { data, error, loading, reload } = useAsync(() => insightsApi.get(days), [days]);

  return (
    <PageContainer wide>
      <PageHeader title="Insights" description="How well the assistant serves your team, and which questions your documents can't answer yet."
        actions={
          <div className="flex rounded-lg bg-slate-100 p-1" role="group" aria-label="Time range">
            {[7, 30, 90].map((n) => (
              <button key={n} onClick={() => setDays(n)} aria-pressed={days === n}
                className={cn("rounded-md px-3 py-1 text-sm font-medium", days === n ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900")}>
                {n} days
              </button>
            ))}
          </div>
        } />

      {error && <ErrorState message={error} onRetry={() => reload()} />}
      {!error && (loading || !data ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36 rounded-xl" />)}</div>
      ) : data.questions === 0 ? (
        <Card><EmptyState icon={<Activity size={22} />} title="No questions yet in this period"
          description="Insights appear as your team asks questions in AI Chat."
          action={<ButtonLink to="/chat">Ask a question</ButtonLink>} /></Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi label="Answer rate" value={pct(data.answer_rate)} icon={<CheckCircle2 size={19} />} tone="bg-brand-50 text-brand-600 ring-brand-100"
              hint={`${data.answered} answered · ${data.unanswered} not in documents`} />
            <Kpi label="Grounded" value={pct(data.grounded_rate)} icon={<ShieldCheck size={19} />} tone="bg-emerald-50 text-emerald-600 ring-emerald-100"
              hint="Answers backed by a verified citation" />
            <Kpi label="Satisfaction" value={pct(data.satisfaction)} icon={<ThumbsUp size={19} />} tone="bg-violet-50 text-violet-600 ring-violet-100"
              hint={`${data.helpful} helpful · ${data.not_helpful} not helpful`} />
            <Kpi label="Response time" value={secs(data.avg_latency_ms)} icon={<Clock size={19} />} tone="bg-amber-50 text-amber-600 ring-amber-100"
              hint={`p95 ${secs(data.p95_latency_ms)} · ${plural(data.active_askers, "person", "people")} asking`} />
          </div>

          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="min-w-0 space-y-6 lg:col-span-2">
              <QuestionsChart d={data} />
              <Card>
                <CardHeader title="Knowledge gaps" description="Questions people asked that your documents couldn't answer. Upload the missing policy to close the gap."
                  action={<ButtonLink to="/knowledge-bases" size="sm" variant="secondary" icon={<Upload size={14} />}>Add documents</ButtonLink>} />
                {data.knowledge_gaps.length === 0 ? (
                  <EmptyState icon={<Lightbulb size={22} />} title="No gaps found" description="Every question in this period was answered from your documents." />
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {data.knowledge_gaps.map((g) => (
                      <li key={g.question} className="flex items-start gap-3 px-5 py-3">
                        <span className="mt-0.5 flex h-7 min-w-7 items-center justify-center rounded-md bg-amber-50 px-1.5 text-xs font-semibold text-amber-700 ring-1 ring-amber-200" title="Times asked">
                          ×{g.times_asked}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="break-words text-sm font-medium text-slate-900">{g.question}</p>
                          <p className="text-xs text-slate-500">Last asked {timeAgo(g.last_asked)}</p>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>

            <div className="min-w-0 space-y-6">
              <Card>
                <CardHeader title="Most cited documents" description="What your team relies on most" />
                {data.top_documents.length === 0 ? <p className="px-5 py-6 text-sm text-slate-500">No citations yet.</p> : (
                  <ul className="space-y-3 p-5">
                    {data.top_documents.map((doc) => (
                      <li key={doc.document_id}>
                        <div className="flex items-center justify-between gap-2 text-sm">
                          <span className="flex min-w-0 items-center gap-2 text-slate-800"><FileText size={14} className="shrink-0 text-slate-500" /><span className="truncate">{doc.document_name}</span></span>
                          <span className="shrink-0 text-xs font-medium text-slate-600 tabular-nums">{doc.citations}</span>
                        </div>
                        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100">
                          <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-indigo-500"
                            style={{ width: `${(doc.citations / data.top_documents[0]!.citations) * 100}%` }} />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
              <Card>
                <CardHeader title="Answers marked not helpful" description="Reader comments point to what to fix" />
                {data.negative_feedback.length === 0 ? (
                  <p className="flex items-center gap-2 px-5 py-6 text-sm text-slate-500"><ThumbsUp size={15} className="text-emerald-600" />No negative feedback.</p>
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {data.negative_feedback.map((n) => (
                      <li key={n.at} className="px-5 py-3">
                        <p className="text-sm font-medium text-slate-900">{n.question}</p>
                        {n.comment && <p className="mt-1 flex gap-1.5 text-sm text-red-700"><MessageSquareWarning size={14} className="mt-0.5 shrink-0" />{n.comment}</p>}
                        <p className="mt-1 line-clamp-2 text-xs text-slate-500">{n.answer}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </div>
          <p className="mt-6 text-xs text-slate-500">Insights are anonymous: they never show who asked a question.</p>
        </>
      ))}
    </PageContainer>
  );
}
