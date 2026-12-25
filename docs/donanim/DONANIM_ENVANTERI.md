# Donanım envanteri (Aşama A)

Eldeki her parçanın model kodunu, elektrik değerlerini ve durumunu burada tutuyoruz. Etiket ve bağlantı fotoğraflarını `docs/donanim/foto/` altına koyun ve tabloda dosya adıyla anın. Bilinmeyen alanı tahminle doldurmayın, `?` bırakın.

**Durum değerleri:** `elde` · `takılı` · `sipariş` · `planlanan` · `arızalı`

> Son güncelleme: 6 Aralık 2026 (kamera düzeni, enkoder ve RealSense satırları güncellendi; 19 Kasım'da robotun başında LiDAR, Arduino, motor sürücü ve kol belirlenmişti). Araç üzerindeki parçalar Emre'nin 15 Kasım'daki bildirimine göre işlendi; model kodlarının çoğu hâlâ `?`. **Yazılım ayarı model koduna bağlı olan iki parça var: LiDAR ve motor sürücü kartı.** İkisinin etiketini okuyup buraya yazmak ilk iş.

## Hesaplama ve depolama

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Jetson Orin Nano Developer Kit | Orin Nano Super (tam kod ?) | 19 V DC | takılı | | JetPack 6.2.1; bilgisayar adı `depogoz`, kullanıcı `depogoz_fc` |
| Jetson güç adaptörü | regülatör (model ?) | 19 V çıkış | takılı | | Batarya → regülatör → 19 V Jetson (kullanıcı, 27 Kasım 2026). 6S tam dolu 25,2 V; Jetson girişi en çok 20 V, regülatör şart. Regülatörün modeli ve akımı yazılacak. |
| NVMe SSD | KIOXIA, 500 GB | — | takılı | | Sistem 12 Ekim'den beri burada (K-003) |
| microSD kart | ? | — | takılı | | Yedek açılış girişi (`sdkart`) |
| Raspberry Pi 4 Model B (2 GB) | `depogoz-pi1` | 5 V (yük altında 5,1 V olmalı) | takılı; yeni yerinde denenmedi | | **25 Aralık'ta direğin yeni en üst katına taşındı.** Kamera 1 (`cam1`), CamArray HAT ile; ajan `/opt/depogoz-cam` 1.2.1. Kit kameraları HAT'siz çalışmadığı için Pi 3'lerle düzen kurulamadı (S-006) |
| Raspberry Pi 3 × 4 | Model B mi B+ mı ? | 5 V / en az 2,5 A (her biri) | elde | | Kit kameralarıyla HAT'siz çalışmıyor; tek satılan IMX519 modülleriyle kullanılabilir |
| Raspberry Pi'lerin beslemesi | ? | 5 V / ? A | ? | | Dört Pi için toplam en az 10 A; dönüştürücü modeli yazılacak |
| Router / modem | TP-Link Archer C7 v2 | ? | takılı | | 20 Kasım'da sıfırlanıp **OpenWrt 25.12.6** yüklendi. Adresi `192.168.1.1`, adres dağıtıyor (DHCP). Mavi (WAN) port da LAN'a alındı: **5 port aynı ağ**, donanımda gigabit; Jetson mavi portta 1 Gbit ile doğrulandı. Wi-Fi: 2.4 GHz `DepoGoz` (WPA2), 5 GHz kapalı. Yönetici ve Wi-Fi şifreleri Emre'de (depoda yok) |

## Kameralar ve sensörler

| Parça | Model / parça kodu | Arayüz | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Raf kamerası × 4 | Arducam IMX519, 16 MP, otomatik odak (B0388 kiti) | CSI → CamArray HAT → Pi 4 | 1'i takılı ve çalışıyor | | Kamera 1: sağ yan, ~1,86 m (25 Aralık'taki kat değişikliğinden önceki ölçü, **yeniden ölçülecek**), HAT'in RX3 kanalı (7 Aralık'a kadar RX2; RX2 kamerası/kablosu bozuk, RX1 kablosu değiştirildi); otomatik odak `imx519_af.json` ile. Kamera 2–4 bağlı değil. Kit kameraları HAT'siz çalışmıyor (S-006, kesinleşti) |
| Çoklu kamera kartı | Arducam CamArray HAT UC-512 Rev D2 | CSI + I2C → Pi 4 | takılı, çalışıyor | | 22 Kasım'dan beri Pi 4'te (tek kanal kipi). Jetson'a bağlıyken 13 Ekim'den beri algılanmıyordu (S-004). Boş kanal seçilirse HAT donar, yalnız güç kesip vermek düzeltir |
| 2B LiDAR | **Hokuyo UTM-30LX** (seri H1304463, firmware 1.20.02; etiket CODE UUTM001) | USB (veri) + **ayrı 12 V DC** besleme | takılı (önde), çalışıyor | | 270°, 0,1–30 m. 19 Kasım'da Jetson'da bağlandı (`/dev/ttyACM0`). Robotun kendi gövdesini ~5 cm'de engel görüyor: montaj/yakın mesafe ayarı yapılacak |
| Derinlik kamerası | Intel RealSense D435 | USB 3 (USB-A girişi) | takılı (önde), çalışıyor | | 40 cm yükseklik, 14,4° aşağı. Engel koruması, alçak engeller, otonom gidişte şart; ön görüş |
| Aydınlatma (LED) | ? | ? V | planlanan | | Kısa pozlama için gerekli |

