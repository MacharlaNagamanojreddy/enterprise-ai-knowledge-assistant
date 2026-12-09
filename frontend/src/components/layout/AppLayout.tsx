import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { BarChart3, FileText, History, Home, Library, LogOut, Menu, MessageSquareText, Moon, ScrollText, Search, Settings, ShieldCheck, Sun, X } from "lucide-react";
import { CommandPalette } from "@/components/CommandPalette";
import { useTheme } from "@/lib/theme";
import { useAuth } from "@/auth/AuthContext";
import { cn, initials } from "@/lib/format";
import { can, ROLE_META } from "@/lib/permissions";
import { Logo } from "./Logo";
import { useEscape } from "@/lib/usePageTitle";

const workspace = [
  { to: "/", label: "Dashboard", icon: Home, end: true },
  { to: "/knowledge-bases", label: "Knowledge Bases", icon: Library },
  { to: "/documents", label: "Documents", icon: FileText },
];
const assistant = [
  { to: "/chat", label: "AI Chat", icon: MessageSquareText },
  { to: "/history", label: "Chat History", icon: History },
];

type Item = (typeof workspace)[number] & { end?: boolean };

function Section({ title, items, onNavigate }: { title: string; items: Item[]; onNavigate?: () => void }) {
  return (
    <div className="mb-6">
      <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">{title}</p>
      <nav className="space-y-0.5" aria-label={title}>
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} onClick={onNavigate}
            className={({ isActive }) => cn(
              "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              isActive ? "bg-gradient-to-r from-brand-500/25 to-brand-500/5 text-white ring-1 ring-inset ring-white/10" : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100",
            )}>
            {({ isActive }) => (<>
              {isActive && <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-brand-500" />}
              <Icon size={18} className={isActive ? "text-brand-400" : "text-slate-500 group-hover:text-slate-300"} />
              {label}
            </>)}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

function Sidebar({ onNavigate, onSearch }: { onNavigate?: () => void; onSearch: () => void }) {
  const { user, logout } = useAuth();
  const { resolved, setTheme } = useTheme();
  const mac = typeof navigator !== "undefined" && /Mac/.test(navigator.platform);
  const role = user ? ROLE_META[user.role] : null;
  return (
    <div className="theme-fixed sidebar-bg flex h-full flex-col">
      <div className="flex h-16 items-center px-5"><Logo dark /></div>
      <div className="px-3 pt-1">
        <button onClick={onSearch} className="flex w-full items-center gap-2.5 rounded-lg bg-white/[0.05] px-3 py-2 text-sm text-slate-400 ring-1 ring-white/[0.08] transition-colors hover:bg-white/[0.08] hover:text-slate-200">
          <Search size={15} /> <span className="flex-1 text-left">Search or ask…</span>
          <kbd className="rounded border border-white/10 px-1.5 text-[10px] font-medium text-slate-400">{mac ? "⌘K" : "Ctrl K"}</kbd>
        </button>
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-4 scroll-thin">
        <Section title="Workspace" items={workspace} onNavigate={onNavigate} />
        <Section title="Assistant" items={assistant} onNavigate={onNavigate} />
        {(can(user, "view_insights") || can(user, "manage_users")) && (
          <Section title="Administration" onNavigate={onNavigate}
            items={[
              ...(can(user, "view_insights") ? [{ to: "/insights", label: "Insights", icon: BarChart3 }] : []),
              ...(can(user, "manage_users") ? [
                { to: "/admin/users", label: "Users & Roles", icon: ShieldCheck },
                { to: "/admin/audit", label: "Audit log", icon: ScrollText },
              ] : []),
            ]} />
        )}
      </div>
      <div className="border-t border-white/[0.06] p-3">
        <div className="mb-2 flex items-center gap-1">
          <NavLink to="/settings" onClick={onNavigate}
            className={({ isActive }) => cn("flex flex-1 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              isActive ? "bg-white/[0.08] text-white" : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100")}>
            <Settings size={18} className="text-slate-500" /> Settings
          </NavLink>
          <button onClick={() => setTheme(resolved === "dark" ? "light" : "dark")}
            aria-label={resolved === "dark" ? "Switch to light mode" : "Switch to dark mode"} title="Toggle theme"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-400 transition-colors hover:bg-white/[0.06] hover:text-white">
            {resolved === "dark" ? <Sun size={17} /> : <Moon size={17} />}
          </button>
        </div>
        <div className="flex items-center gap-3 rounded-xl bg-white/[0.04] px-3 py-2.5 ring-1 ring-white/[0.06]">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#475569] to-[#334155] text-xs font-semibold text-white ring-2 ring-white/10">
            {initials(user?.full_name ?? "?")}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
            {role && (
              <p className="flex items-center gap-1.5 text-xs text-slate-400">
                <span className={cn("h-1.5 w-1.5 rounded-full", role.dot)} />{role.label}
              </p>
            )}
          </div>
          <button onClick={logout} aria-label="Sign out" title="Sign out" className="flex h-9 w-9 items-center justify-center rounded-md text-slate-400 transition-colors hover:bg-white/10 hover:text-white">
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const [palette, setPalette] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  const openPalette = () => { setOpen(false); setPalette(true); };
  const location = useLocation();
  useEffect(() => setOpen(false), [location.pathname]);
  useEscape(open, () => setOpen(false));

  return (
    <div className="relative flex h-full">
      <div className="aurora" aria-hidden><i /><i /><i /></div>
      <aside className="relative z-10 hidden w-64 shrink-0 lg:block"><Sidebar onSearch={openPalette} /></aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-ink/50" onClick={() => setOpen(false)} />
          <aside className="animate-fade-in absolute inset-y-0 left-0 w-72 shadow-xl">
            <button onClick={() => setOpen(false)} aria-label="Close menu" className="absolute right-3 top-3 z-10 flex h-10 w-10 items-center justify-center rounded-md text-slate-300 hover:bg-white/10"><X size={18} /></button>
            <Sidebar onNavigate={() => setOpen(false)} onSearch={openPalette} />
          </aside>
        </div>
      )}

      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="glass glass-strong flex h-14 items-center gap-3 rounded-none border-x-0 border-t-0 px-4 lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Open menu" className="flex h-10 w-10 items-center justify-center rounded-md text-slate-600 hover:bg-slate-100"><Menu size={20} /></button>
          <Logo />
          <button onClick={openPalette} aria-label="Search" className="ml-auto flex h-10 w-10 items-center justify-center rounded-md text-slate-600 hover:bg-slate-100"><Search size={19} /></button>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto"><div key={location.pathname} className="animate-fade-in h-full"><Outlet /></div></main>
      </div>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </div>
  );
}

export function PageContainer({ children, wide = false }: { children: React.ReactNode; wide?: boolean }) {
  return <div className={cn("mx-auto px-4 py-6 sm:px-8 sm:py-8", wide ? "max-w-7xl" : "max-w-6xl")}>{children}</div>;
}
