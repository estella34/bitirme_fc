# Kamera düğümü: Raspberry Pi 3 + Arducam IMX519

> **Durum (16 Kasım 2026):** Ajan sahte kamerayla, gerçek HTTP üzerinden uçtan uca test edildi (ajan → kamera merkezi → kod çözme → mutabakat). **Gerçek Pi + IMX519 ile henüz denenmedi**; kurulum betiği de bir Pi'de hiç çalıştırılmadı. İlk denemede çıkan her farkı bu dosyaya işleyin.
> **İlk Pi denemesi (21 Kasım):** `depogoz-pi1` (Pi 3 B, Debian 13 trixie). Kamera algılanmadı: sürücü `chip id 519` okuyamıyor (`error -5`). Güç hattı elle açılıp I2C taranınca kamera kartında odak motoru (0x0c) ve EEPROM (0x50) cevap verdi, görüntü yongası (0x1a) vermedi; kablo ve CSI girişi sağlam. Pi sürekli düşük gerilim bildirdi. Ayrıntı ve sıradaki adımlar: [DEVIR_NOTU.md](../DEVIR_NOTU.md) Ek 4.
> **22 Kasım:** Kit kameraları HAT'siz çalışmıyor (saat sinyali HAT'ten geliyor, kartta 0 Ω direnç R4'te). Deneysel düzen: **CamArray HAT → Pi 4**, yalnız RX2 kullanılıyor (§11). Ajan bu düzende kuruldu ve açılışta kendiliğinden geliyor. Otomatik odak, depodaki `pi/imx519_af.json` ile çalışıyor (§3; aynı gün akşam, yeni SD kartla). Ayrıntı: [DEVIR_NOTU.md](../DEVIR_NOTU.md) Ek 5.
> **6 Aralık, bugünkü durum:** robotta tek kamera çalışıyor: kit IMX519 → CamArray HAT (RX2) → Pi 4 (`depogoz-pi1`), ajan 1.2.1, otomatik odakta 4 sn sınırı; Orin kamerayı buluyor, telefon QR'ı %100 okundu (30 Kasım). Ajan 1.3.0 (çekim / sensör / JPEG süre başlıkları) depoda, Pi'ye kurulmadı. Aşağıdaki Pi 3 anlatımı ilk tasarımdır; kit kameralarıyla Pi 3 HAT'siz çalışmaz.
> **7 Aralık, kamera arızası ve RX3'e geçiş:** Robotta Jetson'a takılıyken kamera cevap vermez oldu. Sebep Pi değil, kamera kablolarıydı: başta **hem RX1 hem RX2** bozuktu. Ajan RX2'ye ayarlı olduğu için servis kare alamıyor, 8080 dinlenmiyor, Orin kamerayı bulamıyordu. RX1'in kablosu değiştirilince düzeldi; yalnız RX2 bozuk kaldı, sökülüp yedek kablo bekliyor. RX0, RX1, RX3 tek tek kare veriyor. **Robotta artık RX3 kullanılıyor** (`kur.sh cam1 --hat-kanal 3`). Pi 4 kartı da değişti (aynı SD kart, yeni MAC `dc:a6:32:ae:72:f4`); router yeni IP verebilir, duyuru sayesinde Orin yine bulur. Ayrıca Pi'nin Ethernet'ine DHCP'nin yanında sabit `192.168.137.11/24` ve sınırsız DHCP bekleme eklendi (dizüstüne kabloyla bağlıyken IP gelmeyince bağlantı 45 sn'de bir düşüyordu). Ayrıntı §10.
> İlgili kararlar: [K-009 ve K-011](../KARARLAR.md). Router ve ağ testi: [araclar/ag_testi](../../araclar/ag_testi/README.md).

Dört raf kamerasının her biri kendi Raspberry Pi 3'üne CSI ile bağlıdır. Pi'ler Ethernet ile router'a, router Jetson'a bağlıdır. Her Pi'de tek dosyalık bir ajan çalışır ([pi/depogoz_cam.py](../../pi/depogoz_cam.py)): kamerayı açık tutar ve küçük bir HTTP arayüzü sunar. **Kod çözme Pi'de yapılmaz.** Jetson kareyi çeker, çözer ve envantere işler; Pi yalnız "ağ kamerası"dır.

