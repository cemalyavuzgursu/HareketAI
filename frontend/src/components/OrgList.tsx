"use client";

import { useEffect, useState } from "react";
import { ErrorBox, inputClass, primaryButton, secondaryButton, Section } from "./ui";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/errors";

type Item = { id: string; name: string; user_count: number };

export default function OrgList({
  title,
  addLabel,
  path,
}: {
  title: string;
  addLabel: string;
  path: "/admin/departments" | "/admin/roles";
}) {
  const [items, setItems] = useState<Item[] | null>(null);
  const [newName, setNewName] = useState("");
  const [editId, setEditId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [tick, setTick] = useState(0);

  useEffect(() => {
    api<Item[]>(path)
      .then(setItems)
      .catch((e) => setError(errorMessage(e instanceof ApiError ? e.code : "unknown")));
  }, [path, tick]);

  async function act(fn: () => Promise<unknown>, done?: () => void) {
    setError(null);
    try {
      await fn();
      done?.();
      setTick((t) => t + 1);
    } catch (e) {
      setError(errorMessage(e instanceof ApiError ? e.code : "unknown"));
    }
  }

  return (
    <Section title={title}>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          act(
            () => api(path, { method: "POST", body: { name: newName } }),
            () => setNewName(""),
          );
        }}
      >
        <input
          aria-label={addLabel}
          className={inputClass}
          placeholder={addLabel}
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />
        <button className={primaryButton}>Ekle</button>
      </form>
      <ErrorBox message={error} />
      {items === null ? (
        <p className="text-gray-500">Yükleniyor…</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-gray-500">
              <th className="py-1">Ad</th>
              <th>Kullanıcı sayısı</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.id} className="border-t border-gray-100">
                <td className="py-2">
                  {editId === it.id ? (
                    <input
                      aria-label="Yeni ad"
                      className={inputClass}
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                    />
                  ) : (
                    it.name
                  )}
                </td>
                <td>{it.user_count}</td>
                <td className="space-x-2 text-right">
                  {editId === it.id ? (
                    <>
                      <button
                        className={primaryButton}
                        onClick={() =>
                          act(
                            () => api(`${path}/${it.id}`, { method: "PATCH", body: { name: editName } }),
                            () => setEditId(null),
                          )
                        }
                      >
                        Kaydet
                      </button>
                      <button className={secondaryButton} onClick={() => setEditId(null)}>
                        Vazgeç
                      </button>
                    </>
                  ) : confirmId === it.id ? (
                    <>
                      <span>Emin misiniz?</span>
                      <button
                        className={primaryButton}
                        onClick={() =>
                          act(
                            () => api(`${path}/${it.id}`, { method: "DELETE" }),
                            () => setConfirmId(null),
                          )
                        }
                      >
                        Evet
                      </button>
                      <button className={secondaryButton} onClick={() => setConfirmId(null)}>
                        Vazgeç
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        className={secondaryButton}
                        onClick={() => {
                          setEditId(it.id);
                          setEditName(it.name);
                          setConfirmId(null);
                        }}
                      >
                        Yeniden adlandır
                      </button>
                      <button
                        className={secondaryButton}
                        onClick={() => {
                          setConfirmId(it.id);
                          setEditId(null);
                        }}
                      >
                        Sil
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Section>
  );
}
