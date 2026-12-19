"use client";

import { useState } from "react";
import OrgSelect from "./OrgSelect";
import { ErrorBox, Field, inputClass, primaryButton, Section } from "./ui";
import type { Option } from "./adminTypes";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

const EMPTY = { full_name: "", email: "", password: "", system_role: "user", department_id: "", role_id: "" };

export default function UserCreateForm({
  departments,
  roles,
  onCreated,
}: {
  departments: Option[];
  roles: Option[];
  onCreated: () => void;
}) {
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof EMPTY) => (v: string) => setF({ ...f, [k]: v });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/admin/users", {
        method: "POST",
        body: { ...f, department_id: f.department_id || null, role_id: f.role_id || null },
      });
      setF(EMPTY);
      onCreated();
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : "unknown"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Test kullanıcısı ekle">
      <form className="grid gap-3 md:grid-cols-3" onSubmit={submit}>
        <Field label="Ad Soyad">
          <input className={inputClass} value={f.full_name} onChange={(e) => set("full_name")(e.target.value)} required />
        </Field>
        <Field label="E-posta">
          <input className={inputClass} type="email" value={f.email} onChange={(e) => set("email")(e.target.value)} required />
        </Field>
        <Field label="Şifre">
          <input className={inputClass} type="password" autoComplete="new-password" value={f.password}
            onChange={(e) => set("password")(e.target.value)} required />
        </Field>
        <Field label="Yetki">
          <select className={inputClass} value={f.system_role} onChange={(e) => set("system_role")(e.target.value)}>
            <option value="user">Kullanıcı</option>
            <option value="admin">Admin</option>
          </select>
        </Field>
        <OrgSelect label="Departman" options={departments} value={f.department_id} onChange={set("department_id")} />
        <OrgSelect label="Rol" options={roles} value={f.role_id} onChange={set("role_id")} />
        <div className="space-y-2 md:col-span-3">
          <ErrorBox message={error} />
          <button className={primaryButton} disabled={busy}>
            Ekle
          </button>
        </div>
      </form>
    </Section>
  );
}
