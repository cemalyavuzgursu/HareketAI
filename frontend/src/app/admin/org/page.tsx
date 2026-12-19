"use client";

import OrgList from "@/components/OrgList";

export default function AdminOrgPage() {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <OrgList title="Departmanlar" addLabel="Yeni departman" path="/admin/departments" />
      <OrgList title="Roller" addLabel="Yeni rol" path="/admin/roles" />
    </div>
  );
}
