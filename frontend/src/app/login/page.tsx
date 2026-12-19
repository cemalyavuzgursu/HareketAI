"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Card, ErrorBox, Field, inputClass, primaryButton } from "@/components/ui";
import { api, ApiError, sessionCookieWorks, type Me } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const me = await api<Me>("/auth/login", { method: "POST", body: { email, password } });
      if (!(await sessionCookieWorks())) {
        setError(errorMessage("session_cookie_missing"));
        setBusy(false);
        return;
      }
      router.replace(me.system_role === "admin" ? "/admin" : "/");
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : "unknown"));
      setBusy(false);
    }
  }

  return (
    <Card title="Giriş yap">
      <form className="space-y-4" onSubmit={submit}>
        <Field label="E-posta">
          <input className={inputClass} type="email" autoComplete="username" value={email}
            onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Şifre">
          <input className={inputClass} type="password" autoComplete="current-password" value={password}
            onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <ErrorBox message={error} />
        <button className={primaryButton} disabled={busy}>Giriş yap</button>
      </form>
    </Card>
  );
}
