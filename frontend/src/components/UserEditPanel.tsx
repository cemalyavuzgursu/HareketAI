"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMe } from "./AuthGate";
import OrgSelect from "./OrgSelect";
import { ErrorBox, Field, inputClass, primaryButton, secondaryButton, Section } from "./ui";
import type { AdminUser, Option } from "./adminTypes";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

export default function UserEditPanel({
  user,
  departments,
  roles,
  onDone,
}: {
  user: AdminUser;
  departments: Option[];
  roles: Option[];
  onDone: () => void;
}) {
  const me = useMe();
  const router = useRouter();
  const [department, setDepartment] = useState(user.department?.id ?? "");
  const [role, setRole] = useState(user.role?.id ?? "");
  const [systemRole, setSystemRole] = useState<string>(user.system_role);
  const [status, setStatus] = useState(user.is_active ? "active" : "passive");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const isLocal = user.auth_provider === "local";

  async function save() {
    const changes: Record<string, unknown> = {};
    if (department !== (user.department?.id ?? "")) changes.department_id = department || null;
    if (role !== (user.role?.id ?? "")) changes.role_id = role || null;
    if (systemRole !== user.system_role) changes.system_role = systemRole;
    if ((status === "active") !== user.is_active) changes.is_active = status === "active";
    if (isLocal && password) changes.password = password;
    if (Object.keys(changes).length === 0) return onDone();
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/users/${user.id}`, { method: "PATCH", body: changes });
      // Kendi şifresini değiştiren admin'in oturumu sunucuda kapanır.
      if (changes.password && user.id === me.id) return router.replace("/login");
      // Kendi admin yetkisini kaldıran kullanıcı yönetim panelinde kalamaz.
      if (changes.system_role === "user" && user.id === me.id) return router.replace("/");
      onDone();
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : "unknown"));
      setBusy(false);
    }
  }

  return (
    <Section title="Kullanıcıyı düzenle">
      <p className="text-sm text-gray-600">
        {user.full_name} ({user.email})
      </p>
      <div className="grid gap-3 md:grid-cols-3">
        <OrgSelect label="Departman" options={departments} value={department} onChange={setDepartment} />
        <OrgSelect label="Rol" options={roles} value={role} onChange={setRole} />
        <Field label="Yetki">
          <select className={inputClass} value={systemRole} onChange={(e) => setSystemRole(e.target.value)}>
            <option value="user">Kullanıcı</option>
            <option value="admin">Admin</option>
          </select>
        </Field>
        <Field label="Durum">
          <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="active">Aktif</option>
            <option value="passive">Pasif</option>
          </select>
        </Field>
        {isLocal && (
          <Field label="Yeni şifre">
            <input className={inputClass} type="password" autoComplete="new-password" value={password}
              onChange={(e) => setPassword(e.target.value)} />
          </Field>
        )}
      </div>
      <ErrorBox message={error} />
      <div className="flex gap-2">
        <button className={primaryButton} disabled={busy} onClick={save}>
          Kaydet
        </button>
        <button className={secondaryButton} onClick={onDone}>
          Vazgeç
        </button>
      </div>
    </Section>
  );
}
