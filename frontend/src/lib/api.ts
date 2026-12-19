export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, status: number) {
    super(code);
    this.code = code;
    this.status = status;
  }
}

export async function api<T>(
  path: string,
  init?: {
    method?: string;
    body?: unknown;
    /** Oturum düşünce /login'e yönlendirme (çağıran 401'i kendisi ele alır). */
    noAuthRedirect?: boolean;
  },
): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: init?.method ?? "GET",
    credentials: "same-origin",
    headers: {
      "X-Requested-With": "hareket-ai",
      ...(init?.body !== undefined ? { "Content-Type": "application/json" } : {}),
    },
    body: init?.body !== undefined ? JSON.stringify(init.body) : undefined,
  });
  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    let code = "unknown";
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") code = data.detail;
    } catch {
      // gövde JSON değil
    }
    // Oturum süresi dolmuş/kapatılmış: kullanıcıyı giriş sayfasına gönder.
    if (
      res.status === 401 &&
      code === "not_authenticated" &&
      !init?.noAuthRedirect &&
      typeof window !== "undefined" &&
      window.location.pathname !== "/login"
    ) {
      window.location.replace("/login");
    }
    throw new ApiError(code, res.status);
  }
  return (await res.json()) as T;
}

/** Çıkış isteği başarısız olsa da çağıran /login'e yönlendirmelidir. */
export async function logout(): Promise<void> {
  try {
    await api("/auth/logout", { method: "POST", noAuthRedirect: true });
  } catch {
    // sunucuya ulaşılamasa bile oturum ekranından çıkılır
  }
}

/** Giriş/kurulum sonrası çerezin gerçekten yerleştiğini doğrular. */
export async function sessionCookieWorks(): Promise<boolean> {
  try {
    await api("/auth/me", { noAuthRedirect: true });
    return true;
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return false;
    throw e;
  }
}

export type Me = {
  id: string;
  email: string;
  full_name: string;
  system_role: "admin" | "user";
  auth_provider: string;
  department: { id: string; name: string } | null;
  role: { id: string; name: string } | null;
};
