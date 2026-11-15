# Donanım envanteri (Aşama A)

Eldeki her parçanın model kodunu, elektrik değerlerini ve durumunu burada tutuyoruz. Etiket ve bağlantı fotoğraflarını `docs/donanim/foto/` altına koyun ve tabloda dosya adıyla anın. Bilinmeyen alanı tahminle doldurmayın, `?` bırakın.

**Durum değerleri:** `elde` · `takılı` · `sipariş` · `planlanan` · `arızalı`

> Son güncelleme: 16 Kasım 2026. Araç üzerindeki parçalar Emre'nin 15 Kasım'daki bildirimine göre işlendi; model kodlarının çoğu hâlâ `?`. **Yazılım ayarı model koduna bağlı olan iki parça var: LiDAR ve motor sürücü kartı.** İkisinin etiketini okuyup buraya yazmak ilk iş.

## Hesaplama ve depolama

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Jetson Orin Nano Developer Kit | Orin Nano Super (tam kod ?) | 19 V DC | takılı | | JetPack 6.2.1; bilgisayar adı `depogoz`, kullanıcı `depogoz_fc` |
| Jetson güç adaptörü | ? | ? V / ? A | ? | | Araçta bataryadan nasıl beslendiği yazılacak (dönüştürücü modeli ?) |
| NVMe SSD | KIOXIA, 500 GB | — | takılı | | Sistem 12 Ekim'den beri burada (K-003) |
| microSD kart | ? | — | takılı | | Yedek açılış girişi (`sdkart`) |
| Raspberry Pi 3 × 4 | Model B mi B+ mı ? | 5 V / en az 2,5 A (her biri) | takılı | | Kamera düğümleri `cam1`…`cam4`. B: 100 Mbps, B+: gigabit Ethernet |
| Raspberry Pi'lerin beslemesi | ? | 5 V / ? A | ? | | Dört Pi için toplam en az 10 A; dönüştürücü modeli yazılacak |
| Router / modem | TP-Link, model ? | ? | takılı | | 4 LAN + 1 WAN. Alt etiketindeki model ve donanım sürümü yazılacak; beşinci port için `araclar/ag_testi` |

## Kameralar ve sensörler

| Parça | Model / parça kodu | Arayüz | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Raf kamerası × 4 | Arducam IMX519, 16 MP, otomatik odak (B0388 kitinden mi, tek modül mü ?) | CSI → Raspberry Pi 3 | takılı | | Kit kameraları HAT'siz çalışmayabilir (S-006): `rpicam-hello --list-cameras` ile denenecek |
| Çoklu kamera kartı | Arducam CamArray HAT UC-512 Rev D2 | CSI + I2C → Jetson | elde | | Eski düzen; 13 Ekim'den beri algılanmıyor (S-004) |
| 2B LiDAR | **?** ("siyah, kafası turuncumsu, 5–10 yıllık") | USB (?) | takılı (önde) | | Büyük olasılıkla Hokuyo URG serisi. Jetson'da `lsusb`: `15d1:` Hokuyo, `10c4:ea60` RPLIDAR adaptörü. Görüş açısı, menzil ve besleme gerilimi yazılacak |
| Derinlik kamerası | Intel RealSense D435 | USB 3 (USB-A girişi) | takılı (önde) | | Engel koruması ve ön görüş. udev kuralı kurulacak (DEVREYE_ALMA §7) |
| Aydınlatma (LED) | ? | ? V | planlanan | | Kısa pozlama için gerekli |

## Araç (yatay hareket)

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Arduino | Uno (özgün mü klon mu ?) | 5 V (USB) | takılı | | Motor sürücülerinin üstünde. Firmware: `firmware/surus`. Klon ise USB çipi CH340 olabilir |
| Motor sürücü kartı × 2 | **?** | ? V / ? A | takılı | | Biri sol, biri sağ tarafı sürer. Giriş pinlerinin adları (`RPWM/LPWM`, `IN1/IN2/EN` ya da `PWM/DIR`) firmware ayarını belirler: `firmware/README.md` §2 |
| Sürüş motoru × 4 | ? | ? V | takılı | | Redüktör oranı, yüksüz devir ve akım yazılacak. Tekerler sağa sola dönmüyor (skid-steer) |
| Teker × 4 | ? | — | takılı | | **Çap** ve sol-sağ **iz genişliği** ölçülüp yazılacak (Ayarlar → Robot ve sürüş) |
| Enkoder | ? | 5 V (?) | elde, takılı değil | | Takılınca: darbe/tur değeri, `ENCODERS 1` |
| IMU | — | | yok | | |
| Acil durdurma | Uzaktan kumandalı röle + üstte anahtar | ? | takılı | | Yalnız motor gücünü kesiyor; yazılım göremiyor (S-011). Boş yardımcı kontak var mı ? |
| Oyun kolu | Sony DualShock 4 (PS4) | USB / Bluetooth | elde | | Elle sürüş |
| Batarya | 6S LiPo (ara rapora göre), kapasite ? | 22,2 V anma / 25,2 V dolu, ? Ah | ? | | Sürücülerin gerilim sınırıyla karşılaştırılacak |
| Gerilim dönüştürücüler | ? | ? | takılı | | Hangi hattı (Jetson 19 V, Pi 5 V, sensörler) hangisinin beslediği yazılacak |
| Araç ölçüleri | — | — | — | | Genişlik, boy, yerden yükseklik ve ağırlık ölçülecek (Ayarlar → Engel koruması → Robotun ölçüleri) |

## Dikey eksen

Direk 15 Kasım itibarıyla **sabit** kullanılıyor; kameralar sabit yüksekliklerde. Aşağıdakiler teleskopik direk (K-006) içindir.

| Parça | Model / parça kodu | Elektrik değerleri | Durum | Fotoğraf | Not |
|---|---|---|---|---|---|
| Sabit direk | ? | — | takılı | | Boyu ve kameraların yerden yükseklikleri yazılacak (Ayarlar → Kameralar) |
| Teleskopik direk motoru | 5840-31ZY, enkoderli, sonsuz vidalı | 12 V, 40 RPM | planlanan | | Kendini kilitler (K-006) |
| Motor sürücüsü (direk) | BTS7960 | | planlanan | | |
| Direk kontrolcüsü | ? | | planlanan | | ESP32 ya da ikinci Arduino (K-010) |
| Alüminyum kare borular | 60 / 45 / 30 / 15 mm, ~90 cm | — | planlanan | | [ALISVERIS_LISTESI.md](ALISVERIS_LISTESI.md) |
| Plastik parçalar | PLA (yaka, pabuç, makara, taban) | — | elde | | Çoğu basıldı (`mekanik/direk_3m`) |
| İp | 1,2 mm Dyneema | — | planlanan | | |
| Limit anahtarları (2) | — | | planlanan | | |
