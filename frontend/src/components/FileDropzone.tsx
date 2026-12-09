import { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";
import { cn } from "@/lib/format";

const ACCEPT = [".pdf", ".docx", ".txt"];

export function FileDropzone({ onFiles, maxMb = 20, disabled }: { onFiles: (files: File[]) => void; maxMb?: number; disabled?: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const pick = (list: FileList | null) => {
    if (list?.length) onFiles(Array.from(list));
    if (input.current) input.current.value = "";
  };

  return (
    <div
      role="button" tabIndex={0} aria-label="Upload documents"
      onClick={() => !disabled && input.current?.click()}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); if (!disabled) pick(e.dataTransfer.files); }}
      className={cn(
        "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors",
        "focus-visible:outline-2 focus-visible:outline-brand-600",
        over ? "border-brand-500 bg-brand-50" : "border-slate-300 bg-white hover:border-slate-400 hover:bg-slate-50",
        disabled && "pointer-events-none opacity-60",
      )}
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-brand-600"><UploadCloud size={22} /></div>
      <p className="text-sm font-medium text-slate-900"><span className="text-brand-600">Click to upload</span> or drag and drop</p>
      <p className="mt-1 text-xs text-slate-500">PDF, DOCX or TXT · up to {maxMb} MB each</p>
      <input ref={input} type="file" multiple accept={ACCEPT.join(",")} className="hidden" onChange={(e) => pick(e.target.files)} />
    </div>
  );
}

export function isAcceptedFile(f: File): boolean {
  return ACCEPT.some((ext) => f.name.toLowerCase().endsWith(ext));
}