```text
 IMX519 ──CSI── Pi 3 (cam1) ─┐
 IMX519 ──CSI── Pi 3 (cam2) ─┤  Ethernet
 IMX519 ──CSI── Pi 3 (cam3) ─┼──── router ──── Jetson (DepoGöz sunucusu, :8000)
 IMX519 ──CSI── Pi 3 (cam4) ─┘
   ajan :8080 · duyuru UDP 45454          Jetson kareyi çeker → çözer → envantere işler
```

Bağlantıyı hep Jetson açar (Pi'den Jetson'a bağlantı gerekmez). Bu yüzden router'ın WAN portuna takılan Pi de çalışır; ayrıntı §6.

## 1. Önce: kamera Pi'de görünüyor mu?

Yazılımı kurmadan önce tek bir Pi'de deneyin. Açık bir risk var (S-006): kameralar **B0388 dörtlü kitin** kameralarıysa saat sinyalini CamArray HAT'ten alıyor olabilir ve Pi'ye doğrudan bağlanınca çalışmayabilir.

```bash
rpicam-hello --list-cameras
```

Eski sürümde (Bullseye) komutun adı `libcamera-hello`.

| Çıktı | Anlamı |
|---|---|
| `imx519 [4656x3496 …]` satırı | Kamera görünüyor, devam edin |
| `No cameras available!` | Önce §2'deki `config.txt` ayarını yapıp yeniden başlatın. Yine görünmüyorsa şerit kablonun yönünü denetleyin |
| Ayardan sonra da görünmüyor | Kamera HAT'siz çalışmıyor olabilir: tek satılan IMX519 modülü gerekir (S-006) |

## 2. İşletim sistemi ve kamera ayarı

