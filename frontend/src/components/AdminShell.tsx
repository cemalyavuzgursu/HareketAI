"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";
import AuthGate, { useMe } from "./AuthGate";
import { secondaryButton } from "./ui";
import { api } from "@/lib/api";

const NAV = [
  { href: "/admin", label: "Gösterge" },
  { href: "/admin/users", label: "Kullanıcılar" },
  { href: "/admin/org", label: "Departmanlar ve Roller" },
  { href: "/admin/integrations", label: "Entegrasyonlar" },
];

function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const router = useRouter();
  const pathname = usePathname();

  async function logout() {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <div className="flex min-h-screen">
      <nav aria-label="Yönetim menüsü" className="w-56 space-y-1 border-r border-gray-200 p-4">
        {NAV.map((n) => (
          <Link
            key={n.href}
            href={n.href}
            aria-current={pathname === n.href ? "page" : undefined}
            className={`block rounded px-3 py-2 text-sm ${
              pathname === n.href ? "bg-blue-50 font-medium text-blue-700" : "hover:bg-gray-100"
            }`}
          >
            {n.label}
          </Link>
        ))}
      </nav>
      <div className="flex-1">
        <header className="flex items-center justify-end gap-3 border-b border-gray-200 px-6 py-3">
          <span className="text-sm text-gray-700">{me.full_name}</span>
          <button className={secondaryButton} onClick={logout}>
            Çıkış yap
          </button>
        </header>
        <main className="space-y-6 p-6">{children}</main>
      </div>
    </div>
  );
}

export default function AdminShell({ children }: { children: ReactNode }) {
  return (
    <AuthGate require="admin">
      <Shell>{children}</Shell>
    </AuthGate>
  );
}