## Araç (yatay hareket)

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Arduino | **Orijinal Arduino Uno Rev3** (Arduino Srl, USB 2a03:0043) | 5 V (USB) + kalkandan VIN | takılı, çalışıyor | | Firmware `firmware/surus` yüklü (19 Kasım). Jetson'ın USB çoğaltıcısındaki bir giriş (1-2.2) bu kartı tanımıyor; çalışan girişe takılı |
| Motor sürücü kartı | **Pololu Dual VNH5019 Motor Driver Shield** (ASH02A0J3624) | VIN 5,5–24 V, 2 kanal | takılı (Arduino'nun üstünde), çalışıyor | | M1 = sol, M2 = sağ (tahmin; ters ise Ayarlar → Sol ve sağı değiştir). 20 kHz PWM ile sürülmeli; ~490 Hz'te motorlar tıklayıp kalkamadı. Kart Arduino'yu VIN'den de besliyor |
| Sürüş motoru × 4 | ? | ? V | takılı | | Redüktör oranı, yüksüz devir ve akım yazılacak. Tekerler sağa sola dönmüyor (skid-steer) |
| Teker × 4 | ? | — | takılı | | **Çap** ve sol-sağ **iz genişliği** ölçülüp yazılacak (Ayarlar → Robot ve sürüş) |
| Enkoder | Maxon, 1024 CPT (dişli ~310:1) | 5 V | motorlarda var, sayacı (Pico) takılmadı | | İlk aşamada takılmıyor (K-016, danışman). Takılınca: Pico'yu Jetson'a tak, `encoder_ticks_per_rev` = 1269350 ([../pico/ENKODER.md](../pico/ENKODER.md)) |
| IMU | — | | yok | | |
| Acil durdurma | Uzaktan kumandalı röle (A ve B tuşlu kumanda) + üstte anahtar | ? | takılı | | A: aç/kapa. Röle bir süre kendi kendine açılıyordu; B'ye basınca düzeldi (B'nin işlevi bilinmiyor). Yazılım röleyi göremiyor (S-011) |
| Oyun kolu | Sony DualShock 4 (PS4), Bluetooth A0:AB:51:8E:00:A6 | Bluetooth (Jetson'la eşli) | çalışıyor | | Jetson çekirdeğinde PS4 sürücüsü yok: genel HID sürücüsüyle okunuyor (tuş düzeni `ds4_generic`, otomatik seçilir) |
| Batarya | 6S LiPo (ara rapora göre), kapasite ? | 22,2 V anma / 25,2 V dolu, ? Ah | ? | | Sürücülerin gerilim sınırıyla karşılaştırılacak |
| Gerilim dönüştürücüler | ? | ? | takılı | | Hangi hattı (Jetson 19 V, Pi 5 V, sensörler) hangisinin beslediği yazılacak. **Motor hattındaki regülatör** (batarya → kalkan VIN) akıma yetmiyor: tekerler havadayken %58 güçte kesiyor (19 Kasım). Modeli ve akım sınırı öğrenilecek |
| Araç ölçüleri | — | — | — | | Genişlik, boy, yerden yükseklik ve ağırlık ölçülecek (Ayarlar → Engel koruması → Robotun ölçüleri) |

## Dikey eksen

Direk 15 Kasım itibarıyla **sabit** kullanılıyor; kameralar sabit yüksekliklerde. Aşağıdakiler teleskopik direk (K-006) içindir.

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Sabit direk | ? | — | takılı | | Boyu ve kameraların yerden yükseklikleri yazılacak (Ayarlar → Kameralar) |
| Teleskopik direk motoru | **JGY-370 L tipi, 12 V 6 RPM**, sonsuz vidalı, enkodersiz ([Robotistan](https://www.robotistan.com/l-tipi-12v-6-rpm-reduktorlu-dc-motor)) | 12 V; satıcıya göre çalışma torku 10–15 kg·cm, zorlama 25 kg·cm, boşta 60 mA; mil 6 mm D, montaj M3 | ipsiz, boşta döndürüldü (24 Aralık) | | Kendini kilitler (K-006). 5840-31ZY Türkiye'de stokta yoktu. Sigma direk (2 × 140 cm + 2 × 50 cm 20x20 profil) için tahmini ihtiyaç ~6,5 kg·cm (tartılmadı). Tamburun yuvası 8 mm D: 6 mm'ye çevrilmeli ya da adaptör. 2 m çıkış ~2,5 dk (hesap) |
| Motor sürücüsü (direk) | BTS7960B 40 A ([Robotistan](https://www.robotistan.com/bts7960b-20-amper-motor-surucu-karti)) | B+ en çok ~27 V; mantık VCC 3,3–5 V | ipsiz, boşta döndürüldü (24 Aralık) | | Motor gücü 12 V dönüştürücüden (akü 6S, 22–25 V; doğrudan bağlanmaz). Kontrolcü 3,3 V ise VCC'yi de 3,3 V'tan besleyin |
| Direk kontrolcüsü | Arduino Uno (CH340), sürüş kartından ayrı | USB | elde, `firmware/direk` yüklenecek | | D7 R_EN, D8 L_EN, D9 RPWM, D10 LPWM (25 Aralık). Önceki adaylar: Pico (`ozellik/direk-sigma` README'si, envanterde boşta Pico var) ya da Arduino Nano (alışveriş listesi); karar açık (K-010) |
| Alüminyum kare borular | 60 / 45 / 30 / 15 mm, ~90 cm | — | planlanan | | [ALISVERIS_LISTESI.md](ALISVERIS_LISTESI.md) |
| Plastik parçalar | PLA (yaka, pabuç, makara, taban) | — | elde | | Çoğu basıldı (`mekanik/direk_3m`) |
| İp | 1,2 mm Dyneema | — | planlanan | | |
| Limit anahtarları (2) | — | | planlanan | | |
