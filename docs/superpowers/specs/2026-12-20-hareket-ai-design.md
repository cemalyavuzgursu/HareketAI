# Hareket AI — Tasarım Dokümanı

Tarih: 2026-12-20
Durum: Taslak (onay bekliyor)

> İşaretler: **[Karar]** = kullanıcının verdiği karar. **[Öneri]** = tasarımcının kararı; kullanıcı itiraz etmediyse geçerlidir, değiştirilebilir.

---

## 1. Amaç ve neden

Hareket şirketi için, çalışanların şirket bilgilerine (SharePoint, şirket dosya sunucusu), kendi maillerine ve Teams'lerine doğal dilde soru sorabildiği bir AI asistanı. AI modeli kendimiz geliştirilmez; dış bir API (Claude veya Gemini, admin seçer — bkz. 18) kullanılır **[Karar]**.

Sistemin en önemli noktası **şirket bilgisine erişim** ve bu erişimin **yetkiye uygun** olmasıdır: bir çalışan, müdürünün belgelerini AI aracılığıyla da göremez **[Karar]**.

Kod geliştirici tarafından teslim edilir; kurulum ve tüm API anahtarlarının girilmesi Hareket'in yöneticisi (admin) tarafından **yönetim panelinden** yapılır. Geliştirici anahtarlarla uğraşmaz **[Karar]**.

## 2. Hedefler

1. Çalışan, Microsoft şirket hesabıyla giriş yapar ve sohbet ekranından soru sorar.
2. AI, çalışanın **erişim yetkisi olan** SharePoint belgelerinden ve şirket sunucusu dosyalarından cevap verir, **kaynağını gösterir**.
3. AI, çalışanın kendi maillerini ve Teams mesajlarını okuyup arayabilir, özetleyebilir.
4. AI mail ve Teams mesajı **taslağı** hazırlar; taslak sohbet içinde düzenlenebilir bir kutuda çıkar, **çalışan "Gönder"e basarsa** gönderilir **[Karar]**.
5. Admin; kullanıcıları, departmanları, rolleri (hepsi panelden eklenir, sabit değildir **[Karar]**), yetki kurallarını, bağlantıları ve API anahtarlarını panelden yönetir.
6. Sistem Hareket'in kendi ağı içine, Docker ile tek komutla kurulur.

## 3. Hedef dışı (ilk sürümde yok)

- AI'nın kendi başına işlem yapması (onaysız mail gönderme, toplantı kurma, takvim değişikliği).
- Teams içinde bot olarak çalışma (ileride eklenebilir).
- İki sağlayıcıdan (Claude, Gemini) fazlası; aynı anda birden fazla sağlayıcıyla yanıt üretme (bkz. 18).
- CRM/ERP vb. ek bağlantılar.
- Çok şirketli (SaaS) yapı — sistem tek şirket içindir.
- Mobil uygulama (web arayüzü mobilde düzgün görünür, o kadar).
- OneDrive kişisel dosyaları **[Öneri]**.

## 4. Asla olmaması gerekenler (başarısızlık sayılır)

- AI'nın bir kullanıcıya, o kullanıcının kendi başına açamayacağı bir belgenin içeriğini göstermesi.
- Kullanıcı "Gönder"e basmadan herhangi bir mail veya mesajın gönderilmesi.
- API anahtarlarının kodda, düz metin olarak veritabanında veya loglarda bulunması.
- Yetki belirsiz olduğunda belgenin açılması (belirsizse **kapalı** kalır).

## 5. Kısıtlar ve ortam

- Hareket Microsoft 365 kullanıyor: SharePoint, Teams, Outlook.
- Şirketin ayrıca bir dosya sunucusu var; çalışanlar **VPN ile bağlanıp Windows'ta ağ sürücüsü** olarak açıyor (SMB paylaşımı). Klasör yetkilerinin nasıl ayarlandığı bilinmiyor.
- KVKK: şirket verisinin bir kısmı (soruya ilişkin belge parçaları) Claude API'sine gider. Anthropic API verisi varsayılan olarak model eğitiminde kullanılmaz; bu durum panelde ve dokümantasyonda açıkça belirtilir.
- Geliştirici (kullanıcı) denemeleri Microsoft bağlantısı olmadan da yapabilmelidir.

