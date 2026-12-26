# DepoGöz: durum, olabilecek sorunlar ve yapılacaklar

> Son güncelleme: 6 Aralık 2026 (16 Kasım sürümü robotun gerçek durumuna göre baştan yazıldı). Bu belge beş soruyu tek yerde yanıtlar: **ne durumdayız, ne yaptık, robot ne kadar otonom, neler ters gidebilir, neler yapılacak** (araç gerektirenler ve araç olmadan kod tarafında yapılabilecekler ayrı).
> İşi devralan için giriş noktası [DEVIR_NOTU.md](DEVIR_NOTU.md); kısa özet [GUNCEL_DURUM.md](GUNCEL_DURUM.md); sahada adım adım deneme [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md).

İşaretler: ✅ robotta çalıştı · 🧪 yalnız testlerde / simülasyonda doğrulandı · 🟡 kısmen · ⬜ yapılmadı.

## 1. Ne durumdayız

**Tek cümleyle:** Robot gerçek laboratuvarda elle sürülüyor, LiDAR ile haritasını çıkarıyor, haritada kendi yerini bulup hedefe gidiyor ve **30 Kasım'da ilk tam turu yaptı** (rafa gitti, göze 2,4–6 cm ile vardı, kodu okudu). Önündeki engeller artık yazılımdan çok donanımda: motor rölesinin düşmesi (S-012), yavaş okuma, tek bağlı kamera.

