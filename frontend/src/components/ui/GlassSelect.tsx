import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/format";

export interface Option { value: string; label: string }

/** Accessible custom dropdown with a frosted-glass menu (native <select> menus can't be themed). */
export function GlassSelect({ value, onChange, options, label, disabled, className, menuClassName }: {
  value: string; onChange: (value: string) => void; options: Option[]; label: string;
  disabled?: boolean; className?: string; menuClassName?: string;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLUListElement>(null);
  const id = useId();
  const selected = options.find((o) => o.value === value) ?? options[0];

  const show = () => {
    setActive(Math.max(0, options.findIndex((o) => o.value === value)));
    setRect(btn.current?.getBoundingClientRect() ?? null);
    setOpen(true);
  };
  const close = (focus = true) => { setOpen(false); if (focus) btn.current?.focus(); };
  const pick = (o: Option) => { close(); if (o.value !== value) onChange(o.value); };

  useLayoutEffect(() => { if (open) menu.current?.focus(); }, [open]);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => {
      if (!menu.current?.contains(e.target as Node) && !btn.current?.contains(e.target as Node)) close(false);
    };
    const reposition = () => setRect(btn.current?.getBoundingClientRect() ?? null);
    document.addEventListener("mousedown", away);
    window.addEventListener("resize", reposition);
    document.addEventListener("scroll", reposition, true);
    return () => {
      document.removeEventListener("mousedown", away);
      window.removeEventListener("resize", reposition);
      document.removeEventListener("scroll", reposition, true);
    };
  }, [open]);

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(options.length - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === "Home") { e.preventDefault(); setActive(0); }
    else if (e.key === "End") { e.preventDefault(); setActive(options.length - 1); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(options[active]); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === "Tab") close(false);
  };

  const below = rect ? window.innerHeight - rect.bottom > 220 : true;
  return (
    <>
      <button ref={btn} type="button" disabled={disabled} aria-label={label} aria-haspopup="listbox"
        aria-expanded={open} aria-controls={open ? id : undefined}
        onClick={() => (open ? close(false) : show())}
        onKeyDown={(e) => { if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp")) { e.preventDefault(); show(); } }}
        className={cn(
          "glass-input inline-flex h-9 items-center justify-between gap-2 rounded-lg px-3 text-left text-sm font-medium text-slate-700",
          "shadow-sm ring-1 ring-slate-300/80 outline-none transition-all hover:ring-brand-300 focus-visible:ring-2 focus-visible:ring-brand-500",
          "disabled:cursor-not-allowed disabled:opacity-60", open && "ring-2 ring-brand-500", className,
        )}>
        <span className="truncate">{selected?.label}</span>
        <ChevronDown size={15} className={cn("shrink-0 text-slate-400 transition-transform", open && "rotate-180")} />
      </button>
      {open && rect && createPortal(
        <ul ref={menu} id={id} role="listbox" tabIndex={-1} aria-label={label} onKeyDown={onKey}
          aria-activedescendant={`${id}-${active}`}
          style={{
            position: "fixed", left: rect.left, minWidth: rect.width, zIndex: 60,
            ...(below ? { top: rect.bottom + 6 } : { bottom: window.innerHeight - rect.top + 6 }),
          }}
          className={cn("glass glass-strong glass-menu animate-fade-in max-h-64 overflow-auto rounded-xl p-1 shadow-2xl outline-none scroll-thin", menuClassName)}>
          {options.map((o, i) => (
            <li key={o.value} id={`${id}-${i}`} role="option" aria-selected={o.value === value}
              onMouseEnter={() => setActive(i)} onMouseDown={(e) => e.preventDefault()} onClick={() => pick(o)}
              className={cn("flex cursor-pointer items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-sm",
                i === active ? "bg-brand-500/10 text-brand-700" : "text-slate-700",
                o.value === value && "font-semibold")}>
              <Check size={14} className={cn("shrink-0 text-brand-600", o.value === value ? "opacity-100" : "opacity-0")} />
              {o.label}
            </li>
          ))}
        </ul>, document.body)}
    </>
  );
}
