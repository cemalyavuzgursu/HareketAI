const noteClass = "rounded border px-3 py-2 text-sm";

export function ClaudeNote() {
  return (
    <p className={`${noteClass} border-gray-200 bg-gray-50 text-gray-700`}>
      Anahtarı Claude Console&apos;dan (platform.claude.com → API Keys) alın. claude.ai aboneliği
      (Pro, Team, Enterprise) bu uygulamaya bağlanamaz; API kullanımı Console hesabına ayrıca
      faturalanır.
    </p>
  );
}

export function GeminiNote() {
  return (
    <p className={`${noteClass} border-amber-300 bg-amber-50 text-amber-900`}>
      Anahtarı faturalandırması açık (ücretli) bir Google Cloud projesinden alın (Google AI Studio →
      API anahtarları). Ücretsiz katmanda Google, gönderilen içeriği ürünlerini geliştirmek için
      kullanabilir ve inceleyiciler okuyabilir; şirket belgeleri için ücretsiz anahtar kullanmayın.
    </p>
  );
}

export const PROVIDER_LABELS = { anthropic: "Claude (Anthropic)", gemini: "Google Gemini" } as const;
export type Provider = keyof typeof PROVIDER_LABELS;