## 6. Yaklaşımlar

| Yaklaşım | Artı | Eksi | Sonuç |
|---|---|---|---|
| **Python arka uç (FastAPI) + Next.js arayüz + PostgreSQL/pgvector, Docker Compose** | SMB bağlantısı, Windows (NTFS) yetkilerini okuma, PDF/Office/OCR için olgun Python kütüphaneleri | İki dil (Python + TypeScript) | **Seçildi [Karar]** |
| Her şey TypeScript (Next.js tam yığın) | Tek dil | Node'da SMB ve NTFS yetkisi okuyan güvenilir kütüphane yok; belge ayrıştırma zayıf | Elendi |
| Microsoft 365 Copilot | SharePoint/mail/Teams yetkili erişimi hazır | Kullanıcı başı yüksek lisans; dosya sunucusuna erişim zor; panel kontrolü yok | Elendi |

---

## 7. Mimari

```
                ┌───────────────────── Hareket ağı (Docker Compose) ─────────────────────┐
 Çalışan ──▶    │  web (Next.js)  ──▶  api (FastAPI)  ──▶  PostgreSQL + pgvector        │
 (tarayıcı)     │                          │    ▲                                         │
                │                          ▼    │                                         │
                │                     worker (indeksleme/senkron)  ──▶ SMB dosya sunucusu│
                │                     embedding (yerel model)                             │
                └──────────────────────────┬──────────────────────────────────────────────┘
                                           ▼
                          Microsoft Graph (SharePoint, Mail, Teams, Entra)
                          Anthropic API (Claude)
```

Konteynerler **[Öneri]**: `web`, `api`, `worker`, `db` (PostgreSQL 16 + pgvector), `redis` (iş kuyruğu), `embedding` (yerel embedding modeli), `proxy` (Caddy, HTTPS).

Kurulum: `docker compose up -d`. Sistem Hareket ağının içinde çalıştığı için dosya sunucusuna VPN'siz, doğrudan SMB ile bağlanır **[Karar: ağ içine kurulum]**. Çalışanlar uygulamaya VPN üzerinden veya Hareket'in açacağı bir adresten ulaşır.

---

## 8. Kullanıcılar, departmanlar, roller

### 8.1 İki ayrı kavram **[Öneri]**
- **Sistem yetkisi:** `Admin` veya `Kullanıcı`. Paneli kimin yöneteceğini belirler. Sabittir.
- **Departman** ve **rol (iş unvanı):** Admin panelden serbestçe ekler/siler (ör. departman: Satış, Pazarlama; rol: Müdür, Uzman) **[Karar]**.

Her kullanıcının bir departmanı ve bir rolü olur **[Öneri]**.

### 8.2 Departman ve rol ne işe yarar
- Dosya sunucusu "Panel kuralları" modundayken klasör yetkileri (bkz. 9.3).
- Departmana/role özel asistanlar (bkz. 11.4).
- Kullanım/maliyet limitleri (bkz. 13.3).
- **SharePoint yetkisini değiştirmez** — SharePoint yetkisi her zaman SharePoint'ten gelir.

### 8.3 Giriş
- **Microsoft ile giriş (Entra ID SSO)** — çalışanlar için asıl yol. İlk girişte kullanıcı otomatik oluşturulur; departman/rol atanana kadar sadece kendi mail/Teams'i ve "herkese açık" kurallardaki dosyalar kullanılabilir **[Öneri]**.
- **Yerel hesap (e-posta + şifre)** — kurulumda oluşturulan admin hesabı ve deneme amaçlı admin'in açtığı test kullanıcıları için **[Öneri]**. Yerel hesapların Microsoft token'ı olmadığından SharePoint, mail ve Teams özellikleri kapalıdır; yalnızca dosya kaynakları (panel kuralları modunda) çalışır.
- Microsoft'ta hesabı devre dışı bırakılan kullanıcının erişimi bir sonraki istekte / periyodik kontrolde kapatılır. Admin panelden de kullanıcıyı pasif yapabilir.

---

## 9. Bilgi kaynakları ve yetki (en kritik bölüm)

