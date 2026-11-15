# Teknik karar kaydı

Projede verilen her önemli teknik kararı burada tutuyoruz: ne seçildi, neden, hangi alternatifler elendi. Tez yazımında "neden böyle yaptınız" sorusunun cevabı bu dosyadan çıkar.

Yeni kararı en üste ekleyin. Durum: `açık` (henüz verilmedi), `kabul`, `değişti → K-xxx`.

| No | Tarih | Konu | Durum |
|---|---|---|---|
| K-010 | 2026-11-15 | Direk ve taban kontrolcüsü | açık |
| K-009 | 2026-11-05 | Hareket eden kameraların Jetson'a bağlanması | açık |
| K-008 | 2026-11-02 | Robot yazılımı: ROS 2 Humble + Nav2 | kabul |
| K-007 | 2026-11-02 | Barkod/QR çözücü | kabul |
| K-006 | 2026-10-07 | Kamera dizisi ve dikey mekanizma | kabul |
| K-005 | 2026-10-03 | Geliştirme ortamı iCloud dışında | kabul |
| K-004 | 2026-10-03 | Yazılım yığını: FastAPI + SQLite + React/three.js | kabul |
| K-003 | 2026-10-12 | Jetson depolama düzeni | kabul |
| K-002 | 2026-10-03 | Jetson JetPack sürümü | kabul |
| K-001 | 2026-10-03 | Depo yapısı ve dokümantasyon düzeni | kabul |

---

## K-010 — Direk ve taban kontrolcüsü

**Durum:** açık

**Sorun:** Ara rapor hareket kontrolcüsü için "Arduino sınıfı kart ve motor sürücüleri" diyor. Çalışma rehberi ise direk kontrolcüsü olarak ESP32'yi yazıyor (motor, enkoder, limit anahtarları, akım koruması, LED). Elde Arduino var.

**Seçenekler:** Tek kart (taban + direk) ya da iki kart (taban Arduino, direk ESP32). İkisi de Jetson'a USB seri ve metin protokolüyle bağlanır (K-008).

**Karar verilince:** Ara Rapor 2 ve `docs/CALISMA_REHBERI.md` §8 buna göre düzeltilecek.

## K-009 — Hareket eden kameraların Jetson'a bağlanması

**Durum:** açık

