import { Fragment } from "react";

/** Minimal, safe renderer for model output: paragraphs, bullet/numbered lists, **bold**,
 *  and [n] citation markers as clickable chips. No HTML is ever injected. */
function inline(text: string, onCite?: (n: number) => void, valid?: Set<number>) {
  const parts = text.split(/(\*\*[^*]+\*\*|\[\d+\])/g);
  return parts.map((p, i) => {
    const cite = p.match(/^\[(\d+)\]$/);
    if (cite) {
      const n = Number(cite[1]);
      if (valid && !valid.has(n)) return null;
      return (
        <button key={i} type="button" onClick={() => onCite?.(n)} aria-label={`Show source ${n}`}
          className="mx-0.5 inline-flex h-6 min-w-6 -translate-y-px items-center justify-center rounded-md bg-brand-50 px-1.5 align-middle text-xs font-semibold text-brand-700 ring-1 ring-inset ring-brand-200 transition-colors hover:bg-brand-100">
          {n}
        </button>
      );
    }
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={i} className="font-semibold text-slate-900">{p.slice(2, -2)}</strong>;
    return <Fragment key={i}>{p}</Fragment>;
  });
}

export function AnswerContent({ text, onCite, citationNumbers }: { text: string; onCite?: (n: number) => void; citationNumbers?: number[] }) {
  const valid = citationNumbers ? new Set(citationNumbers) : undefined;
  const blocks = text.split(/\n{2,}/);
  return (
    <div className="space-y-3 text-[15px] leading-relaxed text-slate-700">
      {blocks.map((block, bi) => {
        const lines = block.split("\n").filter((l) => l.trim());
        const isList = lines.length > 0 && lines.every((l) => /^\s*([-*•]|\d+[.)])\s+/.test(l));
        if (isList) {
          const ordered = /^\s*\d/.test(lines[0]!);
          const Tag = ordered ? "ol" : "ul";
          return (
            <Tag key={bi} className={ordered ? "list-decimal space-y-1 pl-5" : "list-disc space-y-1 pl-5 marker:text-slate-500"}>
              {lines.map((l, li) => <li key={li}>{inline(l.replace(/^\s*([-*•]|\d+[.)])\s+/, ""), onCite, valid)}</li>)}
            </Tag>
          );
        }
        return <p key={bi}>{lines.map((l, li) => <Fragment key={li}>{li > 0 && <br />}{inline(l, onCite, valid)}</Fragment>)}</p>;
      })}
    </div>
  );
}