### 9.1 Temel ilke
Yetki kontrolü **AI'ya bırakılmaz**. Kullanıcının erişemediği bir belgenin hiçbir parçası Claude'a gönderilmez. Kontrol iki katmanlıdır:
1. **Ön filtre:** İndekste her belgeyle birlikte erişim listesi saklanır; arama sadece kullanıcının erişebileceği belgeler içinde yapılır.
2. **Canlı doğrulama (son kapı):** Aramadan çıkan aday belgeler, Claude'a gönderilmeden hemen önce kaynağın kendisine sorularak tekrar doğrulanır. Doğrulanamayan belge atılır **[Öneri]**. Böylece indeks eski kalsa bile (yetki yeni değişmişse) sızıntı olmaz.

### 9.2 SharePoint — yetki SharePoint'ten gelir **[Karar: A seçeneği]**
- Admin panelden hangi SharePoint sitelerinin/kütüphanelerinin indeksleneceğini seçer **[Öneri]**.
- Worker, uygulama izniyle (application permission) seçili kütüphaneleri indeksler; Graph **delta** sorgularıyla değişiklikleri (ekleme/güncelleme/silme) periyodik çeker. Her belgenin izinleri (kullanıcı ve grup listesi) indekse yazılır.
- Kullanıcının grup üyelikleri Graph'tan çekilir ve önbelleklenir.
- **Canlı doğrulama:** Aday belgeler, **kullanıcının kendi (delegated) token'ı** ile Graph'tan istenir (toplu istek). 403/404 dönen belge atılır. Bu, "kullanıcı SharePoint'te açabiliyorsa AI da kullanabilir" kuralının doğrudan uygulamasıdır.
- **Herkese açık klasör raporu:** Panelde "Everyone / Everyone except external users / tüm şirket" ile paylaşılmış klasörlerin listesi gösterilir; admin canlıya almadan önce gözden geçirir.

### 9.3 Şirket dosya sunucusu (SMB) — iki mod, admin seçer **[Karar]**
Her dosya sunucusu bağlantısı için admin şu modlardan birini seçer:

**Mod 1 — Windows yetkilerini kullan**
- Worker, servis hesabıyla SMB üzerinden bağlanır, her dosya/klasörün NTFS güvenlik tanımını (SID listesi) okur ve indekse yazar.
- Kullanıcı ↔ SID eşleştirmesi Microsoft Graph'taki `onPremisesSecurityIdentifier` alanıyla yapılır (şirket AD'si Entra ile senkronsa vardır); kullanıcının AD gruplarının SID'leri de aynı şekilde alınır. "Everyone", "Authenticated Users", "Domain Users" gibi bilinen SID'ler doğru yorumlanır.
- **Ön kontrol:** Mod seçildiğinde sistem (a) yetkilerin okunabildiğini, (b) kullanıcıların SID'lerinin eşleştirilebildiğini test eder. Biri başarısızsa admin uyarılır ve bu kaynaktan **hiçbir belge açılmaz** (kapalı varsayılan).
- **Canlı doğrulama:** Aday dosyaların güvenlik tanımı Claude'a gitmeden önce SMB'den tekrar okunur (birkaç dakikalık önbellekle). Not: NTFS yetki değişiklikleri dosyanın değiştirilme tarihini değiştirmez; bu yüzden canlı doğrulama ve günlük tam yetki taraması gereklidir.

**Mod 2 — Panel kurallarını kullan**
- Admin, klasör yolu bazında kural tanımlar: `/Muhasebe/**` → Muhasebe departmanı; `/Yonetim/**` → Müdür rolü; `/Ortak/**` → herkes. Hedef olarak: departman, rol, departman+rol, belirli kullanıcı veya herkes seçilebilir.
- Alt klasör, üst klasörün kuralını miras alır; alt klasöre özel kural tanımlanırsa o geçerli olur **[Öneri]**.
- **Hiçbir kurala uymayan dosya kimseye açılmaz** (kapalı varsayılan).

**Yerel klasör kaynağı (deneme için)** **[Öneri]**: Docker'a bağlanan bir klasör de kaynak olarak eklenebilir (yalnızca panel kuralları modu). Geliştiricinin SMB sunucusu olmadan deneme yapmasını sağlar.