| Konu | Durum |
|---|---|
| Arayüz (giriş, roller, ayarlar, dijital ikiz, kabin, haritalama, taramalar, envanter) | ✅ Robotta kullanılıyor |
| Elle sürüş (klavye, ekran, kabin, PS4 kolu) | ✅ Robotta (19–22 Kasım'dan beri) |
| Güvenlik (bekçi, ölü adam, engel koruması, acil duruş) | ✅ Robotta kullanılıyor · ⬜ acil stop rölesi yazılımdan görülmüyor (S-011) |
| Haritalama (yalnız LiDAR, enkodersiz) | ✅ Robotta (25 Kasım'dan beri, laboratuvar ~9 × 12 m) |
| Haritada konum bulma ve izleme | ✅ Robotta · 🟡 uzun düz koridorda kayabiliyor; "arada kötüleşiyor" gözlemi ölçülmedi |
| Otonom hedefe gidiş, başlangıca dönüş | ✅ Robotta (2–3 cm fark, göz ölçüsü) · 🟡 dönüşte röle düşüyor (S-012) |
| Koridor taraması (bir raf boyunca) | ✅ Robotta bir kez (22 Kasım, 19,8 m, 33 çekim) |
| **Tam tur (bütün raflar)** | ✅ **Robotta ilk kez 30 Kasım'da** · 🟡 başlangıca dönüş röle yüzünden yarım kaldı |
| Kamera | 🟡 Tek kamera bağlı (kit IMX519 + CamArray HAT + Pi 4, Kamera 1). Kamera 2–4 yok |
| Kod okuma | ✅ Telefon ekranındaki QR %100 · ⬜ basılı KL- Code 128 etiketle ölçülmedi · 🟡 göz başına 24–30 sn |
| Envanter, mutabakat, PDF / CSV rapor | 🧪 Testlerde ve simülasyonda; robottan gelen tek kodla çalıştı |
| 4–6 Aralık işleri (motor gücü kesilince duraklama, süre ölçümü, canlı okuma, tur bitişi, PDF rapor, doctor, KL biçimi) | 🧪 Testlerde · ⬜ **Jetson'a gönderilmedi** |
| Enkoder | ⏸ Yazılım ve Pico hazır, danışman ilk aşamada istemedi (K-016) |
| ROS 2 + Nav2 | ⏸ Köprü depoda, WSL'de sanal robotla denendi; robotta kullanılmıyor (K-013 fiilî durum) |
| Testler | ✅ 357 test; GitHub Actions her push'ta |

## 2. Ne yaptık

| Alan | Yapılan |
|---|---|
| Kimlik ve yetki | Giriş, ilk kurulum, izleyici / operatör / yönetici, API anahtarları, giriş kilidi, denetim kaydı (K-012) |
| Ayarlar | Depo düzeni, robot ve gövde, engel koruması, LiDAR, derinlik kamerası, kameralar (odak / pozlama / kazanç), tarama, oyun kolu tuş ataması: hepsi arayüzden |
| Robot denetimi | 20 Hz döngü, skid-steer, hız/ivme sınırları, üç katmanlı bekçi, hıza bağlı durma mesafesi (K-021), LiDAR + RealSense engel koruması, dönüşte süpürülen alan denetimi, motor gücü kesilince duraklama |
| Haritalama ve gezinme | Tarama eşleştirmeyle harita (`robot/slam.py`), kayıtlı haritada konum (dal-ve-sınır, K-019), A* gezgin, hassas yaklaşma, raflar haritaya iki köşeyle (K-018), harita değişiklik katmanı (K-023) |
| Görevler | Elle tarama, koridor taraması (hedefli), tam tur (akarak, K-020), başlangıca dönüş; her görevde deney ölçümleri |
| Kameralar | Pi ajanı (HAT kanalı, odak, süre başlıkları), kurulum betiği, ağda bulma, Jetson kapanınca Pi'leri kapatma |
| Kod okuma ve envanter | zxing-cpp, okunacak tür ayarı (K-022), koli kodu biçimi (K-025), göz eşleme (K-015, K-024), mutabakat, inceleme kuyruğu, stok içe/dışa aktarma (WMS CSV), PDF tarama raporu |
| Firmware | Arduino Uno + VNH5019 (20 kHz PWM), akım ölçümü, bekçi; Pico enkoder sayacı |
| Araçlar | `depogoz doctor`, ağ testi, GitHub Actions |
| Belgeler | Kararlar K-001–K-026, devir notu, devreye alma, proje günlüğü |

Ayrıntı ve dosya yolları: [DEVIR_NOTU.md](DEVIR_NOTU.md). Mimari: [YAZILIM.md](YAZILIM.md).

## 3. Robot ne kadar otonom?

Kısa yanıt: **Robot laboratuvarda bütün rafları kendi dolaşıp okuyabiliyor (tam tur), ama bu bir kez başarıldı ve dönüşte donanım sorunu var.** Operatör haritayı bir kez elle sürerek çıkarır ve rafları haritaya yerleştirir; sonrasında tur tek tuşla başlar.

| Kip | Robot ne yapar | Operatör ne yapar | Gerçek robotta |
|---|---|---|---|
| **Elle sürüş** | Komutu uygular; engele yaklaşınca yavaşlar ve durur | Kabin, klavye ya da PS4 koluyla sürer | ✅ |
| **Haritalama** | Sürülürken LiDAR'dan harita çıkarır | Robotu odada dolaştırır, kaydeder | ✅ |
| **Hedefe gidiş** | Haritada dokunulan yere yol bulup gider, engel çıkarsa dolanır ya da bekler | Hedefe dokunur | ✅ |
| **Koridor taraması** | Rafa LiDAR ile sabit uzaklıkta ilerler, kod görünce durup çeker | Robotu rafın başına koyar | ✅ (bir kez) |
| **Tam tur** | Rafların önünden akarak geçer, her gözde çeker, başlangıca döner | Yalnız başlatır | ✅ (bir kez, 30 Kasım) |

**Konum nasıl biliniyor?** Enkoder ve IMU yok. Robot LiDAR taramasını kayıtlı haritayla eşleştirerek yerini buluyor; sürüş komutunun ileri hızı da tahmine katılıyor (uzun koridorda LiDAR ilerlemeyi ayırt edemediği için). Konum 8 sn güvenilmez kalırsa otonom gidiş durur.

**Sınırlar:**
- Harita ve raf yerleşimi laboratuvar değiştikçe eskir; harita değişiklik katmanı (K-023) bunu öğrenir ama robotta denenmedi.
- Uzun, özelliksiz koridorda konum kayabilir; enkoder takılırsa (K-016) bu çok iyileşir.
- Arka taraf kör; geri yalnız LiDAR arkayı görüyorsa ve yavaş.
- Tur bitişinde başlangıca dönülemezse görev uyarıyla biter, robot elle geri götürülür.

## 4. Olabilecek sorunlar

Olasılık ve etki kaba öngörüdür (D düşük, O orta, Y yüksek). "Gerçekleşti" yazanlar risk değil, yaşanmış durumdur.

### 4.1 Donanım

| # | Sorun | Durum / olasılık | Ne yapılır |
|---|---|---|---|
| 1 | **Motor akım darbesi röleyi düşürüyor, USB aygıtları kopuyor (S-012)** | **Gerçekleşti (30 Kasım), en önemli açık sorun** | Röle ve USB hub'ı motor hattından ayrı, kararlı hattan beslemek ya da 1000–2200 µF kondansatör; topraklama; dönüş başında gerilim ölçümü. Geçici: "Yerinde dönüşte en az güç" 0,35, "Dönüş ivmesi" 1,0. Yazılım duraklatıyor (Jetson'a gönderilince) |
| 2 | Kit kameraları HAT'siz çalışmıyor (S-006) | Kesinleşti | Pi 4 + CamArray HAT ile çalışıyor. Dört kamera için düzen seçilmeli (§5.3) |
| 3 | Pi'nin beslemesi sınırda (5 V regülatör 4,8 V'a ayarlı) | O / O | Pi girişinde yük altında 5,1 V olacak şekilde ayarlamak; `depogoz doctor` düşük voltaj uyarısını gösterir |
| 4 | Pi SD kartı ani güç kesilmesinde bozuluyor | Gerçekleşti (bir kez) | Pi'yi `poweroff` ya da Jetson güç tuşuyla kapatmak; çalışan kartın imajını yedeklemek |
| 5 | Motor hattında 12 V regülatör: hız düşük (~0,3 m/s) | Kesin / D | Motor etiketi ve regülatörün beslediği hatlar öğrenilmeden yükseltilmemeli |
| 6 | Batarya gerilimi ölçülemiyor | Kesin / O | Gerilim bölücü + Pico ADC (yapılmadı); şimdilik multimetre |
| 7 | Router portları | Çözüldü | Router'a OpenWrt kuruldu, WAN portu da LAN'da: 5 port aynı ağ (20 Kasım) |
| 8 | Jetson'da eski yazılım kalır | **Kesin şu an** | §5.1 adım 2 |

