"use client";

import EntraSetupSteps from "@/components/EntraSetupSteps";
import IntegrationForm from "@/components/IntegrationForm";
import { Section } from "@/components/ui";

export default function AdminIntegrationsPage() {
  return (
    <div className="max-w-2xl space-y-6">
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
