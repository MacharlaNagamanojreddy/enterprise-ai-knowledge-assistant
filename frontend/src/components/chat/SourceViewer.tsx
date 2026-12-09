import { useEffect, useRef, useState } from "react";
import { FileText, X } from "lucide-react";
import { documentApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { Citation, SourceView } from "@/api/types";
import { cn, pageLabel } from "@/lib/format";
import { useEscape } from "@/lib/usePageTitle";
import { Spinner } from "@/components/ui/Spinner";
import { ErrorState } from "@/components/ui/EmptyState";

/** Render a passage, highlighting the sentence(s) the answer relied on. The excerpt is
 *  whitespace-normalised (and may be trimmed with "…"), so match it word by word,
 *  tolerating any whitespace between words, and stop at a whole word. */
function Highlighted({ text, excerpt }: { text: string; excerpt: string }) {
  const words = excerpt.replace(/^…|…$/g, "").trim().split(/\s+/).filter(Boolean);
  if (excerpt.trim().endsWith("…")) words.pop(); // last word may be cut off
  const escaped = words.slice(0, 120).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const match = escaped.length ? new RegExp(escaped.join("\\s+")).exec(text) : null;
  if (!match) return <>{text}</>;
  const at = match.index, end = at + match[0].length;
  return (
    <>
      {text.slice(0, at)}
      <mark className="rounded bg-amber-100 px-0.5 text-slate-900 ring-1 ring-amber-200">{text.slice(at, end)}</mark>
      {text.slice(end)}
    </>
  );
}

export { Highlighted };

export function SourceViewer({ citation, onClose }: { citation: Citation | null; onClose: () => void }) {
  const [data, setData] = useState<SourceView>();
  const [error, setError] = useState<string>();
  const focusRef = useRef<HTMLDivElement>(null);
  useEscape(!!citation, onClose);

  useEffect(() => {
    if (!citation) return;
    setData(undefined); setError(undefined);
    documentApi.source(citation.document_id, citation.chunk_index, 1)
      .then(setData).catch((e) => setError(getErrorMessage(e)));
  }, [citation]);
  useEffect(() => { focusRef.current?.scrollIntoView({ block: "center" }); }, [data]);

  if (!citation) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`Source: ${citation.document_name}`}>
      <div className="absolute inset-0 bg-ink/40 backdrop-blur-[1px]" onClick={onClose} />
      <aside className="animate-slide-in relative flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <header className="flex items-start gap-3 border-b border-slate-200 px-5 py-4">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600"><FileText size={18} /></span>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Source {citation.number}</p>
            <h2 className="break-words text-base font-semibold text-slate-900">{citation.document_name}</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {[pageLabel(citation.page_start, citation.page_end), `passage ${citation.chunk_index + 1}${data ? ` of ${data.total_chunks}` : ""}`,
                `relevance ${Math.round(citation.score * 100)}%`].filter(Boolean).join(" · ")}
            </p>
          </div>
          <button onClick={onClose} aria-label="Close source" className="flex h-9 w-9 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100"><X size={18} /></button>
        </header>
        <div className="flex-1 overflow-y-auto px-5 py-5 scroll-thin">
          {error ? <ErrorState message={error} /> : !data ? <div className="flex justify-center py-16"><Spinner size={24} /></div> : (
            <div className="space-y-4">
              {data.chunks.map((c) => {
                const focus = c.chunk_index === data.focus_index;
                return (
                  <div key={c.chunk_index} ref={focus ? focusRef : undefined}
                    className={cn("rounded-xl border p-4 text-[14px] leading-relaxed whitespace-pre-line",
                      focus ? "border-brand-300 bg-brand-50/40 text-slate-800 ring-2 ring-brand-100" : "border-slate-200 text-slate-500")}>
                    <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      {focus ? "Cited passage" : c.chunk_index < data.focus_index ? "Before" : "After"}
                      {pageLabel(c.page_start, c.page_end) && ` · ${pageLabel(c.page_start, c.page_end)}`}
                    </p>
                    {focus ? <Highlighted text={c.content} excerpt={citation.excerpt} /> : c.content}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
