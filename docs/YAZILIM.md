# DepoGöz yazılımı

Bu belge depodaki yazılımın bütününü anlatır: `backend/` (Python, FastAPI), `web/` (React, three.js), `pi/` (Raspberry Pi kamera ajanı) ve `firmware/` (Arduino Uno sürüş kartı). Nasıl çalıştığını, nasıl çalıştırılacağını ve neyin doğrulanıp neyin doğrulanmadığını içerir.

> **Durum (16 Kasım 2026):** Yığının tamamı simülasyonda uçtan uca çalışıyor ve testlerle doğrulanıyor. **Gerçek donanımda hiçbir parçası henüz denenmedi.** Sahada sıralı deneme: [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md). Kalan işler: [DEVIR_NOTU.md](DEVIR_NOTU.md).

## Mimari

```text
 Raspberry Pi 3 × 4                 Jetson Orin Nano (DepoGöz sunucusu, :8000)              Tarayıcı
 ┌───────────────────┐   HTTP     ┌─────────────────────────────────────────────┐  REST   ┌──────────────────────┐
 │ pi/depogoz_cam.py │◀───────────│ kamera merkezi                              │◀───────▶│ giriş, genel bakış   │
 │ IMX519 (CSI)      │   kare     │   çek → çöz (zxing-cpp) → göze bağla        │  Web-   │ dijital ikiz (3B)    │
 └───────────────────┘            │       → mutabakat → SQLite + kanıt görüntüsü│  Socket │ sürüş ve görev       │
                                  │                                             │         │ taramalar, inceleme  │
 Arduino Uno ◀─── USB seri ──────▶│ robot çalışma zamanı (20 Hz denetim döngüsü)│         │ envanter             │
 2B LiDAR ──── USB / Ethernet ───▶│   elle sürüş · engel koruması · acil duruş  │         │ kameralar, cihazlar  │
 RealSense ─── USB 3 ────────────▶│   görevler · konum tahmini                  │         │ ayarlar              │
 PS4 kolu ──── USB / Bluetooth ──▶│   sürücüler: gerçek ya da simülasyon        │         └──────────────────────┘
                                  │ kimlik ve yetki · ayarlar · denetim kaydı   │
                                  └─────────────────────────────────────────────┘
```

Temel ilkeler:

- **Tek süreç.** Envanter, robot denetimi ve arayüz aynı sunucudadır; ayrı bir robot programı yoktur. ROS kullanılmıyor (bunun K-008 ile ilişkisi açık karar: [K-013](KARARLAR.md)).
- **Gerçek ve sanal aynı koddan geçer.** Her cihazın sanal karşılığı vardır. Simülasyon açıkken sürüş, engel koruması, görevler, kod çözme ve mutabakat gerçek donanımdakiyle aynı kodu çalıştırır; yalnız en alttaki sürücü değişir.
- **Emin olunmayan bilgi kesinmiş gibi yazılmaz.** Okunamayan ya da çelişen göz inceleme kuyruğuna düşer; hangi göze ait olduğu bilinmeyen okuma "konumsuz" saklanır.
- **3B çizim tarayıcıda yapılır.** Jetson yalnız derlenmiş dosyaları ve veriyi sunar; GPU'su AI modeline kalır.
- **İnternetsiz çalışır.** Yazı tipleri ve bütün betikler pakete gömülüdür.

## Çalışma kipleri