**Sorun:** CSI kablosu en fazla ~2 m (Türkiye'de bulunan en uzun 200 cm) ve uzayıp kısalan direkte güvenilir değil. Kitteki kablolar 30 cm.

**Denenen ve elenen:** 3 Pi Zero + USB gadget (16–17 Ekim). Kartlar tek çekirdekli, Wi-Fi'sız ve yavaş; SD kart yazımında sürekli sorun çıktı.

**Adaylar:**
- **4 × Raspberry Pi 3 + Ethernet (5 Kasım önerisi):** Her kamera bir Pi 3'e CSI ile bağlanır, Pi'ler ve Orin TP-Link router'a Ethernet ile takılır. Router'da 4 LAN + 1 WAN var. Beşinci cihazın WAN portunda çalışıp çalışmadığı modele bağlı; `araclar/ag_testi/` bunu ölçer. Risk: B0388 kitinin kameraları HAT olmadan Pi'ye bağlanamayabilir (Arducam); tek satılan IMX519 gerekebilir. WAN çalışmazsa 5 portlu gigabit switch.
- **Üst kameralar USB:** Alt kameralar CamArray'de kalır, üsttekiler USB kamera (Logitech C920 yeter, Brio 4K rahat). Aktif USB uzatma ve elle pozlama/odak gerekir.
- **Direği kısaltmak:** 2,2–2,5 m ve dört kamera 1–2 m CSI kablosuyla CamArray'de.

**Sonraki adım:** Bir Pi 3'te tek kamerayla `rpicam-hello --list-cameras`; çalışırsa ağ testi.

## K-008 — Robot yazılımı: ROS 2 Humble + Nav2

**Durum:** kabul (Ara Rapor 1, 2 Kasım 2026)

**Karar:** Ubuntu 22.04 / JetPack 6.2 üzerinde ROS 2 Humble. Harita SLAM Toolbox ile, konum AMCL ile, hareket Nav2 ile. Hareket kontrolcüsü USB seri ve basit metin protokolüyle; arayüz Wi-Fi üzerinden tarayıcıda. Wi-Fi koparsa robot göreve devam eder, sonuçlar veritabanında kalır.

**Gerekçe:** Humble, Ubuntu 22.04'te doğrudan çalışan uzun destekli sürüm; ROS 1'in desteği bitti. Kamera sürücüsü JetPack 7'de olmadığı için 22.04'te kalınıyor (K-002).

**Elenen:** ROS 1 Noetic (desteği bitti), Cartographer ve GMapping (ROS 2 için daha az bakım).

**Açık nokta:** Mevcut FastAPI sunucusu (K-004) ile ROS 2 düğümlerinin nasıl konuşacağı henüz yazılmadı.

## K-007 — Barkod/QR çözücü

**Durum:** kabul (gerçek kamerayla doğrulanacak)

**Karar:** zxing-cpp ana çözücü; okuyamadığı karelerde OpenCV WeChat (CNN modelli) yedek. Sonra YOLO ile etiket bölgesi bulma (A1) ve OCR yedeği (A2) eklenecek; hepsi aynı test kümesinde B0/B1 ile karşılaştırılır.

**Gerekçe:** 1080p sentetik testte zxing-cpp 7–9 ms/kare ile en hızlı ve en dayanıklıydı, 0,8 m / 2,7 piksel/modülde tüm kodları okudu. WeChat yedeği en bulanık koşulda okumayı %0'dan %40'a çıkardı.

**Elenen:** Google ML Kit (yalnız Android/iOS), OpenCV QRCodeDetector (~8 kat yavaş), Dynamsoft (lisans ücreti).

## K-006 — Kamera dizisi ve dikey mekanizma

**Durum:** kabul (7 Ekim 2026)

**Karar:** Dört kamera rafa bakan tek yüzde. Kameraları 4 kademeli teleskopik alüminyum direk taşır (60 / 45 / 30 / 15 mm kare boru). Halat-makara düzeniyle tek motor bütün kademeleri birlikte açar; kameralar arası mesafe hep eşit kalır. Kapalıyken ~1 m, açıkken ~2,9 m. Motor 5840-31ZY enkoderli sonsuz vidalı (kendini kilitler), sürücü BTS7960, ip 1,2 mm Dyneema. Plastik parçalar Bambu A1'de basılıyor.

**Elenen:** 2+2 kamera düzeni ve tek kızaklı lift; makas (lazy-tongs) mekanizması (3 Ekim'de konuşuldu, depoya hiç girmedi); direkte plastik profil (alüminyumdan ~20 kat esnek).

**Ayrıntı:** `docs/TELESKOPIK_DIREK.md`, `mekanik/direk_3m/README.md`, `docs/donanim/ALISVERIS_LISTESI.md`.

## K-005 — Geliştirme ortamı iCloud dışında

**Durum:** kabul

**Sorun:** Proje iCloud ile senkronize edilen Masaüstünde duruyor ve diskte yer az. macOS dosyaları buluta boşaltıyor, Python ve Node bu dosyaları okurken takılıyor; sunucu açılmıyor.

**Karar:** `backend/.venv` ve `web/node_modules`, iCloud'un senkronize etmediği `.nosync` klasörlerinde tutuluyor (sembolik bağ ile). Kalıcı çözüm, projeyi iCloud dışındaki bir klasöre taşımak. Bu karar ekip arkadaşıyla birlikte verilecek.

## K-004 — Yazılım yığını

**Durum:** kabul

**Karar ve gerekçe:**
- **Arka uç:** Python + FastAPI. Kamera, AI ve kod okuma tarafıyla aynı dil; Jetson'da (Python 3.10) doğrudan çalışıyor. Canlı akış WebSocket ile.
- **Veritabanı:** SQLite (WAL kipi). Ayrı bir veritabanı sunucusu gerektirmiyor, tek dosya, Jetson'da hafif. Veri modeli SQLAlchemy ile yazıldı; gerekirse PostgreSQL'e geçiş bağlantı adresini değiştirmek kadar kolay.
- **Kod çözücü:** zxing-cpp. QR ve 1D/2D barkodları tek kütüphanede, C++ hızında çözüyor; aarch64 (Jetson) için hazır paketi var.
- **Arayüz:** React + TypeScript + three.js (react-three-fiber). 3B çizim kullanıcının tarayıcısında yapılır, Jetson'un GPU'su AI'a kalır. Yazı tipleri pakete gömülü; internetsiz depo ağında çalışır.

**Elenen:** Sunucu tarafında şablonlu HTML (3B dijital ikiz için yetersiz), ayrı bir PostgreSQL sunucusu (bu ölçek için gereksiz bakım yükü).

## K-003 — Jetson depolama düzeni

**Durum:** kabul (12 Ekim 2026): **işletim sistemi NVMe'de.** Sistem SD karttan 500 GB KIOXIA NVMe'ye klonlandı ve NVMe'den açılıyor. SD karta dokunulmadı; extlinux'ta `sdkart` adlı yedek açılış girişi var.

Karar öncesi seçenekler:

**Seçenekler:**
- İşletim sistemi microSD'de, NVMe `/data` olarak veri diski (JetPack 6 yolunda Mac'ten kurulabilir).
- İşletim sistemi doğrudan NVMe'de (JetPack 7 ISO kurulumcusuyla veya Ubuntu bilgisayar + SDK Manager ile).
- Yalnız microSD (en basit; veri seti büyüyünce yavaş ve yıpranmaya açık).

**Öneri:** Elde NVMe varsa ilk seçenek. Ayrıntı: `docs/jetson/KURULUM.md` §3A ve §7.

## K-002 — Jetson JetPack sürümü

**Durum:** kabul — **JetPack 6.2.1** (Jetson Linux r36.4.4, Ubuntu 22.04), microSD kart imajıyla kurulum.

**Seçenekler:** JetPack 6.2.1 (r36.4.4, Ubuntu 22.04) veya JetPack 7.2.1 (r39.2.1, Ubuntu 24.04).

**Gerekçe:** Projenin ihtiyaçları (CSI kamera, OpenCV, barkod çözücü, YOLO + TensorRT) 6.2.1'de karşılanıyor; 7.2.1'in yenilikleri bu projede belirleyici değil. Kurulum USB bellek gerektirmiyor. Dört kamera bağlantısı en büyük risk. Üçüncü taraf kamera sürücüleri genelde belirli Jetson Linux sürümlerine bağlı ve 6.x en geniş desteğe sahip. Kamera üreticisi r39 desteğini belirtirse 7.2.1'e geçilebilir. Ayrıntı: `docs/jetson/KURULUM.md` §1.

## K-001 — Depo yapısı ve dokümantasyon düzeni

**Durum:** kabul

**Karar:**
- Tüm belgeler `docs/` altında. Brifing, yol haritası ve mekanizma taslağı Markdown olarak tutuluyor; `docs/index.html` tıklanabilir yol haritası.
- Jetson'a özgü betikler `jetson/scripts/`, Jetson'dan alınan raporlar `jetson/kayitlar/` altında.
- Büyük dosyalar (veri seti, ham görüntü/video, model ağırlıkları, imajlar) git'e girmiyor. Nerede tutuldukları belgelenecek.
- Satır sonları LF (`.gitattributes`). Jetson, macOS ve Windows arasında betikler bozulmuyor.
