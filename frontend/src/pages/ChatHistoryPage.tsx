import { useState } from "react";
import { Link } from "react-router-dom";
import { MessageSquareText, Pencil, Search, Trash2 } from "lucide-react";
import { chatApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { Conversation } from "@/api/types";
import { useAsync } from "@/lib/useAsync";
import { timeAgo } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button, ButtonLink, IconButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Field";
import { ConfirmDialog, Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";

export function ChatHistoryPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(chatApi.list);
  const [query, setQuery] = useState("");
  const [renaming, setRenaming] = useState<Conversation>();
  const [title, setTitle] = useState("");
  const [deleting, setDeleting] = useState<Conversation>();
  const [busy, setBusy] = useState(false);

  const q = query.toLowerCase();
  const shown = (data ?? []).filter((c) => c.title.toLowerCase().includes(q) || c.last_message_preview?.toLowerCase().includes(q));

  const rename = async () => {
    if (!renaming) return;
    setBusy(true);
    try { await chatApi.rename(renaming.id, title); toast.success("Conversation renamed"); setRenaming(undefined); reload(true); }
    catch (e) { toast.error(getErrorMessage(e)); }
    finally { setBusy(false); }
  };
  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try { await chatApi.remove(deleting.id); toast.success("Conversation deleted"); setDeleting(undefined); reload(true); }
    catch (e) { toast.error(getErrorMessage(e)); }
    finally { setBusy(false); }
  };

  return (
    <PageContainer>
      <PageHeader title="Chat history" description="Revisit, rename or remove past conversations."
        actions={<ButtonLink to="/chat" icon={<MessageSquareText size={16} />}>New chat</ButtonLink>} />
      {error && <div className="mb-4"><ErrorState message={error} onRetry={() => reload()} /></div>}

      {(data?.length ?? 0) > 0 && (
        <div className="relative mb-4 max-w-sm">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search conversations" aria-label="Search conversations"
            className="h-9 w-full rounded-lg border-0 bg-white pl-9 pr-3 text-sm shadow-sm ring-1 ring-slate-300 outline-none focus:ring-2 focus:ring-brand-600" />
        </div>
      )}

      <Card>
        {error ? null : loading ? <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}</div>
          : data?.length === 0 ? <EmptyState icon={<MessageSquareText size={22} />} title="No conversations yet"
              description="Questions you ask in AI Chat are saved here with their answers and sources."
              action={<ButtonLink to="/chat">Ask your first question</ButtonLink>} />
          : shown.length === 0 ? <p className="py-12 text-center text-sm text-slate-500">No conversations match “{query}”.</p>
          : (
            <ul className="divide-y divide-slate-100">
              {shown.map((c) => (
                <li key={c.id} className="group flex items-center gap-4 px-5 py-4 hover:bg-slate-50/70">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-500"><MessageSquareText size={17} /></div>
                  <Link to={`/chat/${c.id}`} className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <p className="line-clamp-2 text-sm font-medium text-slate-900 group-hover:text-brand-700">{c.title}</p>
                      {c.knowledge_base_name && <Badge tone="blue" className="shrink-0">{c.knowledge_base_name}</Badge>}
                    </div>
                    <p className="mt-0.5 truncate text-sm text-slate-500">{c.last_message_preview ?? "No messages yet"}</p>
                  </Link>
                  <div className="hidden shrink-0 text-right text-xs text-slate-500 sm:block">
                    <p>{timeAgo(c.updated_at)}</p>
                    <p className="mt-0.5">{c.message_count} messages</p>
                  </div>
                  <div className="flex shrink-0 gap-1 opacity-60 group-hover:opacity-100">
                    <IconButton label={`Rename ${c.title}`} onClick={() => { setRenaming(c); setTitle(c.title); }}><Pencil size={15} /></IconButton>
                    <IconButton label={`Delete ${c.title}`} onClick={() => setDeleting(c)} className="hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></IconButton>
                  </div>
                </li>
              ))}
            </ul>
          )}
      </Card>

      <Modal open={!!renaming} onClose={() => setRenaming(undefined)} title="Rename conversation"
        footer={<><Button variant="secondary" onClick={() => setRenaming(undefined)}>Cancel</Button>
          <Button loading={busy} disabled={!title.trim()} onClick={rename}>Save</Button></>}>
        <Input label="Title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && title.trim() && rename()} />
      </Modal>
      <ConfirmDialog open={!!deleting} loading={busy} onClose={() => setDeleting(undefined)} onConfirm={remove}
        title="Delete this conversation?" description={`“${deleting?.title}” and all its messages will be permanently deleted.`} />
    </PageContainer>
  );
}
