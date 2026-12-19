export default function EntraSetupSteps() {
  return (
    <ol className="list-decimal space-y-1 pl-5 text-sm text-gray-700">
      <li>Azure portalı → Microsoft Entra ID → App registrations → New registration.</li>
      <li>Uygulama için bir Client secret oluşturun.</li>
      <li>
        API izinleri → Delegated: openid profile email offline_access User.Read Files.Read.All Sites.Read.All Mail.ReadWrite Mail.Send Chat.Read ChatMessage.Send ChannelMessage.Read.All ChannelMessage.Send Team.ReadBasic.All Channel.ReadBasic.All People.Read User.ReadBasic.All
      </li>
      <li>API izinleri → Application: Sites.Read.All Files.Read.All User.Read.All GroupMember.Read.All</li>
      <li>Admin consent (yönetici onayı) verin.</li>
      <li>Dizin (tenant) kimliğini, uygulama (client) kimliğini ve secret değerini aşağıya girin.</li>
    </ol>
  );
}