- **Raspberry Pi OS Bookworm** önerilir (64 bit "Lite" yeterli; masaüstü gerekmez). Bullseye de desteklenir.
- Raspberry Pi Imager'da kartı yazarken: bilgisayar adı `depogoz-cam1` … `depogoz-cam4`, SSH açık, kendi kullanıcı adınız. Ajan kimliğini bilgisayar adından da çıkarır (`depogoz-cam3` → `cam3`).
- Kamera ayarı `/boot/firmware/config.txt` dosyasındadır (Bullseye'da `/boot/config.txt`):

  ```ini
  camera_auto_detect=0

  [all]
  dtoverlay=imx519
  ```

  Bunu elle yazmak yerine §4'teki kurulum betiğine `--overlay` verebilirsiniz; betik dosyanın yedeğini alır.

## 3. Otomatik odak paketleri (Arducam)

IMX519'un sürücüsü Raspberry Pi OS'ta hazır gelir, ama **odak motorunun denetimi** için Arducam'ın libcamera paketleri gerekir. Arducam'ın güncel yönergesi: [16MP IMX519 kurulumu](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/). Yazıldığı tarihteki komutlar:

```bash
wget -O install_pivariety_pkgs.sh https://github.com/ArduCAM/Arducam-Pivariety-V4L2-Driver/releases/download/install_script/install_pivariety_pkgs.sh
```

```bash
chmod +x install_pivariety_pkgs.sh && ./install_pivariety_pkgs.sh -p libcamera_dev && ./install_pivariety_pkgs.sh -p libcamera_apps
```

Denetim (odaklanıp bir kare çeker):

```bash
rpicam-still -n -t 2000 --autofocus-mode auto --autofocus-on-capture -o deneme.jpg
```

Bu paketler olmadan ajan yine çalışır; yalnız odak sabit kalır ve arayüzde kameranın yanında **"Odak denetimi yok"** uyarısı görünür. Koli etiketini okumak için odak şart olduğundan bu adımı atlamayın.

> **22 Kasım, trixie (libcamera 0.7.2):** Stok `/usr/share/libcamera/ipa/rpi/vc4/imx519.json`'da odak algoritması (`rpi.af`) yok. libcamera `AfMode` ve `LensPosition`'ı yine listeliyor ama merceği sürmüyor; `rpicam-still` "no AF algorithm" uyarısı veriyor. Arducam paketlerinin trixie'de kurulup kurulmadığı denenmedi. Ajan odak yokluğunu ilk karenin üst verisinde `AfState` olmamasından anlar.

> **Çözüm (22 Kasım akşamı, Pi 4 + HAT, doğrulandı):** Mercek donanımı sağlam: `v4l2-ctl -d /dev/v4l-subdev1 -c focus_absolute=N` ile AK7375 0–4095 arası sürülünce netlik değişiyor; 2–4 m'deki sahne için tepe ~1050. Depodaki `pi/imx519_af.json` = stok `imx519.json` + imx708'in `rpi.af` bölümü, eşleme `"map": [0.0, 950, 15.0, 4000]` (diyoptri → mercek kodu; 950 ölçüme dayanıyor, 4000 tahmin). `kur.sh` bu dosyayı `/opt/depogoz-cam/ipa/rpi/vc4/imx519.json`'a koyar ve `LIBCAMERA_IPA_CONFIG_PATH=/opt/depogoz-cam/ipa` yazar; libcamera önce oraya bakar. `LIBCAMERA_RPI_TUNING_FILE` ve `LIBCAMERA_RPI_VC4_TUNING_FILE` libcamera 0.7.2'de **işe yaramadı** (günlükte hâlâ stok dosya). Denetim: `journalctl -u depogoz-cam | grep "tuning file"` → `/opt/depogoz-cam/ipa/...`; `/api/status` → `focus.supported: true`. Otomatik odak ~2,2 sn; açılışta bir kez yapılır. Yakın mesafede (< 50 cm) doğruluğu ölçülmedi. Arducam paketleri gerekmedi.

## 4. Ajanı kurmak

`pi/` klasörünü Pi'ye kopyalayın ve kurulum betiğini çalıştırın. Betik birden fazla kez çalıştırılabilir.

```bash
scp -r pi KULLANICI@PI_ADRESI:~/depogoz-pi
```

```bash
ssh KULLANICI@PI_ADRESI
```

```bash
cd ~/depogoz-pi && sudo ./kur.sh cam1 --overlay --hostname
```

```bash
sudo reboot
```

Öbür Pi'lerde `cam2`, `cam3`, `cam4` ile yineleyin.

| Seçenek | Ne yapar |
|---|---|
| `cam1` … | Kamera kimliği. DepoGöz'de **Ayarlar → Kameralar → Kimlik** ile aynı olmalı |
| `--overlay` | `config.txt`'ye §2'deki iki satırı ekler (yeniden başlatma ister) |
| `--hostname` | Bilgisayar adını `depogoz-cam1` yapar |
| `--key ANAHTAR` | Jetson'la paylaşılan anahtar. **Ayarlar → Kameralar → Paylaşılan anahtar** ile aynı olmalı. Verilmezse doğrulama yapılmaz |
| `--hat-kanal N` | Kamera CamArray HAT'in RXN girişinde (0..3); §11. `--hat-yok` ayarı kaldırır |

Betiğin yaptıkları: `python3-picamera2` paketini kurar, ajanı `/opt/depogoz-cam/` altına koyar, ayarları `/etc/default/depogoz-cam` dosyasına yazar, `depogoz-cam` servisini kurup açılışta başlayacak şekilde etkinleştirir. Arducam paketlerine (§3) ve ağ ayarına dokunmaz.

## 5. Çalıştığını doğrulamak

Pi üzerinde:

```bash
systemctl status depogoz-cam
```

```bash
journalctl -u depogoz-cam -n 50
```

```bash
curl -s http://localhost:8080/api/status
```

Ağdaki bir bilgisayardan `http://PI_ADRESI:8080` adresini açın: canlı görüntü görünmeli.

DepoGöz'de:

1. **Cihazlar → Ağda bulunan kamera düğümleri:** Pi birkaç saniye içinde listede görünür.
2. **Ayarlar → Kameralar:** her kamera için kimlik (`cam1`…), yerden **yükseklik**, **baktığı yön** (sol / sağ) ve gerekiyorsa **görüntüyü döndür** ayarını girin. Adres `auto` kalabilir.
3. **Kameralar** sayfası: canlı görüntü, **Otomatik odakla**, **Çek ve oku**.

> Simülasyon açıkken bütün kameralar sanaldır. Gerçek kameraları görmek için **Ayarlar → Robot ve sürüş → Simülasyon** kapalı olmalı.

## 6. Ağ

- **Hepsi aynı ağdaysa** (router Access Point kipinde ya da araya switch): Pi'ler kendiliğinden bulunur. Her ajan birkaç saniyede bir UDP 45454'e duyuru yayınlar; adres DHCP ile değişse de sorun olmaz.
- **Sabit adres** sahada daha öngörülebilirdir. Ağ testindeki plan kullanılabilir:

  | Cihaz | Adres | DepoGöz'deki adres alanı |
  |---|---|---|
  | Jetson | 192.168.50.10 | |
  | pi1 → `cam1` | 192.168.50.11 | `http://192.168.50.11:8080` |
  | pi2 → `cam2` | 192.168.50.12 | `http://192.168.50.12:8080` |
  | pi3 → `cam3` | 192.168.50.13 | `http://192.168.50.13:8080` |
  | pi4 → `cam4` | 192.168.50.14 | `http://192.168.50.14:8080` |

- **Bir Pi router'ın WAN portundaysa** (ağ testinde `NAT_CEKME` sonucu): duyuru o Pi'den Jetson'a ulaşmaz, kamera kendiliğinden bulunmaz. O kameranın adresini elle yazın (ağ testindeki planda `http://192.168.60.14:8080`). Bağlantıyı Jetson açtığı için görüntü alma ve odak çalışır.
- **Hız:** Tam çözünürlüklü bir kare birkaç MB'tır. Pi 3B'nin Ethernet'i 100 Mbps olduğu için dört kameradan birer kare almak birkaç saniye sürer; tarama zaten dur-çek-ilerle biçiminde çalışır.

## 7. Ayarlar

Ayarlar `/etc/default/depogoz-cam` dosyasındaki ortam değişkenleridir. Değiştirdikten sonra `sudo systemctl restart depogoz-cam`.

| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `DEPOGOZ_CAM_ID` | bilgisayar adından | Kamera kimliği (`cam1`…`cam4`) |
| `DEPOGOZ_PORT` | `8080` | HTTP portu |
| `DEPOGOZ_KEY` | boş | Paylaşılan anahtar; doluysa her istekte `X-DepoGoz-Key` başlığı aranır |
| `DEPOGOZ_PREVIEW` | `1152x864` | Canlı görüntü boyutu |
| `DEPOGOZ_STILL` | `4656x3496` | Kod okuma için tam çekim boyutu |
| `DEPOGOZ_FOCUS` | boş | Açılıştaki mercek konumu (diyoptri, 0 = sonsuz). Boşsa açılışta bir kez otomatik odak yapılır |
| `DEPOGOZ_HFLIP` / `DEPOGOZ_VFLIP` | boş | `1`: görüntüyü yatay / dikey çevir |
| `DEPOGOZ_HAT_CHANNEL` | boş | CamArray HAT'te kullanılacak giriş (0..3 = RX0..RX3). Boş: HAT yok |
| `DEPOGOZ_HAT_BUS` | `10` | HAT'in I2C hattı (Pi 3/4: 10; Pi 5: CAM1 için 4, CAM0 için 6) |

Odak ve pozlama çalışırken DepoGöz arayüzünden de değiştirilir (**Kameralar** sayfası); ajanın uçları: `POST /api/focus`, `POST /api/autofocus`, `POST /api/controls` (ayrıca `POST /api/shutdown`, §9b).

## 8. Bellek ve çözünürlük

Pi 3'te 1 GB bellek var; 16 MP'lik tam çekim için ayrılan bellek (CMA) yetmeyebilir. Ajan bu durumda **yarı çözünürlüğe** (2328×1748) düşer ve arayüzde uyarı gösterir. Tam çözünürlük için `config.txt`'de:

```ini
dtoverlay=vc4-kms-v3d,cma-320
```

Neden önemli: kabaca bir hesapla (merceğin yatay görüş açısı ~66° alınırsa; ölçülmedi) 1 m'den bakıldığında tam çözünürlükte 30 mm'lik bir QR'ın modülü ~5 piksele, yarı çözünürlükte ~2,6 piksele denk gelir. İkincisi çözücünün sınırındadır (K-007'deki sentetik testte sınır ~2,7 piksel/modül). Gerçek okuma oranını QR test sayfasıyla ölçün ve sonucu [GUNCEL_DURUM.md](../GUNCEL_DURUM.md)'ye yazın.

