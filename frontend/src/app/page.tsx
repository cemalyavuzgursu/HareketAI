"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import AuthGate, { useMe } from "@/components/AuthGate";
import { Card, secondaryButton } from "@/components/ui";
import { api } from "@/lib/api";

function Home() {
  const me = useMe();
  const router = useRouter();

  async function logout() {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <Card title={`Hoş geldiniz, ${me.full_name}`}>
      <p>Sohbet yakında burada olacak.</p>
      <div className="flex gap-2">
        {me.system_role === "admin" && (
          <Link href="/admin" className={secondaryButton}>
            Yönetim paneli
          </Link>
        )}
        <button className={secondaryButton} onClick={logout}>
          Çıkış yap
        </button>
      </div>
    </Card>
  );
}

export default function HomePage() {
  return (
    <AuthGate require="user">
      <Home />
    </AuthGate>
  );
}
