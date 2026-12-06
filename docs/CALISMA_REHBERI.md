# DepoGöz: çalışma rehberi (ekip için)

> Son güncelleme: 16 Kasım 2026 (yeni arayüz, robot yazılımı ve Pi kamera düğümleri için §1, §4–§8 güncellendi). Genel durum özeti: [GUNCEL_DURUM.md](GUNCEL_DURUM.md).
> **6 Aralık notu:** Jetson'a kod artık Mac'ten SSH ile gönderiliyor (Jetson GitHub'a erişemiyor) ve arayüz Mac'te derlenip kopyalanıyor; komutlar [GUNCEL_DURUM.md](GUNCEL_DURUM.md) "Jetson'da dikkat edilecekler"de. Sağlık denetimi: `depogoz doctor`. Robotun bugünkü durumu: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md).
> Bu dosya, Jetson'a bağlanıp proje üzerinde çalışmak için gereken her şeyi anlatıyor.
> **Şifreler burada yok**; ayrıca söylenir.

## 1. Kısa özet

- **Depo:** https://github.com/estella34/bitirme_fc. Proje Jetson'da da `~/bitirme` klasöründe duruyor.
- **Jetson Orin Nano Super:**
  - Kullanıcı `depogoz_fc`, bilgisayar adı `depogoz`.
  - JetPack 6.2.1 (Ubuntu 22.04, Jetson Linux 36.4.7, firmware 36.4.7).
- **DepoGöz sunucusu:**
  - Jetson'da `depogoz` adlı systemd servisi olarak çalışıyor, açılışta kendiliğinden başlıyor.
  - Port **8000**.
- **Arayüz:** Tarayıcıda `http://<jetson-ip>:8000`. **Giriş gerekir**; hiç kullanıcı yokken ilk kurulum ekranı yönetici hesabını oluşturur. Parola unutulursa Jetson'da `cd ~/bitirme/backend && .venv/bin/depogoz reset-password KULLANICI_ADI`.
- **Yazılımın bütünü:** [YAZILIM.md](YAZILIM.md). **Robotu sahada devreye alma:** [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md). **Pi kamera düğümleri:** [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md).

## 2. Ağ ve IP adresleri

### Jetson hangi ağa bağlanıyor?
- **Otomatik:** Jetson daha önce bağlandığı Wi-Fi ağlarını hatırlıyor. Şu an kullandığımız ağ telefonun internet paylaşımı. Adı: **`internet`**.
- **Ethernet:** Kablo takılırsa o ağdan otomatik adres alır.
- **Kendi Wi-Fi'si yok:** Jetson kendi ağını yaymıyor; böyle bir ayar yapılmadı.

### IP adresini bulmak
Telefonun paylaşımı **her açılışta farklı bir ağ adresi** veriyor. Örneğin bir gün `10.92.90.x`, başka gün `10.51.89.x`. Ama Jetson şimdiye kadar hep **sonu `.64` olan** adresi aldı.

| Tarih | Bilgisayarın adresi | Jetson |
|---|---|---|
| 7 Ekim | 10.92.90.89 | **10.92.90.64** |
| 29 Ekim | 10.51.89.89 | **10.51.89.64** |

Jetson'ı bulmanın yolları:
1. **Bilgisayarın adresine bak, sonunu `.64` yap:**
   - macOS: `ipconfig getifaddr en0`
   - Windows: `ipconfig`

   Örneğin bilgisayar `10.51.89.89` ise Jetson büyük ihtimalle `10.51.89.64`'tür.