### 9.4 İndeksleme
- Desteklenen biçimler **[Öneri]**: PDF, DOCX, XLSX, PPTX, TXT, CSV, MD; eski DOC/XLS/PPT (LibreOffice ile dönüştürülerek); taranmış PDF ve görseller (Tesseract OCR, Türkçe dil paketi).
- Belgeler parçalara bölünür, her parça için embedding üretilir; arama **vektör + tam metin (Türkçe)** karışık yapılır.
- Embedding: varsayılan olarak **yerel, çok dilli model** (ör. bge-m3) konteyner içinde çalışır — ek API anahtarı gerekmez, belge içerikleri indeksleme için dışarı çıkmaz **[Öneri]**. Panelden dış bir embedding servisine geçiş seçeneği bırakılabilir (geçiş tam yeniden indeksleme gerektirir).
- Senkron sıklığı panelden ayarlanır (varsayılan: SharePoint delta 15 dk, SMB değişiklik taraması 30 dk, tam yetki taraması gece) **[Öneri]**.
- Panelde indeksleme durumu: kaynak başına belge sayısı, son senkron, hatalı dosyalar.

### 9.5 Kaynak gösterme
Her cevapta kullanılan belgeler listelenir; SharePoint belgeleri tıklanınca SharePoint'te açılır, sunucu dosyaları için dosya yolu gösterilir (indirme yetkisi kullanıcının o dosyaya erişimine bağlıdır) **[Öneri]**. Bilgi bulunamazsa AI uydurmaz, "bulamadım" der.

---

## 10. Mail ve Teams

### 10.1 Erişim
- Kullanıcının **kendi delegated token'ı** ile canlı (indekslenmeden) Graph üzerinden **[Öneri]**: mail arama/okuma, Teams sohbet ve kanal mesajları arama/okuma. Microsoft kendi yetkisini uygular; kullanıcı sadece kendi görebildiğini görür.
- Microsoft ile giriş yapan kullanıcıda ek "bağla" adımı yoktur; gerekli izinler girişte alınır.

### 10.2 Okuma + taslak + Gönder düğmesi **[Karar]**
- AI mail veya Teams mesajı yazması istendiğinde sohbet içinde **ayrı, düzenlenebilir bir kart** üretir:

```
┌─ ✉ Mail taslağı ──────────────────────────────┐
│ Kime:  ahmet.yilmaz@hareket.com.tr            │
│ Bilgi: (boş)                                  │
│ Konu:  Teklif revizyonu hk.                   │
│ ───────────────────────────────────────────── │
│ Merhaba Ahmet Bey, ...                        │
│        [Outlook'a taslak kaydet]  [Gönder ▶]  │
└───────────────────────────────────────────────┘
```

  Teams kartı: Kime (kişi veya ekip/kanal) + Metin + Gönder.
- Alanlar kullanıcı tarafından düzenlenebilir. Kime alanı şirket rehberinden (Graph) otomatik tamamlanır **[Öneri]**.
- **Gönderme işlemini AI yapamaz.** AI'nın elinde gönderme aracı yoktur; sadece taslak kartı üretebilir. "Gönder" düğmesi doğrudan arka uca istek atar ve kullanıcının token'ıyla gönderir. Mail yanıtı (bir maile cevap) durumunda ilgili mail dizisine yanıt olarak gider **[Öneri]**.
- Gönderilen kart "Gönderildi ✓ (saat)" durumuna geçer ve tekrar gönderilemez.

### 10.3 Gerekli Microsoft izinleri **[Öneri]**
Delegated: `openid profile email offline_access User.Read Files.Read.All Sites.Read.All Mail.ReadWrite Mail.Send Chat.Read ChatMessage.Send ChannelMessage.Read.All ChannelMessage.Send Team.ReadBasic.All Channel.ReadBasic.All People.Read User.ReadBasic.All`
Application: `Sites.Read.All Files.Read.All User.Read.All GroupMember.Read.All`
Hepsi tek bir Entra uygulama kaydında; yönetici onayı (admin consent) gerekir. Panel bu listeyi ve kurulum adımlarını gösterir.

---

## 11. Sohbet ekranı

### 11.1 Temel
- Türkçe arayüz, mobil uyumlu.
- Sohbet geçmişi (kullanıcıya özel; yeniden adlandırma, silme, arama).
- Yanıtlar akışlı (streaming) gelir.
- AI hangi aracı kullanıyorsa kısaca gösterilir ("Belgelerde aranıyor…", "Mailler okunuyor…").

