import { AlertCircle, CheckCircle2, Clock, Loader2 } from "lucide-react";
import type { DocumentStatus } from "@/api/types";
import { cn } from "@/lib/format";

type Tone = "green" | "amber" | "red" | "blue" | "slate";
const tones: Record<Tone, string> = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  amber: "bg-amber-50 text-amber-700 ring-amber-600/20",
  red: "bg-red-50 text-red-700 ring-red-600/15",
  blue: "bg-brand-50 text-brand-700 ring-brand-600/15",
  slate: "bg-slate-100 text-slate-600 ring-slate-500/15",
};

export function Badge({ tone = "slate", children, className }: { tone?: Tone; children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", tones[tone], className)}>
      {children}
    </span>
  );
}

const statusMeta: Record<DocumentStatus, { tone: Tone; label: string; icon: React.ReactNode }> = {
  ready: { tone: "green", label: "Ready", icon: <CheckCircle2 size={12} /> },
  processing: { tone: "blue", label: "Processing", icon: <Loader2 size={12} className="animate-spin" /> },
  pending: { tone: "amber", label: "Queued", icon: <Clock size={12} /> },
  failed: { tone: "red", label: "Failed", icon: <AlertCircle size={12} /> },
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const m = statusMeta[status];
  return <Badge tone={m.tone}>{m.icon}{m.label}</Badge>;
}

export function FileTypeIcon({ name }: { name: string }) {
  const ext = name.split(".").pop()?.toLowerCase();
  const color = ext === "pdf" ? "bg-red-50 text-red-700" : ext === "docx" ? "bg-brand-50 text-brand-700" : "bg-slate-100 text-slate-700";
  return (
    <span className={cn("inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold tracking-wide", color)}>
      {ext?.toUpperCase()}
    </span>
  );
}
