# DepoGöz

**Dikey kameralı depo envanter robotu.** Adındaki "göz" hem raf gözünü hem de rafa bakan kamerayı anlatır.

Lisans bitirme projesi. Depo raflarının önünde duran küçük bir robot, dikey olarak yükselen kamera platformuyla koli etiketlerini görüntüler. Bu görüntülerden raf gözü bazında envanter kaydı üretir: **tarama kimliği, raf/göz, görünen koli sayısı, okunan kimlik, görüntü kanıtı ve sonuç durumu**.

Projenin yapay zekâ katkısı, kendi depo görüntülerimizle fine-tune edilen bir barkod/etiket bölgesi tespit modeli ve okunamayan etiketler için OCR yedeğidir. Her AI modülü, klasik barkod çözücüden oluşan baseline ile aynı test kümesinde karşılaştırılır.

## Durum

| Aşama | Konu | Durum |
|---|---|---|
| A | Parçaları tanı | **büyük ölçüde tamam**: LiDAR Hokuyo UTM-30LX, sürücü Pololu VNH5019, Arduino Uno ([envanter](docs/donanim/DONANIM_ENVANTERI.md)) |
| B | Jetson kurulumu | **tamam**: JetPack 6.2.1, sistem NVMe'de ([çalışma rehberi](docs/CALISMA_REHBERI.md)) |
| C | Kameralar | **devam ediyor**: kit kameraları HAT'siz çalışmıyor (S-006); şu an tek kamera CamArray HAT + Raspberry Pi 4 ile robotta çalışıyor. Kamera 2–4 bağlı değil ([rehber](docs/pi/KAMERA_DUGUMU.md)) |
| D | Teleskopik direk | **devam ediyor** (`ozellik/direk-sigma` dalında); robotta direk sabit (K-006) |
| E | Direk kontrolü | bekliyor: kontrolcü seçimi açık (K-010) |
| F | AI'sız okuma hattı (baseline) | **robotta çalışıyor**: zxing-cpp, Code 128 koli etiketi (K-022), yalnız `KL-` + rakam koli sayılır (K-025), ürün başına adet izdüşümle (K-026), göz eşleme, mutabakat, PDF / CSV rapor. Telefondaki QR %100 okundu; basılı etiketle okuma oranı ölçülmedi, göz başına 24–30 sn |
| G–H | Veri seti ve AI katmanı | bekliyor |
| I | Taban, LiDAR, navigasyon | **robotta çalışıyor**: elle sürüş, engel koruması, enkodersiz LiDAR haritalama, haritada konum ve hedefe gidiş, 30 Kasım'da ilk tam tur. Açık: motor rölesi dönüşte düşüyor (S-012). Gezinme sunucunun içinde, ROS 2 köprüsü yedek (K-013) |
| J | Bütünleştirme ve testler | **başladı**: 357 test, her push'ta GitHub Actions; robotta tam tur ölçümleri final raporu (15 Ocak 2027) için toplanacak |

Son güncelleme: 6 Aralık 2026. İşi devralan (kişi ya da yapay zekâ) için: [docs/DEVIR_NOTU.md](docs/DEVIR_NOTU.md) · durum, olabilecek sorunlar ve yapılacaklar: [docs/DURUM_VE_PLAN.md](docs/DURUM_VE_PLAN.md) · özet: [docs/GUNCEL_DURUM.md](docs/GUNCEL_DURUM.md) · tarih sırasıyla her şey: [proje günlüğü](docs/index.html) · kararlar: [docs/KARARLAR.md](docs/KARARLAR.md) · aşamaların ilk tanımı: [docs/YOL_HARITASI.md](docs/YOL_HARITASI.md)

## Hızlı başlangıç

```bash
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
cd web && npm install && npm run build
```

```bash
cd backend && .venv/bin/depogoz serve --port 8000 --sim
```

Sonra http://localhost:8000 adresini açın. İlk açılışta kurulum ekranı yönetici hesabını oluşturur. `--sim` sanal robotu, sanal LiDAR'ı ve sanal kameraları başlatır: **Genel bakış → Simülasyon turunu başlat** ile bütün depo taranır, **Sürüş ve görev** sayfasında robot klavyeyle sürülür. Gerçek donanımla: `--real` (Jetson'da varsayılan budur).

Ayrıntılar: [docs/YAZILIM.md](docs/YAZILIM.md) · robotu sahada devreye alma: [docs/robot/DEVREYE_ALMA.md](docs/robot/DEVREYE_ALMA.md) · testler: `cd backend && .venv/bin/python -m pytest -q`

## Depo yapısı

