import { forwardRef } from "react";
import { Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/format";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "inverse" | "inverseGhost";
type Size = "sm" | "md";

const variants: Record<Variant, string> = {
  primary: "btn-primary text-white disabled:opacity-60",
  secondary: "bg-white text-slate-700 ring-1 ring-inset ring-slate-300 shadow-sm hover:bg-slate-50",
  ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
  danger: "bg-red-600 text-white shadow-sm hover:bg-red-700 disabled:bg-red-600/60",
  // For dark surfaces (hero banners)
  // Fixed colours: these sit on always-dark surfaces in both themes.
  inverse: "bg-[#ffffff] text-[#0f172a] shadow-sm hover:bg-[#eff5ff]",
  inverseGhost: "bg-white/10 text-white ring-1 ring-inset ring-white/20 hover:bg-white/20",
};
const sizes: Record<Size, string> = { sm: "h-8 px-3 text-sm gap-1.5", md: "h-10 px-4 text-sm gap-2" };

interface Props extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: React.ReactNode;
}

export function buttonClasses(variant: Variant = "primary", size: Size = "md", className?: string) {
  return cn(
    "inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-lg font-medium transition-all duration-150",
    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
    "disabled:cursor-not-allowed disabled:opacity-70",
    variants[variant], sizes[size], className,
  );
}

/** A router link styled as a button: one focusable element, no <button> inside <a>. */
export function ButtonLink({ to, variant, size, icon, className, children }: {
  to: string; variant?: Variant; size?: Size; icon?: React.ReactNode; className?: string; children: React.ReactNode;
}) {
  return <Link to={to} className={buttonClasses(variant, size, className)}>{icon}{children}</Link>;
}

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", size = "md", loading, icon, className, children, disabled, ...rest }, ref,
) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cn(
        "inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-lg font-medium transition-all duration-150",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
        "disabled:cursor-not-allowed disabled:opacity-70",
        variants[variant], sizes[size], className,
      )}
      {...rest}
    >
      {loading ? <Loader2 size={16} className="animate-spin" /> : icon}
      {children}
    </button>
  );
});

export function IconButton({ label, className, ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button
      aria-label={label}
      title={label}
      className={cn(
        "inline-flex h-10 w-10 items-center justify-center rounded-md text-slate-500 transition-colors md:h-8 md:w-8",
        "hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-brand-600",
        className,
      )}
      {...rest}
    />
  );
}
