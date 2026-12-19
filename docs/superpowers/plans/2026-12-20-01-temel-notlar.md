# Aşama 1 (Temel) — Uygulama Notları

Aşama 1 uygulanırken verilen kararlar ve sonraki aşamalara bırakılan işler. Plan: `2026-12-20-01-temel.md`.

## Açık karar (kullanıcı)
- **Kurulum ucu herkese açık:** Yeni kurulan sisteme ilk ulaşan kişi admin olabilir. Şimdilik README uyarısıyla korunuyor ("Kurulumdan hemen sonra admin hesabını oluşturun..."). Öneri: ilk açılışta sunucu kayıtlarına yazılan tek seferlik kurulum kodu. Kullanıcı kararı bekleniyor.

## Uygulama sırasında verilen kararlar
| # | Karar | Yanlışsa bedeli |
|---|---|---|
| R1 | Varsayılanı olan alan `configured` için dolu sayılır; okuma varsayılanı döner | Tek koşul değişikliği |
| R2 | Görev 10, Microsoft kurulum sayfasını ortak `EntraSetupSteps` bileşenine çevirebilir | Yok |
| R3 | Geliştirme compose dosyası ayrı proje adı (`hareketai-dev`) kullanır | Yok |
| R4 | `ENTRYPOINT ["sh", "/app/entrypoint.sh"]` (Windows'ta çalıştırma izni kaybolur) | Yok |
| R5 | Backend imajı yalnızca bağımlılıkları kurar, uygulama `/app`'ten çalışır | Yok |
| R6 | Geliştirme ağı sabit alt ağ `10.250.0.0/24` (bu makinede Docker adres havuzu dolu) | Başka makinede çakışırsa tek satır |
| R7 | Geliştirme portları yalnızca `127.0.0.1` | Yok |
| R8 | Giriş sınırı (e-posta, istemci IP) başına; advisory kilit; argon2 thread havuzunda | — (R9–R16 ile genişletildi) |
| R9 | (e-posta, IP) 5/15 dk + e-posta başına 50/15 dk; IPv6 /64 bazında | Eşikler sabit, ayarlanabilir |
| R10 | Tüm doğrulama hataları `422 {"detail":"invalid_input"}` | Yok |
| R11 | Son 30 günde başarıyla girilen ağ, e-posta başına sınırdan muaf; IPv4-mapped IPv6 → IPv4 | Kurbanın kendi ağındaki saldırgan yalnızca e-posta sınırını aşar (5/15 dk yine geçerli) |
| R12 | Test e-postaları `@example.com` | Yok |
| R13 | İstemci IP'si Linux + IPv4'te korunur; IPv6 için `"userland-proxy": false`; Docker Desktop yalnızca geliştirme (README'de) | Yanlış yapılandırılmış sunucuda sınır e-posta başına düşer |
| R14 | Üretim ağında `ip_range 10.251.0.0/25`; proxy `10.251.0.250` sabit | Yok |
| R15 | IP başına 30/15 dk (e-postadan bağımsız) + argon2 için `Semaphore(4)` | Çok kullanıcılı ofis NAT'ında eşik ayarı gerekebilir |
| R16 | Bilinen (e-posta, ağ) çifti IP başına sınırdan muaf; (e-posta, IP) 5/15 dk her zaman geçerli | Aynı NAT'taki saldırgan bilinen hesaplara 5/15 dk dener |

## Sonraki aşamalara bırakılanlar
- **Aşama 4 (Entra SSO):** `needs_admin` true iken Microsoft ile otomatik kullanıcı oluşturma reddedilmeli (kurulum kilidini atlamamalı).
- `login_attempts` ve süresi dolmuş `sessions` hiç temizlenmiyor; IP sorgusu için `(ip, at)` indeksi yok. Temizlik işi + indeks eklenmeli.
- Başarılı giriş (e-posta, IP) hata sayacını sıfırlamıyor (3 hata + giriş + 2 hata → kilit).
- `master.key` kaybolursa görüntülemede sessizce yenisi üretiliyor (anahtarlar `secret_unreadable` görünür); uyarı eklenebilir.
- Seçenek dışı model değeri `invalid_value` alıyor; Türkçe metni "geçersiz karakter" diyor (yalnızca elle hazırlanmış istekte görülür).
- Backend imajı root kullanıcıyla çalışıyor; frontend README ve `public/*.svg` create-next-app şablonu.
- `COOKIE_SECURE`: HTTPS kurulunca `true` yapılmalı; HSTS veya "https ise secure" seçeneği düşünülebilir.
- Departman/rol sıralaması Türkçe alfabe sırasına tam uymayabilir (veritabanı collation).
- Küçük test kalitesi maddeleri: eşzamanlılık testleri bariyerle zorlanmıyor; bazı IntegrityError yedek yolları test edilmiyor; AuthGate hata yolu e2e'de yok.
