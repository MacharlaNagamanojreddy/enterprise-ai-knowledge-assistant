import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ChevronRight, FileText, Lock, MessageSquareText, Pencil, Trash2 } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { can } from "@/lib/permissions";
import { RoleBadge } from "@/components/ui/RoleBadge";
import { chatApi, documentApi, kbApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { DocumentItem } from "@/api/types";
import { useAsync, usePolling } from "@/lib/useAsync";
import { plural } from "@/lib/format";
import { PageContainer } from "@/components/layout/AppLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Modal";
import { EmptyState, ErrorState } from "@/components/ui/EmptyState";
import { FullPageSpinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { DocumentTable } from "@/components/DocumentTable";
import { FileDropzone, isAcceptedFile } from "@/components/FileDropzone";
import { KnowledgeBaseFormModal } from "./KnowledgeBasesPage";

interface UploadRow { name: string; progress: number; error?: string }

export function KnowledgeBaseDetailPage() {
  const { kbId = "" } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const manage = can(user, "manage_knowledge_bases");
  const upload = can(user, "upload_documents");
  const kb = useAsync(() => kbApi.get(kbId), [kbId]);
  const docs = useAsync(() => kbApi.documents(kbId), [kbId]);
  const [uploads, setUploads] = useState<UploadRow[]>([]);
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState<{ kind: "kb" } | { kind: "doc"; doc: DocumentItem }>();
  const [busy, setBusy] = useState(false);

  const inFlight = (docs.data ?? []).some((d) => d.status === "pending" || d.status === "processing");
  usePolling(() => { docs.reload(true); kb.reload(true); }, inFlight);

  const uploadFiles = async (files: File[]) => {
    const accepted = files.filter(isAcceptedFile);
    files.filter((f) => !isAcceptedFile(f)).forEach((f) => toast.error(`${f.name}: only PDF, DOCX and TXT are supported`));
    for (const file of accepted) {
      setUploads((u) => [...u, { name: file.name, progress: 0 }]);
      const update = (patch: Partial<UploadRow>) =>
        setUploads((u) => u.map((r) => (r.name === file.name ? { ...r, ...patch } : r)));
      try {
        await kbApi.upload(kbId, file, (p) => update({ progress: p }));
        setUploads((u) => u.filter((r) => r.name !== file.name));
        toast.success(`${file.name} uploaded — processing started`);
      } catch (e) {
        update({ error: getErrorMessage(e) });
      }
      docs.reload(true);
    }
    kb.reload(true);
  };

  const reprocess = async (d: DocumentItem) => {
    try { await documentApi.reprocess(d.id); toast.info(`Reprocessing ${d.filename}`); docs.reload(true); }
    catch (e) { toast.error(getErrorMessage(e)); }
  };

  const doConfirm = async () => {
    if (!confirm) return;
    setBusy(true);
    try {
      if (confirm.kind === "kb") {
        await kbApi.remove(kbId);
        toast.success("Knowledge base deleted");
        navigate("/knowledge-bases");
        return;
      }
      await documentApi.remove(confirm.doc.id);
      toast.success(`Deleted ${confirm.doc.filename}`);
      docs.reload(true); kb.reload(true);
      setConfirm(undefined);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const askQuestions = async () => {
    try { const c = await chatApi.create(kbId); navigate(`/chat/${c.id}`); }
    catch (e) { toast.error(getErrorMessage(e)); }
  };

  if (kb.loading && !kb.data) return <FullPageSpinner />;
  if (kb.error) return <PageContainer><ErrorState message={kb.error} onRetry={() => kb.reload()} /></PageContainer>;
  const k = kb.data!;
  const readyCount = (docs.data ?? []).filter((d) => d.status === "ready").length;

  return (
    <PageContainer>
      <PageHeader title={k.name} description={k.description ?? undefined}
        breadcrumb={<span className="flex items-center gap-1"><Link to="/knowledge-bases" className="hover:text-slate-700">Knowledge bases</Link><ChevronRight size={14} /><span className="text-slate-700">{k.name}</span></span>}
        actions={<>
          {manage && <>
            <Button variant="secondary" size="sm" icon={<Pencil size={14} />} onClick={() => setEditing(true)}>Edit</Button>
            <Button variant="secondary" size="sm" icon={<Trash2 size={14} />} onClick={() => setConfirm({ kind: "kb" })}>Delete</Button>
          </>}
          <Button size="sm" icon={<MessageSquareText size={14} />} onClick={askQuestions} disabled={readyCount === 0}
            title={readyCount === 0 ? "Upload a document and wait for it to be ready" : undefined}>Ask questions</Button>
        </>} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-4">
          {upload ? <FileDropzone onFiles={uploadFiles} /> : (
            <Card className="flex gap-3 p-4 text-sm text-slate-600">
              <Lock size={18} className="mt-0.5 shrink-0 text-slate-500" />
              <div>
                <p className="font-medium text-slate-900">Read-only access</p>
                <p className="mt-1">Your role {user && <RoleBadge role={user.role} className="mx-0.5 align-middle" />} can browse and ask questions. Ask an admin for Member access to upload documents.</p>
              </div>
            </Card>
          )}
          {uploads.length > 0 && (
            <Card className="divide-y divide-slate-100">
              {uploads.map((u) => (
                <div key={u.name} className="px-4 py-3">
                  <div className="flex justify-between text-sm"><span className="truncate font-medium text-slate-700">{u.name}</span>{!u.error && <span className="text-slate-500">{u.progress}%</span>}</div>
                  {u.error ? (
                    <div className="mt-1 flex items-start justify-between gap-2 text-xs text-red-600">
                      <span>{u.error}</span>
                      <button className="shrink-0 font-medium hover:underline" onClick={() => setUploads((x) => x.filter((r) => r.name !== u.name))}>Dismiss</button>
                    </div>
                  ) : (
                    <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-brand-600 transition-all" style={{ width: `${u.progress}%` }} /></div>
                  )}
                </div>
              ))}
            </Card>
          )}
          <Card className="p-4 text-sm text-slate-600">
            <p className="font-medium text-slate-900">How processing works</p>
            <p className="mt-1">Each file is read, split into overlapping passages and embedded for semantic search. When it shows <span className="font-medium text-emerald-700">Ready</span>, it can answer questions.</p>
          </Card>
        </div>

        <Card className="min-w-0 lg:col-span-2">
          <CardHeader title="Documents" description={`${plural(docs.data?.length ?? 0, "file")} · ${readyCount} ready`} />
          {docs.error ? <div className="p-5"><ErrorState message={docs.error} onRetry={() => docs.reload()} /></div>
            : docs.loading && !docs.data ? <div className="flex justify-center p-10"><FullPageSpinner /></div>
            : docs.data!.length === 0 ? <EmptyState icon={<FileText size={22} />} title="No documents in this knowledge base"
                description="Upload PDF, DOCX or TXT files on the left to make them searchable." />
            : <DocumentTable docs={docs.data!} onReprocess={reprocess} onDelete={(doc) => setConfirm({ kind: "doc", doc })} />}
        </Card>
      </div>

      {editing && <KnowledgeBaseFormModal open initial={k} onClose={() => setEditing(false)}
        onSaved={(updated) => { setEditing(false); kb.setData({ ...k, ...updated }); toast.success("Changes saved"); }} />}
      <ConfirmDialog open={!!confirm} loading={busy} onClose={() => setConfirm(undefined)} onConfirm={doConfirm}
        title={confirm?.kind === "kb" ? `Delete “${k.name}”?` : `Delete ${confirm?.kind === "doc" ? confirm.doc.filename : ""}?`}
        description={confirm?.kind === "kb"
          ? "All documents and their indexed passages in this knowledge base will be permanently deleted. Conversations are kept."
          : "The file and its indexed passages will be permanently deleted. Past answers that cited it keep their text."} />
    </PageContainer>
  );
}
