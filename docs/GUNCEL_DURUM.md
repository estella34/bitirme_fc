# DepoGöz: güncel durum (16 Kasım 2026)

> İlk sürümü 7 Ekim'de Emre yazdı; 15 Kasım'da Ömerhan'ın oturumlarındaki gelişmeler, 16 Kasım'da robot yazılımı ve yeni arayüz eklendi (`ozellik/profesyonel-arayuz-robot` dalında yapıldı, aynı gün `main`'e alındı).
> Tarih sırasıyla her şey: [proje günlüğü](index.html) (içerik `docs/veri.js`). Kararlar: [KARARLAR.md](KARARLAR.md). İşi devralan için: [DEVIR_NOTU.md](DEVIR_NOTU.md). Olabilecek sorunlar ve yapılacakların tamamı: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md).

Proje: rafları kamerayla tarayıp koli etiketlerini (QR/barkod) okuyan, eksik ya da yanlış koliyi 3B "dijital ikiz" üzerinde gösteren depo envanter robotu. Beyin Jetson Orin Nano; kameralar robotun üstündeki direkte.

## Kısaca nerede kaldık

| Parça | Durum |
|---|---|
| Jetson Orin Nano | ✅ Kuruldu: JetPack 6.2.1, Ubuntu 22.04, Jetson Linux 36.4.7 (firmware de 36.4.7). Sistem 12 Ekim'den beri 500 GB NVMe'de (K-003) |
| Kameralar: 4 × Arducam IMX519, her biri bir Raspberry Pi 3'te | 🟡 Donanım bağlandı (15 Kasım, K-009): kameralar CSI ile Pi'lere, Pi'ler Ethernet ile router'a, router Jetson'a. Yazılım hazır (Pi ajanı + kamera merkezi, K-011) ama **gerçek kamerayla denenmedi**. Risk: kit kameraları HAT'siz çalışmayabilir (S-006) |
| Eski kamera düzeni (CamArray, Jetson'da) | ⚠️ 7 Ekim'de çalıştı; 13 Ekim'den beri algılanmıyor (S-004). Yazılımda hâlâ destekleniyor ama ana yol artık Pi düğümleri |
| DepoGöz yazılımı (sunucu + web arayüzü) | ✅ Yeniden kuruldu: giriş ve roller, ayarlar, cihazlar, sürüş, görevler, envanter. Simülasyonda uçtan uca test edildi (tarayıcıda da). Jetson'a henüz çekilmedi |
| Robot: sürüş, engel koruması, tarama görevleri | 🟡 Yazıldı ve simülasyonda test edildi (K-013, K-014). **Gerçek donanımda hiçbir parçası denenmedi** (S-008). Sıralı deneme listesi: [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) |
| Otonomluk | 🟡 Elle sürüş ve **bir raf boyunca otonom tarama** (koridor taraması) gerçek robot için hazır. **Bütün depoyu kendi dolaşması (tam tur) yalnız simülasyonda**: gerçek robotta konumlama yok. Ayrıntı: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md) §3 |
| Sürüş kartı firmware'i (Arduino Uno) | 🟡 Yazıldı; bilgisayarda derlenip sürücüyle test edildi. AVR için derlenmedi, karta yüklenmedi ([firmware/README.md](../firmware/README.md)) |
| Harita tabanlı gezinme (ROS 2 + Nav2, K-008) | ⬜ Başlanmadı. Yazılan robot katmanıyla ilişkisi açık karar (K-013) |
| Direk | 🟡 Şimdilik **sabit** kullanılıyor; kameralar sabit yüksekliklerde. Teleskopik direk (K-006): plastik parçalar basıldı, metal parçalar alınacak |
| Ara Rapor 1 | ✅ Yazıldı (İngilizce, Overleaf). Ara Rapor 2: 7 Aralık, final: 15 Ocak 2027 |

## Donanım şu an nasıl bağlı (Emre, 15 Kasım)

