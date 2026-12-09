import { RotateCw, Trash2 } from "lucide-react";
import type { DocumentItem } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { canManageDocument } from "@/lib/permissions";
import { formatBytes, timeAgo } from "@/lib/format";
import { FileTypeIcon, StatusBadge } from "@/components/ui/Badge";
import { IconButton } from "@/components/ui/Button";

interface Props {
  docs: DocumentItem[];
  kbNames?: Record<string, string>;
  onReprocess: (d: DocumentItem) => void;
  onDelete: (d: DocumentItem) => void;
}

function Actions({ d, onReprocess, onDelete }: { d: DocumentItem } & Pick<Props, "onReprocess" | "onDelete">) {
  return (
    <div className="flex justify-end gap-1">
      {(d.status === "failed" || d.status === "ready") && (
        <IconButton label={`Reprocess ${d.filename}`} onClick={() => onReprocess(d)}><RotateCw size={15} /></IconButton>
      )}
      <IconButton label={`Delete ${d.filename}`} onClick={() => onDelete(d)} className="hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></IconButton>
    </div>
  );
}

export function DocumentTable({ docs, kbNames, onReprocess, onDelete }: Props) {
  const { user } = useAuth();

  return (
    <>
      {/* Phones: stacked cards */}
      <ul className="divide-y divide-slate-100 md:hidden">
        {docs.map((d) => (
          <li key={d.id} className="flex gap-3 px-4 py-3">
            <FileTypeIcon name={d.filename} />
            <div className="min-w-0 flex-1">
              <p className="break-words text-sm font-medium text-slate-900">{d.filename}</p>
              <p className="mt-0.5 text-xs text-slate-500">
                {formatBytes(d.size_bytes)} · {timeAgo(d.created_at)}
                {kbNames && ` · ${kbNames[d.knowledge_base_id] ?? "—"}`}
              </p>
              <div className="mt-2"><StatusBadge status={d.status} /></div>
              {d.error_message && <p className="mt-1 text-xs text-red-600">{d.error_message}</p>}
            </div>
            {canManageDocument(user, d) && <Actions d={d} onReprocess={onReprocess} onDelete={onDelete} />}
          </li>
        ))}
      </ul>

      {/* Tablet and up: table. `relative` keeps the sr-only header from widening the page. */}
      <div className="relative hidden overflow-x-auto md:block">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs font-medium uppercase tracking-wide text-slate-500">
              <th className="px-5 py-3 font-medium">Document</th>
              {kbNames && <th className="hidden px-3 py-3 font-medium lg:table-cell">Knowledge base</th>}
              <th className="px-3 py-3 font-medium">Status</th>
              <th className="hidden px-3 py-3 text-right font-medium xl:table-cell">Chunks</th>
              <th className="px-3 py-3 font-medium">Uploaded</th>
              <th className="sticky right-0 w-24 bg-white px-4 py-3"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {docs.map((d) => (
              <tr key={d.id} className="group hover:bg-slate-50/70">
                <td className="px-5 py-3">
                  <div className="flex items-center gap-3">
                    <FileTypeIcon name={d.filename} />
                    <div className="min-w-0">
                      <p className="max-w-[14rem] truncate font-medium text-slate-900 xl:max-w-xs" title={d.filename}>{d.filename}</p>
                      <p className="text-xs text-slate-500">{formatBytes(d.size_bytes)}</p>
                    </div>
                  </div>
                </td>
                {kbNames && <td className="hidden px-3 py-3 text-slate-600 lg:table-cell">{kbNames[d.knowledge_base_id] ?? "—"}</td>}
                <td className="px-3 py-3">
                  <StatusBadge status={d.status} />
                  {d.error_message && <p className="mt-1 max-w-[14rem] text-xs text-red-600">{d.error_message}</p>}
                </td>
                <td className="hidden px-3 py-3 text-right tabular-nums text-slate-600 xl:table-cell">{d.status === "ready" ? d.chunk_count : "—"}</td>
                <td className="whitespace-nowrap px-3 py-3 text-slate-500">
                  {timeAgo(d.created_at)}
                  {d.uploaded_by && <p className="max-w-[10rem] truncate text-xs text-slate-500">by {d.uploaded_by}</p>}
                </td>
                <td className="sticky right-0 bg-white px-4 py-3 group-hover:bg-slate-50">
                  {canManageDocument(user, d) && <Actions d={d} onReprocess={onReprocess} onDelete={onDelete} />}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
