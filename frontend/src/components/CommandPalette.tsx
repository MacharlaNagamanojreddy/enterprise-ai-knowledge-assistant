import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BarChart3, CornerDownLeft, FileText, History, Home, Library, MessageSquareText, Moon, ScrollText,
  Search, Settings, ShieldCheck, Sparkles, Sun,
} from "lucide-react";
import { chatApi, documentApi, kbApi } from "@/api/endpoints";
import type { Conversation, DocumentItem, KnowledgeBase, Permission } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { can } from "@/lib/permissions";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/format";

interface Item {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: React.ReactNode;
  run: () => void;
}

const PAGES: { label: string; to: string; icon: React.ReactNode; perm?: Permission; keywords?: string }[] = [
  { label: "Dashboard", to: "/", icon: <Home size={16} /> },
  { label: "Knowledge bases", to: "/knowledge-bases", icon: <Library size={16} /> },
  { label: "Documents", to: "/documents", icon: <FileText size={16} />, keywords: "files uploads" },
  { label: "New chat", to: "/chat", icon: <MessageSquareText size={16} />, keywords: "ask question ai" },
  { label: "Chat history", to: "/history", icon: <History size={16} /> },
  { label: "Insights", to: "/insights", icon: <BarChart3 size={16} />, perm: "view_insights", keywords: "analytics gaps feedback" },
  { label: "Users & roles", to: "/admin/users", icon: <ShieldCheck size={16} />, perm: "manage_users", keywords: "admin permissions" },
  { label: "Audit log", to: "/admin/audit", icon: <ScrollText size={16} />, perm: "manage_users", keywords: "security events" },
  { label: "Settings", to: "/settings", icon: <Settings size={16} /> },
];

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { resolved, setTheme } = useTheme();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [data, setData] = useState<{ kbs: KnowledgeBase[]; docs: DocumentItem[]; chats: Conversation[] }>();
  const input = useRef<HTMLInputElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    opener.current = document.activeElement as HTMLElement | null;
    setQuery(""); setActive(0);
    setTimeout(() => input.current?.focus(), 0);
    Promise.all([kbApi.list(), documentApi.list(), chatApi.list()])
      .then(([kbs, docs, chats]) => setData({ kbs, docs, chats }))
      .catch(() => setData({ kbs: [], docs: [], chats: [] }));
    return () => opener.current?.focus?.();
  }, [open]);

  const items = useMemo<Item[]>(() => {
    const q = query.trim().toLowerCase();
    const match = (...texts: (string | undefined)[]) => !q || texts.some((t) => t?.toLowerCase().includes(q));
    const go = (to: string) => () => { navigate(to); onClose(); };
    const out: Item[] = [];
    if (q) {
      out.push({ id: "ask", group: "Ask", label: `Ask AI: “${query.trim()}”`, hint: "Answer from your documents",
        icon: <Sparkles size={16} />, run: () => { navigate("/chat", { state: { ask: query.trim() } }); onClose(); } });
    }
    PAGES.filter((p) => !p.perm || can(user, p.perm)).filter((p) => match(p.label, p.keywords))
      .forEach((p) => out.push({ id: `page-${p.to}`, group: "Go to", label: p.label, icon: p.icon, run: go(p.to) }));
    const toggle = resolved === "dark" ? "light" : "dark";
    if (match("theme dark light mode appearance", `${toggle} mode`)) {
      out.push({ id: "theme", group: "Preferences", label: `Switch to ${toggle} mode`, icon: toggle === "dark" ? <Moon size={16} /> : <Sun size={16} />,
        run: () => { setTheme(toggle); onClose(); } });
    }
    if (data && q) {
      data.kbs.filter((k) => match(k.name, k.description ?? "")).slice(0, 4).forEach((k) =>
        out.push({ id: `kb-${k.id}`, group: "Knowledge bases", label: k.name, hint: `${k.document_count} documents`, icon: <Library size={16} />, run: go(`/knowledge-bases/${k.id}`) }));
      data.docs.filter((d) => match(d.filename)).slice(0, 5).forEach((d) =>
        out.push({ id: `doc-${d.id}`, group: "Documents", label: d.filename, hint: d.status, icon: <FileText size={16} />, run: go(`/knowledge-bases/${d.knowledge_base_id}`) }));
      data.chats.filter((c) => match(c.title, c.last_message_preview ?? "")).slice(0, 5).forEach((c) =>
        out.push({ id: `chat-${c.id}`, group: "Conversations", label: c.title, icon: <MessageSquareText size={16} />, run: go(`/chat/${c.id}`) }));
    }
    return out;
  }, [query, data, user, resolved, navigate, onClose, setTheme]);

  useEffect(() => { setActive(0); }, [query]);

  if (!open) return null;
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") { e.preventDefault(); onClose(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(items.length - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); items[active]?.run(); }
  };

  let lastGroup = "";
  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center px-4 pt-[12vh]" role="dialog" aria-modal="true" aria-label="Command palette">
      <div className="absolute inset-0 bg-ink/40 backdrop-blur-[2px]" onClick={onClose} />
      <div className="animate-fade-in relative w-full max-w-xl overflow-hidden glass glass-strong rounded-2xl shadow-2xl" onKeyDown={onKey}>
        <div className="flex items-center gap-3 border-b border-slate-100 px-4">
          <Search size={18} className="shrink-0 text-slate-500" />
          <input ref={input} value={query} onChange={(e) => setQuery(e.target.value)} role="combobox" aria-expanded="true"
            aria-controls="palette-list" aria-activedescendant={items[active] ? `palette-${items[active]!.id}` : undefined}
            placeholder="Search or ask a question…" className="h-14 flex-1 bg-transparent text-[15px] text-slate-900 outline-none placeholder:text-slate-500" />
          <kbd className="hidden rounded-md border border-slate-200 px-1.5 py-0.5 text-[11px] text-slate-500 sm:block">esc</kbd>
        </div>
        <ul id="palette-list" role="listbox" className="max-h-[50vh] overflow-y-auto p-2 scroll-thin">
          {items.length === 0 && <li className="px-3 py-8 text-center text-sm text-slate-500">No results</li>}
          {items.map((it, i) => {
            const header = it.group !== lastGroup ? it.group : null;
            lastGroup = it.group;
            return (
              <li key={it.id} role="presentation">
                {header && <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{header}</p>}
                <button id={`palette-${it.id}`} role="option" aria-selected={i === active} onMouseMove={() => setActive(i)} onClick={it.run}
                  className={cn("flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm",
                    i === active ? "bg-brand-50 text-brand-700" : "text-slate-700")}>
                  <span className={i === active ? "text-brand-600" : "text-slate-500"}>{it.icon}</span>
                  <span className="min-w-0 flex-1 truncate">{it.label}</span>
                  {it.hint && <span className="shrink-0 text-xs text-slate-500">{it.hint}</span>}
                  {i === active && <CornerDownLeft size={14} className="shrink-0 text-brand-600" />}
                </button>
              </li>
            );
          })}
        </ul>
        <div className="flex gap-4 border-t border-slate-100 px-4 py-2 text-[11px] text-slate-500">
          <span>↑↓ to navigate</span><span>↵ to open</span><span>esc to close</span>
        </div>
      </div>
    </div>
  );
}