### 11.2 Sohbete dosya yükleme
Kullanıcı dosya yükleyip hakkında soru sorabilir. Yüklenen dosya sadece o sohbette kullanılır, indekse eklenmez.

### 11.3 AI'nın araçları
`belge_ara`, `belge_oku`, `mail_ara`, `mail_oku`, `teams_ara`, `teams_oku`, `mail_taslagi_olustur`, `teams_taslagi_olustur`. Kullanıcıda ilgili bağlantı yoksa (ör. yerel hesap) o araç AI'ya hiç verilmez.

### 11.4 Departman asistanları
Admin panelden asistan tanımlar: ad, açıklama, ek talimatlar (ör. "teklif yazarken şu formatı kullan"), hazır soru şablonları, kimlerin kullanabileceği (departman/rol). Kullanıcı sohbet başlatırken "Genel asistan" veya kendisine açık bir departman asistanını seçer. Asistan yetkiyi **genişletemez**, sadece talimat ekler.

### 11.5 Şirket tanıtımı
Admin panelden şirket hakkında genel bir metin (ne iş yapar, üslup, kısaltmalar) girer; tüm sohbetlere sistem talimatı olarak eklenir.

---

## 12. Yönetim paneli

| Sayfa | İçerik |
|---|---|
| Gösterge | Aktif kullanıcı, soru sayısı, bu ayki maliyet, kaynak/senkron durumu, son hatalar |
| Kullanıcılar | Liste, departman/rol atama, sistem yetkisi, pasif yapma, test (yerel) kullanıcı ekleme |
| Departmanlar / Roller | Ekle, düzenle, sil |
| Bilgi kaynakları | SharePoint site seçimi; SMB ve yerel klasör bağlantıları; mod seçimi; panel kuralları; senkron sıklığı; indeks durumu; "herkese açık" raporu; "şimdi senkronla" |
| Entegrasyonlar / API ayarları | Aktif AI sağlayıcı seçimi (Claude / Gemini); Claude API anahtarı + model seçimi; Gemini API anahtarı + model seçimi; Microsoft (Tenant ID, Client ID, Client Secret); SMB bilgileri (adres, paylaşım, kullanıcı, şifre). Her biri için **"Bağlantıyı test et"** |
| Asistanlar | Departman asistanları ve şablonlar |
| Şirket tanıtımı | Sistem talimatı metni |
| Limitler | Kullanıcı/departman aylık limitleri, model fiyat tablosu |
| Denetim kayıtları | Kim, ne zaman, hangi araçları kullandı, hangi belgelere erişildi |
| Sistem | Yedekleme durumu, sürüm, sağlık kontrolü |

---

## 13. Güvenlik, uyum, maliyet

### 13.1 API anahtarlarının saklanması **[Karar: panelden girilir] / [Öneri: yöntem]**
- Anahtarlar veritabanında **şifreli** saklanır (AES-GCM).
- Şifreleme ana anahtarı ilk açılışta **otomatik üretilir** ve Docker volume'unda bir dosyada tutulur — kimsenin elle bir şey yapması gerekmez. Panel, bu dosyanın yedeklenmesi gerektiğini uyarır (kaybolursa anahtarlar yeniden girilir).
- Panelde kaydedilmiş anahtarın sadece son 4 karakteri görünür. Anahtarlar loglara yazılmaz, API yanıtlarında asla dönmez.

### 13.2 Denetim kaydı ve gizlilik **[Öneri]**
- Varsayılan: meta veri kaydedilir (kullanıcı, zaman, kullanılan araçlar, erişilen belge kimlikleri, gönderilen mail/mesajların alıcıları ve zamanı, token kullanımı).
- Soru/cevap metinlerinin admin tarafından görülebilmesi **varsayılan kapalı**; panelden açılabilir ve açıkken kullanıcılara bilgilendirme gösterilir (KVKK).
- Kayıt saklama süresi panelden ayarlanır (varsayılan 180 gün).

### 13.3 Maliyet kontrolü
- Her istekte token kullanımı kaydedilir; model fiyat tablosuyla TL/USD maliyeti hesaplanır.
- Kullanıcı ve departman bazında aylık limit; limit dolunca kullanıcı bilgilendirilir ve yeni soru engellenir (admin hariç) **[Öneri]**.