2. **Ağdaki cihazları listele:** `arp -a` (macOS ve Windows'ta çalışır). Listede `.64` ile biten adres Jetson'dır.
3. **Jetson'ın kendi ekranında:** Terminal'i aç (Ctrl+Alt+T), `hostname -I` yaz. İlk adres doğru olan. `172.17.0.1` Docker'ın iç adresi, onu kullanma.
4. **Ağ yoksa USB-C kablo:** Jetson'ın USB-C girişini veri kablosuyla bilgisayara bağla. Jetson **her zaman `192.168.55.1`** adresinde olur. İnternet ya da Wi-Fi gerekmez; sunum ve gösterimler için en güvenilir yol bu.

## 3. Jetson'a bağlanmak (SSH)

```bash
ssh depogoz_fc@<jetson-ip>
```
- İlk bağlantıda "Are you sure…?" sorusuna `yes` yaz. Sonra Jetson'ın şifresini gir.
- **Şifresiz bağlanmak için** bilgisayarının SSH anahtarını bir kez Jetson'a tanıt:
  ```bash
  ssh-keygen -t ed25519            # anahtarın yoksa (Enter, Enter, Enter)
  ssh-copy-id depogoz_fc@<jetson-ip>
  ```
- Windows'ta PowerShell'de `ssh` komutu var. `ssh-copy-id` yoksa:
  ```powershell
  type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh depogoz_fc@<jetson-ip> "cat >> ~/.ssh/authorized_keys"
  ```

### Şifre isteyen (sudo) işler
| İş | Komut |
|---|---|
| Kapatmak | `ssh -t depogoz_fc@<ip> 'sudo shutdown -h now'` |
| Yeniden başlatmak | `ssh -t depogoz_fc@<ip> 'sudo reboot'` |
| Sunucuyu yeniden başlatmak (kod değişince) | `ssh -t depogoz_fc@<ip> 'sudo systemctl restart depogoz'` |
| Sunucunun durumu ve son kayıtları | `ssh depogoz_fc@<ip> 'systemctl status depogoz; journalctl -u depogoz -n 50'` |

## 4. Kodu güncellemek (iş akışı)

Kodun ana kaynağı GitHub deposu. Önerilen akış:
1. Kendi bilgisayarında değiştir, commit'le, GitHub'a push'la.
2. Jetson'da çek ve servisi yeniden başlat:
   ```bash
   ssh depogoz_fc@<ip>
   cd ~/bitirme
   git remote get-url origin 2>/dev/null || git remote add origin https://github.com/estella34/bitirme_fc.git
   git pull origin main
   ```
3. **Python (arka uç) değiştiyse:**
   ```bash
   cd ~/bitirme/backend && .venv/bin/pip install -e ".[realsense]"   # bağımlılık değiştiyse (pyserial, httpx, pyrealsense2)
   .venv/bin/python -m pytest -q                                      # testler (160+ test, ~1 dk)
   sudo systemctl restart depogoz
   ```
   Servis dosyası (`jetson/depogoz.service`) değiştiyse yeniden kopyalayın:
   ```bash
   sudo cp ~/bitirme/jetson/depogoz.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl restart depogoz
   ```
4. **Arayüz (web/) değiştiyse:** Arayüz Jetson'da derleniyor. Node.js `~/.local/node` altında kurulu.
   ```bash
   export PATH=$HOME/.local/node/bin:$PATH
   cd ~/bitirme/web && npm ci && npm run build
   ```
   Tarayıcıda sayfayı yenilemen yeterli; sunucuyu yeniden başlatmaya gerek yok.

> Jetson'daki eski kopyada `mac` adında bir uzak depo var; Mac'ten git bundle ile güncelleniyordu. Artık GitHub'ı (`origin`) kullanın.

## 5. Klasör yapısı

| Klasör | İçerik |
|---|---|
| `backend/` | Sunucu (Python 3.10, FastAPI, SQLite): kimlik ve yetki, kod okuma (zxing-cpp), mutabakat, robot denetimi (sürüş, engel koruması, görevler), simülasyon. Jetson'da sanal ortamı `backend/.venv`. |
| `web/` | Arayüz (React + three.js): Genel bakış, Dijital ikiz, Sürüş ve görev, Taramalar, İnceleme, Envanter, Kameralar, Cihazlar, Okuma testi, Ayarlar |
| `pi/` | Raspberry Pi kamera ajanı (`depogoz_cam.py`), kurulum betiği (`kur.sh`) ve servis dosyası |
| `firmware/` | Arduino Uno sürüş kartı firmware'i (`surus/`; ayarlar `config.h`) |
| `jetson/` | Jetson kurulum betikleri (`scripts/kurulum_sonrasi.sh`, `saglik_kontrolu.sh`) ve `depogoz.service` |
| `araclar/` | Ağ testi (`ag_testi/`), proje günlüğü için commit listesi üreticisi |
| `mekanik/` | Teleskopik direk tasarımları (OpenSCAD), STL ve A1 baskı tablaları (.3mf) |
| `docs/` | Kararlar, Jetson kurulum rehberi, malzeme ve alışveriş listeleri |

Jetson'da veri (veritabanı ve fotoğraflar) `~/depogoz-veri` altında durur.

### Faydalı komutlar (Jetson'da, `~/bitirme/backend` içinde)
```bash
.venv/bin/depogoz print-sheet -o test.pdf     # yazdırılabilir A4 barkod/QR test sayfası
.venv/bin/depogoz benchmark --code KL-992104  # hasarlı QR okuma dayanıklılık testi
.venv/bin/depogoz demo-world                  # demo deposunu veritabanına ekle
.venv/bin/depogoz ports                       # takılı USB seri aygıtlar (sürüş kartı, LiDAR)
.venv/bin/depogoz users                       # kullanıcılar
.venv/bin/depogoz create-admin AD             # yönetici oluştur (parolayı sorar)
.venv/bin/depogoz reset-password AD           # parolayı değiştir, açık oturumları kapat
```
Test sayfası arayüzden de alınabilir: `http://<ip>:8000/api/test-sheet` (PDF) ya da `?format=png`.

## 6. Kameralar

### Raf kameraları: Raspberry Pi düğümleri (güncel düzen, K-009 / K-011)
- **Bağlantı:** 4 × Arducam IMX519, her biri CSI ile kendi Raspberry Pi 3'üne. Pi'ler Ethernet ile TP-Link router'a, router Jetson'a.
- **Yazılım:** Her Pi'de `depogoz-cam` servisi (`pi/depogoz_cam.py`) kamerayı ağa açar; Jetson kareyi çeker ve çözer. Kurulum, ağ ve sorun giderme: [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md).
- **Görüntüye bakmak:** DepoGöz → **Kameralar** ya da doğrudan `http://<pi-adresi>:8080`.
- **Hızlı kontrol:**
  ```bash
  curl http://<pi-adresi>:8080/api/status         # ajan yanıt veriyor mu
  ssh <kullanıcı>@<pi-adresi> 'systemctl status depogoz-cam; rpicam-hello --list-cameras'
  ```
- ⚠️ Gerçek kamerayla henüz denenmedi. Kit (B0388) kameraları HAT olmadan çalışmayabilir (S-006).

### Eski düzen: CSI kameralar Jetson'da (Arducam CamArray + 4 × IMX519 16 MP)
- **Bağlantı:** 4 kamera → CamArray adaptörü (UC-512 Rev D2) → tek yassı kablo → Jetson'ın kamera girişi.
- **Güç:** Adaptörün 6 delikli soketi Jetson'ın 40 pinli başlığının **1–6 numaralı pinlerine** takılır. Adaptördeki **3.3V** yazısı **1 numaralı pine** gelmeli.
- ⚠️ **Adaptör ile Jetson arasındaki kablonun yönü önemli.** Ters takılınca kameralar kontrol komutlarına cevap veriyor ama **görüntü gelmiyor**.
- **En az 3 kamera takılı olmalı**, yoksa adaptör görüntü göndermiyor.
- **Görüntü düzeni:** Dört görüntü 2×2 tek karede birleşiyor: sol üst 1, sağ üst 2, sol alt 3, sağ alt 4. Kamera başına ~4 MP.
- **I2C adresleri:** Adaptör ve odak motoru I2C **bus 10** üzerinde. Adaptör `0x24`, odak motoru (AK7375) `0x0c`. Kamera sensörü `0x1a`.
- **Odak:** 0 = yakın, 4095 = uzak. Odak motoru dört kamerada birlikte hareket eder.
- **Görüntüye bakmak:**
  - DepoGöz → **Kameralar** sekmesi (canlı görüntü, otomatik odak, çek ve oku).
  - Ya da Jetson'da `./kamera_izle.sh` (dördü birden), `./kamera_izle.sh 2` (tek kamera).
  - İkisi aynı anda çalışmaz, kamerayı tek program kullanabiliyor.
  - **Cheese gibi normal kamera programları bu kameraları açamaz.** Görüntü yalnız NVIDIA'nın Argus servisi üzerinden alınabiliyor.
- **Hızlı kontrol:**
  ```bash
  ls /dev/video*                                   # kamera aygıtı
  i2cdetect -y -r 10                               # 24 ve UU(1a) görünmeli
  journalctl -k -b | grep imx519                   # sürücü kayıtları
  curl localhost:8000/api/camera                   # DepoGöz kamera durumu
  ```
- ⚠️ **29 Ekim durumu:** Adaptör I2C'de hiç görünmüyordu (`0x24` yok). Güç soketi ve kablo kontrol edilecek. Yazılım tarafı sağlam.

### Intel RealSense D435 (derinlik kamerası)
- **Doğru giriş:** Jetson'ın **USB-A (USB 3.2)** girişlerinden birine, **USB 3 destekli** kabloyla takılmalı. USB-C girişi USB 2.0 hızında; orada bağlantı yavaş ve kopuyor.
- **Python kütüphanesi:** `pyrealsense2` pip'ten kuruluyor; Jetson için hazır paketi var, denendi. DepoGöz'de isteğe bağlı bağımlılık: `pip install -e ".[realsense]"`.
- **Kalan adım:** Sunucunun kameraya erişebilmesi için udev kuralı eklenecek (sudo gerekiyor). Komutlar: [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §7.
- **Amaç (15 Kasım):** Robotun önünde engel koruması (LiDAR'ın göremediği alçak ve yüksek engeller) ve sürüş ekranındaki ön görüş. Yazılım hazır, gerçek kamerayla denenmedi.

## 7. Bilinen tuzaklar (önemli)

1. **Sistem dili İngilizce kalmalı.** Türkçe dilde "i/İ" dönüşümü yüzünden Arducam kurulum betiği çöktü (`lsblk: unknown column`). Kurulum betiklerini `LC_ALL=C` ile çalıştırın.
2. **Ubuntu'nun "Software Updater" penceresinden güncelleme yapmayın.** Kamera sürücüsü NVIDIA çekirdeğinin yerine kuruldu. Bütün `nvidia-l4t-*` paketleri `apt-mark hold` ile kilitli; yine de büyük güncellemeleri birlikte yapalım.
3. **Jetson'daki tarayıcılar ekran kartını kullanamıyor** (snap yalıtımı yüzünden). Bu yüzden:
   - Chromium menüdeki kısayoldan açılmalı (`--disable-gpu --enable-unsafe-swiftshader` ile). Başka yoldan açılınca 3B sahne "WebGL kullanılamıyor" der.
   - 3B dijital ikize bilgisayardan bakmak çok daha akıcı.
   - Snap sistemi `snapd 24724` sürümünde sabitlendi; yeni sürüm Chromium'u açtırmıyordu.
4. **`pkill -f "..."` komutunu SSH ile verirken dikkat.** Desen, komutun kendi satırına da uyuyor ve SSH oturumunu öldürüyor. `pkill -x <ad>` kullanın.
5. **SSH'tan kapatma ve servis yeniden başlatma şifre ister.** `ssh -t` ile verin (bkz. 3. bölüm).
   - **Sürüş kartı, LiDAR ya da kol "bağlı değil" görünüyorsa** önce servis dosyasına bakın: sunucunun `dialout` (seri port), `input` (kol) ve `video` gruplarında çalışması gerekir. Güncel `jetson/depogoz.service` bunu sağlar; eski kopya kuruluysa yeniden kopyalayın (§4).
   - **Seri port adları değişir** (`/dev/ttyACM0` bugün Arduino, yarın LiDAR olabilir). DepoGöz kartları USB kimliğinden bulur; elle port yazmayın, `depogoz ports` ile bakın.
6. **Firmware** 36.4.7. Açılış bölümü küçük olduğu için otomatik firmware güncellemesi yer bulamıyor; gerekirse NVIDIA'nın elle yöntemiyle yapılıyor (Jetson'da `/opt/ota_package/t23x/TEGRA_BL_3767_super.Cap`).
7. **Güç butonu** (ONPOW, radyatörün altındaki buton başlığına bağlı) açar ama kendi başına kapatmaz:
   - GNOME güç tuşunu üstüne alıyor (`systemd-inhibit --list` → `gsd-media-keys ... handle-power-key`). Bu yüzden `logind.conf`'taki `HandlePowerKey` işlemiyor; GNOME'un ayarında da "kapat" seçeneği yok (`gsettings ... power-button-action` yalnız `nothing/suspend/hibernate/interactive` alır).
   - Çözüm: `depogoz-guc-tusu` servisi tuşu doğrudan okur, kısa basışta `systemctl poweroff` çalıştırır. Önce kapatmadan dene (Ctrl+C ile çık), sonra kur:
     ```bash
     cd ~/bitirme && sudo python3 jetson/scripts/guc_tusu.py --deneme
     sudo cp jetson/depogoz-guc-tusu.service /etc/systemd/system/
     sudo systemctl daemon-reload && sudo systemctl enable --now depogoz-guc-tusu
     ```
   - Basışın Jetson'a ulaşıp ulaşmadığı: `journalctl -b -u systemd-logind | grep "Power key"`.

## 8. Donanım kararları ve sıradaki işler

- **Direk:** 4 kademeli teleskopik, halat-makara düzeni.
  - Kapalıyken ~1 m, açıkken ~2,9 m. Kameralar arası mesafe her kademede eşit: 7 cm'den 67 cm'ye.
  - Yükselirken motor tek ipi sarıyor; inerken ipi bırakıyor ve borular kendi ağırlıklarıyla iniyor.
  - Motor ipindeki yük ~34 N, sürtünmeyle 50–60 N. Ayrıntı: `mekanik/direk_3m/README.md`.
- **Motor ve parçalar:**
  - Motor: 5840-31ZY enkoderli 12 V 40 RPM, sonsuz vida (kendini kilitliyor).
  - Sürücü: BTS7960. İp: 1,2 mm Dyneema.
  - Liste: `docs/donanim/ALISVERIS_LISTESI.md`.
- **Direk şu an sabit kullanılıyor** (15 Kasım); kameralar sabit yüksekliklerde. Aşağıdaki teleskopik direk planı sonraya kaldı.
- **Kameraların bağlantısı (K-009, 15 Kasım'da karara bağlandı):** CSI kablosu uzayıp kısalan direkte çalışmaz.
  - ~~3 Pi Zero + USB ağ bağlantısı~~: 17 Ekim'de elendi (tek çekirdek, Wi-Fi yok, SD kart sorunları).
  - **Seçilen düzen:** 4 × Raspberry Pi 3, kameralar CSI ile Pi'lere; Pi'ler ve Orin TP-Link router'a Ethernet ile. Donanım bu düzende bağlandı; yazılımı §6'da. Router'ın WAN portu test aracıyla sınanacak: `araclar/ag_testi/README.md`.
  - ⚠️ Kitteki (B0388) kameralar HAT olmadan Pi'ye bağlanamayabilir; önce bir Pi'de `rpicam-hello --list-cameras`.
- **Taban kontrolcüsü:** motor sürücülerinin üstündeki Arduino Uno (K-014; firmware `firmware/surus`).
- **ESP32:** Direk kontrolcüsü olarak düşünülüyor: motor, enkoder, limit anahtarları, akım koruması, LED. Ara rapor "Arduino sınıfı kart" diyor; karar K-010 (teleskopik direğe geçilince).
- **Sıradaki işler** (güncel liste [GUNCEL_DURUM.md](GUNCEL_DURUM.md)'de):
  1. Yeni yazılımı Jetson'a çekmek ve robotu sırayla devreye almak: [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md).
  2. Pi 3 + kamera denemesi (S-006), ajan kurulumu ve ağ testi.
  3. QR okuma testi (0,5 / 1 / 1,5 m).
  4. LiDAR ve motor sürücü modellerini belirlemek.
  5. K-013 kararı (yazılan robot katmanı ile ROS 2 + Nav2).
  6. Direğin montajı ve motor braketi.
