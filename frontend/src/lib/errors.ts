const MESSAGES: Record<string, string> = {
  setup_already_done: "Kurulum zaten tamamlanmış.",
  invalid_credentials: "E-posta veya şifre hatalı.",
  too_many_attempts: "Çok fazla hatalı deneme. 15 dakika sonra tekrar deneyin.",
  weak_password: "Şifre en az 10 karakter olmalı.",
  name_taken: "Bu ad zaten kullanılıyor.",
  in_use: "Bu kayıt kullanıcılara atanmış; önce atamaları kaldırın.",
  email_taken: "Bu e-posta zaten kayıtlı.",
  last_admin: "Sistemde en az bir aktif admin kalmalı.",
  cannot_deactivate_self: "Kendi hesabınızı pasif yapamazsınız.",
  secret_unreadable:
    "Kayıtlı anahtar okunamadı (şifreleme anahtarı değişmiş olabilir). Lütfen yeniden girin.",
  forbidden: "Bu işlem için yetkiniz yok.",
  invalid_input: "Girilen bilgiler geçersiz. Lütfen alanları kontrol edin.",
  not_found: "Kayıt bulunamadı.",
  csrf: "İstek doğrulanamadı. Sayfayı yenileyip tekrar deneyin.",
  not_authenticated: "Oturum açmanız gerekiyor.",
  unknown_field: "Tanınmayan bir alan gönderildi.",
  unknown_department: "Seçilen departman bulunamadı.",
  unknown_role: "Seçilen rol bulunamadı.",
  not_local_user: "Bu işlem yalnızca yerel hesaplar için geçerli.",
  invalid_value: "Değer geçersiz karakterler içeriyor (boşluk, görünmeyen karakter vb.).",
  provider_not_configured: "Önce bu sağlayıcının API anahtarını girip kaydedin.",
  master_key_invalid:
    "Sunucudaki şifreleme anahtarı dosyası bozuk veya erişilemiyor. Sistem yöneticisine başvurun.",
  // yalnızca arayüzde üretilir (giriş/kurulum sonrası /auth/me 401)
  session_cookie_missing:
    "Oturum çerezi kaydedilemedi. HTTPS kullanmıyorsanız .env dosyasında COOKIE_SECURE=false olmalı.",
};

export function errorMessage(code: string): string {
  return MESSAGES[code] ?? "Beklenmeyen bir hata oluştu.";
}