### 13.4 Belge içine gizlenmiş talimatlar (prompt injection)
- Belge/mail içerikleri Claude'a "veri" olarak, açıkça işaretlenmiş bloklar içinde verilir; sistem talimatı bunların talimat olarak izlenmemesini söyler.
- Asıl koruma mimaridir: AI yetkisiz belgeye zaten ulaşamaz (bölüm 9) ve hiçbir şeyi gönderemez (bölüm 10.2). En kötü durumda yanlış bir taslak üretir, kullanıcı görür.

### 13.5 Diğer
- HTTPS (Caddy). Oturumlar güvenli çerezle; CSRF koruması.
- Kullanıcıların Microsoft token'ları şifreli saklanır, yenileme token'ı ile tazelenir.
- PostgreSQL günlük otomatik yedek (volume'a, 7 gün saklama) **[Öneri]**.

---

## 14. Kurulum sihirbazı **[Karar]**

İlk açılışta:
1. **Admin hesabı oluştur — zorunlu.** Atlanamaz.
2. Microsoft bağlantısı (Entra uygulama kaydı adımları ekran ekran + izin listesi) — **Atla**.
3. AI sağlayıcı seçimi (Claude veya Gemini) + o sağlayıcının API anahtarı + model — **Atla**.
4. Dosya sunucusu bağlantısı + yetki modu — **Atla**.

Atlanan her adım panelden daha sonra yapılabilir. Eksik ayarlar panel göstergesinde "yapılandırılmadı" olarak görünür. AI anahtarı girilmemişse sohbet ekranı "AI henüz yapılandırılmadı" mesajı gösterir.

---

## 15. Geliştirici / deneme kolaylıkları **[Öneri]**

- Microsoft olmadan deneme: yerel hesaplar + yerel klasör kaynağı + panel kuralları ile tüm yetki mantığı denenebilir.
- Örnek veri komutu: birkaç departman, rol, test kullanıcısı ve örnek belgeler oluşturur.
- Yetki mantığı için otomatik testler: "X kullanıcısı Y belgesini göremez" senaryoları zorunlu test kapsamındadır.

---

## 16. İnceleme sonrası kararlar **[Öneri]**

- **Yapım sırası:** Hareket'te AD/Entra senkronu olup olmadığı bilinmediği için önce **Panel kuralları modu** uçtan uca yapılır ve test edilir; **Windows yetkileri modu** sonra eklenir. Ön kontrol (bölüm 9.3) mod kullanılamıyorsa zaten kapalı tutar.
- **Kullanıcı bilgilendirme / KVKK:** İlk girişte kullanıcıya "soruların ve ilgili belge parçalarının Claude API'sine (yurt dışı) gönderildiği" bilgisini veren ve onay alınan bir ekran gösterilir; metni panelden düzenlenir. Hukuki uygunluk değerlendirmesi Hareket'in sorumluluğundadır. AI sağlayıcı katmanı soyut yazılır; ileride AWS Bedrock / Google Vertex üzerinden Claude eklenebilir.
- **SharePoint uygulama izni:** Varsayılan `Sites.Read.All`. Hareket IT'si yalnızca `Sites.Selected` verirse, panel seçilen siteler için gereken izin adımlarını gösterir (ikinci öncelik).
- **SharePoint izin okuma:** Uygulama kimlik doğrulaması için client secret yanında sertifika desteği de eklenir (bazı izin uç noktaları sertifika ister).
- **NTFS değerlendirmesi:** Deny girdileri ve paylaşım (share) düzeyi izinleri de hesaba katılır; şüpheli durumda kapalı.

### 16.1 Bilinmeyenler için varsayılanlar (kullanıcı "varsayılan koy" dedi)

**Kurulacak makine** **[Öneri]**
- Hedef: Docker çalıştıran **Linux** makine (önerilen Ubuntu 24.04 LTS); dosya sunucusu Windows ise yanına bir Linux sanal makine açılır. Windows üzerinde Docker hedeflenmez.
- Minimum: 4 vCPU, 8 GB RAM, 100 GB disk. Önerilen: 8 vCPU, 16 GB RAM. GPU gerekmez.
- Uygulama dosya sunucusunun ağı içindeyse doğrudan SMB. Değilse **isteğe bağlı VPN konteyneri** (WireGuard veya OpenVPN): admin VPN yapılandırma dosyasını panelden yükler, konteyner o ağa bağlanır, worker SMB'ye oradan ulaşır. İkinci öncelik.
- Embedding: varsayılan yerel model. Panelde "Dış embedding servisi (Voyage AI)" seçeneği olur. Makine zayıfsa admin buna geçer (yeniden indeksleme gerekir).

**Ölçek varsayımı** **[Öneri]**
- 200 kullanıcıya kadar, toplam 200.000 dosya / 500 GB'a kadar veri. Tasarım ve testler bu ölçeğe göre yapılır.
- İlk indeksleme arka planda, sıra ile ilerler; panelde ilerleme ve tahmini süre gösterilir. Sistem indeksleme bitmeden de kullanılabilir.
- Soru başına canlı yetki doğrulaması en fazla ~20 aday belgeyle sınırlanır (Graph toplu isteği tek çağrı).
- Bu ölçeğin çok üstü ortaya çıkarsa (milyonlarca dosya) arama ve tarama tarafı yeniden değerlendirilir.

**Deneme ortamı** **[Karar]**
- Geliştirici kendi Microsoft 365 deneme/geliştirici ortamını açar; SharePoint, mail ve Teams özellikleri orada uçtan uca denenir.
- Geliştirme Docker profili bir **Samba konteyneri** içerir; SMB bağlantısı ve panel kuralları modu gerçek SMB üzerinden denenir.
- Windows yetkileri modu: deneme ortamında AD senkronu olmayacağından, NTFS yetki okuma ve SID eşleştirme mantığı sentetik verilerle otomatik testlerle doğrulanır; gerçek ortamda ilk denemede ön kontrol ekranı ayrıntılı teşhis gösterir.

## 18. Ek: Gemini desteği ve abonelik sorusu **[Karar]** (2026-12-20)

- **Sağlayıcılar:** Claude (Anthropic API) ve Google Gemini (Gemini API). Admin ikisinin de anahtarını girebilir; **aktif sağlayıcı** panelden tek seçimle belirlenir (varsayılan Claude). Sohbet (Aşama 2) yalnızca aktif sağlayıcıyı kullanır. Sağlayıcı katmanı soyut yazılır.
- **Gemini anahtarı:** Google AI Studio / faturalandırması açık bir Google Cloud projesinden alınır. Gemini API'nin ücretsiz katmanında Google gönderilen içeriği ürünlerini geliştirmek için kullanabilir ve insan inceleyiciler okuyabilir; ücretli katmanda kullanmaz. Panelde bu uyarı gösterilir; şirket verisi için ücretli proje şarttır.
- **Abonelik (claude.ai / Gemini aboneliği):** Uygulamaya bağlanamaz. Anthropic, claude.ai girişinin üçüncü taraf uygulamalarda kullanılmasına ve bu bilgilerin saklanmasına izin vermez; uygulamalar Console API anahtarı kullanır. Kullanıcıya göre Hareket'in planı büyük olasılıkla Enterprise **[Varsayım — teyit edilmedi]**; Enterprise'da plana dahil aylık API kredisi yoktur (yalnızca Max/Ultra/Team'de var; Team ise ayda en fazla 500 $ kredi claude.ai → Organization settings → Billing'den bir Console organizasyonuna bağlanabilir); API kullanımı Console organizasyonuna ayrıca faturalanır. KVKK bilgilendirme metni aktif sağlayıcıya göre yazılır.

## 17. Geliştiriciye (builder) bırakılanlar

- Arayüz görsel tasarımı ve bileşen kütüphanesi seçimi.
- Parça boyutu, arama sıralaması, embedding modelinin kesin seçimi (çok dilli, Türkçe'de iyi olmak şartıyla).
- Önbellek süreleri, kuyruk yapısı, tablo şeması ayrıntıları.
- HTTPS sertifikasının iç ağ/dış adres senaryosuna göre nasıl alınacağı.
- Varsayılan Claude modeli (panelden değiştirilebilir olmak şartıyla, güncel model).
