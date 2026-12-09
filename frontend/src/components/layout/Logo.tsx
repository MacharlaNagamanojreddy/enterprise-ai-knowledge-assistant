import { cn } from "@/lib/format";

export function Logo({ compact = false, dark = false }: { compact?: boolean; dark?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-brand-500 to-indigo-600 shadow-sm shadow-brand-600/30">
        <svg viewBox="0 0 24 24" className="h-[18px] w-[18px] text-white" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M4 5h9a4 4 0 0 1 0 8H4z" /><path d="M4 13h10a4 4 0 0 1 0 8H4z" opacity=".55" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <p className={cn("text-[15px] font-semibold tracking-tight", dark ? "text-white" : "text-slate-900")}>Lumen</p>
          <p className={cn("text-[11px] font-medium", dark ? "text-slate-400" : "text-slate-500")}>Knowledge Assistant</p>
        </div>
      )}
    </div>
  );
}
