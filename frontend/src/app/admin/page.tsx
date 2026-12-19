"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ErrorBox, Section } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

type IntegrationSummary = { key: string; title: string; configured: boolean; error: string | null };

function badge(i: IntegrationSummary) {
  if (i.error) return { text: "Anahtar okunamadı", cls: "bg-amber-100 text-amber-900" };
  if (i.configured) return { text: "Yapılandırıldı", cls: "bg-green-100 text-green-800" };
  return { text: "Yapılandırılmadı", cls: "bg-gray-100 text-gray-700" };
}

export default function AdminDashboardPage() {
  const [integrations, setIntegrations] = useState<IntegrationSummary[]>([]);
  const [activeUsers, setActiveUsers] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api<IntegrationSummary[]>("/admin/integrations"),
      api<{ is_active: boolean }[]>("/admin/users"),
    ])
      .then(([ints, users]) => {
        setIntegrations(ints);
        setActiveUsers(users.filter((u) => u.is_active).length);
      })
      .catch((e) => setError(errorMessage(e instanceof ApiError ? e.code : "unknown")));
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Gösterge</h1>
      <ErrorBox message={error} />
      <div className="grid gap-4 md:grid-cols-3">
        {integrations.map((i) => {
          const b = badge(i);
          return (
            <Section key={i.key} title={i.title}>
              <span className={`inline-block rounded px-2 py-1 text-xs font-medium ${b.cls}`}>{b.text}</span>
              <div>
                <Link href="/admin/integrations" className="text-sm text-blue-700 underline">
                  Ayarla
                </Link>
              </div>
            </Section>
          );
        })}
        <Section title="Aktif kullanıcı">
          <p className="text-3xl font-semibold">{activeUsers ?? "…"}</p>
        </Section>
      </div>
    </div>
  );
}
