"use client";

import EntraSetupSteps from "@/components/EntraSetupSteps";
import IntegrationForm from "@/components/IntegrationForm";
import { Section } from "@/components/ui";

export default function AdminIntegrationsPage() {
  return (
    <div className="max-w-2xl space-y-6">
      <p role="note" className="rounded border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-900">
        Kayıtlı anahtarlar sunucudaki master.key dosyasıyla şifrelenir. Bu dosyayı düzenli olarak
        yedekleyin (README → Yedekleme). Dosya kaybolursa anahtarları yeniden girmeniz gerekir.
      </p>
      <Section title="Claude (AI)">
        <IntegrationForm integrationKey="anthropic" />
      </Section>
      <Section title="Microsoft 365">
        <EntraSetupSteps />
        <IntegrationForm integrationKey="microsoft" />
      </Section>
    </div>
  );
}