### 4.2 Sürüş ve güvenlik

| # | Sorun | Durum / olasılık | Ne yapılır |
|---|---|---|---|
| 9 | Acil stop rölesi yazılımdan görülmüyor (S-011) | Kesin / O | Yardımcı kontağı Arduino'ya bağlamak (`ESTOP_PIN`; yazılım hazır) |
| 10 | Alçak nesneler LiDAR düzleminin (57 cm) altında | Gerçekleşti (30 Kasım, dönüşte çarpma) | Dönüş artık daha önce görülen engelleri ve RealSense'in alçak engellerini (60 sn) sayıyor. RealSense kesilirse otonom durur |
| 11 | Arka taraf kör | Kesin / O | Geri hız sınırlı, geri yalnız LiDAR arkayı görüyorsa; kalıcı çözüm arkaya sensör |
| 12 | Skid-steer zor dönüyor, "Dönerken takıldı" yanlış alarmı | Gerçekleşti, düzeltildi | Mutlak açı ölçüsü (2 sn'de 6°), `spin_min_duty`; sarı zemin şeritleri dönüşü zorlaştırıyor olabilir |
| 13 | Wi-Fi gecikmesi (LINK 143 ms görüldü) | O / D | Bekçi durdurur; kol Jetson'a doğrudan bağlı, ağdan etkilenmez |
| 14 | Gövde ölçüleri yanlış girilir | O / O | Gövde boyu **ön koruma dahil** ölçülüp girilmeli; batarya yerleri varsayılan |

### 4.3 Konum ve otonom sürüş

| # | Sorun | Durum / olasılık | Ne yapılır |
|---|---|---|---|
| 15 | Uzun düz koridorda konum kayar (enkoder yok) | Gerçekleşti, iyileştirildi | Komut hızı tahmine katılıyor; kalıcı çözüm enkoder (K-016) |
| 16 | Laboratuvar değişince harita uyumu düşer, konum bulunamaz | Gerçekleşti (%65–67), iyileştirildi | Seçili haritada eşik %60, son konumdan arama; harita değişiklik katmanı (K-023, robotta denenmedi); gerekirse yeniden haritalamak |
| 17 | "Konum arada kötüleşiyor" (operatör gözlemi) | Ölçülmedi | Deney ölçümleriyle (hassas varış hatası) izlemek; araştırma: [ARASTIRMA_PROMPTU_KONUMLAMA_2.md](ARASTIRMA_PROMPTU_KONUMLAMA_2.md) |
| 18 | Haritada olmayan engel yolu kapatır | Gerçekleşti, iyileştirildi | Gezgin dolanır; yol yoksa bakış noktasına gidip bekler ve sebebini söyler |
| 19 | Raflar haritaya yanlış yerleştirilir | O / O | İki köşe ile yerleştirme, ölçek %3'ü aşarsa uyarı; "Haritada raf çiz" |
| 20 | Koridor taraması açık çerçeveli rafta yüzü bulamaz | O / O | Tam tur bunu kullanmaz (haritayla gider); koridor taraması gerçek açık rafta denenmedi |

### 4.4 Okuma ve envanter

| # | Sorun | Durum / olasılık | Ne yapılır |
|---|---|---|---|
| 21 | **Okuma yavaş: göz başına 24–30 sn** | Gerçekleşti | Süre parçaları ölçülüyor (5 Aralık). Robotta ölçüp darboğaza göre: 8 MP / kırpılmış çekim, çözmeyi kod bölgesine sınırlamak, Wi-Fi yerine kablo |
| 22 | Basılı Code 128 etiketle okuma oranı bilinmiyor | O–Y / Y | KL- etiketlerini basıp 0,9 m'de, tam turda ölçmek; test sayfası (`docs/test_sayfasi/depogoz_test_sayfasi.pdf`) |
| 23 | En alt raf (R1, 0–1,48 m) kameranın altında | Kesin | Kamerayı ya da direği alçaltmak; ikinci kamera |
| 24 | Kod komşu göze ya da aynı koli iki kez sayılır (kamera ölçüleri yanlış) | O / O | İzdüşüm (K-026) kamera yüksekliği, görüş açısı ve bakış sapmasına dayanır: robotta ölçülmeli |
| 25 | Kolideki kargo / üretici barkodu koli sanılır | Çözüldü (K-025) | Yalnız `KL-` + rakam koli sayılır, kalanlar "yok sayılan" listesinde |
| 26 | Görünen koli sayısı gerçek robotta yok | Kesin / O | Eksik koli "okunamadı" görünür; koli tespit modeli ya da derinlikten sayım (§5.2) |
| 27 | Robot denemelerindeki "Kutu-1" gibi kodlar artık koli sayılmaz | Kesin | Etiketler `KL-` + rakam basılmalı; gerekirse Ayarlar → Tarama → Koli kodu biçimi geçici boşaltılır |

### 4.5 Sistem ve süreç

| # | Sorun | Durum / olasılık | Ne yapılır |
|---|---|---|---|
| 28 | Simülasyon iyimser (dolu raf gövdesi, düzgün motor) | Kesin / O | Her yeniliği robotta denemek; "robotta denenmedi" notlarını güncel tutmak |
| 29 | Jetson'da kalıcı günlük yok | Kesin / D | `/var/log/journal` açmak |
| 30 | Bağlantı HTTP | D / O | Yalıtılmış ağ; gerekiyorsa HTTPS (DEVREYE_ALMA §9) |
| 31 | Disk kanıt görüntüleriyle dolar | D / O | Ayarlar → Sistem → depolama; `depogoz doctor` |
| 32 | Rapordaki mimari (ROS 2 + Nav2) ile robotta çalışan ROS'suz yol farklı | Kesin / O | K-013 fiilî durumu; final raporunda hangisinin anlatılacağına karar |
| 33 | Yönetici parolası unutulur | D / D | Jetson'da `depogoz reset-password` |

## 5. Neler yapılacak

### 5.1 Araç eldeyken (sırayla)

1. **Röle sorununu çözmek (S-012):** ayrı besleme / kondansatör, sonra yerinde dönüşü 10 kez denemek.
2. **Jetson'ı güncellemek:** güncel `main`'i gönder, arayüzü derleyip kopyala, `sudo systemctl restart depogoz`, sonra `depogoz doctor`. Pi ajanını 1.3.0'a yükselt (`pi/kur.sh`).
3. **Ayarları robota göre düzeltmek:** Kamera 2–4 devre dışı, Kamera 1 odak, RealSense kare hızı 30, tam güçte hız ölçülüp girilmiş mi.
4. **KL- Code 128 etiketlerini basıp** stoğu içe aktarmak; tam turda okuma oranını ve göz başına süreyi ölçmek (Taramalar → Deney ölçümleri, `journalctl -u depogoz | grep "Okuma süreleri"`).
5. **4–6 Aralık işlerini robotta denemek:** canlı okuma, başlangıca dönülemezse uyarıyla bitiş, motor gücü kesilince duraklama ve sürdürme, yok sayılan kodlar (koliye bir kargo barkodu yapıştırarak), PDF rapor.
6. **Harita değişiklik katmanını denemek** (DEVIR_NOTU "30 Kasım (4)" listesi).
7. Acil stop yardımcı kontağını Arduino'ya bağlamak.
8. R1 için kamera yüksekliği; ikinci kamera.
9. Elle sayımla karşılaştırmalı tam tur (final raporu için).

### 5.2 Kod tarafında, araç olmadan yapılabilecekler

Önem sırasıyla. Biten maddeler altta.

| # | İş | Neden | Büyüklük |
|---|---|---|---|
| 1 | **Okumayı hızlandırmak** (robottaki süre ölçümüne göre): kırpılmış / 8 MP çekim, önizlemede görülen kod bölgesinde çözme | Göz başına 24–30 sn | Orta |
| 2 | **İzdüşümü robotta denemek** (K-026): kamera ölçülerini girip aynı KL'li 2–3 koliyle adedi doğrulamak | Yanlış adet | Küçük (yazıldı) |
| 3 | Arayüzde "bu göze git" | Tek gözü yeniden okumak için | Küçük |
| 4 | Direk hız zarfı (direk hareketliyken sürüş hızını sınırlamak) | Teleskopik direk gelince | Küçük–orta |
| 5 | RPP (regulated pure pursuit) yol takibi | Daha düzgün otonom sürüş | Orta |
| 6 | YOLO ile insan algılama (RealSense görüntüsünde) | İnsan yanında yavaşlamak | Orta |
| 7 | Görünen koli sayısı (derinlikten ya da görüntüden) | Eksik koliyi okunamayandan ayırmak | Büyük (veri ister) |
| 8 | YOLO etiket dedektörü (A1) ve OCR yedeği (A2) | Projenin yapay zekâ katkısı (WP6–WP7) | Büyük (veri ister) |
| 9 | Batarya gerilimi göstergesi (Pico ADC) | Batarya bitince Pi SD kartı bozuluyor | Küçük–orta |
| 10 | Bakım: HTTPS kurulum betiği, yedekten geri yükleme, Pi'leri toplu güncelleme, kalıcı günlük | Sahada zaman | Küçük |
| 11 | Konumlama iyileştirmeleri: benzer koridorda aday eleme, AprilTag | Konum kayması | Orta |
| 12 | WeChat QR yedeği (K-007) | Code 128'e geçince önemi azaldı | Orta |
| 13 | Teleskopik direk kontrolcüsü (K-010 kararından sonra) | Direk hareketli olunca | Orta |

**Bitenler (16 Kasım listesinden):** konumlama ve robotta tam tur (sunucu içi, K-018/K-019/K-020) · konum kaybında durma · engelden dolanma (gezgin) · `depogoz doctor` · LiDAR (UTM-30LX) ve sürücü kartı (VNH5019) desteği · ROS 2 köprüsü (robotta kullanılmıyor) · PDF tarama raporu ve WMS CSV biçimleri · GitHub Actions · kolideki diğer barkodları ayıklama (K-025). Enkoder kalibrasyon sihirbazı enkoder takılmadığı için ertelendi.

### 5.3 Ekipçe verilecek kararlar

| Konu | Soru |
|---|---|
| [K-013](KARARLAR.md) | Robotta çalışan ROS'suz yol mu kalıcı, ROS 2 + Nav2 köprüsü mü? Final raporunda nasıl anlatılacak? |
| [K-016](KARARLAR.md) | Enkoder ikinci aşamada takılacak mı? (danışmanla) |
| Kameralar | Dört kamera için düzen: her kamera ayrı Pi 4 + HAT mı, bir HAT'te birden çok kamera (dörtlü kip, ~4 MP) mı? |
| [K-010](KARARLAR.md) | Direk kontrolcüsü: ESP32 mi, ikinci Arduino mu? |
| S-007 | Rapordaki değerler (rafa 0,5 m, kamera ~2,2 m) ile robottakiler (0,9 m, Kamera 1 ~1,86 m) final raporunda eşitlenmeli |

**Verilmiş:** S-002 → K-026 (KL numarası ürünü gösterir, adet izdüşümle sayılır), S-006 (kit kameraları HAT ister).

## 6. Hangi soru nerede yanıtlanıyor

| Soru | Belge |
|---|---|
| Nereden başlayacağım, ne doğrulandı, ne kaldı? | [DEVIR_NOTU.md](DEVIR_NOTU.md) |
| Proje genel olarak nerede, donanım nasıl bağlı? | [GUNCEL_DURUM.md](GUNCEL_DURUM.md) |
| Yazılım nasıl çalışıyor, nasıl çalıştırılır? | [YAZILIM.md](YAZILIM.md) |
| Araç eldeyken sırayla ne yapacağım? | [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) |
| Pi'lere kamerayı nasıl kurarım? | [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md) |
| Arduino'ya firmware'i nasıl yüklerim, pinler ne? | [../firmware/README.md](../firmware/README.md) |
| Enkoder nasıl bağlanır? | [pico/ENKODER.md](pico/ENKODER.md) |
| Jetson'a nasıl bağlanırım, bilinen tuzaklar ne? | [CALISMA_REHBERI.md](CALISMA_REHBERI.md) |
| CSV biçimleri (WMS) | [VERI_BICIMLERI.md](VERI_BICIMLERI.md) |
| Neyi neden seçtik? | [KARARLAR.md](KARARLAR.md) |
| Hangi gün ne oldu, hangi sorunlar açık? | [proje günlüğü](index.html) (`veri.js`) |
