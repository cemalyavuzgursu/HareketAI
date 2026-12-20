# HareketAI

Şirket içi dosya ve e-posta verisi üzerinde, kullanıcı yetkilerine saygı duyan yapay zekâ asistanı.
Bu depo Aşama 1'i (temel: kurulum sihirbazı, giriş, yönetim paneli, entegrasyon ayarları) içerir.

API anahtarları (Claude, Gemini, Microsoft 365 vb.) **yalnızca yönetim panelinden** girilir; `.env` dosyasına,
koda veya komut satırına yazılmaz. Panelde kaydedilen anahtarlar şifreli saklanır ve arayüzde yalnızca son 4 karakteri görünür.

## Gereksinimler

- **Linux** (önerilen: Ubuntu 24.04 LTS) üzerinde Docker Engine + Docker Compose v2. Windows üzerinde Docker hedeflenmez.
- Minimum: 4 vCPU, 8 GB RAM, 100 GB disk. Önerilen: 8 vCPU, 16 GB RAM. GPU gerekmez.
- 80 (ve HTTPS için 443) numaralı portlar boş olmalıdır.
- Yığın `10.251.0.0/24` iç Docker ağını kullanır; bu aralık makinenizdeki başka bir ağla çakışıyorsa
  `docker-compose.yml` içinde `subnet`, `ip_range`, proxy `ipv4_address` ve api'nin `--forwarded-allow-ips` değerini **birlikte** değiştirin
  (proxy adresi `ip_range` dışında kalmalıdır; X-Forwarded-For yalnızca bu adresten güvenilir sayılır).
- **İstemci IP'si:** Giriş denemesi sınırı gerçek istemci IP'sine bağlıdır. Linux sunucuda IPv4 ile yayınlanan portlar kaynak IP'yi korur.
  Sunucuya IPv6 ile erişiliyorsa `/etc/docker/daemon.json` içine `"userland-proxy": false` ekleyip Docker'ı yeniden başlatın
  (ya da portları IPv6'da yayınlamayın). Docker Desktop (Windows/Mac) istemci IP'lerini gizler; yalnızca geliştirme için kullanın.
  Sınırlar (15 dakikalık pencere): aynı e-posta + IP için 5, aynı IP'den tüm hesaplar için toplam 30 hatalı deneme.
  Son 30 gün içinde o IP'den başarıyla giriş yapmış kullanıcılar IP toplam sınırından muaftır (VPN/NAT arkasındaki ofisler için).

## Kurulum

```bash
git clone https://github.com/cemalyavuzgursu/HareketAI.git
cd HareketAI
cp .env.example .env
# .env dosyasını açın ve POSTGRES_PASSWORD değerini doldurun (yalnızca harf/rakam)
docker compose up -d --build
```

Tarayıcıda makinenin adresini açın (örn. `http://SUNUCU-ADRESI/`); kurulum sihirbazı açılır.
Yönetici hesabı zorunludur; Microsoft 365 ve yapay zekâ adımları "Atla" ile geçilebilir, sonradan
**Yönetim → Entegrasyonlar** sayfasından girilir.

> **Güvenlik:** Kurulumdan hemen sonra admin hesabını oluşturun; kurulum tamamlanana kadar sistemi dışarıya açmayın.
> Kurulum sihirbazı ilk admin oluşturulana kadar herkese açıktır.

### Yapay zekâ sağlayıcısı

**Yönetim → Entegrasyonlar → Yapay zekâ sağlayıcısı** bölümünden Claude veya Google Gemini seçilir; sohbet seçili sağlayıcıyla çalışır.

- **Claude:** Anahtar Claude Console'dan (platform.claude.com → API Keys) alınır. claude.ai aboneliği (Pro/Team/Enterprise) uygulamaya bağlanamaz; API kullanımı Console hesabına ayrıca faturalanır.
- **Gemini:** Anahtar faturalandırması açık bir Google Cloud projesinden (Google AI Studio) alınır. Ücretsiz katmanda Google gönderilen içeriği ürünlerini geliştirmek için kullanabilir; şirket verisi için ücretsiz anahtar kullanmayın.

### HTTPS

`.env` içinde `SITE_ADDRESS` değerini alan adınız yapın (örn. `SITE_ADDRESS=ai.sirket.com`) ve `COOKIE_SECURE=true` ayarlayın;
Caddy sertifikayı otomatik alır (alan adı bu makineye çözülmeli, 80/443 internetten erişilebilir olmalı).
HTTPS kurulmadan `COOKIE_SECURE=true` bırakılırsa düz HTTP'de giriş yapılamaz.

### Yedekleme ve veri (ÖNEMLİ)

- **`api-data` volume'undaki `master.key` dosyasını yedekleyin.** Panelde kaydedilen tüm API anahtarları bu anahtarla şifrelenir;
  dosya kaybolursa kayıtlı anahtarlar çözülemez ve hepsini yeniden girmeniz gerekir. Yedek almak için:
  `docker compose cp api:/data/master.key ./master.key.yedek` (dosyayı güvenli bir yerde saklayın, depoya koymayın).
- Veritabanı `db-data` volume'unda durur; düzenli `pg_dump` alın: `docker compose exec db pg_dump -U hareket hareket > yedek.sql`.
- `POSTGRES_PASSWORD` yalnızca `db-data` volume'u **ilk oluşturulurken** etkilidir; sonradan `.env` içindeki şifreyi değiştirmek
  veritabanı şifresini değiştirmez. (Geliştirme yığınındaki `docker/db-init` başlangıç betikleri de yalnızca taze volume'da çalışır; üretim yığını başlangıç betiği bağlamaz.)
- `docker compose down -v` tüm volume'ları (veritabanı ve `master.key` dahil) siler. Üretimde `-v` kullanmayın.

### Güncelleme

```bash
git pull
docker compose up -d --build
```

Veritabanı migrasyonları `api` açılırken otomatik çalışır.

## Geliştirme

Geliştirme yığını ayrı bir proje olarak çalışır (`docker-compose.dev.yml`, portlar yalnızca 127.0.0.1'e bağlanır):

```bash
docker compose -f docker-compose.dev.yml up -d db api   # veritabanı + API (http://localhost:8000)
cd frontend && npm ci && npm run dev                    # arayüz (http://localhost:3000)
```

Testler:

```bash
# Arka uç (konteyner içinde)
docker compose -f docker-compose.dev.yml run --rm api pytest

# Uçtan uca (Playwright; geliştirme yığını açık olmalı, veritabanını sıfırlar)
cd frontend && npx playwright install chromium && npx playwright test

# Üretim yığınına karşı (sıfırlama atlanır; taze volume ile başlatılmış olmalı)
BASE_URL=http://localhost SKIP_RESET=1 npx playwright test e2e/setup.spec.ts
```
