# Hareket AI — Yol Haritası

**Spec:** `docs/superpowers/specs/2026-12-20-hareket-ai-design.md`

Spec birden fazla alt sistem içerdiği için iş, her biri kendi başına çalışan ve test edilebilen aşamalara bölünmüştür. Her aşamanın ayrıntılı planı, bir önceki aşama bittiğinde (gerçek kod tabanına bakılarak) yazılır.

| # | Aşama | Spec bölümleri | Bittiğinde ne çalışır |
|---|---|---|---|
| 1 | **Temel** — Docker iskeleti, şifreli ayarlar, kurulum sihirbazı (admin zorunlu, Claude/Microsoft adımları atlanabilir), yerel giriş, kullanıcı/departman/rol yönetimi, API ayarları sayfası + bağlantı testi | 7, 8.1, 8.3 (yerel), 12 (ilgili sayfalar), 13.1, 13.5, 14 (1–3. adımlar) | Admin sistemi kurar, panelden kullanıcı/departman/rol yönetir, Claude ve Microsoft anahtarlarını girip test eder |
| 2 | **Sohbet** — Claude ile sohbet ekranı, akışlı yanıt, geçmiş, sohbete dosya yükleme, şirket tanıtımı, KVKK onay ekranı, token/maliyet kaydı ve limitler | 11.1, 11.2, 11.5, 13.3, 16 (KVKK) | Kullanıcılar Claude ile sohbet eder; admin maliyeti görür ve limit koyar |
| 3 | **Dosya kaynakları ve yetkili arama** — yerel klasör + SMB kaynakları, panel kuralları modu, belge ayrıştırma/OCR, yerel embedding, hibrit arama, ön filtre + canlı doğrulama, kaynak gösterme, denetim kaydı, sihirbazın 4. adımı | 9.1, 9.3 (Mod 2), 9.4, 9.5, 11.3 (belge araçları), 12, 13.2, 13.4, 14 (4. adım), 15 | AI, kullanıcının yetkili olduğu sunucu dosyalarından kaynak göstererek cevap verir |
| 4 | **Microsoft** — Entra SSO, token saklama/yenileme, SharePoint site seçimi, delta senkron, izin indeksleme + canlı doğrulama, herkese açık raporu | 8.3 (SSO), 9.2, 10.3 | Çalışanlar Microsoft ile girer; AI SharePoint belgelerinden yetkiye uygun cevap verir |
| 5 | **Mail ve Teams** — okuma/arama araçları, mail ve Teams taslak kartları, Gönder düğmesi, rehberden otomatik tamamlama | 10.1, 10.2, 11.3 | AI mail/Teams okur, taslak hazırlar; kullanıcı Gönder'e basınca gider |
| 6 | **Tamamlayıcılar** — Windows yetkileri modu, departman asistanları, VPN konteyneri, Sites.Selected akışı, Voyage embedding seçeneği, yedekleme ve sistem sayfası | 9.3 (Mod 1), 11.4, 13.5, 16, 16.1 | Spec'in tamamı |

Sıra gerekçesi: 1 her şeyin temeli. 2, Microsoft olmadan denenebilen ilk kullanıcı değeri. 3, sistemin en kritik kısmı olan yetkili belge erişimini Microsoft'a bağımlı olmadan (yerel klasör + Samba) kurar ve test eder; 4 aynı yetki altyapısına SharePoint'i ekler. 5, 4'teki Microsoft oturumuna dayanır. 6'daki işler birbirinden bağımsızdır ve ikinci önceliktedir (spec bölüm 16).
