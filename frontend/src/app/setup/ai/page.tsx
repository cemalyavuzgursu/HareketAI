"use client";

import { useRouter } from "next/navigation";
import AuthGate from "@/components/AuthGate";
import IntegrationForm from "@/components/IntegrationForm";
import { Card, secondaryButton } from "@/components/ui";

export default function SetupAiPage() {
  const router = useRouter();
  const next = () => router.replace("/admin");
  return (
    <AuthGate require="admin">
      <Card title="Claude (AI) bağlantısı">
        <IntegrationForm
          integrationKey="anthropic"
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
