"use client";

import { useEffect, useState } from "react";
import type { AdminUser, Option } from "@/components/adminTypes";
import UserCreateForm from "@/components/UserCreateForm";
import UserEditPanel from "@/components/UserEditPanel";
import { ErrorBox, secondaryButton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString("tr-TR") : "—");

export default function AdminUsersPage() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [departments, setDepartments] = useState<Option[]>([]);
  const [roles, setRoles] = useState<Option[]>([]);
  const [editing, setEditing] = useState<AdminUser | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [tick, setTick] = useState(0);
  const load = () => setTick((t) => t + 1);

  useEffect(() => {
    Promise.all([
      api<AdminUser[]>("/admin/users"),
      api<Option[]>("/admin/departments"),
      api<Option[]>("/admin/roles"),
    ])
      .then(([u, d, r]) => {
        setUsers(u);
        setDepartments(d);
        setRoles(r);
      })
      .catch((e) => setError(errorMessage(e instanceof ApiError ? e.code : "unknown")));
  }, [tick]);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Kullanıcılar</h1>
      <ErrorBox message={error} />
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-gray-500">
            {["Ad", "E-posta", "Departman", "Rol", "Yetki", "Durum", "Son giriş"].map((h) => (
              <th key={h} className="py-1">
                {h}
              </th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} className="border-t border-gray-100">
              <td className="py-2">{u.full_name}</td>
              <td>{u.email}</td>
              <td>{u.department?.name ?? "—"}</td>
              <td>{u.role?.name ?? "—"}</td>
              <td>{u.system_role === "admin" ? "Admin" : "Kullanıcı"}</td>
              <td>{u.is_active ? "Aktif" : "Pasif"}</td>
              <td>{fmt(u.last_login_at)}</td>
              <td>
                <button className={secondaryButton} onClick={() => setEditing(u)}>
                  Düzenle
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {editing && (
        <UserEditPanel
          key={editing.id}
          user={editing}
          departments={departments}
          roles={roles}
          onDone={() => {
            setEditing(null);
            load();
          }}
        />
      )}
      <UserCreateForm departments={departments} roles={roles} onCreated={load} />
    </div>
  );
}
