import { useEffect, useRef } from "react";
import { ArrowUp, Square } from "lucide-react";
import { cn } from "@/lib/format";

export function Composer({ value, onChange, onSend, disabled, placeholder, streaming, onStop }: {
  value: string; onChange: (v: string) => void; onSend: () => void; disabled?: boolean; placeholder?: string;
  streaming?: boolean; onStop?: () => void;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);
  useEffect(() => { if (!disabled) ref.current?.focus(); }, [disabled]);

  const canSend = !disabled && value.trim().length > 0;
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (canSend) onSend(); }}
      className="flex items-end gap-2 glass glass-strong rounded-2xl p-2 ring-1 ring-slate-300/60 focus-within:ring-2 focus-within:ring-brand-600">
      <textarea ref={ref} rows={1} value={value} maxLength={2000} disabled={disabled}
        onChange={(e) => onChange(e.target.value)} aria-label="Ask a question"
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); if (canSend) onSend(); } }}
        placeholder={placeholder ?? "Ask a question about your documents…"}
        className="max-h-[200px] flex-1 resize-none bg-transparent px-2 py-1.5 text-[15px] text-slate-900 outline-none placeholder:text-slate-500" />
      {streaming ? (
        // Distinct keys: React must not reuse this <button> as the submit button. Otherwise
        // the re-render triggered by stopping turns the clicked element into type="submit"
        // before the click finishes, and the question is sent again.
        <button key="stop" type="button" onClick={(e) => { e.preventDefault(); onStop?.(); }} aria-label="Stop generating" title="Stop"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-ink text-white transition-colors hover:opacity-90">
          <Square size={14} fill="currentColor" />
        </button>
      ) : (
        <button key="send" type="submit" disabled={!canSend} aria-label="Send"
          className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-colors",
            canSend ? "bg-brand-600 text-white hover:bg-brand-700" : "bg-slate-100 text-slate-500")}>
          <ArrowUp size={18} />
        </button>
      )}
    </form>
  );
}