- **Kameralar:** 4 × Arducam IMX519 (16 MP, otomatik odaklı). Her biri CSI ile kendi Raspberry Pi 3'üne bağlı. Pi'ler Ethernet ile TP-Link modem/router'a, router Jetson'a bağlı. Port yetmezse bir Pi farklı bağlanacak.
- **LiDAR:** önde, 2B. Modeli bilinmiyor ("siyah, kafası turuncumsu, 5–10 yıllık"; büyük olasılıkla Hokuyo URG serisi). Yazılım Hokuyo (SCIP 2.0) ve RPLIDAR'ı destekliyor.
- **Intel RealSense D435:** önde, USB. Engel korumasında (alçak ve yüksek engeller) ve sürüş ekranındaki ön görüşte kullanılıyor.
- **Sürüş:** 4 motor, 2 motor sürücü (sol taraf / sağ taraf); tekerler sağa sola dönmüyor (skid-steer). Sürücülerin üstünde Arduino Uno. Sürücü modeli bilinmiyor.
- **Enkoder:** var ama takılı değil. **IMU yok.** Robotun konumu bu yüzden verdiği komuttan tahmin ediliyor ve kayıyor (S-010).
- **Acil durdurma:** röleyle uzaktan kesme + üstte bir anahtar. Yazılım bunu göremiyor (S-011).
- **PS4 kolu:** elle sürüş için. Jetson'a ya da arayüzü açan bilgisayara bağlanabilir.
- **Direk:** şimdilik sabit.

## Arayüzü açmak

Jetson ile aynı ağdaki herhangi bir bilgisayardan tarayıcıda `http://JETSON_ADRESI:8000`. Adresi bulmak: [CALISMA_REHBERI.md](CALISMA_REHBERI.md) §2.

- **Giriş gerekir.** Hiç kullanıcı yokken ilk kurulum ekranı gelir ve yönetici hesabını oluşturur. Parolalar depoda yazılı değildir.
- Roller: **izleyici** (yalnız görür, acil duruşa basabilir), **operatör** (sürer, görev başlatır, kamerayla okur, incelemeyi sonuçlandırır), **yönetici** (ayarlar, depo düzeni, stok içe aktarma, kullanıcılar, API anahtarları, denetim kaydı).

Sol menü:

| Bölüm | Sayfalar |
|---|---|
| İzleme | **Genel bakış** (durum, son tarama, cihazlar), **Dijital ikiz** (3B depo, robot, LiDAR haritası) |
| Operasyon | **Sürüş ve görev** (klavye / ekran kumandası / kol, LiDAR görünümü, ön görüş, görevler), **Taramalar**, **İnceleme**, **Envanter** (stok listesi, CSV) |
| Donanım | **Kameralar** (canlı görüntü, odak, çek ve oku), **Cihazlar** (sürüş kartı, LiDAR, RealSense, kol, seri portlar, ağdaki kameralar) |
| Sistem | **Okuma testi**, **Ayarlar** (depo düzeni, robot, engel koruması, LiDAR, kameralar, tarama, kullanıcılar, sistem) |

Üst çubuktaki **ACİL DUR** her sayfadadır.

**3B sahneye bilgisayardan bakın.** Jetson'daki tarayıcılar ekran kartını kullanamıyor; 3B sahne orada işlemciyle çiziliyor ve kasıyor.

### Araç yanınızda değilken denemek (simülasyon)

Herhangi bir bilgisayarda (kurulum: [YAZILIM.md](YAZILIM.md)):

```bash
cd backend && .venv/bin/depogoz serve --sim
```

Sanal robot, sanal LiDAR ve sanal kameralar gerçek sürücülerle aynı koddan geçer.

1. **Genel bakış → Simülasyon turunu başlat:** robot depodaki bütün rafları dolaşır. Senaryoda bilerek konmuş sorunlar (kayıp koli, hasarlı etiket, yanlış yere konmuş koli) vardır; tur bitince kaçının yakalandığı gösterilir.
2. **Sürüş ve görev:** W/A/S/D ile sürün; duvara doğru sürünce engel koruması durdurur.
3. **Dijital ikiz:** bir raf gözüne tıklayın; beklenen ve okunan kodlar, kanıt görüntüsü.

### Gerçek kamerayla denemek

1. **Envanter**'de bir koli kodunu not alın, telefonda QR'a çevirin.
2. **Kameralar** sayfasında telefonu bir kameraya 30–50 cm'den gösterin → **Otomatik odakla** → **Çek ve oku**.
3. Kod görüntüde çerçevelenir; dijital ikizde ilgili göz güncellenir.

## Eski kamera düzeni: CamArray (Jetson'da)

Bu düzen 13 Ekim'den beri çalışmıyor (S-004) ve ana yol olmaktan çıktı; bilgiler kayıt için duruyor. Yazılımda "Jetson CSI" türünde kamera olarak hâlâ seçilebilir.