## 9. Kamerasız deneme

Ajan herhangi bir bilgisayarda sahte kamerayla çalıştırılabilir (Pillow gerekir):

```bash
python3 pi/depogoz_cam.py --mock --id cam1 --port 8081
```

Sonra DepoGöz'ü gerçek donanım kipinde başlatıp (`depogoz serve --real`) **Ayarlar → Kameralar**'da `cam1`'in adresine `http://127.0.0.1:8081` yazın. Sahte kameranın gösterdiği kod `DEPOGOZ_MOCK_CODE` ile değiştirilir.

## 9b. Jetson kapanınca Pi'ler de kapanır

Pi'nin gücü çalışırken kesilince SD kart bozulabilir (22 Kasım'da bir kart böyle öldü). Bu yüzden Jetson kapanırken kamera Pi'leri de düzgünce kapatılır:

- **Pi:** ajanın `POST /api/shutdown` ucu (anahtar varsa ister). `kur.sh` servis kullanıcısına yalnız `systemctl poweroff` için parolasız sudo izni verir (`/etc/sudoers.d/depogoz-cam`). İzin yoksa uç 503 döner. Sahte kamerayla (`--mock`) asla gerçekten kapatmaz.
- **Jetson:** `depogoz pi-kapat` ayarda adresi yazılı `pi` düğümlerine ve ~7 sn içinde ağ duyurusu gelen bütün ajanlara kapatma isteği gönderir. `jetson/depogoz-pi-kapat.service` bunu Jetson kapanırken çalıştırır (güç butonu, `sudo poweroff`, menü fark etmez). **Yeniden başlatmada ve DepoGöz servisi yeniden başlatılırken Pi'lere dokunmaz.**
- Kurulum: Pi'de `sudo ./kur.sh cam1 --hat-kanal 2` (yeniden), Jetson'da birim dosyasının başındaki iki komut.
- Elle: `depogoz pi-kapat` (Pi'leri gerçekten kapatır). Kapanıştan sonra Jetson'daki günlük: `journalctl -b -1 -u depogoz-pi-kapat`.
- Güvenlik: paylaşılan anahtar boşsa ağdaki herkes Pi'yi kapatabilir (diğer uçlarda olduğu gibi). Anahtar önerilir: Jetson'da **Ayarlar → Kameralar → Paylaşılan anahtar**, Pi'de `kur.sh ... --key AYNI_ANAHTAR`.
- Pi'yi kapattıktan sonra yeniden açmak için gücü çekip takmak gerekir (Pi 4'te açma düğmesi yok); bu kapalıyken güvenlidir.

