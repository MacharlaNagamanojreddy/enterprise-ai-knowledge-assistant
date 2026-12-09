import { usePageTitle } from "@/lib/usePageTitle";

export function PageHeader({ title, description, actions, breadcrumb }: {
  title: string; description?: string; actions?: React.ReactNode; breadcrumb?: React.ReactNode;
}) {
  usePageTitle(title);
  return (
    <header className="mb-6">
      {breadcrumb && <div className="mb-2 text-sm text-slate-500">{breadcrumb}</div>}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate text-3xl font-bold tracking-tight text-slate-900">{title}</h1>
          {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
        </div>
        {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
      </div>
    </header>
  );
}
