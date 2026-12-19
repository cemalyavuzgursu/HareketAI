"use client";

import AuthGate from "@/components/AuthGate";
import { Card } from "@/components/ui";

export default function AdminPage() {
  return (
    <AuthGate require="admin">
      <Card title="Yönetim paneli">
        <p className="text-gray-500">Yakında.</p>
      </Card>
    </AuthGate>
  );
}
