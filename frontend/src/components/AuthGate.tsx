"use client";

import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Me } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { ErrorBox, secondaryButton } from "./ui";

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
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const status = await api<{ needs_admin: boolean }>("/setup/status");
        if (status.needs_admin) return router.replace("/setup");
        const current = await api<Me>("/auth/me", { noAuthRedirect: true });
        if (require === "admin" && current.system_role !== "admin") {
          return router.replace("/");
        }
        if (!cancelled) setMe(current);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) router.replace("/login");
        else if (!cancelled) setLoadError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [require, router, attempt]);

  if (loadError) {
    return (
      <div className="space-y-3 p-8">
        <ErrorBox message={loadError} />
        <button
          className={secondaryButton}
          onClick={() => {
            setLoadError(null);
            setAttempt((n) => n + 1);
          }}
        >
          Tekrar dene
        </button>
      </div>
    );
  }
  if (!me) return <p className="p-8 text-gray-500">Yükleniyor…</p>;
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>;
}