- 4 × Arducam IMX519 → **CamArray adaptörü (UC-512)** → tek kabloyla Jetson'ın kamera girişine.
- Adaptör dört görüntüyü 2×2 tek karede birleştirir (kamera başına ~4 MP, saniyede ~9–17 kare).
- Adaptör, 40 pinli başlığın **1–6 numaralı pinlerine** oturur. Adaptördeki 3.3V yazısı Jetson'ın 1 numaralı pinine gelmeli.
- ⚠️ **Adaptör ile Jetson arasındaki kablonun yönü önemli.** Ters takılıyken kameralar "var" görünüyor ama görüntü gelmiyor.
- En az 3 kamera takılı olmalı, yoksa adaptör görüntü göndermiyor.
- Odak motoru dört kamerada birlikte hareket eder (0 = yakın, 4095 = uzak).
- **Cheese gibi normal kamera programları bu kameraları açamaz.** Görüntü yalnız NVIDIA'nın kamera servisi üzerinden alınabiliyor.

## Jetson'da dikkat edilecekler

- **Ubuntu'nun "Software Updater" penceresine güvenme.** Kamera sürücüsü NVIDIA çekirdeğinin yerine kuruldu. NVIDIA paketleri güncellemeye karşı kilitlendi ama yine de büyük güncellemeleri birlikte yapalım.
- **Sistem dili İngilizce bırakılmalı.** Türkçe dil ayarı ("İ/ı" sorunu yüzünden) kamera sürücüsünün kurulumunu bozmuştu. Klavye Türkçe Q, saat İstanbul.
- **Chromium:** Menüdeki kısayoldan açılmalı (özel ayarlarla açılıyor). Başka yoldan açılırsa 3B sahne "WebGL kullanılamıyor" der.
- **Kullanıcı:** `depogoz_fc`. Şifreyi ayrıca söylerim, buraya yazmıyorum.
- **Yeni sürümü çektikten sonra** servis dosyasını yeniden kopyalayın: sunucunun seri portlara ve kola erişmesi için gruplar eklendi ([robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §1).

## Donanım kararları (özet)

**Direk:** Teleskopik, 4 kademeli kare alüminyum boru (60 / 45 / 30 / 15 mm, ~90 cm boylar). Kapalıyken ~1 m, açıkken ~2,9 m. Halat-makara düzeniyle bütün kademeler birlikte açılıyor ve kameralar arası mesafe hep eşit kalıyor. Plastik parçalar (yakalar, kayar pabuçlar, makaralar, taban) Bambu A1'de PLA ile basılıyor. Ayrıntı: [mekanik/direk_3m/README.md](../mekanik/direk_3m/README.md). **15 Kasım itibarıyla direk sabit kullanılıyor;** teleskopik sürüm sonraya kaldı.

**Motor (direk):** 5840-31ZY enkoderli sonsuz vidalı motor, 12 V, 40 RPM. Kendini kilitliyor, yani elektrik gidince direk düşmüyor. **Sürücü:** BTS7960. **İp:** 1,2 mm Dyneema (esnemeyen ip). Tam liste: [donanim/ALISVERIS_LISTESI.md](donanim/ALISVERIS_LISTESI.md)

**Kamera görüşü:** Yaptığımız simülasyona göre rafa en iyi mesafe **0,8–1,1 m**, 30 mm'lik QR etiketlerle. Alt raflar için alt kamera ~25° aşağı, üst kamera ~15° yukarı eğilmeli. Robot hareket ederken okuyabilmesi için kısa pozlama ve LED aydınlatma gerekiyor.

## 8 Ekim – 16 Kasım arası

| Tarih | Ne oldu |
|---|---|
| 12 Ekim | Jetson sistemi SD karttan NVMe'ye taşındı; SD kart yedek açılış seçeneği (K-003) |
| 13 Ekim | Direk alüminyum kalıyor, plastik profil elendi. Sallanmaya karşı: eklem boşluğu, 300 mm bindirme, hafif tepe, çapraz destek |
| 13 Ekim | Kameralar algılanmamaya başladı (imx519 probe -121) |
| 16–17 Ekim | Üst kameralar için 3 Pi Zero denendi, elendi: tek çekirdek, Wi-Fi yok, SD kart sorunları |
| 29 Ekim | Dayanıklı QR okuma, test sayfası, güç butonu servisi, çalışma rehberi (Emre). Adaptör I2C'de görünmüyor |
| 2–5 Kasım | Ara Rapor 1 yazıldı: ROS 2 Humble + Nav2 (K-008), zxing-cpp + WeChat (K-007), 10 iş paketi ve Gantt |
| 5 Kasım | Öneri: 4 × Raspberry Pi 3 + Orin, TP-Link router ile Ethernet. Router'ın WAN portunu ölçen test aracı yazıldı |
| 15 Kasım | Donanım Pi 3 düzeninde bağlandı; şasiye LiDAR, RealSense, Arduino ve PS4 kolu eklendi (K-009 kabul) |
| 15–16 Kasım | Yazılım yeniden kuruldu: giriş ve roller (K-012), arayüzden ayarlar, robot denetim katmanı ve simülasyon (K-013), sürüş kartı firmware'i (K-014), Pi kamera ajanı (K-011), adres etiketiyle göz eşleme (K-015). Simülasyonda test edildi; donanımda denenmedi |

## Ara rapordaki iş bölümü ve takvim

| Paket | Konu | Sorumlu | Tarih |
|---|---|---|---|
| WP2 | Jetson ve kameralar | Ömerhan | 5 Eki – 15 Kas |
| WP3 | Dikey kamera direği | Emre | 12 Eki – 22 Kas |
| WP4 | Klasik okuma hattı (B0/B1) | Ortak | 26 Eki – 22 Kas |
| WP5 | Taban, LiDAR SLAM, navigasyon | Ortak | 2 Kas – 13 Ara |
| WP6 | Veri toplama ve etiketleme | Ortak | 16 Kas – 6 Ara |
| WP7 | Dedektör ve OCR (A1/A2) | Ömerhan | 30 Kas – 27 Ara |
| WP8 | Veritabanı, tekilleştirme, arayüz | Emre | 16 Kas – 20 Ara |
| WP9 | Bütünleştirme ve laboratuvar testleri | Ortak | 14 Ara – 10 Oca |

## Belgeler arası tutarsızlıklar (S-007)

Birlikte netleştirilip Ara Rapor 2'de düzeltilecek:
- **Rafa mesafe:** rapor 0,5 m, Emre'nin simülasyonu 0,8–1,1 m. Yazılımda koridor taramasının varsayılan mesafesi 0,90 m (**Ayarlar → Tarama**).
- **Kamera yüksekliği:** rapor ~2,2 m, prototip direk ~2,9 m; direk şu an sabit.
- **Kontrolcü:** taban Arduino Uno olarak karara bağlandı (K-014); direk kontrolcüsü açık (K-010).
- **Yazılım:** rapor ROS 2 + Nav2 diyor; yazılan robot katmanı FastAPI sunucusunun içinde ve ROS'suz. İlişkileri **K-013**'te açık karar; Ara Rapor 2'den önce verilmeli.

## Sıradaki işler

1. **Yeni yazılımı Jetson'a çekip donanımı sırayla devreye almak:** [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md). İlk iş sürüş kartına firmware'i yüklemek ve tekerler havadayken yönleri ve bekçiyi denemek.
2. **Bir Pi 3'te kamerayı görmek** (`rpicam-hello --list-cameras`, S-006), sonra dört Pi'ye ajanı kurmak: [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md). Router'ın beşinci portu için `araclar/ag_testi`.
3. LiDAR'ın ve motor sürücülerinin modelini belirleyip [donanim/DONANIM_ENVANTERI.md](donanim/DONANIM_ENVANTERI.md)'ye yazmak.
4. **K-013'e karar vermek:** yazılan robot katmanı ile ROS 2 + Nav2'nin ilişkisi.
5. QR'larla gerçek okuma testi (0,5 / 1 / 1,5 m, farklı ışıkta) ve raf adres etiketlerini basıp ilk koridor taraması.
6. Enkoderleri takmak (konum tahmini için); acil stop rölesinin yardımcı kontağını Arduino'ya bağlamak.
7. Teleskopik direk: alüminyum boru, motor, ip ve sürücü siparişi; montaj.
8. Veri toplama ve YOLO dedektör (WP6–WP7).

## Kod ve belgeler

Bütün proje tek git deposunda (Jetson'da `~/bitirme`):
- `backend/`: sunucu (Python, FastAPI): kimlik, envanter, kod okuma, mutabakat, robot denetimi, simülasyon
- `web/`: arayüz (React + three.js)
- `pi/`: Raspberry Pi kamera ajanı ve kurulum betiği
- `firmware/`: Arduino Uno sürüş kartı firmware'i
- `jetson/`: Jetson kurulum betikleri ve servis dosyaları
- `araclar/`: ağ testi, proje günlüğü için commit listesi üreticisi
- `mekanik/`: direk tasarımları (OpenSCAD) ve basılacak dosyalar
- `docs/`: kararlar, durum, rehberler, proje günlüğü
