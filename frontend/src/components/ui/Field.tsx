import { forwardRef, useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { cn } from "@/lib/format";

const base =
  "block w-full rounded-lg border-0 glass-input px-3 py-2 text-sm text-slate-900 shadow-sm ring-1 ring-inset " +
  "ring-slate-300 placeholder:text-slate-500 focus:ring-2 focus:ring-inset focus:ring-brand-600 outline-none";

interface FieldProps { label: string; error?: string; hint?: string }

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & FieldProps>(
  function Input({ label, error, hint, className, type, ...rest }, ref) {
    const id = useId();
    const [reveal, setReveal] = useState(false);
    const isPassword = type === "password";
    return (
      <div className={className}>
        <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-700">{label}</label>
        <div className="relative">
          <input
            ref={ref} id={id} type={isPassword && reveal ? "text" : type}
            aria-invalid={!!error} aria-describedby={error || hint ? `${id}-msg` : undefined}
            className={cn(base, "h-10", isPassword && "pr-11", error && "ring-red-400 focus:ring-red-500")} {...rest}
          />
          {isPassword && (
            <button type="button" onClick={() => setReveal((r) => !r)} aria-label={reveal ? "Hide password" : "Show password"}
              className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-lg text-slate-500 hover:text-slate-800 focus-visible:outline-2 focus-visible:outline-brand-600">
              {reveal ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          )}
        </div>
        {(error || hint) && (
          <p id={`${id}-msg`} className={cn("mt-1.5 text-xs", error ? "text-red-600" : "text-slate-500")}>{error || hint}</p>
        )}
      </div>
    );
  },
);

export function Textarea({ label, error, hint, className, ...rest }: React.TextareaHTMLAttributes<HTMLTextAreaElement> & FieldProps) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-700">{label}</label>
      <textarea id={id} aria-invalid={!!error} className={cn(base, "min-h-20 resize-y", error && "ring-red-400")} {...rest} />
      {(error || hint) && <p className={cn("mt-1.5 text-xs", error ? "text-red-600" : "text-slate-500")}>{error || hint}</p>}
    </div>
  );
}

export function Select({ label, children, className, ...rest }: React.SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-700">{label}</label>
      <select id={id} className={cn(base, "h-10 pr-8")} {...rest}>{children}</select>
    </div>
  );
}
