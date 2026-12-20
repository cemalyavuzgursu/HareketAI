"use client";

import { useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { ErrorBox, Field, inputClass, primaryButton, secondaryButton } from "./ui";

type FieldView = {
  name: string;
  label: string;
  secret: boolean;
  required: boolean;
  options: string[] | null;
  option_labels: Record<string, string> | null;
  value: string | null;
  masked: string | null;
};

export type IntegrationKey = "ai" | "anthropic" | "gemini" | "microsoft";

type IntegrationView = {
  key: string;
  title: string;
  testable: boolean;
  configured: boolean;
  error: string | null;
  fields: FieldView[];
};

export default function IntegrationForm({
  integrationKey,
  onSaved,
  extraActions,
}: {
  integrationKey: IntegrationKey;
  onSaved?: () => void;
  extraActions?: ReactNode;
}) {
  const [view, setView] = useState<IntegrationView | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  function load(v: IntegrationView) {
    setView(v);
    setValues(
      Object.fromEntries(v.fields.map((f) => [f.name, f.secret ? "" : (f.value ?? "")])),
    );
  }

  useEffect(() => {
    // Geç gelen eski bir yanıt, kullanıcının bu arada yazdıklarını silmesin.
    let stale = false;
    api<IntegrationView[]>("/admin/integrations")
      .then((all) => {
        if (stale) return;
        const v = all.find((i) => i.key === integrationKey);
        if (v) load(v);
        else setError(errorMessage("not_found"));
      })
      .catch((e) => {
        if (!stale) setError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
      });
    return () => {
      stale = true;
    };
  }, [integrationKey]);

  async function run(action: "save" | "test") {
    setBusy(true);
    setError(null);
    setTestResult(null);
    try {
      if (action === "test") {
        setTestResult(
          await api(`/admin/integrations/${integrationKey}/test`, {
            method: "POST",
            body: { values },
          }),
        );
      } else {
        load(
          await api(`/admin/integrations/${integrationKey}`, {
            method: "PUT",
            body: { values },
          }),
        );
        onSaved?.();
      }
    } catch (e) {
      setError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
    } finally {
      setBusy(false);
    }
  }

  if (!view) return error ? <ErrorBox message={error} /> : <p className="text-gray-500">Yükleniyor…</p>;

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        run("save");
      }}
    >
      {view.error && (
        <p role="alert" className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          {errorMessage(view.error)}
        </p>
      )}
      {view.fields.map((f, i) => (
        <Field key={f.name} label={f.label}>
          {f.options ? (
            <select
              className={inputClass}
              value={values[f.name] ?? ""}
              onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
            >
              {f.options.map((o) => (
                <option key={o} value={o}>
                  {f.option_labels?.[o] ?? o}
                </option>
              ))}
            </select>
          ) : (
            <input
              className={inputClass}
              type={f.secret ? "password" : "text"}
              // Parola yöneticileri bu alanları hesap bilgisi sanıp doldurmasın.
              name={`${integrationKey}-setting-${i}`}
              autoComplete={f.secret ? "new-password" : "off"}
              data-1p-ignore
              data-lpignore="true"
              value={values[f.name] ?? ""}
              placeholder={
                f.secret && f.masked
                  ? `Kayıtlı: ${f.masked} — değiştirmek için yeni değer girin`
                  : undefined
              }
              onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
            />
          )}
        </Field>
      ))}
      <ErrorBox message={error} />
      {testResult && (
        <p
          role="status"
          className={`rounded border px-3 py-2 text-sm ${
            testResult.ok
              ? "border-green-300 bg-green-50 text-green-800"
              : "border-red-300 bg-red-50 text-red-800"
          }`}
        >
          {testResult.message}
        </p>
      )}
      <div className="flex gap-2">
        {view.testable && (
          <button type="button" className={secondaryButton} disabled={busy} onClick={() => run("test")}>
            Bağlantıyı test et
          </button>
        )}
        <button type="submit" className={primaryButton} disabled={busy}>
          Kaydet
        </button>
        {extraActions}
      </div>
    </form>
  );
}
