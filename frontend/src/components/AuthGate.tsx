"use client";

import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Me } from "@/lib/api";

const MeContext = createContext<Me | null>(null);

export function useMe(): Me {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe yalnızca AuthGate içinde kullanılabilir");
  return me;
}

export default function AuthGate({
  require,
  children,
}: {
  require: "user" | "admin";
  children: ReactNode;
}) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const status = await api<{ needs_admin: boolean }>("/setup/status");
        if (status.needs_admin) return router.replace("/setup");
        const current = await api<Me>("/auth/me");
        if (require === "admin" && current.system_role !== "admin") {
          return router.replace("/");
        }
        if (!cancelled) setMe(current);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) router.replace("/login");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [require, router]);

  if (!me) return <p className="p-8 text-gray-500">Yükleniyor…</p>;
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>;
}
