import { GlassSelect } from "@/components/ui/GlassSelect";
import { useMemo, useState } from "react";
import { FileText, Search } from "lucide-react";
import { documentApi, kbApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { DocumentItem, DocumentStatus } from "@/api/types";
import { useAsync, usePolling } from "@/lib/useAsync";
import { cn } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { ButtonLink } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/Modal";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { DocumentTable } from "@/components/DocumentTable";

const tabs: { key: DocumentStatus | "all"; label: string }[] = [
  { key: "all", label: "All" }, { key: "ready", label: "Ready" },
  { key: "processing", label: "Processing" }, { key: "failed", label: "Failed" },
];

export function DocumentsPage() {
  const toast = useToast();
  const docs = useAsync(() => documentApi.list());
  const kbs = useAsync(kbApi.list);
  const [tab, setTab] = useState<(typeof tabs)[number]["key"]>("all");
  const [kbFilter, setKbFilter] = useState("");
  const [query, setQuery] = useState("");
  const [deleting, setDeleting] = useState<DocumentItem>();
  const [busy, setBusy] = useState(false);

  const kbNames = useMemo(() => Object.fromEntries((kbs.data ?? []).map((k) => [k.id, k.name])), [kbs.data]);
  const all = docs.data ?? [];
  usePolling(() => docs.reload(true), all.some((d) => d.status === "pending" || d.status === "processing"));

  const inTab = (d: DocumentItem, k: string) =>
    k === "all" || (k === "processing" ? d.status === "processing" || d.status === "pending" : d.status === k);
  // Tab counts reflect the knowledge-base filter and search, so they match what you'll see.
  const filtered = all.filter((d) =>
    (!kbFilter || d.knowledge_base_id === kbFilter) && d.filename.toLowerCase().includes(query.toLowerCase()));
  const count = (k: string) => filtered.filter((d) => inTab(d, k)).length;
  const shown = filtered.filter((d) => inTab(d, tab));
  const onTabKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length]!;
    setTab(next.key);
    document.getElementById(`tab-${next.key}`)?.focus();
  };

  const reprocess = async (d: DocumentItem) => {
    try { await documentApi.reprocess(d.id); toast.info(`Reprocessing ${d.filename}`); docs.reload(true); }
    catch (e) { toast.error(getErrorMessage(e)); }
  };
  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try { await documentApi.remove(deleting.id); toast.success(`Deleted ${deleting.filename}`); setDeleting(undefined); docs.reload(true); }
    catch (e) { toast.error(getErrorMessage(e)); }
    finally { setBusy(false); }
  };

  return (
    <PageContainer wide>
      <PageHeader title="Documents" description="Every file in the workspace, who uploaded it, and its processing status." />
      {docs.error && <div className="mb-4"><ErrorState message={docs.error} onRetry={() => docs.reload()} /></div>}

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
          <div className="flex gap-1 rounded-lg bg-slate-100 p-1" role="tablist">
            {tabs.map((t, i) => (
              <button key={t.key} id={`tab-${t.key}`} role="tab" aria-selected={tab === t.key} aria-controls="documents-panel"
                tabIndex={tab === t.key ? 0 : -1} onClick={() => setTab(t.key)} onKeyDown={(e) => onTabKey(e, i)}
                className={cn("rounded-md px-3 py-1 text-sm font-medium transition-colors",
                  tab === t.key ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900")}>
                {t.label} <span className="ml-1 text-xs text-slate-600 tabular-nums">{count(t.key)}</span>
              </button>
            ))}
          </div>
          <div className="flex w-full flex-wrap gap-2 sm:w-auto">
            <GlassSelect value={kbFilter} onChange={setKbFilter} label="Filter by knowledge base" className="w-52"
              options={[{ value: "", label: "All knowledge bases" }, ...(kbs.data ?? []).map((k) => ({ value: k.id, label: k.name }))]} />
            <div className="relative w-full sm:w-auto">
              <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search files" aria-label="Search files"
                className="h-9 w-full rounded-lg sm:w-56 border-0 bg-white pl-9 pr-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
            </div>
          </div>
        </div>
        <div id="documents-panel" role="tabpanel">
        {docs.error ? null : docs.loading ? <div className="space-y-3 p-5">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-12" />)}</div>
          : all.length === 0 ? <EmptyState icon={<FileText size={22} />} title="No documents uploaded"
              description="Upload files inside a knowledge base to see them here."
              action={<ButtonLink to="/knowledge-bases">Go to knowledge bases</ButtonLink>} />
          : shown.length === 0 ? <p className="py-12 text-center text-sm text-slate-500">No documents match these filters.</p>
          : <DocumentTable docs={shown} kbNames={kbNames} onReprocess={reprocess} onDelete={setDeleting} />}
        </div>
      </Card>

      <ConfirmDialog open={!!deleting} loading={busy} onClose={() => setDeleting(undefined)} onConfirm={remove}
        title={`Delete ${deleting?.filename}?`} description="The file and its indexed passages will be permanently deleted." />
    </PageContainer>
  );
}
