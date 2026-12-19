"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Card, ErrorBox, Field, inputClass, primaryButton } from "@/components/ui";
import { api, ApiError, sessionCookieWorks } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

export default function SetupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ needs_admin: boolean }>("/setup/status")
      .then((s) => {
        if (!s.needs_admin) router.replace("/login");
      })
      .catch(() => {});
  }, [router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (password !== again) {
      setError("Şifreler eşleşmiyor.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api("/setup/admin", {
        method: "POST",
        body: { email, full_name: fullName, password },
      });
      if (!(await sessionCookieWorks())) {
        setError(errorMessage("session_cookie_missing"));
        setBusy(false);
        return;
      }
      router.replace("/setup/microsoft");
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : "unknown"));
      setBusy(false);
    }
  }

  return (
    <Card title="Kurulum: yönetici hesabı">
      <p className="text-sm text-gray-600">İlk yönetici hesabını oluşturun.</p>
      <form className="space-y-4" onSubmit={submit}>
        <Field label="Ad Soyad">
          <input className={inputClass} value={fullName} onChange={(e) => setFullName(e.target.value)} required />
        </Field>
        <Field label="E-posta">
          <input className={inputClass} type="email" autoComplete="username" value={email}
            onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Şifre">
          <input className={inputClass} type="password" autoComplete="new-password" value={password}
            onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <Field label="Şifre (tekrar)">
          <input className={inputClass} type="password" autoComplete="new-password" value={again}
            onChange={(e) => setAgain(e.target.value)} required />
        </Field>
        <ErrorBox message={error} />
        <button className={primaryButton} disabled={busy}>Kurulumu başlat</button>
      </form>
    </Card>
  );
}
