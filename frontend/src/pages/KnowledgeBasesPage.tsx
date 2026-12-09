import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Library, MoreHorizontal, Plus, Search } from "lucide-react";
import { kbApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { KnowledgeBase } from "@/api/types";
import { useAsync } from "@/lib/useAsync";
import { cn, plural, timeAgo } from "@/lib/format";
import { can } from "@/lib/permissions";
import { useAuth } from "@/auth/AuthContext";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Textarea } from "@/components/ui/Field";
import { ConfirmDialog, Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";

export function KnowledgeBaseFormModal({ open, onClose, initial, onSaved }: {
  open: boolean; onClose: () => void; initial?: KnowledgeBase; onSaved: (kb: KnowledgeBase) => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError(undefined);
    try {
      const kb = initial
        ? await kbApi.update(initial.id, { name, description: description.trim() || null })
        : await kbApi.create(name, description);
      onSaved(kb);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={initial ? "Edit knowledge base" : "New knowledge base"}
      description="Group related documents so questions can be scoped to them.">
      <form onSubmit={save} className="space-y-4">
        {error && <ErrorState message={error} />}
        <Input label="Name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder="e.g. HR Policies" required />
        <Textarea label="Description" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000}
          placeholder="What kind of documents live here? (optional)" />
        <div className="-mx-5 mt-5 flex justify-end gap-2 rounded-b-xl border-t border-slate-100 bg-slate-50/60 px-5 py-3">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={!name.trim()}>{initial ? "Save changes" : "Create"}</Button>
        </div>
      </form>
    </Modal>
  );
}

const ACCENTS = [
  "from-brand-500 to-indigo-500 text-brand-600 bg-brand-50",
  "from-emerald-500 to-teal-500 text-emerald-600 bg-emerald-50",
  "from-amber-500 to-orange-500 text-amber-600 bg-amber-50",
  "from-violet-500 to-fuchsia-500 text-violet-600 bg-violet-50",
  "from-sky-500 to-cyan-500 text-sky-600 bg-sky-50",
  "from-rose-500 to-pink-500 text-rose-600 bg-rose-50",
];
function accentFor(id: string) {
  let h = 0;
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return ACCENTS[h % ACCENTS.length]!;
}

function KbCard({ kb, onEdit, onDelete, manage }: { kb: KnowledgeBase; onEdit: () => void; onDelete: () => void; manage: boolean }) {
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!menu) return;
    const close = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !menuRef.current?.contains(e.target as Node)) setMenu(false);
    };
    document.addEventListener("keydown", close);
    document.addEventListener("mousedown", close);
    return () => { document.removeEventListener("keydown", close); document.removeEventListener("mousedown", close); };
  }, [menu]);
  const accent = accentFor(kb.id);
  const [from, to, text, bg] = accent.split(" ");
  return (
    <Card className="group relative flex flex-col overflow-hidden p-5 card-lift">
      <div className={cn("absolute inset-x-0 top-0 h-1 bg-gradient-to-r", from, to)} />
      <div className="flex items-start justify-between">
        <div className={cn("flex h-10 w-10 items-center justify-center rounded-xl", bg, text)}><Library size={20} /></div>
        {manage && <div ref={menuRef} className="relative z-10">
          <button aria-label={`Actions for ${kb.name}`} onClick={() => setMenu((m) => !m)} aria-expanded={menu} aria-haspopup="menu"
            className="flex h-9 w-9 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100 hover:text-slate-700"><MoreHorizontal size={18} /></button>
          {menu && (
            <div className="animate-fade-in absolute right-0 z-10 mt-1 w-36 rounded-lg bg-white py-1 shadow-lg ring-1 ring-slate-200">
              <button onClick={() => { setMenu(false); onEdit(); }} className="block w-full px-3 py-1.5 text-left text-sm text-slate-700 hover:bg-slate-50">Rename</button>
              <button onClick={() => { setMenu(false); onDelete(); }} className="block w-full px-3 py-1.5 text-left text-sm text-red-600 hover:bg-red-50">Delete</button>
            </div>
          )}
        </div>}
      </div>
      <Link to={`/knowledge-bases/${kb.id}`} className="mt-4 after:absolute after:inset-0 after:content-['']">
        <h3 className="text-base font-semibold text-slate-900">{kb.name}</h3>
      </Link>
      <p className="mt-1 line-clamp-2 min-h-10 text-sm text-slate-500">{kb.description || "No description"}</p>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500">
        <span className="whitespace-nowrap font-medium text-slate-700">{plural(kb.document_count, "document")}</span>
        <span className="whitespace-nowrap">{kb.created_by ? `by ${kb.created_by} · ` : ""}{timeAgo(kb.updated_at)}</span>
      </div>
    </Card>
  );
}

export function KnowledgeBasesPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const { user } = useAuth();
  const manage = can(user, "manage_knowledge_bases");
  const { data, error, loading, reload } = useAsync(kbApi.list);
  const [query, setQuery] = useState("");
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<KnowledgeBase>();
  const [deleting, setDeleting] = useState<KnowledgeBase>();
  const [busy, setBusy] = useState(false);

  const filtered = (data ?? []).filter((kb) => kb.name.toLowerCase().includes(query.toLowerCase()));

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await kbApi.remove(deleting.id);
      toast.success(`Deleted “${deleting.name}”`);
      setDeleting(undefined);
      reload(true);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <PageContainer>
      <PageHeader title="Knowledge bases" description="Shared collections of company documents that everyone's questions draw from."
        actions={manage ? <Button icon={<Plus size={16} />} onClick={() => setCreating(true)}>New knowledge base</Button> : undefined} />

      {error && <div className="mb-4"><ErrorState message={error} onRetry={() => reload()} /></div>}

      {(data?.length ?? 0) > 0 && (
        <div className="relative mb-5 max-w-xs">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search knowledge bases" aria-label="Search knowledge bases"
            className="h-9 w-full rounded-lg border-0 bg-white pl-9 pr-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-44 rounded-xl" />)}</div>
      ) : error ? null : data && data.length === 0 ? (
        <Card><EmptyState icon={<Library size={22} />} title={manage ? "Create your first knowledge base" : "No knowledge bases yet"}
          description={manage ? "A knowledge base is a collection of documents, like “HR Policies” or “Engineering Handbook”."
            : "A manager or admin needs to create one before documents can be added."}
          action={manage ? <Button icon={<Plus size={16} />} onClick={() => setCreating(true)}>New knowledge base</Button> : undefined} /></Card>
      ) : filtered.length === 0 ? (
        <p className="py-10 text-center text-sm text-slate-500">No knowledge bases match “{query}”.</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((kb) => <KbCard key={kb.id} kb={kb} manage={manage} onEdit={() => setEditing(kb)} onDelete={() => setDeleting(kb)} />)}
        </div>
      )}

      {creating && <KnowledgeBaseFormModal open onClose={() => setCreating(false)}
        onSaved={(kb) => { setCreating(false); toast.success("Knowledge base created"); navigate(`/knowledge-bases/${kb.id}`); }} />}
      {editing && <KnowledgeBaseFormModal open initial={editing} onClose={() => setEditing(undefined)}
        onSaved={() => { setEditing(undefined); toast.success("Changes saved"); reload(true); }} />}
      <ConfirmDialog open={!!deleting} loading={busy} onClose={() => setDeleting(undefined)} onConfirm={remove}
        title={`Delete “${deleting?.name}”?`}
        description={`This permanently deletes the knowledge base and its ${deleting?.document_count ?? 0} document(s). Conversations are kept. This can't be undone.`} />
    </PageContainer>
  );
}
