import { Loader2 } from "lucide-react";

export function Spinner({ size = 20, label = "Loading" }: { size?: number; label?: string }) {
  return <Loader2 size={size} className="animate-spin text-slate-500" aria-label={label} role="status" />;
}

export function FullPageSpinner() {
  return <div className="flex h-full items-center justify-center"><Spinner size={28} /></div>;
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-slate-200/70 ${className}`} />;
}
