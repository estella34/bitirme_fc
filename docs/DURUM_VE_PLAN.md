# DepoGöz: durum, olabilecek sorunlar ve yapılacaklar

> Son güncelleme: 16 Kasım 2026. Bu belge beş soruyu tek yerde yanıtlar: **ne durumdayız, ne yaptık, robot ne kadar otonom, neler ters gidebilir, neler yapılacak** (araç gerektirenler ve araç olmadan kod tarafında yapılabilecekler ayrı).
> İşi devralan için giriş noktası [DEVIR_NOTU.md](DEVIR_NOTU.md); sahada adım adım deneme [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md).

## 1. Ne durumdayız

**Tek cümleyle:** Yazılımın tamamı yazıldı ve simülasyonda uçtan uca çalışıyor; **gerçek araçta henüz hiçbir şey denenmedi.** Bundan sonraki darboğaz kod değil, donanım denemesidir.

| Konu | Durum |
|---|---|
| Arayüz (giriş, roller, ayarlar, dijital ikiz, taramalar, envanter) | ✅ Yazıldı; tarayıcıda simülasyonla sayfa sayfa denendi |
| Elle sürüş (klavye, ekran kumandası, PS4 kolu) | ✅ Yazıldı, simülasyonda denendi · ⬜ gerçek araçta denenmedi |
| Güvenlik (üç katmanlı bekçi, engel koruması, acil duruş) | ✅ Yazıldı, testleri var · ⬜ gerçek araçta denenmedi |
| Otonom koridor taraması (bir raf boyunca) | ✅ Yazıldı, simülasyonda denendi · ⬜ gerçek rafta denenmedi |
| Otonom tam depo turu (bütün raflar) | 🟡 **Yalnız simülasyonda çalışıyor.** Gerçek robotta kapalı: konumlama yok (bkz. §3) |
| Kameralar (4 × Pi 3 + IMX519) | ✅ Pi ajanı ve Jetson tarafı yazıldı · ⬜ gerçek kamerayla denenmedi |
| Kod okuma, göz eşleme, mutabakat | ✅ Yazıldı · ⬜ gerçek raf görüntüsüyle okuma oranı ölçülmedi |
| Sürüş kartı firmware'i (Arduino Uno) | ✅ Yazıldı, bilgisayarda derlenip test edildi · ⬜ AVR için derlenmedi, karta yüklenmedi |
| Testler | ✅ 163 test geçiyor (Python 3.11 ve Jetson'daki 3.10) |
| Bilinmeyen donanım | ⚠️ LiDAR'ın ve motor sürücü kartlarının modeli belli değil |

## 2. Ne yaptık

| Alan | Yapılan |
|---|---|
| Kimlik ve yetki | Giriş ekranı, ilk kurulum, izleyici / operatör / yönetici rolleri, API anahtarları, giriş kilidi, denetim kaydı |
| Ayarlar | Depo düzeni, robot, engel koruması, LiDAR, derinlik kamerası, kameralar, tarama, oyun kolu: hepsi arayüzden; sunucuyu yeniden başlatmak gerekmiyor |
| Robot denetimi | 20 Hz denetim döngüsü, skid-steer kinematiği, hız ve ivme sınırları, üç katmanlı durdurma, LiDAR + RealSense ile engel koruması, geri gidişte kör hareket sınırı, yazılımsal acil duruş |
| Cihaz sürücüleri | Arduino sürüş kartı (USB seri), Hokuyo (SCIP 2.0), RPLIDAR A serisi, Intel RealSense D435, PS4 kolu; USB portlarını kimliğinden bulma |
| Simülasyon | Sanal depo, sanal robot, sanal LiDAR, derinlik ve kameralar; gerçek donanımla aynı kod yolundan geçer |
| Görevler | Elle tarama, koridor taraması (otonom), tam tur (otonom, yalnız simülasyon) |
| Kameralar | Raspberry Pi'de tek dosyalık kamera ajanı, kurulum betiği, ağda kendiliğinden bulma, odak denetimi |
| Envanter | Kod → raf gözü eşleme (adres etiketi / stok listesi), adres etiketi basma, stok içe aktarma, CSV dışa aktarma, inceleme kuyruğu |
| Firmware | Arduino Uno sürüş kartı: üç sürücü türü, rampa, bekçi, sağlamalı seri protokol |
| Belgeler | Yazılım, devreye alma listesi, Pi kamera düğümü, firmware, kararlar (K-011–K-015), proje günlüğü |

Ayrıntı ve dosya yolları: [DEVIR_NOTU.md](DEVIR_NOTU.md) → "Bu dalda yapılanlar". Mimari: [YAZILIM.md](YAZILIM.md).

## 3. Robot ne kadar otonom?

Kısa yanıt: **Elle de sürülür, otonom da gider; ama gerçek robotta otonomluk şu an bir raf boyuncadır.** Bütün depoyu kendi başına dolaşması yalnız simülasyonda çalışıyor.

| Kip | Robot ne yapar | Operatör ne yapar | Gerçek robotta |
|---|---|---|---|
| **Elle sürüş** | Komutu uygular; engele yaklaşınca yavaşlar ve durur | Klavye, ekran kumandası ya da PS4 koluyla sürer | Var (denenmedi) |
| **Elle tarama** | Kameralar belirli aralıkla ya da "Şimdi çek" ile çekip okur | Robotu sürer ya da yerine koyar | Var (denenmedi) |
| **Koridor taraması** (otonom) | Rafın ön yüzüne LiDAR ile sabit mesafede **kendi ilerler**, adım adım durur, çeker, raf bitince durur; engel çıkarsa bekler | Robotu rafın başına, rafa paralel koyar ve başlatır; raf bitince sonraki rafa sürer | Var (denenmedi) |
| **Tam tur** (tam otonom) | Bütün rafları **kendi dolaşır**, her gözün önünde durur, çeker | Yalnız başlatır | **Yok** (yalnız simülasyon) |

**Tam tur gerçek robotta neden kapalı?** Raflar arasında gezebilmek için robotun depodaki yerini bilmesi gerekir. Şu an bilemiyor:

- Enkoderler takılı değil, IMU yok: robot yerini yalnız "şu kadar güç verdim, şu kadar gitmişimdir" diye tahmin ediyor ve bu tahmin birkaç metrede kayıyor.
- LiDAR'ı bilinen depo düzeniyle eşleştirip konumu düzelten yazılım (konumlama) henüz yok.

Yazılım bu yüzden tam turu bilerek kilitliyor: konumu kaymış bir robotun raflar arasında kendi başına gezmesi güvenli değildir. Koridor taraması bu sorundan etkilenmez, çünkü depodaki konumu değil rafa olan uzaklığı kullanır.

**Tam otonomu gerçek robotta açmak için gerekenler:**

1. **Konumlama yazılımı** (kod işi; araç olmadan yazılıp simülasyonda sınanabilir): LiDAR taramasını depo düzeniyle eşleştirip konumu sürekli düzeltmek. Ayrıntı §5.2, madde 1.
2. **Depo düzeninin doğru girilmesi:** rafların konumu ve ölçüleri arayüze birkaç santimetre doğrulukla girilmeli (konumlama bu çizime güvenir).
3. **Enkoderlerin takılması** (şart değil ama iki LiDAR düzeltmesi arasındaki tahmini çok iyileştirir).
4. **Sahada doğrulama:** önce tek koridorda, sonra iki raf arasında geçişle.

Diğer yol, Ara Rapor 1'de yazıldığı gibi konumlama ve gezinmeyi **ROS 2 + Nav2** ile yapmaktır (K-008). İki yolun ilişkisi açık karardır: [K-013](KARARLAR.md).

## 4. Olabilecek sorunlar

Olasılık ve etki kaba öngörüdür (D düşük, O orta, Y yüksek). "Kesin" yazanlar risk değil, bugünkü durumdur.

### 4.1 İlk gün: donanım uyumu

| # | Sorun | Olasılık / etki | Nasıl anlaşılır | Ne yapılır |
|---|---|---|---|---|
| 1 | Firmware AVR için derlenmez (bugüne kadar yalnız bilgisayarda derlendi) | O / Y | `arduino-cli compile` hata verir | Hata metni kaydedilir; düzeltme küçük bir kod işidir ([firmware/README.md](../firmware/README.md)) |
| 2 | Motor sürücü kartının türü ya da pinleri varsayılanla uyuşmaz | Y / O | Motor dönmez, ters döner ya da tek taraf döner | `config.h`'da tür ve pin tablosu; arayüzde yön kutuları (firmware/README §2) |
| 3 | LiDAR desteklenen iki aileden (Hokuyo SCIP 2.0, RPLIDAR A) değil | O / Y | Cihazlar'da LiDAR çevrimdışı; `lsusb` başka üretici gösterir | Model yazılır, sürücüsü eklenir (kod işi). O zamana kadar elle sürüş çalışır ama engel koruması ve otonom tarama çalışmaz |
| 4 | Kit (B0388) kameraları HAT olmadan Pi'de çalışmaz (S-006) | O–Y / Y | `rpicam-hello --list-cameras` kamera göstermez | Tek satılan IMX519 modülleri; ya da CamArray'i Jetson'da yeniden çalıştırmak (S-004) |
| 5 | Otomatik odak paketleri kurulamaz | O / O | Kameranın yanında "Odak denetimi yok" uyarısı | Arducam'ın güncel yönergesi; geçici olarak sabit odak ([pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md) §3) |
| 6 | Pi 3'ün belleği 16 MP çekime yetmez | Y / O | "Tam çözünürlük alınamadı" uyarısı; uzaktaki QR okunmaz | `cma-320` ayarı; rafa yaklaşmak; daha büyük etiket (KAMERA_DUGUMU §8) |
| 7 | Router'ın beşinci (WAN) portu diğerleriyle aynı ağa girmez | O / D | Bir kamera kendiliğinden bulunmaz | Adresi elle yazmak ya da 5 portlu switch (`araclar/ag_testi`) |
| 8 | Motorların akım darbeleri Arduino'yu, Pi'leri ya da Jetson'ı sıfırlar | O / Y | Görev "Sürüş kartı bağlantısı koptu" diye duraklar; kameralar kaybolup gelir | Elektroniği ayrı regülatörden beslemek, ortak GND, kondansatör |
| 9 | Batarya gerilimi (6S: dolu 25,2 V) sürücünün sınırına yakın ya da üstünde | ? / Y (kalıcı hasar) | — | Güç vermeden önce sürücünün veri sayfasına bakmak (firmware/README §1) |
| 10 | RealSense görünmez (USB 2 girişi, udev kuralı) | O / D | Cihazlar'da çevrimdışı | USB-A girişi, udev kuralı (DEVREYE_ALMA §7). Engel koruması LiDAR ile sürer |
| 11 | PS4 kolunun tuşları yanlış eşlenir | O / D | Cihazlar → Kol testi | Tuş düzeni ayarı; USB ile bağlamak; gerekirse tarayıcıdan sürmek |
| 12 | Jetson'da eski servis dosyası kalır | Y / O | Sürüş kartı, LiDAR ve kol "bağlı değil" | Servis dosyasını yeniden kopyalamak (DEVREYE_ALMA §1) |

### 4.2 Sürüş ve güvenlik

| # | Sorun | Olasılık / etki | Nasıl anlaşılır | Ne yapılır |
|---|---|---|---|---|
| 13 | Acil stop rölesi yazılımdan görülmüyor (S-011) | Kesin / O | Röleye basılınca ekran robotu sürüyor sanır, görev durmaz, konum kayar | Rölenin yardımcı kontağını Arduino'ya bağlamak (`ESTOP_PIN`; yazılım tarafı hazır) |
| 14 | Arka taraf kör: sensörler önde | Kesin / O | Geri giderken engel görülmez | Geri hız sınırlı (0,15 m/s) ve uyarı var; operatör arkaya bakar. Kalıcı çözüm arkaya sensör |
| 15 | LiDAR tek bir yatay dilimi görür: alçak, yüksek, cam, parlak ya da mat siyah engeller | O / Y | Robot engeli görmeden yaklaşır | RealSense'i devrede tutmak; düşük hız; otonom taramada robotun yanında yürümek |
| 16 | Skid-steer yüksek sürtünmeli zeminde zor döner; direk sallanır | O / O | Dönüşte motor zorlanır, araç titrer | Dönüş hızını ve ivmeyi düşürmek; dönüş verimini ölçmek (DEVREYE_ALMA §8) |
| 17 | Wi-Fi gecikmesi ya da kopması | O / D | Arayüzden sürerken dur-kalk | Bekçi robotu durdurur (güvenli). Kolu doğrudan Jetson'a bağlamak ağdan bağımsız sürüş sağlar |
| 18 | Engel korumasının ölçüleri gerçek araçla uyuşmaz | O / O | Dar yerde gereksiz durur ya da köşeyi sıyırır | Robotun genişlik, boy ve LiDAR montaj değerlerini ölçüp girmek |

### 4.3 Konum ve otonom sürüş

| # | Sorun | Olasılık / etki | Nasıl anlaşılır | Ne yapılır |
|---|---|---|---|---|
| 19 | Enkoder yok: konum tahmini kayar (S-010) | Kesin / O–Y | Dijital ikizde robot gerçek yerinde değil; harita bulanır | "Konumu ayarla"; haritaya eklemeyi kapatmak; enkoder takmak; konumlama yazmak (§5.2-1) |
| 20 | Tam otonom tur gerçek robotta yok | Kesin / Y | Görev başlatılınca "güvenilir konumlama ister" hatası | Konumlama (§5.2-1) ya da ROS 2 + Nav2 (K-013) |
| 21 | Koridor taraması açık çerçeveli gerçek rafta rafın yüzünü bulamaz (simülasyonda raf dolu gövdedir) | O–Y / Y | "Raf görünmüyor" hatası ya da robot yalpalar | LiDAR hizasında koli ya da palet varsa sorun azalır. Algoritmayı raf dikmelerine göre sağlamlaştırmak kod işidir (§5.2-3); sahadan bir LiDAR kaydı gerekir |
| 22 | Engel yolu kapatınca görev dolanmaz | Kesin / O | Robot bekler, sonra görev "Yol kapalı" diye biter | Engeli kaldırıp yeniden başlatmak. Dolanma kod işidir (§5.2-4) |
| 23 | Depo düzeni arayüze yanlış ölçüyle girilir | O / O | Dijital ikiz gerçeği tutmaz; ileride konumlama şaşar | Rafları şerit metreyle ölçüp girmek; bir köşeyi başlangıç noktası seçmek |

### 4.4 Okuma ve envanter

| # | Sorun | Olasılık / etki | Nasıl anlaşılır | Ne yapılır |
|---|---|---|---|---|
| 24 | Gerçek kamerada okuma oranı düşük çıkar (mesafe, odak, hareket bulanıklığı, ışık); bugüne kadar ölçülmedi | O–Y / Y | "Okunamadı" gözler çoğalır | Odak, tam çözünürlük, 0,8–1,1 m mesafe, LED aydınlatma, durduktan sonra bekleme, daha büyük etiket. Kod tarafı: WeChat yedeği (§5.2-6), YOLO dedektör |
| 25 | Adres etiketleri basılıp yapıştırılmaz | O / O | Okumalar "konumsuz" kalır ya da stok listesine göre işlenir | Etiketleri basmak (Ayarlar → Depo düzeni). Stok listesi yöntemi yanlış göze konmuş koliyi yakalayamaz |
| 26 | Bir karede komşu gözler de görünür; koli–etiket eşlemesi gerçek rafta doğrulanmadı | O / O | Koli yan göze yazılır | İnceleme kuyruğu yakalar; eşleme kuralı gerçek görüntüyle ayarlanır (kod işi) |
| 27 | Görünen koli sayısı gerçek robotta yok | Kesin / O | Eksik koli de "okunamadı" görünür; "kayıp" denemez | Koli tespit modeli ya da derinlikten sayım (§5.2-7) |
| 28 | Aynı koli iki farklı gözde okunur | D–O / O | İki gözde de aynı kod; biri "çelişki" olur | İnceleme kuyruğu. Tekilleştirme kuralı kod işidir (§5.2-8) |

### 4.5 Sistem ve süreç

| # | Sorun | Olasılık / etki | Nasıl anlaşılır | Ne yapılır |
|---|---|---|---|---|
| 29 | Simülasyon iyimserdir: raflar dolu gövde, kamera tek göz görür, motor düzgün | Kesin / O | Sahada simülasyonda görülmeyen davranışlar | Her adımı sahada denemek; farkları belgelere ve simülasyona işlemek |
| 30 | Bağlantı HTTP: parola yerel ağda şifresiz gider | D / O | — | Yalıtılmış ağda çalışmak; gerekiyorsa HTTPS (DEVREYE_ALMA §9) |
| 31 | Pi'lerin SD kartı ani güç kesilmesinde bozulur | O / O | Pi açılmaz, kamera kaybolur | Çalışan kartın imajını yedeklemek; mümkünse kapatıp güç kesmek |
| 32 | Jetson diski kanıt görüntüleriyle dolar | D / O | Ayarlar → Sistem → depolama | Eski taramaları silmek; yedek almak |
| 33 | Ara rapor ROS 2 + Nav2 diyor, yazılan katman ROS'suz (S-009) | Kesin / O | Rapor ile kod tutmaz | K-013'e karar vermek; Ara Rapor 2'yi buna göre yazmak |
| 34 | Yönetici parolası unutulur | D / D | Giriş yapılamaz | Jetson'da `depogoz reset-password` |

## 5. Neler yapılacak

### 5.1 Araç eldeyken (donanım ve insan gerekir)

Sıralı ve ayrıntılı hâli [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md)'de. Özet:

1. Jetson'ı güncellemek, ilk yöneticiyi oluşturmak.
2. Motor sürücü kartının türünü belirleyip firmware'i Arduino'ya yüklemek.
3. Tekerler havadayken yönleri, en küçük PWM'i ve dört bekçi testini yapmak.
4. Yazılım acil duruşunu ve röleyi denemek.
5. LiDAR'ın modelini belirlemek, bağlamak, yönünü doğrulamak.
6. Engel korumasını karton kutuyla denemek.
7. RealSense'i bağlamak.
8. Hızı ve dönüş verimini ölçüp girmek.
9. PS4 kolunu bağlamak.
10. Bir Pi'de kamerayı görmek (S-006), dört Pi'ye ajanı kurmak, odak ve okuma denemesi.
11. Test deposunun düzenini girmek, adres etiketlerini basıp yapıştırmak, stoğu içe aktarmak.
12. Elle tarama, sonra koridor taraması; sonuçları elle sayımla karşılaştırmak.

Donanım iyileştirmeleri (yazılım tarafı hazır, bağlanınca çalışır): enkoderleri takmak, acil stop rölesinin yardımcı kontağını Arduino'ya bağlamak, batarya gerilim bölücüsü.

### 5.2 Kod tarafında, araç olmadan yapılabilecekler

Bunlar bir yapay zekâ yardımcısıyla, araç elde değilken yazılıp simülasyonda ve testlerle doğrulanabilir. Önem sırasıyla:

| # | İş | Neden | Araçsız nasıl doğrulanır | Büyüklük |
|---|---|---|---|---|
| 1 | **Konumlama: LiDAR'ı depo düzeniyle eşleştirip konumu düzeltmek; ardından tam turu gerçek robotta açmak** | Gerçek robotta tam otonomun tek eksiği (§3) | Simülasyonda konum tahminine bilerek kayma ve gürültü eklenir; tur boyunca kestirilen konum gerçek konumla karşılaştırılır | Büyük |
| 2 | Konum kaybında güvenli davranış: eşleşme kötüleşince görevi duraklatmak, operatörden konum istemek | 1. maddenin güvenlik ağı | Simülasyonda robotu "ışınlayarak" | Orta (1 ile birlikte) |
| 3 | Koridor taramasını açık çerçeveli rafa göre sağlamlaştırmak | Risk 21 | Simülasyona dikmeli, içi boş raf modeli eklenir; sahadan gelen LiDAR kaydı tekrar oynatılır | Orta |
| 4 | Engelden dolanma ve yeniden rota | Risk 22: şu an bekleyip bırakıyor | Simülasyonda yola engel koyarak | Orta–büyük |
| 5 | Enkoder odometrisi için kalibrasyon sihirbazı (arayüzde 2 m ve 360° ölçüm adımları) | DEVREYE_ALMA §8'deki elle hesabı kaldırır | Simülasyonda bilinen hatayla | Orta |
| 6 | OpenCV WeChat QR yedeği (K-007'de kararı var, kodda yok) | Bulanık ve uzak kodlarda okuma oranı | Sentetik bozuk QR'larla mevcut benchmark | Orta |
| 7 | Görünen koli sayısı: derinlikten ya da görüntüden | Risk 27: eksik koliyi okunamayandan ayırmak | Sentetik görüntü; asıl doğrulama gerçek veriyle | Büyük (veri ister) |
| 8 | Tekilleştirme: aynı kolinin farklı karelerde, kameralarda ve gözlerde tekrar okunması | Risk 28, S-002 | Birim testleri, simülasyon | Küçük–orta |
| 9 | `depogoz doctor`: Jetson'da tek komutla sağlık denetimi (gruplar, portlar, kameralar, disk, sürümler) | Devreye almayı hızlandırır | Sahte cihazlarla | Küçük |
| 10 | Model belli olunca: bilinmeyen LiDAR ya da sürücü kartı için destek | Risk 2, 3 | Protokolü konuşan sahte cihaz | Küçük–orta |
| 11 | ROS 2 köprüsü (K-013 a ya da b seçilirse) | Ara rapordaki mimari | ROS kurulu bir ortam ister | Orta–büyük |
| 12 | YOLO etiket dedektörü (A1) ve OCR yedeği (A2) | Projenin yapay zekâ katkısı (yol haritası G–H) | Kendi veri setimiz gerekir | Büyük (veri ister) |
| 13 | Tarama raporu (PDF özet), WMS'e geri aktarım biçimi | Sunum ve gerçek kullanım | Testler | Küçük–orta |
| 14 | Bakım kolaylıkları: HTTPS kurulum betiği, yedekten geri yükleme, Pi'leri toplu güncelleme | Sahada zaman kazandırır | Testler | Küçük |
| 15 | GitHub Actions ile her itmede test ve tip denetimi | `main` bozulmasın | Kendisi | Küçük |
| 16 | Teleskopik direk kontrolcüsü: firmware ve sürücü (K-010 karara bağlanınca) | Direk hareketli olunca | Sürüş kartındaki gibi bilgisayarda derleyip test | Orta |

1. ve 2. maddeler birlikte, "gerçek robotta tam otonom tur" hedefinin yazılım kısmıdır. Yazılsa bile sahada doğrulanana kadar "çalışıyor" denmemeli.

### 5.3 Ekipçe verilecek kararlar

| Karar | Soru | Ne zaman |
|---|---|---|
| [K-013](KARARLAR.md) | Yazılan ROS'suz denetim katmanı ile ROS 2 + Nav2 nasıl birleşecek? Konumlamayı kendimiz mi yazacağız (§5.2-1), Nav2 mi kullanacağız? | Ara Rapor 2'den (7 Aralık) önce |
| [K-010](KARARLAR.md) | Direk kontrolcüsü: ESP32 mi, ikinci Arduino mu? | Teleskopik direğe geçilince |
| S-007 | Rapordaki değerler (rafa mesafe 0,5 m, kamera yüksekliği ~2,2 m) ile ölçülenler | Ara Rapor 2 |
| S-002 | Barkod SKU mu, tekil koli kimliği mi? Tekilleştirme kuralını belirler | Tarama denemelerinden önce |

## 6. Hangi soru nerede yanıtlanıyor

| Soru | Belge |
|---|---|
| Nereden başlayacağım, ne doğrulandı, ne kaldı? | [DEVIR_NOTU.md](DEVIR_NOTU.md) |
| Proje genel olarak nerede, donanım nasıl bağlı? | [GUNCEL_DURUM.md](GUNCEL_DURUM.md) |
| Yazılım nasıl çalışıyor, nasıl çalıştırılır? | [YAZILIM.md](YAZILIM.md) |
| Araç eldeyken sırayla ne yapacağım? | [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) |
| Pi'lere kamerayı nasıl kurarım? | [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md) |
| Arduino'ya firmware'i nasıl yüklerim, pinler ne? | [../firmware/README.md](../firmware/README.md) |
| Jetson'a nasıl bağlanırım, bilinen tuzaklar ne? | [CALISMA_REHBERI.md](CALISMA_REHBERI.md) |
| Neyi neden seçtik? | [KARARLAR.md](KARARLAR.md) |
| Hangi gün ne oldu, hangi sorunlar açık? | [proje günlüğü](index.html) (`veri.js`) |
