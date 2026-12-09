import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { getErrorMessage } from "@/api/client";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { ErrorState } from "@/components/ui/EmptyState";
import { usePageTitle } from "@/lib/usePageTitle";

export function passwordProblem(p: string): string | undefined {
  if (!p) return undefined;
  if (p.length < 8) return "At least 8 characters";
  if (!/[A-Za-z]/.test(p) || !/\d/.test(p)) return "Include at least one letter and one number";
  if (new TextEncoder().encode(p).length > 72) return "At most 72 bytes";
  return undefined;
}

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const pwError = passwordProblem(form.password);
  usePageTitle("Create account");
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim() || !form.email.trim() || !form.password) { setError("Fill in your name, email and password."); return; }
    if (pwError) return;
    setBusy(true); setError(undefined);
    try {
      await register(form.name, form.email, form.password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout title="Create your account" subtitle="Join your company's knowledge workspace. New accounts start with read-only access until an admin grants more."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-brand-600 hover:text-brand-700">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {error && <ErrorState message={error} />}
        <Input label="Full name" autoComplete="name" required value={form.name} onChange={set("name")} placeholder="Jane Cooper" />
        <Input label="Work email" type="email" autoComplete="email" required value={form.email} onChange={set("email")} placeholder="you@company.com" />
        <Input label="Password" type="password" autoComplete="new-password" required value={form.password} onChange={set("password")}
          error={pwError} hint="8+ characters with a letter and a number" />
        <Button type="submit" loading={busy} className="w-full">
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
