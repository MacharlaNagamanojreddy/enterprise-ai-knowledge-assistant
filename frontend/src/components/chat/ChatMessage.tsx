import { useState } from "react";
import { AlertTriangle, Check, Copy, Info, Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import { chatApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { Citation, Message } from "@/api/types";
import { cn, initials } from "@/lib/format";
import { useToast } from "@/components/ui/Toast";
import { AnswerContent } from "./AnswerContent";
import { CitationCard } from "./CitationCard";

const NOT_FOUND_PREFIX = "I couldn't find information about this in your documents";

export function UserMessage({ m, name }: { m: Pick<Message, "content">; name: string }) {
  return (
    <div className="animate-fade-in flex justify-end gap-3">
      <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-tr-md bg-brand-600 px-4 py-2.5 text-[15px] leading-relaxed text-white shadow-sm">{m.content}</div>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ink text-xs font-semibold text-white">{initials(name)}</div>
    </div>
  );
}

function AssistantAvatar() {
  return <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-indigo-600 text-white shadow-sm"><Sparkles size={15} /></div>;
}

function Actions({ m, onChange }: { m: Message; onChange: (m: Message) => void }) {
  const toast = useToast();
  const [copied, setCopied] = useState(false);
  const [asking, setAsking] = useState(false);
  const [comment, setComment] = useState("");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(m.content.replace(/\s*\[\d+\]/g, ""));
      setCopied(true); setTimeout(() => setCopied(false), 1500);
    } catch { toast.error("Couldn't copy to the clipboard"); }
  };
  const rate = async (value: 1 | -1, note?: string) => {
    const next = m.feedback === value && note === undefined ? null : value;
    try {
      onChange(await chatApi.feedback(m.id, next, note));
      setAsking(next === -1 && note === undefined);
      if (note !== undefined) { toast.success("Thanks, your feedback helps improve the documents"); setComment(""); }
    } catch (e) { toast.error(getErrorMessage(e)); }
  };

  const btn = "flex h-8 w-8 items-center justify-center rounded-md text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800";
  return (
    <div className="mt-3">
      <div className="flex items-center gap-0.5">
        <button className={btn} onClick={copy} aria-label="Copy answer" title="Copy">{copied ? <Check size={15} className="text-emerald-600" /> : <Copy size={15} />}</button>
        <button className={cn(btn, m.feedback === 1 && "bg-emerald-50 text-emerald-600")} onClick={() => rate(1)} aria-label="Helpful" aria-pressed={m.feedback === 1} title="Helpful"><ThumbsUp size={15} /></button>
        <button className={cn(btn, m.feedback === -1 && "bg-red-50 text-red-600")} onClick={() => rate(-1)} aria-label="Not helpful" aria-pressed={m.feedback === -1} title="Not helpful"><ThumbsDown size={15} /></button>
        {m.latency_ms != null && <span className="ml-2 text-xs text-slate-500">Answered in {(m.latency_ms / 1000).toFixed(1)}s</span>}
      </div>
      {asking && (
        <form className="animate-fade-in mt-2 flex max-w-md gap-2" onSubmit={(e) => { e.preventDefault(); void rate(-1, comment); setAsking(false); }}>
          <input autoFocus value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000}
            placeholder="What was wrong or missing? (optional)" aria-label="Feedback comment"
            className="h-9 flex-1 rounded-lg border-0 bg-white px-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
          <button type="submit" className="h-9 rounded-lg bg-ink px-3 text-sm font-medium text-white hover:opacity-90">Send</button>
        </form>
      )}
    </div>
  );
}

export function AssistantMessage({ m, onChange, onOpenSource }: {
  m: Message; onChange?: (m: Message) => void; onOpenSource?: (c: Citation) => void;
}) {
  const [active, setActive] = useState<number>();
  const notFound = m.content.startsWith(NOT_FOUND_PREFIX);
  const ungrounded = !notFound && m.citations.length === 0;

  const focus = (n: number) => {
    setActive(n);
    const c = m.citations.find((x) => x.number === n);
    if (c) document.getElementById(`cite-${m.id}-${c.number}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };

  return (
    <div className="animate-fade-in flex gap-3">
      <AssistantAvatar />
      <div className="min-w-0 flex-1 pt-1">
        {notFound ? (
          <div className="flex gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
            <Info size={18} className="mt-0.5 shrink-0 text-slate-500" />
            <div><p className="font-medium text-slate-800">No answer in your documents</p><p className="mt-0.5">{m.content.replace(/^I couldn't find information about this in your documents\.\s*/, "")}</p></div>
          </div>
        ) : (
          <AnswerContent text={m.content} onCite={focus} citationNumbers={m.citations.map((c) => c.number)} />
        )}
        {ungrounded && (
          <p className="mt-3 flex items-center gap-1.5 text-xs text-amber-700">
            <AlertTriangle size={13} /> This answer isn't linked to a source passage. Verify it before relying on it.
          </p>
        )}
        {m.citations.length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Sources · click to read in context</p>
            <div className="grid gap-2">
              {m.citations.map((c) => (
                <CitationCard key={c.number} id={`cite-${m.id}-${c.number}`} c={c} active={active === c.number} onOpen={() => onOpenSource?.(c)} />
              ))}
            </div>
          </div>
        )}
        {onChange && <Actions m={m} onChange={onChange} />}
      </div>
    </div>
  );
}

export function StreamingMessage({ text }: { text: string }) {
  return (
    <div className="flex gap-3">
      <AssistantAvatar />
      <div className="min-w-0 flex-1 pt-1">
        {text ? (
          <div className="text-[15px] leading-relaxed text-slate-700 whitespace-pre-wrap">
            {text}<span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-brand-500 align-middle" aria-hidden />
          </div>
        ) : (
          <div className="flex items-center gap-3 pt-0.5 text-sm text-slate-500">
            <span className="flex gap-1">{[0, 1, 2].map((i) => <span key={i} className="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400" style={{ animationDelay: `${i * 0.15}s` }} />)}</span>
            Searching your documents…
          </div>
        )}
      </div>
    </div>
  );
}
