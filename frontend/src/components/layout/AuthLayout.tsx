import { CheckCircle2, Sparkles } from "lucide-react";
import { Logo } from "./Logo";

const points = [
  "Answers grounded in your own documents",
  "Every claim linked to its source and page",
  "Honest when the answer isn't in your files",
];

export function AuthLayout({ title, subtitle, children, footer }: {
  title: string; subtitle: string; children: React.ReactNode; footer: React.ReactNode;
}) {
  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative flex flex-col justify-center overflow-hidden px-4 py-12 sm:px-12">
        <div className="aurora !absolute" aria-hidden><i /><i /><i /></div>
        <div className="relative z-10 mx-auto w-full max-w-sm">
          <div className="animate-pop-in"><Logo /></div>
          <div className="glass glass-strong animate-pop-in delay-1 mt-8 rounded-3xl p-7 shadow-xl">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
            <p className="mt-2 text-sm text-slate-500">{subtitle}</p>
            <div className="auth-stagger mt-7">{children}</div>
          </div>
          <p className="animate-pop-in delay-3 mt-6 text-center text-sm text-slate-500">{footer}</p>
        </div>
      </div>

      <div className="theme-fixed surface-dark relative hidden overflow-hidden lg:block">
        <div className="aurora !absolute" aria-hidden><i /><i /><i /></div>
        <div className="animate-grid absolute inset-0 opacity-[0.08] [background-image:linear-gradient(to_right,white_1px,transparent_1px),linear-gradient(to_bottom,white_1px,transparent_1px)] [background-size:40px_40px]" />
        <div className="relative flex h-full flex-col justify-center px-16">
          <p className="animate-pop-in inline-flex items-center gap-2 text-sm font-medium text-brand-200">
            <Sparkles size={16} className="pulse-ring rounded-full" /> Enterprise knowledge, answered
          </p>
          <h2 className="animate-pop-in delay-1 mt-3 max-w-md text-4xl font-bold leading-tight tracking-tight">
            <span className="shimmer-text">Ask your company's documents</span>
            <span className="text-white"> — and see exactly where each answer comes from.</span>
          </h2>
          <ul className="mt-8 space-y-3">
            {points.map((p, i) => (
              <li key={p} style={{ animationDelay: `${300 + i * 120}ms` }}
                className="animate-pop-in flex items-center gap-3 text-sm text-slate-300">
                <CheckCircle2 size={18} className="text-brand-300" /> {p}
              </li>
            ))}
          </ul>
          <div className="animate-pop-in delay-5 mt-12 max-w-md">
            <div className="animate-float rounded-2xl border border-white/15 bg-white/[0.07] p-5 shadow-2xl shadow-indigo-950/40 backdrop-blur-xl">
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Example</p>
              <p className="mt-2 text-sm text-slate-100">“Full-time employees receive 25 days of paid annual leave per year.”</p>
              <p className="mt-3 inline-flex items-center gap-1.5 rounded-md bg-brand-500/25 px-2 py-1 text-xs text-brand-100 ring-1 ring-white/10">
                [1] employee_handbook.pdf · p. 4
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
