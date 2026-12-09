import { ArrowUpRight, FileText } from "lucide-react";
import type { Citation } from "@/api/types";
import { cn, pageLabel } from "@/lib/format";

export function CitationCard({ c, active, onOpen, id }: { c: Citation; active: boolean; onOpen?: () => void; id?: string }) {
  const pages = pageLabel(c.page_start, c.page_end);
  return (
    <button type="button" id={id} onClick={onOpen}
      className={cn("group w-full rounded-xl border bg-white p-3 text-left transition-all hover:border-brand-300 hover:shadow-sm",
        "focus-visible:outline-2 focus-visible:outline-brand-600",
        active ? "border-brand-400 ring-2 ring-brand-100" : "border-slate-200")}>
      <div className="flex items-center gap-2">
        <span className="flex h-5 min-w-5 items-center justify-center rounded bg-brand-600 px-1 text-[11px] font-semibold text-white"
          title={`Source ${c.number} · relevance ${Math.round(c.score * 100)}%`}>{c.number}</span>
        <FileText size={14} className="shrink-0 text-slate-500" />
        <span className="truncate text-sm font-medium text-slate-800" title={c.document_name}>{c.document_name}</span>
        {pages && <span className="shrink-0 text-xs text-slate-500">· {pages}</span>}
        <ArrowUpRight size={14} className="ml-auto shrink-0 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-brand-600" />
      </div>
      <p className="mt-2 line-clamp-3 border-l-2 border-slate-200 pl-3 text-[13px] leading-relaxed text-slate-600">{c.excerpt}</p>
    </button>
  );
}
