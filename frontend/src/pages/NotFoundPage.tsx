import { ButtonLink } from "@/components/ui/Button";

export function NotFoundPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center">
      <p className="text-sm font-semibold text-brand-600">404</p>
      <h1 className="mt-2 text-2xl font-semibold text-slate-900">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500">The page you're looking for doesn't exist or was moved.</p>
      <ButtonLink to="/" className="mt-6">Back to dashboard</ButtonLink>
    </div>
  );
}