```text
.
├── backend/                    # Python (FastAPI): kimlik, envanter, kod okuma, mutabakat, robot denetimi
│   ├── envanter/
│   │   ├── api/                # HTTP ve WebSocket uçları
│   │   ├── services/           # kod çözme, mutabakat, göz eşleme, ayarlar, denetim kaydı
│   │   └── robot/              # denetim döngüsü, sürücüler (sürüş kartı, LiDAR, RealSense, kol), görevler, simülasyon
│   └── tests/
├── web/                        # React + three.js: giriş, dijital ikiz, sürüş, taramalar, envanter, ayarlar
├── pi/                         # Raspberry Pi kamera ajanı, kurulum betiği, servis
├── firmware/
│   ├── surus/                  # Arduino Uno sürüş kartı firmware'i (ayarlar: config.h)
│   └── host_test/              # firmware'i bilgisayarda derleyip test etmek için Arduino benzetimi
├── docs/
│   ├── DEVIR_NOTU.md           # işi devralan için: ne yapıldı, ne doğrulandı, ne kaldı
│   ├── DURUM_VE_PLAN.md        # durum, otonomluk, olabilecek sorunlar, yapılacaklar
│   ├── PROJE_BRIFINGI.md       # projeye yeni katılan için tam bağlam
│   ├── YOL_HARITASI.md         # aşamalar, çıktılar, metrikler
│   ├── MEKANIZMA_TASLAGI.md    # dikey kamera mekanizması taslağı
│   ├── YAZILIM.md              # yazılım mimarisi, çalıştırma, robot API'si
│   ├── KARARLAR.md             # teknik karar kaydı
│   ├── GUNCEL_DURUM.md         # kısa durum özeti
│   ├── CALISMA_REHBERI.md      # Jetson'a bağlanma, güncelleme, kameralar, tuzaklar
│   ├── index.html              # proje günlüğü sayfası (görünüm)
│   ├── veri.js                 # günlüğün içeriği: aşamalar, kayıtlar, sorunlar, kararlar
│   ├── commitler.js            # git geçmişinden üretilir, elle düzenlenmez
│   ├── robot/DEVREYE_ALMA.md   # robotu sahada sırayla deneme listesi
│   ├── pi/KAMERA_DUGUMU.md     # Raspberry Pi + IMX519 kamera düğümü kurulumu
│   ├── donanim/                # donanım envanteri ve fotoğraflar
│   ├── jetson/                 # Jetson kurulum rehberi
│   └── referans/               # referans görseller
├── araclar/
│   ├── commitleri_guncelle.py  # docs/commitler.js'i git log'dan üretir
│   └── ag_testi/               # 4 Pi + Orin router ağ testi (K-009)
└── jetson/
    ├── scripts/                # Jetson'da çalışan kurulum / kontrol betikleri
    ├── depogoz.service         # sunucuyu açılışta başlatan systemd birimi
    └── kayitlar/               # Jetson'dan alınan sağlık kontrolü raporları
```

Ayrıca `mekanik/` (direk tasarımları). İleride eklenecek: direk kontrolcüsü firmware'i, AI eğitim kodu.

## Donanım

- NVIDIA Jetson Orin Nano Developer Kit (görüntü alma, AI çıkarımı, envanter, arayüz)
- 4 × Arducam 16 MP otomatik odaklı IMX519 (B0388 kiti); kit kameraları CamArray HAT ister, şu an biri HAT + Raspberry Pi 4 ile bağlı, kare Ethernet ile TP-Link router üzerinden Jetson'a (K-009, K-011)
- Hokuyo UTM-30LX 2B LiDAR ve Intel RealSense D435 (önde; engel koruması, haritalama, ön görüş)
- Şasi: 4 motor, Pololu Dual VNH5019 sürücü kalkanı, direksiyonsuz (skid-steer); Arduino Uno (K-014). Enkoderler var, sayacı (Pico) ilk aşamada takılmıyor (K-016)
- PS4 kolu (elle sürüş); röleli uzaktan acil durdurma
- Direk: şimdilik sabit. Hedef 4 kademeli teleskopik direk, 5840-31ZY motor + BTS7960 (K-006); kontrolcüsü açık (K-010)
- 6S LiPo batarya

Ayrıntı: [docs/donanim/DONANIM_ENVANTERI.md](docs/donanim/DONANIM_ENVANTERI.md)

## Çalışma düzeni

- `main` her zaman çalışan, düzgün hâlde tutulur. Yazılım ve donanım doğrudan `main`'de ilerler (26 Kasım kararı); mekanik (direk) `ozellik/direk-sigma` dalında. Her push'ta GitHub Actions testleri ve arayüz derlemesini çalıştırır; push'tan önce `git fetch` ile öteki kişinin işine bakılır.
- Commit mesajı biçimi `alan: ne yapıldı`. Örnekler: `jetson: sağlık kontrolü betiği`, `docs: mekanizma ölçüleri güncellendi`, `envanter: barkod çözücü baseline`.
- Verilen her teknik karar [docs/KARARLAR.md](docs/KARARLAR.md) dosyasına yazılır.
- Her çalışma oturumunun sonunda proje günlüğü güncellenir: `docs/veri.js` içine ilerleme, sorun, karar veya vazgeçilen fikir eklenir. Commit'ten sonra `python araclar/commitleri_guncelle.py` çalıştırılır ve `docs/commitler.js` ayrıca commit'lenir.
- Veri seti, ham görüntü, video ve model ağırlıkları git'e girmez (bkz. `.gitignore`).
