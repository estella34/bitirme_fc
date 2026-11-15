# Devir notu: profesyonel arayüz + robot yığını (15 Kasım 2026)

> Bu not, işi devralacak kişi ya da yapay zekâ içindir. **Önce bunu okuyun.**
> Dal: `ozellik/profesyonel-arayuz-robot` (henüz `main`'e birleştirilmedi; birleştirmeden önce kullanıcıya sorun).
> Durum: arka uç bitti ve test edildi; arayüz tarayıcıda (simülasyonla) sayfa sayfa doğrulandı.
> **Gerçek donanımda hiçbir şey denenmedi.** Kalan iş belgelerdir: aşağıda "Kalan işler".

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
| Kurulum | Pi kurulum betiği ve servisi; Jetson servisine seri port / kol grupları | `pi/kur.sh`, `pi/depogoz-cam.service`, `jetson/depogoz.service` |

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
- Arayüz: TypeScript denetimi temiz, `npm run build` başarılı. Tarayıcıda simülasyonla denendi: giriş ve ilk
  kurulum, Genel bakış, Dijital ikiz, Sürüş ve görev (klavye / ekran kumandasıyla sürüş, acil dur), Taramalar,
  Envanter, Kameralar, Cihazlar, Ayarlar (robot, kameralar, depo düzeni, kullanıcılar, denetim, sistem) ve
  telefon genişliği (375 px, yatay taşma yok).

**Doğrulanmadı (dürüst liste)**
- Arayüz yalnız simülasyonla ve masaüstü tarayıcıda denendi; Jetson'daki tarayıcıda ve gerçek kameralarla denenmedi.
- `pi/kur.sh` yalnız sözdizimi denetiminden geçti (`bash -n`); bir Raspberry Pi'de hiç çalıştırılmadı.
- **Gerçek donanımın hiçbiri denenmedi** (araç yanımızda değildi): Arduino, LiDAR, RealSense, Pi kameralar, PS4 kolu.
- Firmware **AVR için derlenmedi** (bu Mac'te Rosetta yok; `arduino-cli`'nin derleyicisi Intel). İlk yüklemede derleme hatası çıkabilir.
- picamera2 ile gerçek IMX519 (odak denetimi için Arducam libcamera paketleri gerekir).
- Hokuyo ve RPLIDAR sürücüleri yalnız protokol düzeyinde sahte cihazlara karşı test edildi.
- Gerçek robotta konum **açık çevrim tahmindir** (enkoder yok): dijital ikizdeki robot simgesi kayar; operatör
  "Konumu ayarla" ile düzeltir. Tam tur gerçek robotta bilerek kapalıdır.

## Kalan işler (sırayla)

1. **Eksik belgeleri yaz** (koddan bu yollara atıf var, dosyalar henüz yok):
   - `docs/pi/KAMERA_DUGUMU.md`: Pi 3 + IMX519 kurulumu. `sudo ./kur.sh cam1 [--key ..] [--overlay] [--hostname]`;
     `config.txt`: `camera_auto_detect=0`, `dtoverlay=imx519`; odak denetimi için Arducam
     `install_pivariety_pkgs.sh -p libcamera_dev` ve `-p libcamera_apps`; bilgisayar adları `depogoz-cam1..4`;
     tam çözünürlük alınamazsa `dtoverlay=vc4-kms-v3d,cma-320`; denetim `http://<pi>:8080`.
   - `firmware/README.md`: yükleme (`arduino-cli compile` / `upload --fqbn arduino:avr:uno firmware/surus`),
     `config.h`'daki sürücü türü ve pin tablosu, Seri Monitör'den elle deneme, `firmware/host_test` ile kartsız test.
   - `docs/robot/DEVREYE_ALMA.md`: sahada sırayla deneme listesi (tekerler havada: yön ve en küçük PWM →
     bekçi / acil duruş → LiDAR → engel koruması → hız ve dönüş verimi ölçümü → kol → kameralar → elle tarama →
     koridor taraması; tarayıcıdaki kol için HTTPS: `depogoz serve --ssl-certfile .. --ssl-keyfile ..`).
2. **Eski belgeleri güncelle** (hâlâ CamArray'li, girişsiz, "Demo taramayı başlat"lı düzeni anlatıyorlar):
   `README.md`, `docs/GUNCEL_DURUM.md`, `docs/CALISMA_REHBERI.md`, `docs/YAZILIM.md` ("Kimlik doğrulama yok"
   artık yanlış), `docs/KARARLAR.md` (yeni kararlar: Pi kamera düğümleri, kimlik / roller, robot yığını +
   simülasyon, seri protokol, ROS kullanılmaması), `docs/donanim/DONANIM_ENVANTERI.md`.
3. **Jetson'da güncelleme:** `git pull`, `backend/.venv/bin/pip install -e .` (yeni bağımlılıklar: `pyserial`,
   `httpx`; RealSense için `.[realsense]`), `web` derlemesi, `jetson/depogoz.service` yeniden kopyalanır
   (`SupplementaryGroups=dialout input video` eklendi). İlk yönetici: tarayıcıdaki kurulum ekranı ya da
   `depogoz create-admin <ad>`.
4. Doğrulama bitince `main`'e birleştir (önce kullanıcıya sor).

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
- `var.nosync/sim/` oluşturuldu (simülasyon verisi; git'e girmez). Buradaki yerel yönetici hesabı kullanıcıya
  aittir; parolası hiçbir dosyada yazılı değildir.
