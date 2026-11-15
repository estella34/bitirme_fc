# Devir notu: profesyonel arayüz + robot yığını (15 Kasım 2026)

> Bu not, işi devralacak kişi ya da yapay zekâ içindir. **Önce bunu okuyun.**
> Dal: `ozellik/profesyonel-arayuz-robot` (henüz `main`'e birleştirilmedi).
> Çalışma yarıda kesildi: arka uç bitti ve test edildi; arayüz yazıldı ama **tarayıcıda denenmedi**;
> diğer belgeler **henüz güncellenmedi**. Aşağıdaki "Kalan işler" sırayla yapılmalı.

## Donanım (kullanıcının 15 Kasım'da bildirdiği güncel durum)

- **Kameralar:** 4 × Arducam IMX519 (16 MP, otomatik odak). Her biri CSI ile kendi **Raspberry Pi 3**'üne bağlı.
  Pi'ler Ethernet ile bir **TP-Link modem/yönlendiriciye**, o da Jetson'a bağlı. (Port yetmezse bir Pi farklı
  bağlanacak; yazılım aynı ağda olmalarından başka şey istemez.) Eski CamArray düzeni artık ana yol değil.
- **Direk:** şimdilik **sabit**; kameralar sabit yüksekliklerde. Teleskopik direk sonraya kaldı.
- **Sürüş:** 4 motor, **2 motor sürücü** (sol taraf / sağ taraf), tekerler dönmüyor → skid-steer.
  Sürücülerin üstünde **Arduino Uno** var. Sürücü modeli **bilinmiyor** (firmware üç türü destekliyor).
- **Enkoder:** var ama **takılı değil**. **IMU yok.**
- **Acil durdurma:** röleli uzaktan kesme + üstte bir anahtar. Yazılım bunu **göremiyor** (algılama hattı yok).
- **LiDAR:** önde, 2B, modeli **bilinmiyor** ("siyah, kafası turuncumsu, 5–10 yıllık" → büyük olasılıkla
  Hokuyo URG serisi). Doğrulamak için Jetson'da `lsusb`: `15d1:` görünüyorsa Hokuyo'dur.
- **RealSense D435:** önde, USB.  **PS4 kolu:** elle sürüş için.

## Bu dalda yapılanlar

| Alan | Ne | Nerede |
|---|---|---|
| Kimlik | Giriş, ilk kurulum, roller (izleyici / operatör / yönetici), oturum çerezi, API anahtarı, giriş kilidi, CSRF köken denetimi | `backend/envanter/security.py`, `api/auth.py`, `api/deps.py` |
| Yönetim | Kullanıcılar, arayüzden değişen ayarlar (9 bölüm), denetim kaydı, sistem bilgisi / günlük / yedek | `api/admin.py`, `api/system.py`, `services/settings_store.py`, `services/audit.py` |
| Robot | 20 Hz denetim döngüsü, skid-steer kinematiği, engel koruması, acil duruş, konum tahmini | `backend/envanter/robot/` (`runtime.py` en üstteki açıklamayı okuyun) |
| Sürücüler | Arduino sürüş kartı (seri), Hokuyo SCIP 2.0, RPLIDAR A serisi, RealSense, PS4 kolu (evdev) | `robot/drive.py`, `robot/lidar/`, `robot/depth.py`, `robot/gamepad.py` |
| Simülasyon | Sanal depo + sanal robot/LiDAR/derinlik/kameralar; gerçek donanımla aynı kod yolu | `robot/world.py` |
| Görevler | Elle tarama, koridor taraması (LiDAR ile raf takibi), tam tur (yalnız simülasyon) | `robot/missions.py`, `api/missions.py` |
| Kameralar | Kamera merkezi (Pi / Jetson CSI / sanal), ağ duyurusuyla bulma | `robot/cameras/hub.py`, `api/cameras.py` |
| Pi ajanı | Tek dosyalık HTTP kamera sunucusu (`--mock` ile kamerasız denenir) | `pi/depogoz_cam.py` |
| Göz eşleme | Kod → raf gözü: adres etiketi / stok listesi / açık bilgi; çok gözlü kare | `services/association.py`, `services/capture.py` |
| Firmware | Arduino Uno sürüş kartı; BTS7960 / L298N / PWM+DIR; bekçi, rampa, sağlama | `firmware/surus/` (ayarlar `config.h`) |
| Arayüz | Giriş ekranı, sol menü, Genel bakış, Sürüş ve görev, Taramalar, Envanter, Kameralar, Cihazlar, Ayarlar | `web/src/` |

Seri protokol `backend/envanter/robot/protocol.py` ve `firmware/surus/surus.ino` başında yazılı.
Eski "Demo taramayı başlat" kaldırıldı; yerine simülasyonda **tam tur** görevi var.

## Doğrulananlar ve doğrulanmayanlar

**Doğrulandı**
- Arka uç: **161 test geçiyor** (Python 3.11 ve Jetson'daki gibi Python 3.10 + numpy 1.26). `ruff` temiz.
- Simülasyonda tam tur: 72 göz tarandı, senaryodaki **7/7 sorun yakalandı, 0 yanlış alarm**, çarpışma yok.
- Koridor taraması, engel koruması, acil duruş, operatörün devralması: simülasyonda test edildi.
- Firmware: `surus.ino`'nun **aynısı** bilgisayarda derlenip Jetson tarafındaki sürücüyle konuşturuldu
  (`backend/tests/test_firmware.py`; üç sürücü türünün pin mantığı dahil).
- Pi ajanı: sahte kamerayla gerçek HTTP üzerinden uçtan uca (ajan → merkez → kod çözme → mutabakat).
- Arayüz: TypeScript denetimi temiz, `npm run build` başarılı.

**Doğrulanmadı (dürüst liste)**
- **Arayüz tarayıcıda hiç açılmadı.** Görsel düzen, giriş akışı, sürüş ekranı denenmedi. İlk iş bu.
- **Gerçek donanımın hiçbiri denenmedi** (araç yanımızda değildi): Arduino, LiDAR, RealSense, Pi kameralar, PS4 kolu.
- Firmware **AVR için derlenmedi** (bu Mac'te Rosetta yok; `arduino-cli`'nin derleyicisi Intel). İlk yüklemede derleme hatası çıkabilir.
- picamera2 ile gerçek IMX519 (odak denetimi için Arducam libcamera paketleri gerekir).
- Hokuyo ve RPLIDAR sürücüleri yalnız protokol düzeyinde sahte cihazlara karşı test edildi.
- Gerçek robotta konum **açık çevrim tahmindir** (enkoder yok): dijital ikizdeki robot simgesi kayar; operatör
  "Konumu ayarla" ile düzeltir. Tam tur gerçek robotta bilerek kapalıdır.

## Kalan işler (sırayla)

1. **Arayüzü tarayıcıda doğrula:** `.claude/launch.json` → `depogoz-sim` (ya da aşağıdaki komut). İlk kurulum
   ekranında yönetici oluştur; her sayfayı gez; Genel bakış → "Simülasyon turunu başlat"; Sürüş ekranında
   klavyeyle sür. Görsel/işlevsel hataları düzelt.
2. **Belgeleri güncelle** (hâlâ eski düzeni anlatıyorlar): `README.md`, `docs/GUNCEL_DURUM.md`,
   `docs/CALISMA_REHBERI.md`, `docs/YAZILIM.md`, `docs/KARARLAR.md` (yeni kararlar: Pi kameralar, kimlik,
   robot yığını + simülasyon, seri protokol, ROS kullanılmaması), `docs/donanim/DONANIM_ENVANTERI.md`.
3. **Eksik kurulum dosyaları:** `pi/kur.sh` + `pi/depogoz-cam.service` + `docs/pi/KAMERA_DUGUMU.md`
   (config.txt: `camera_auto_detect=0`, `dtoverlay=imx519`; odak için Arducam `install_pivariety_pkgs.sh`);
   `firmware/README.md` (yükleme, pin tablosu); `docs/robot/DEVREYE_ALMA.md` (sahada adım adım deneme listesi).
4. **`jetson/depogoz.service` güncelle:** `SupplementaryGroups=dialout input` (seri port + kol),
   Jetson'da `pip install -e .` yeniden (yeni bağımlılıklar: `pyserial`, `httpx`; RealSense için `.[realsense]`).
5. Hafıza/dal: doğrulama bitince `main`'e birleştir (kullanıcıya sor).

## Çalıştırma

```bash
cd backend && .venv/bin/python -m pytest -q
```

```bash
cd web && npm run build
```

```bash
ENVANTER_DATA_DIR=var.nosync/sim backend/.venv/bin/depogoz serve --port 8000 --sim
```

Gerçek donanımla: `depogoz serve --real` (ya da Ayarlar → Robot → Simülasyon kapalı). Yönetici hesabı
tarayıcıdaki ilk kurulum ekranından ya da `depogoz create-admin <ad>` ile oluşturulur.

## Bu bilgisayarda yapılan değişiklikler (depo dışı)

- Homebrew ile `python@3.11` (eski sanal ortam buna bakıyordu), `uv` ve `arduino-cli` kuruldu;
  `arduino-cli` AVR çekirdeğini `~/Library/Arduino15` altına indirdi (Rosetta olmadan derleyemiyor).
- `var.nosync/sim/` oluşturuldu (simülasyon verisi; git'e girmez). İçindeki `YEREL_TEST_HESABI.txt`
  yerel deneme için üretilmiş kullanıcı adı/paroladır; hesap henüz oluşturulmadı.
