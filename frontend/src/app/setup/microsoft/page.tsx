"use client";

import { useRouter } from "next/navigation";
import AuthGate from "@/components/AuthGate";
import EntraSetupSteps from "@/components/EntraSetupSteps";
import IntegrationForm from "@/components/IntegrationForm";
import { Card, secondaryButton } from "@/components/ui";

export default function SetupMicrosoftPage() {
  const router = useRouter();
  const next = () => router.replace("/setup/ai");
  return (
    <AuthGate require="admin">
      <Card title="Microsoft 365 bağlantısı">
        <EntraSetupSteps />
        <IntegrationForm
          integrationKey="microsoft"
          onSaved={next}
          extraActions={
            <button type="button" className={secondaryButton} onClick={next}>
              Atla
            </button>
          }
        />
      </Card>
    </AuthGate>
  );
}