## 10. Sorun giderme

| Belirti | Bakılacak yer |
|---|---|
| Kamera **Cihazlar**'da görünmüyor | Jetson'dan `curl http://PI_ADRESI:8080/api/status`. Yanıt geliyorsa duyuru ulaşmıyordur: adresi elle yazın (§6). Gelmiyorsa kablo, IP ve `systemctl status depogoz-cam` |
| Servis sürekli yeniden başlıyor | `journalctl -u depogoz-cam -n 50`. Çoğunlukla kamera algılanmıyordur (§1, §2) |
| "Odak denetimi yok" uyarısı | Ayar dosyasında odak algoritması yok: `kur.sh`'yi depodaki `imx519_af.json` yanındayken yeniden çalıştırın (§3) |
| `No cameras available!`, I2C'de hiçbir şey yok (0x24 bile) | HAT'ten gelen şerit kablo Pi'de **DISPLAY** yuvasına takılı olabilir; **CAMERA** yuvası mikro HDMI'larla ses jakının arasındadır (22 Kasım'da bu yüzden bir saat kaybedildi) |
| "Tam çözünürlük alınamadı" uyarısı | CMA belleği (§8) |
| Görüntü ters ya da yan | `DEPOGOZ_HFLIP` / `DEPOGOZ_VFLIP` ya da **Ayarlar → Kameralar → Görüntüyü döndür** |
| İstekler 401 dönüyor | Pi'deki `DEPOGOZ_KEY` ile DepoGöz'deki paylaşılan anahtar farklı |
| Kareler bulanık | Önce **Otomatik odakla**. Hareket bulanıklığıysa pozlamayı kısaltın, ışığı artırın; robot çekimden önce durup bekler (**Ayarlar → Tarama → Durduktan sonra bekleme**) |
| HAT'li düzende "Camera frontend has timed out" | Seçili RX girişinde kamera yok, kablo bozuk ya da HAT takıldı. Boş ya da bozuk kanal bir kez seçilince HAT hiçbir kanaldan kare vermiyor: **Pi'nin gücünü kesip verin** (`reboot` HAT'i sıfırlamayabilir). Kamera I2C'den tanınsa da (`Device found is imx519`) görüntü hattı ölü olabilir. Hangi girişin sağlam olduğunu bulmak için güç kesip verdikten sonra önce dördü bir arada kipte (`0x00`) tek kare çekin: siyah kalan çeyrek bozuk giriştir (sol üst RX0). Dördü bir arada kip, girişlerden biri boşsa hiç kare vermeyebilir; kanal değiştirildikten sonra da güvenilmez (7 Aralık) |
| Bir kanal çalışmıyor | Kamerayı ve kablosunu çalışan bir kanaldakiyle yer değiştirin: siyah kamera ile birlikte taşınıyorsa kamera/kablo, yerinde kalıyorsa HAT girişi. 7 Aralık'ta RX1 ve RX2'nin şerit kabloları bozuk çıktı |
| Pi dizüstüne kabloyla bağlıyken görünüp kayboluyor | Ethernet yalnız DHCP'liyse ve DHCP veren yoksa NetworkManager bağlantıyı 45 sn'de bir düşürür. Çözüm: `sudo nmcli con mod 'Wired connection 1' +ipv4.addresses 192.168.137.11/24 ipv4.dhcp-timeout infinity` (DHCP yine çalışır) |

## 11. CamArray HAT ile (B0388 kit kameraları)

Kit kameraları saat sinyalini HAT'ten alır; Pi'ye doğrudan takılınca sensör I2C'den cevap vermez (`failed to read chip id 519, error -5`). Kartta (UC-873) saat kaynağını 3 pedli bir 0 Ω direnç seçer: kit sürümünde R4 (kablodan gelen saat), tek satılan sürümde R3 (karttaki 24 MHz osilatör). Lehim yapılmayacaksa HAT gerekir.

22 Kasım'da denenen düzen:

- HAT'in **MIPI_TX0** çıkışı → Pi 4'ün CAMERA girişi; kameralar HAT'in **RX** girişlerine.
- HAT'in altındaki 2 × 3 dişi yuva Pi'nin GPIO başlığının **1–6. pinlerine** oturur (SD kart ucundaki köşe: 3,3 V, +5 V, +5 V, I2C, GND); HAT'in gücü oradan gelir. Type-C girişine güç vermek gerekmedi. Bu pinler dolu olduğu için Pi iki yoldan beslenir: Pi'nin kendi USB-C'si ya da **HAT'in USB-C'si** (HAT'e verilen 5 V yuva üzerinden Pi'nin 5 V hattına geçiyor ve Pi açılıyor; 22 Kasım'da adaptörle denendi). İkincisinde Pi'nin giriş koruması atlanır: 5,1 V, en çok 5,25 V; iki kaynağı aynı anda takmayın.
- `config.txt` §2'deki gibi (`dtoverlay=imx519`). Açılışta HAT dördü-bir-arada kipindedir: tek karede dört kamera, her biri 2328×1748.
- Ajan `--hat-kanal N` ile açılışta yalnız RXN'yi etkinleştirir; kare o kameranın tam çözünürlüğüdür (4656×3496). Ölçülen: tam kare ~1,35 sn, önizleme ~0,07 sn (Pi 4, dizüstünden).
- Robotta kullanılan giriş: **RX3** (7 Aralık'tan beri; RX2 bozuk).
- Elle kanal seçimi (Arducam): `i2cset -y 10 0x24 0x24 0x22` (RX2). `0x02/0x12/0x22/0x32` = RX0..RX3, `0x00` = dördü bir arada.
