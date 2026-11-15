# DepoGöz

**Dikey kameralı depo envanter robotu.** Adındaki "göz" hem raf gözünü hem de rafa bakan kamerayı anlatır.

Lisans bitirme projesi. Depo raflarının önünde duran küçük bir robot, dikey olarak yükselen kamera platformuyla koli etiketlerini görüntüler. Bu görüntülerden raf gözü bazında envanter kaydı üretir: **tarama kimliği, raf/göz, görünen koli sayısı, okunan kimlik, görüntü kanıtı ve sonuç durumu**.

Projenin yapay zekâ katkısı, kendi depo görüntülerimizle fine-tune edilen bir barkod/etiket bölgesi tespit modeli ve okunamayan etiketler için OCR yedeğidir. Her AI modülü, klasik barkod çözücüden oluşan baseline ile aynı test kümesinde karşılaştırılır.

## Durum

| Aşama | Konu | Durum |
|---|---|---|
| A | Parçaları tanı | devam ediyor |
| B | Jetson kurulumu | **tamam**: JetPack 6.2.1, sistem NVMe'de ([çalışma rehberi](docs/CALISMA_REHBERI.md)) |
| C | Kameralar | **devam ediyor**: 7 Ekim'de çalıştı, şu an algılanmıyor (S-004); hareket eden kameraların bağlantısı açık (K-009) |
| D | Teleskopik direk | **devam ediyor**: plastik parçalar basıldı, metal parçalar alınacak (K-006) |
| E | Direk kontrolü | bekliyor (kontrolcü seçimi K-010) |
| F | AI'sız okuma hattı (baseline) | **yazılım hazır**: QR/barkod çözme, mutabakat, arayüz ([YAZILIM.md](docs/YAZILIM.md)); gerçek kamerayla denenmedi |
| G–H | Veri seti ve AI katmanı | bekliyor |
| I | Taban, LiDAR, ROS 2 Nav2 | bekliyor (K-008) |
| J | Bütünleştirme ve testler | bekliyor; final raporu 15 Ocak 2027 |

Son güncelleme: 15 Kasım 2026. Özet: [docs/GUNCEL_DURUM.md](docs/GUNCEL_DURUM.md) · tarih sırasıyla her şey: [proje günlüğü](docs/index.html) · kararlar: [docs/KARARLAR.md](docs/KARARLAR.md) · aşamaların ilk tanımı: [docs/YOL_HARITASI.md](docs/YOL_HARITASI.md)

## Hızlı başlangıç

```bash
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
cd web && npm install && npm run build
```

```bash
cd backend && .venv/bin/depogoz serve --port 8000
```

Sonra http://localhost:8000 adresini açıp **Demo taramayı başlat** düğmesine basın. Ayrıntılar, robot API'si ve Jetson kurulumu için: [docs/YAZILIM.md](docs/YAZILIM.md).

## Depo yapısı

```text
.
├── backend/                    # Python (FastAPI): API, kod okuma, mutabakat, LiDAR haritası, demo
│   ├── envanter/
│   └── tests/
├── web/                        # React + three.js: 3B dijital ikiz, inceleme, taramalar, okuma testi
├── docs/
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

İleride eklenecek klasörler: `firmware/` (dikey eksen kontrolcüsü), `mekanik/` (CAD ve çizimler), AI eğitim kodu.

## Donanım

- NVIDIA Jetson Orin Nano Developer Kit (görüntü alma, AI çıkarımı, envanter, arayüz)
- 4 × Arducam 16 MP otomatik odaklı IMX519 + CamArray HAT UC-512 (B0388 kiti)
- 2B LiDAR (model doğrulanacak), tekerlekli şasi ve sürüş motorları (mevcut)
- Arduino + motor sürücü (taban); direk için ESP32 düşünülüyor (K-010)
- 4 kademeli teleskopik direk, 5840-31ZY motor + BTS7960 (K-006)
- 6S LiPo batarya
- Değerlendirilen: 4 × Raspberry Pi 3 + TP-Link router (K-009), Intel RealSense D435 (amaç belli değil)

Ayrıntı: [docs/donanim/DONANIM_ENVANTERI.md](docs/donanim/DONANIM_ENVANTERI.md)

## Çalışma düzeni

- `main` her zaman çalışan, düzgün hâlde tutulur. Yeni iş kısa ömürlü bir dalda yapılır: `ozellik/kamera-yakalama`, `duzeltme/seri-zaman-asimi`, `belge/jetson-kurulum`.
- Commit mesajı biçimi `alan: ne yapıldı`. Örnekler: `jetson: sağlık kontrolü betiği`, `docs: mekanizma ölçüleri güncellendi`, `envanter: barkod çözücü baseline`.
- Verilen her teknik karar [docs/KARARLAR.md](docs/KARARLAR.md) dosyasına yazılır.
- Her çalışma oturumunun sonunda proje günlüğü güncellenir: `docs/veri.js` içine ilerleme, sorun, karar veya vazgeçilen fikir eklenir. Commit'ten sonra `python araclar/commitleri_guncelle.py` çalıştırılır ve `docs/commitler.js` ayrıca commit'lenir.
- Veri seti, ham görüntü, video ve model ağırlıkları git'e girmez (bkz. `.gitignore`).
