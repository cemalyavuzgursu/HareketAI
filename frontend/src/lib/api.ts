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
  init?: { method?: string; body?: unknown },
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
    throw new ApiError(code, res.status);
  }
  return (await res.json()) as T;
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