| | Simülasyon | Gerçek donanım |
|---|---|---|
| Sürüş | Sanal şasi (fizik, gecikme) | Arduino Uno, USB seri ([firmware/README.md](../firmware/README.md)) |
| LiDAR | Depo düzeninden ışın izleme | Hokuyo (SCIP 2.0) ya da RPLIDAR A serisi |
| Derinlik | Kaba derinlik görüntüsü | Intel RealSense D435 (`pyrealsense2`) |
| Raf kameraları | Göze göre üretilen görüntü (QR'lı koliler, adres etiketi) | Raspberry Pi düğümleri ([pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md)) ya da Jetson'daki CamArray |
| Konum | Sanal dünyanın gerçek konumu | Komuttan tahmin (enkoder takılınca enkoder) |

Kip üç yolla seçilir; üsttekiler alttakini ezer:

1. Komut satırı: `depogoz serve --sim` ya da `--real`.
2. Ortam değişkeni: `ENVANTER_SIMULATION=true|false`.
3. Arayüz: **Ayarlar → Robot ve sürüş → Simülasyon**. Varsayılanı Jetson'da kapalı, diğer bilgisayarlarda açıktır.

Simülasyon dünyası veritabanındaki depo düzeninden kurulur: gerçek test deposunun rafları arayüzden girilirse aynı görev önce orada prova edilebilir.

`ENVANTER_ROBOT_ENABLED=false` ile sunucu yalnız envanter ve arayüz olarak çalışır (sürüş, LiDAR ve görevler kapalı). Robotu başka bir yazılım sürecekse bu kip kullanılır; bkz. "Dış sistemler".

## Kimlik ve yetki

Giriş gerekir. Hiç kullanıcı yokken arayüz **ilk kurulum** ekranını açar ve yönetici hesabını oluşturur.

| Rol | Yapabildikleri |
|---|---|
| İzleyici | Her şeyi görür; **acil duruşa basabilir** |
| Operatör | + robotu sürer, görev başlatır ve durdurur, acil duruşu kaldırır, konumu düzeltir, kamerayla okur, incelemeyi sonuçlandırır, ayarları görür |
| Yönetici | + ayarları ve depo düzenini değiştirir, stok içe aktarır, tarama siler, kullanıcıları ve API anahtarlarını yönetir, denetim kaydını ve sistem günlüğünü görür, yedek alır |

- Parola özeti scrypt; oturum sunucuda saklanır ve tek tek kapatılabilir (kullanıcı menüsü → Oturumlar). Ayrıntı ve gerekçe: [K-012](KARARLAR.md).
- Hatalı giriş sınırı, oturum süreleri ve en kısa parola: **Ayarlar → Oturum güvenliği**.
- Değişiklik yapan her işlem **Ayarlar → Denetim kaydı**'na düşer.
- Betikler ve dış sistemler için **Ayarlar → API anahtarları**. Anahtar yalnız oluşturulduğunda bir kez gösterilir:

  ```bash
  curl -H "X-API-Key: ANAHTAR" http://JETSON_ADRESI:8000/api/robot/state
  ```

Komut satırı (`cd backend`):

| Komut | İşi |
|---|---|
| `.venv/bin/depogoz create-admin AD --name "Ad Soyad"` | Yönetici oluşturur (parolayı sorar) |
| `.venv/bin/depogoz reset-password AD` | Parolayı değiştirir, açık oturumları kapatır |
| `.venv/bin/depogoz users` | Kullanıcıları listeler |

> Varsayılan bağlantı HTTP'dir; parola yerel ağda şifresiz gider. HTTPS: `depogoz serve --ssl-certfile … --ssl-keyfile …` ([robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §9).

## Robot denetim katmanı

Kaynak: `backend/envanter/robot/`. Giriş noktası `runtime.py`; dosyanın başındaki açıklama döngüyü anlatır.

Her 50 ms'de bir:

1. Aygıtlar okunur (sürüş kartı, LiDAR, derinlik kamerası, oyun kolu).
2. Kimin sürdüğüne karar verilir: **acil duruş > elle sürüş (robota bağlı kol, sonra arayüz) > görev > bekleme**.
3. Engel koruması uygulanır, ivme sınırlanır.
4. İstenen hız (v, ω) sol/sağ görev oranına çevrilip sürüş kartına yollanır.
5. Konum güncellenir; durum ve LiDAR noktaları dijital ikize yayınlanır.

| Kip | Anlamı |
|---|---|
| `idle` | Komut yok, robot duruyor |
| `manual` | Operatör sürüyor (ölü adam anahtarı basılı) |
| `auto` | Görev sürüyor |
| `estop` | Yazılımsal acil duruş kilitli; elle kaldırılana kadar hareket yok |
| `offline` | Sürüş kartı bağlı değil |

**Durdurma güvencesi** üç katmanlıdır; herhangi biri tek başına motorları durdurur: denetim döngüsü taze komut gelmeyince hedefi sıfırlar, seri sürücü karta sıfır yollar, kart komut kesilince kendi bekçisiyle durur. Arayüz kapanırsa, ağ koparsa ya da sunucu çökerse robot durur.

**Elle sürüş.** Arayüzden klavye (W/A/S/D, Shift hassas kip, Boşluk acil dur), ekran kumandası ya da bilgisayara bağlı kol; robota (Jetson'a) bağlı PS4 kolu ayrıca okunur ve önceliklidir. Aynı anda tek kişi sürebilir.

**Engel koruması** (`safety.py`). Robotun önündeki, genişliği kadar koridora bakılır: yavaşlama mesafesinde hız düşer, durma mesafesinde o yöne hareket kesilir; yerinde dönüş serbesttir. LiDAR tek bir yatay dilimi görür; derinlik kamerası onun altında ve üstünde kalan engelleri ekler. LiDAR arkayı görmüyorsa geri gidişte hız düşük bir değerle sınırlanır ("kör hareket"). Bu yazılımsal korumadır; **donanımsal acil durdurmanın yerini tutmaz** ve röle yazılımdan görülmez.

**Konum.** Simülasyonda gerçek konum bilinir. Gerçek robotta enkoder takılı olmadığı için konum, verilen komuttan tahmin edilir ve kayar; operatör **Dijital ikiz → Konumu ayarla** ile düzeltir. Konum yeniden başlatmada korunur.

### Görevler

| Görev | Ne yapar | Nerede çalışır |
|---|---|---|
| Elle tarama | Robotu operatör sürer (ya da robot durur); kameralar belirli aralıkla ya da "Şimdi çek" ile çekip okur | Gerçek + simülasyon |
| Koridor taraması | Robot rafa paralel konur; LiDAR ile rafın ön yüzüne sabit mesafede ilerler, adım adım durup çeker, raf bitince durur. Depodaki konumunu bilmesi gerekmez | Gerçek + simülasyon |
| Tam tur | Bütün rafları rafın önünden akarak dolaşır, her gözde çeker, başlangıca döner. Kayıtlı haritada konum ve haritaya yerleştirilmiş raflar ister (K-018, K-020) | Gerçek (haritayla; 30 Kasım'da robotta çalıştı) + simülasyon |

Görevler duraklatılıp sürdürülebilir. Operatör sürüşü devralırsa görev duraklar; LiDAR verisi kesilirse ya da sürüş kartı koparsa da duraklar.

### Kod hangi göze ait?

Bir karede okunan koli kodu şu sırayla göze bağlanır ([K-015](KARARLAR.md)):

1. Görevin açıkça bildirdiği göz.
2. Aynı karede okunan **raf adres etiketi** (göz kodunu taşıyan QR; **Ayarlar → Depo düzeni → Adres etiketlerini yazdır**).
3. Kodun **stok listesinde** kayıtlı olduğu göz.

Hiçbiri sonuç vermezse okuma konumsuz saklanır ve **Taramalar**'da ayrı listelenir.

## Göz durumları

Okunan kodlar beklenen stokla (WMS'ten CSV) ve görünen koli sayısıyla karşılaştırılır (`services/reconcile.py`).

| Durum | Anlamı | 3B'de |
|---|---|---|
| Doğrulandı | Okunan kodlar beklenenle birebir aynı | Kraft koli, yeşil etiket |
| Çelişki | Beklenmeyen kod var ya da beklenen koli yok | Yerinde olmayan koli kırmızı yanıp sönen "hayalet"; yanlış koli kırmızı |
| Okunamadı | Koli görünüyor ama kimliği okunamadı | Sarı koli |
| Boş | Göz boş ve boş olması bekleniyordu | Zeminde gri işaret |
| Stok bilgisi yok | Kod okundu ama bu göz için beklenen stok tanımlı değil | Mavi etiketli koli |
| Taranmadı | Henüz bu gözün sonucu yok | Soluk, yarı saydam koli |

"Görünen koli sayısı" (`box_count`), eksik koliyle okunamayan koliyi birbirinden ayırır. Simülasyonda sanal dünyadan gelir; gerçek robotta ileride koli tespit modeli verecek (yol haritası H). Değer yokken sistem temkinli davranır ve "okunamadı" der.

Kod okuma (`services/decoder.py`) karşılaştırma yöntemlerine göre işaretlenir: **B0** tam görüntü, **B1** klasik ön işleme yedeği, **A1** AI tespit modelinin kırptığı bölge (ileride). Her okuma hangi yöntemle bulunduğunu kaydeder. Okunacak kod türleri **Ayarlar → Tarama → Okunacak kod türleri** ile sınırlanır (K-022); boşsa bütün türler okunur.

## Çalıştırma (geliştirme)

İlk kurulum, her makinede bir kez:

```bash
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
cd web && npm install
```

Arayüzü derleyin (dosyalar `web/dist` altına çıkar; sunucu bunları kendisi sunar):

```bash
cd web && npm run build
```

Sunucuyu simülasyonla başlatın, sonra http://localhost:8000 adresini açın:

```bash
cd backend && .venv/bin/depogoz serve --port 8000 --sim
```

İlk açılışta veritabanı boşsa bir **demo deposu** oluşturulur. **Genel bakış → Simülasyon turunu başlat** sanal robotu bütün depoda dolaştırır: senaryoda bilerek konmuş 2 kayıp koli, 2 hasarlı etiket, 1 yanlış yere konmuş koli ve 1 kayıt dışı koli vardır (toplam 7 sorunlu göz); tur bitince sistemin bunların kaçını yakaladığı gösterilir.

Arayüz üzerinde çalışırken anlık yenileme için `npm run dev` (http://localhost:5173; API'yi :8000'e yönlendirir).

Testler ve kod denetimi:

```bash
cd backend && .venv/bin/python -m pytest -q && .venv/bin/ruff check envanter tests
```

```bash
cd web && npm run typecheck
```

Faydalı komutlar (`cd backend`):

| Komut | İşi |
|---|---|
| `.venv/bin/depogoz ports` | Takılı USB seri aygıtları (sürüş kartı, LiDAR) |
| `.venv/bin/depogoz doctor` | Robotu denetler: servis, disk, veritabanı, sürüş kartı, LiDAR, RealSense, Pi'ler; ne yapılacağını yazar |
| `.venv/bin/depogoz print-sheet -o test.pdf` | Yazdırılabilir A4 barkod/QR test sayfası |
| `.venv/bin/depogoz benchmark --code KL-992104` | Hasarlı QR okuma dayanıklılık testi |
| `.venv/bin/depogoz demo-world` | Demo deposunu veritabanına ekler |

### macOS + iCloud uyarısı

Masaüstü/Belgeler iCloud'a senkronize ediliyorsa ve diskte yer azsa, macOS dosyaları buluta boşaltır. Python ve Node bu dosyaları okurken dakikalarca takılabilir (K-005). Çözümler:

- **En iyisi:** projeyi iCloud dışında bir klasörde tutmak (ör. `~/Projeler/bitirme`).
- **Proje Masaüstünde kalacaksa:** `.venv` ve `node_modules` klasörlerini sonu `.nosync` ile biten bir klasöre koyup sembolik bağ vermek. iCloud bu klasörlere dokunmaz.

```bash
cd backend && python3.11 -m venv .venv.nosync && ln -s .venv.nosync .venv
```

## Jetson'a kurulum

Jetson'a bağlanma, kodu çekme ve servisi yönetme: [CALISMA_REHBERI.md](CALISMA_REHBERI.md) §3–§4. Yeni sürüme geçiş adımları (bağımlılıklar, arayüz derlemesi, servis dosyası, ilk yönetici): [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §1.

Kısaca:

```bash
cd ~/bitirme/backend && python3 -m venv .venv && .venv/bin/pip install -e ".[realsense]"
```

```bash
export PATH=$HOME/.local/node/bin:$PATH && cd ~/bitirme/web && npm ci && npm run build
```

```bash
sudo cp ~/bitirme/jetson/depogoz.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now depogoz
```

Servis sunucuyu `depogoz_fc` kullanıcısıyla çalıştırır; seri portlar, oyun kolu ve kamera için gereken gruplar servis dosyasındadır. Veri (veritabanı, kanıt görüntüleri, robotun son konumu) `~/depogoz-veri` altında durur. Jetson'da Python 3.10 kullanılır; kod ve testler 3.10 ile de doğrulanmıştır.

## Ayarlar

İki tür ayar vardır.

**Açılış ayarları** ortam değişkenleridir (`ENVANTER_` öneki; `backend/envanter/config.py`):

| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `ENVANTER_DATA_DIR` | `./var` | Veritabanı ve görüntülerin klasörü |
| `ENVANTER_SIMULATION` | boş | `true` / `false`: simülasyonu zorlar; boşsa arayüzdeki ayar geçerlidir |
| `ENVANTER_ROBOT_ENABLED` | `true` | `false`: yalnız envanter ve arayüz |
| `ENVANTER_COOKIE_SECURE` | boş | Oturum çerezine Secure bayrağı; boşsa HTTPS'te kendiliğinden eklenir |
| `ENVANTER_TRUST_PROXY` | `false` | Sunucu bir ters vekilin arkasındaysa istemci adresi `X-Forwarded-For`'dan okunur |

**Çalışma ayarları** veritabanında durur ve arayüzden değişir (`services/settings_store.py`). Değişiklik hemen uygulanır; sunucuyu yeniden başlatmak gerekmez.

| Bölüm (Ayarlar →) | İçerik |
|---|---|
| Genel | Sistem adı, kurum, robotun bulunduğu depo |
| Depo düzeni | Depolar, raflar, gözler; adres etiketleri |
| Robot ve sürüş | Simülasyon, şasi ölçüleri, hız ve ivme sınırları, sürüş kartı portu ve yönleri, en küçük PWM, enkoder, batarya eşiği |
| Engel koruması | Durma ve yavaşlama mesafeleri, robotun ölçüleri, görülmeyen yöne hız sınırı |
| LiDAR | Sürücü, bağlantı, montaj konumu ve yönü, kullanılan açı, haritaya ekleme |
| Derinlik kamerası | Akış, montaj, engel korumasında ve haritada kullanım |
| Kameralar | Kamera düğümleri (kimlik, adres, yükseklik, baktığı yön), paylaşılan anahtar, ağ duyurusu |
| Oyun kolu | Robota bağlı kol: tuş düzeni, ölü bölge, hassasiyet |
| Tarama | Göz eşleme yöntemi, yeniden çekim, elle tarama aralığı, koridor taraması mesafesi ve adımı |
| Kullanıcılar, API anahtarları, Oturum güvenliği, Denetim kaydı | Erişim |
| Sistem | Sürüm, depolama, sunucu günlüğü, veritabanı yedeği |

## API

Etkileşimli belge sunucu çalışırken `http://SUNUCU:8000/docs` adresindedir. Bütün uçlar `/api` altındadır ve oturum çerezi ya da `X-API-Key` ister (`/api/health` ve `/api/auth/status`, `login`, `setup` dışında).

| Alan | Uçlar |
|---|---|
| Kimlik | `/api/auth/status`, `setup`, `login`, `logout`, `me`, `password`, `sessions` |
| Depo ve envanter | `/api/warehouses`, `/api/racks`, `/api/warehouses/{id}/twin`, `summary`, `map`; `/api/locations/{id}`; `/api/stock`, `/api/stock/import`, `/api/stock/export.csv`; `/api/label-sheet` |
| Tarama | `/api/scans`, `/api/scans/{id}`, `captures`, `finish`, `export.csv`; `/api/review`, `/api/observations/{id}/review` |
| Robot | `/api/robot/state`, `estop`, `estop/reset`, `pose`, `restart`, `lidar`, `front.jpg`, `front/stream`, `sim`; WebSocket `/api/robot/teleop` |
| Görev | `/api/missions`, `/api/missions/current`, `/api/missions/current/{stop\|pause\|resume\|capture}` |
| Kameralar | `/api/cameras`, `/api/cameras/{id}/stream`, `snapshot`, `focus`, `autofocus`; `/api/cameras/read` |
| Cihazlar | `/api/devices` |
| Yönetim | `/api/users`, `/api/api-keys`, `/api/settings`, `/api/audit`, `/api/system`, `/api/system/logs`, `/api/system/backup` |
| Araçlar | `/api/decode` (görüntü yükle, çöz), `/api/test-sheet` |
| Canlı olaylar | WebSocket `/api/ws` |

`/api/camera/*` uçları eski CamArray düzeni içindir.

### Dış sistemler

**Beklenen stok** (WMS dışa aktarımı; yönetici):

```http
POST /api/stock/import?warehouse_id=1   (multipart: file=stok.csv)
```

CSV başlıkları `location_code;code;quantity;description`. Ayraç `;` ya da `,` olabilir.

**Taramayı dışarıdan beslemek.** Görüntüyü başka bir yazılım çekiyorsa (ör. robotu ROS sürüyorsa; K-013 seçenek b) aynı hat HTTP ile kullanılır:

```http
POST /api/scans
{"warehouse_id": 1, "mode": "robot", "note": "A koridoru gece sayımı"}
```

```text
POST /api/scans/{scan_id}/captures      (multipart form)
  image                 JPEG/PNG dosyası (özgün çözünürlük; kanıt olarak saklanır)
  location_code         ör. A01-2-3  (raf-seviye-pozisyon)
  camera_id             ör. cam1
  vertical_position_mm  kameranın yüksekliği
  box_count             (isteğe bağlı) görünen koli sayısı
```

Bitince `POST /api/scans/{scan_id}/finish`; sonuç `GET /api/scans/{scan_id}/export.csv`.

**Konum ve LiDAR'ı dışarıdan beslemek** (yalnız `ENVANTER_ROBOT_ENABLED=false` iken anlamlıdır; 5–10 Hz):

```http
POST /api/robot/telemetry
{
  "warehouse_id": 1,
  "pose": {"x": 5.2, "y": 7.5, "yaw": 0.0},
  "mast_mm": 750,
  "state": "moving",
  "points": [[1.2, 0.4, 0.6]]
}
```

`points` robot ekseninde (x ileri, y sol, z yukarı) 3B noktalardır; 2B LiDAR için `scan2d` gönderilebilir (`angle_min`, `angle_increment`, `ranges`; ROS `LaserScan` ile aynı alanlar).

## Kod haritası

| Yer | İçerik |
|---|---|
| `backend/envanter/main.py` | Uygulama, güvenlik başlıkları, açılış ve kapanış |
| `backend/envanter/api/` | Uçlar; yetki kuralları `deps.py` |
| `backend/envanter/security.py` | Parola özeti, oturum belirteçleri, giriş sınırı |
| `backend/envanter/services/` | `decoder` (kod çözme), `reconcile` (mutabakat), `association` (göz eşleme), `capture` (çek ve oku), `inventory` (kayıt), `settings_store`, `audit`, `mapping` (LiDAR haritası) |
| `backend/envanter/robot/runtime.py` | Denetim döngüsü |
| `backend/envanter/robot/` | `kinematics`, `safety`, `missions`, `drive` + `protocol` (sürüş kartı), `lidar/` (Hokuyo, RPLIDAR, sanal), `depth` (RealSense), `gamepad`, `cameras/hub`, `ports`, `world` (simülasyon) |
| `web/src/` | `shell/` (menü, üst çubuk, acil dur), `pages/` (sayfalar), `three/` (3B sahne), `teleop.ts` (sürüş kanalı), `store.ts` (durum), `api.ts` |
| `pi/depogoz_cam.py` | Kamera ajanı |
| `firmware/surus/` | Sürüş kartı firmware'i |

## Testler

`cd backend && .venv/bin/python -m pytest -q` (163 test). Öne çıkanlar:

- **Simülasyonda uçtan uca:** elle adımlanan denetim döngüsüyle görevler saniyeler içinde koşar. Tam tur 72 gözü tarar; senaryodaki 7 sorunlu gözün 7'sini yakalar, yanlış alarm vermez, çarpışmaz.
- **Güvenlik:** bekçi, ölü adam anahtarı, engel önünde durma, kör geri gidiş sınırı, acil duruş kilidi, ikinci operatörün devralamaması.
- **Firmware:** `surus.ino`'nun aynısı bilgisayarda derlenir ve Jetson tarafındaki seri sürücüyle konuşturulur.
- **LiDAR sürücüleri:** Hokuyo SCIP 2.0 ve RPLIDAR, protokolü konuşan sahte cihazlara karşı.
- **Pi ajanı:** sahte kamerayla gerçek HTTP üzerinden ajan → merkez → kod çözme → mutabakat.
- **Kimlik:** roller, giriş kilidi, oturumlar, API anahtarları, köken denetimi.

Arayüz ayrıca tarayıcıda simülasyonla sayfa sayfa denendi (masaüstü ve telefon genişliği).

## Bilinen sınırlar

- **Donanımda doğrulananlar ve doğrulanmayanlar** [DEVIR_NOTU.md](DEVIR_NOTU.md)'nin başında ve sonunda. Kısaca: sürüş, LiDAR, RealSense, kol, tek kamera, haritalama, hedefe gidiş ve tam tur robotta çalıştı; basılı Code 128 ile okuma oranı, çoklu kamera ve ROS 2 yolu robotta denenmedi.
- **Enkoder takılı değil, IMU yok:** konum LiDAR'ın kayıtlı haritayla eşleşmesinden ve sürüş komutundan gelir. Uzun, özelliksiz koridorda kayabilir. Haritasız gerçek robotta tam tur kapalıdır.
- **Acil stop rölesi yazılımdan görülmüyor.** Basıldığında yazılım robotu hâlâ sürüyor sanabilir.
- **Arka taraf korunmuyor:** LiDAR ve derinlik kamerası öndedir.
- **Koridor taraması** simülasyonda rafları dolu gövde görür; gerçek raflar açık çerçevedir ve raf yüzünün LiDAR'dan çıkarılması sahada doğrulanmalıdır.
- **Görünen koli sayısı** gerçek robotta yok (koli tespit modeli bekleniyor); bu yüzden eksik koli ile okunamayan koli ayırt edilemez ve göz "okunamadı" olur.
- **Simülasyondaki kamera** baktığı tek gözü görür; gerçek kamera komşu gözleri de görebilir (adres etiketleri bunu çözer).
- B1 ön işlemesi sentetik görüntülerde ölçülebilir katkı göstermedi; parametreleri gerçek kamera verisiyle ayarlanmalı.
- Varsayılan bağlantı HTTP'dir.
