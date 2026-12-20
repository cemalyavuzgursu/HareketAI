"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ClaudeNote, GeminiNote, PROVIDER_LABELS, type Provider } from "@/components/AiNotes";
import AuthGate from "@/components/AuthGate";
import IntegrationForm from "@/components/IntegrationForm";
import { Card, ErrorBox, Field, inputClass, secondaryButton } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

export default function SetupAiPage() {
  const router = useRouter();
  const [provider, setProvider] = useState<Provider | null>(null);
  const [error, setError] = useState<string | null>(null);
  const next = () => router.replace("/admin");

  // Kayıtlı sağlayıcıyla başla; sayfa yeniden açılınca seçim sessizce Claude'a dönmesin.
  useEffect(() => {
    api<{ key: string; fields: { name: string; value: string | null }[] }[]>("/admin/integrations")
      .then((all) => {
        const saved = all.find((i) => i.key === "ai")?.fields.find((f) => f.name === "provider")?.value;
        setProvider(saved && saved in PROVIDER_LABELS ? (saved as Provider) : "anthropic");
      })
      .catch((e) => {
        setProvider("anthropic");
        setError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
      });
  }, []);

  async function saveProviderAndContinue() {
    setError(null);
    try {
      await api("/admin/integrations/ai", { method: "PUT", body: { values: { provider } } });
      next();
    } catch (e) {
      setError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
    }
  }

  return (
    <AuthGate require="admin">
      <Card title="Yapay zekâ bağlantısı">
        {provider === null ? (
          <p className="text-gray-500">Yükleniyor…</p>
        ) : (
          <>
            <Field label="Sağlayıcı">
              <select
                className={inputClass}
                value={provider}
                onChange={(e) => setProvider(e.target.value as Provider)}
              >
                {(Object.keys(PROVIDER_LABELS) as Provider[]).map((p) => (
                  <option key={p} value={p}>
                    {PROVIDER_LABELS[p]}
                  </option>
                ))}
              </select>
            </Field>
            {provider === "anthropic" ? <ClaudeNote /> : <GeminiNote />}
            <ErrorBox message={error} />
            <IntegrationForm
              key={provider}
              integrationKey={provider}
              onSaved={saveProviderAndContinue}
              extraActions={
                <button type="button" className={secondaryButton} onClick={next}>
                  Atla
                </button>
              }
            />
          </>
        )}
      </Card>
    </AuthGate>
  );
}
