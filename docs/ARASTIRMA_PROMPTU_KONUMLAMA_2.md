# Araştırma istemi: enkodersiz 2B LiDAR ile sağlam konumlama ve harita kalitesi

> 30 Kasım 2026 akşamı hazırlandı. Derin araştırma aracına (Gemini / ChatGPT Deep Research vb.) `---` altından itibaren olduğu gibi yapıştırılır. Sonuç gelince özeti `docs/KARARLAR.md`'ye ve devir notuna işlenir. Önceki raporlar: "DepoGöz Otonom Gezinme ve Algılama", "DepoGöz Konumlama ve Dinamik Haritalama", "DepoGöz Harita Güncelleme ve Gezinme".

---

Sen mobil robotlarda 2B LiDAR SLAM, haritada konumlama (localization), sensör füzyonu ve gerçek sahada sağlamlık konusunda uzman bir araştırmacısın. Aşağıdaki robot için kaynaklı, güncel (2018–2026, özellikle 2023–2026) ve doğrudan uygulanabilir bir rapor istiyorum.

**Biçim kuralları:**
- Cevabı **Türkçe** yaz; teknik terimlerin İngilizcesini parantez içinde ver.
- Uydurma kaynak verme; bulamadığını "bulamadım" diye yaz.
- Üretici beyanını, hakemli bulguyu ve forum / blog deneyimini ayrı ayrı işaretle.
- Her öneriyi bizim kısıtlarımıza göre değerlendir. "ROS 2 kurun, Nav2 kullanın" gibi genel tavsiye işimize yaramaz; ROS'suz Python/NumPy kodumuza ne eklenmeli, onu söyle.

## 1. Proje ve amaç

- **Proje:** DepoGöz. Depo raflarındaki koli etiketlerini (Code 128) kamerayla okuyup envanter çıkaran otonom robot; lisans bitirme projesi. 2 öğrenci, final 15 Ocak 2027 (~6 hafta).
- **Görev:** Robot kayıtlı haritada konumlanır, rafların önüne gider. Raf yüzüne paralel, ~0,9 m uzaklıkta akarak ya da göz göz durup çeker. Başlangıca döner. Operatör haritada bir noktaya dokunup robotu oraya da gönderebilir.
- **Gereken doğruluk:**
  - Raf önünde yan sapma ±3 cm, yön ±2°.
  - Varışta ±2–5 cm.
  - Konum tur boyunca hiç kaybolmamalı. Kaybolursa robot güvenle durmalı ve kendini yeniden bulabilmeli.

## 2. Donanım

- **İşlemci:** Jetson Orin Nano 8 GB (JetPack 6.2.1, Ubuntu 22.04, Python 3.10, aarch64, 6 çekirdek Cortex-A78AE). Sunucu süreci ~%50 işlemci kullanıyor, çekirdeklerin 2/3'ü boş.
- **LiDAR:** Hokuyo UTM-30LX.
  - 270° görüş, 0,25° açı adımı (1081 ışın), 40 Hz.
  - 0,1–30 m menzil; ±30 mm (10 m'ye kadar).
  - USB, tek yankı, yoğunluk değeri kullanmıyoruz.
  - Yerden 57 cm yükseklikte. Arkada 90° kör dilim; direk ayakları birkaç ışını keser, maskeleniyor.
- **Derinlik kamerası:** Intel RealSense D435. 40 cm yükseklikte, 14° aşağı eğik, öne bakıyor. Şu an konumlamada kullanılmıyor; yalnız engel ve alçak engel için.
- **Gövde ve sürüş:**
  - Kızaklı yönlendirmeli (skid-steer), 65 × 52 cm.
  - Arduino Uno sürüş kartı, PWM ile iki taraf. Otonomda en çok 0,30 m/s.
  - Yerinde dönerken tekerler kayıyor: istenen açısal hızın çoğu zaman %25–50'si gerçekleşiyor.
- **Enkoder ve IMU yok.** Danışman ilk aşamada enkoder istemedi. Kod hazır: ayrı bir Raspberry Pi Pico sayacaktı. IMU hiç yok.
- **Güç:** 6S LiPo (22,2 V), regülatörlerle 19 V (Jetson) ve 12 V.
- **Kameralar:** raf kameraları ayrı Raspberry Pi'lerde, konumlamayla ilgisiz.

## 3. Yazılım mimarisi (ROS yok)

FastAPI sunucusu, tek Python süreci, iş parçacıkları:

1. **Denetim döngüsü (~20–50 Hz):**
   - LiDAR turunu alır, robot eksenine çevirir.
   - Engel korumasını uygular: hıza bağlı durma mesafesi, LiDAR + D435.
   - Sürüş kartına (v, w) gönderir.
   - Haritalama / konum izleme iş parçacığına son turu bırakır (beklemeden, en çok ~14 Hz). Yanında sürüş katmanının o anki (v, w) değeri de gider.
2. **Haritalama (kendi SLAM'imiz, `slam.py` → `ScanSlam`):**
   - Tarama seyreltme: 6 cm voksel, en çok 400 nokta, 22 m'ye kadar.
   - Korelasyon araması (correlative scan matching): Gauss bulanık "eşleştirme alanına" (σ = 9 cm) karşı pencere taraması.
   - Gauss-Newton ince ayar.
   - Anahtar kareler (keyframe); log-odds doluluk ızgarası (5 cm).
   - Döngü kapatma: alt haritaya korelasyon, eşik 0,6, iki yönde bilgi oranı denetimi.
   - Poz grafiği iyileştirme.
   - Haritalama enkodersiz, yalnız LiDAR. Çıktı ROS map_server biçimi (`harita.pgm` / `yaml`).
3. **Kayıtlı haritada konum (`Tracker`, tek hipotez):**
   - *Bütün haritada arama:* Cartographer tarzı dal-ve-sınır (branch-and-bound); 6 düzeyli max-pool piramit, 1,5° açı adımı.
   - *Aday kabulü ışın ışın (`visibility`):*
     - inlier: duvara 10 cm'den yakın biten ışın oranı;
     - short: haritadaki yüzeyden önce biten;
     - through: haritadaki duvarın 25 cm'den fazla içinden geçen;
     - vis = inlier / (görülebilir);
     - spread: oturan ışınların açısal yayılımı.
   - *Kabul eşikleri:*
     - ipucusuz arama: vis ≥ 0,72, inlier ≥ 0,35, through ≤ 0,15, spread ≥ 120°, iki aday arası fark ≥ 0,08;
     - "hangi haritadayım" araması: daha sıkı;
     - operatörün gösterdiği yer: through ≤ 0,20 ve (puan ≥ 0,50 ya da vis ≥ 0,65 ve inlier ≥ 0,35).
   - *İzleme (her tur):*
     - Tahmin: önceki hız; 30 Kasım'dan beri ileri hız için sürüş komutunun v değeri kullanılıyor, dönüş için önceki hız.
     - ±(0,10 + 0,6·dt) m ve ±(3° + 1,2·dt) penceresinde kaba arama.
     - Gauss-Newton: Cauchy ağırlıklı (IRLS), tahmine σ = 8 cm ön kabulle (komut hızı varken; yoksa 0,4 m).
     - Puan = noktaların eşleştirme alanındaki ortalaması.
   - *Kayıp kararı:* puan < 0,30 ve noktaların %35'inden azı bir duvara 10 cm'den yakın; bu art arda 12 turda olursa "konum kayboldu".
   - Kayıptan sonra kendiliğinden yeniden bulma yok. Operatör "robotun yerini göster" demeli.
   - Son bilinen yer diske yazılıyor; "hangi haritadayım" önce ona bakıyor.
4. **Gezinme (`gezgin.py`):**
   - 10 cm maliyet ızgarasında A*, 1 Hz yeniden plan.
   - Geçici engel katmanı; yerinde dönüşte süpürülen alan denetimi; hassas yaklaşma (son 50 cm yavaş, 2 cm hedef).
   - Ulaşılamayan hedefte en yakın bakış noktası.
   - Konum kaybolursa 8 sn bekler, sonra durur.
5. **Harita değişiklik katmanı (`degisim.py`):**
   - L0 kayıtlı harita (konumlama yalnız bunu kullanır).
   - L1 LiDAR değişikliği: pencereli CUSUM, iki bakış yönüyle boşaltma.
   - L2 RealSense alçak engel.
   - Genişleme ızgarası: haritanın dışını çizer.
   - "Haritaya işle" operatör onayıyla ana haritayı günceller ve büyütür; eski harita yedeklenir.
6. **Arayüz:** React; haritada robot, tarama, yol, değişiklikler.

## 4. Sahada yaşanan sorun (asıl araştırma konusu)

Laboratuvar: koridor ve odalar, toplam ~25 × 20 m.

- **Harita:** "Lab Koridor -1". 12 dk, 77 m yol, 399 anahtar kare, 6 döngü kapatma, yalnız LiDAR.
  - Harita gözle bakınca bazı bölgelerde bozuk. Odadan koridora çıkan yerlerde yelpaze biçimli çapraz gri kamalar var (konumun haritalarken kaydığı izlenimi). Duvarların bir kısmı çift ya da kalın.
  - "Haritaya işle" iki kez yapıldı: 171 + 8 hücre "yeni engel" ana haritaya yazıldı. Konum kayarken öğrenildiyse harita daha da bozulmuş olabilir.
- **Belirti 1:** kayıtlı haritada sürerken (elle de, otonom da) konum sık kayboluyor.
  - Son örnek (yeni kodla): otonom gidiş başladıktan ~60 sn sonra, haritanın bozuk görünen sol-alt bölgesine giderken. Kayıp anında puan 0,27, duvara oturan nokta %28.
  - Değişiklik katmanının kapısı da aynı yerde "haritaya oturan ışın %21" diyerek yazmayı durdurdu.
- **Belirti 2:** kayıptan sonra gösterilen yerde yeniden bulma bazen reddediliyor. Örnek: "uyum %82, duvardan geçen ışın %8" ama ortalama puan < 0,50. Bu eşik 30 Kasım'da gevşetildi.
- **Belirti 3 (simülasyon):** 24 m'lik özelliksiz koridorda eski kod konumu hiç ilerletmedi (22 m hata). Sürüş komutunun ileri hızı tahmine katılınca 2 cm'ye indi. Gerçek hızın istenenden ±%30 farklı olduğu odada da ≤ 4 cm. Ama komut hızı gerçek hızdan çok farklıysa (kayma, yokuş, akü düşük) koridorda hata büyür.
- **Belirti 4:** ilk gün aynı laboratuvarda tam tur gözlere 1,2–3,2 cm ile vardı. Yani yöntem iyi haritada çalışıyor; sorun harita kalitesine ve uzun / özelliksiz bölgelere bağlı görünüyor.
- **Eksik:** ham LiDAR taramalarını kaydetmiyoruz (rosbag benzeri yok). Robotta yaşanan kaybı çevrimdışı yeniden oynatıp inceleyemiyoruz.

## 5. Ne yapamıyoruz, ne yapmaya çalışıyoruz

- **Yapamadığımız:**
  - Enkodersiz, IMU'suz robotta harita bozuk ya da ortam özelliksizken konumu tutmak.
  - Kaybı erken fark edip kendiliğinden toparlanmak.
  - Bozuk haritayı fark edip onarmak ya da operatöre "harita şurada bozuk, yeniden haritalayın" demek.
  - Haritalamayı ilk seferde iyi yaptırmak.
- **İstediğimiz:**
  - Tur boyunca konumun hiç kaybolmaması.
  - Kaybolursa robotun durup kendini bulması.
  - Haritanın sahada güvenilir biçimde çıkarılması ve zamanla bozulmaması.

## 6. Araştırılacaklar

### A. Teşhis: sorun haritada mı, izlemede mi?

1. Bir 2B doluluk haritasının kalitesi nasıl ölçülür? Örnekler: kalın / çift duvar oranı, çizgi kalınlığı, ışın tutarlılığı, döngü kapatma artıkları, poz grafiği belirsizliği, "map consistency" ölçütleri. Otomatik "harita şu bölgede bozuk" uyarısı üretmek için yöntemler.
2. Haritalamanın kendi kayıtlarından (anahtar kare pozları, eşleşme puanları, döngü kapatma artıkları, "düz koridor" bayrakları) bozuk bölgeyi bulmak mümkün mü?
3. Saha teşhisi için ne kaydetmeliyiz (tarama, zaman, komut hızı, tahmin, puanlar)? Hangi biçimde? Python'da yeniden oynatma ve görselleştirme için hazır araçlar var mı?

### B. Haritalama kalitesi (enkodersiz 2B LiDAR)

4. Enkodersiz yalnız-LiDAR SLAM'de haritalamanın en iyi uygulamaları:
   - sürüş hızı ve dönüş hızı sınırları;
   - döngüleri ne zaman ve nasıl kapatmalı;
   - koridorlarda ne yapılmalı;
   - başlangıca dönüşün önemi;
   - insan ve kapı gibi dinamik nesneler.
5. Kendi SLAM'imiz yerine haritalamayı çevrimdışı daha güçlü bir araçla yapmak:
   - Google Cartographer, slam_toolbox, Hector SLAM, KISS-ICP / 2B uyarlamaları, GMapping.
   - Bunlar ROS'suz ya da Docker içinde, kaydedilmiş taramalardan harita üretmek için kullanılabilir mi?
   - Jetson'da ya da dizüstünde çalıştırma, çıktıyı bizim `pgm` / `yaml` biçimimize alma.
   - Hangisi enkodersiz 270° LiDAR'da en iyi sonucu veriyor (kıyaslamalar)?
6. Haritalamada sürüş komutunun hızını "zayıf odometri" olarak kullanmak doğru mu? Kızaklı tekerin kaymasıyla nasıl başa çıkılır?

### C. Konumlama algoritması

7. Tek hipotezli tarama eşleştirme (bizimki) ile parçacık filtresi (AMCL, olasılıksal ışın modeli / likelihood field) ve çok hipotezli izleme karşılaştırması: sağlamlık, işlemci yükü, uygulama kolaylığı.
   - Python/NumPy'de 500–2000 parçacıklı likelihood-field AMCL Orin Nano'da 10 Hz'de çalışır mı?
   - Hazır, ROS'suz Python uygulamaları var mı?
8. Kayıp tespiti için puan ve inlier dışında daha iyi ölçütler: tutarlılık testi, Hessian / kovaryans, artık dağılımı, "localizability" haritası.
9. Kendiliğinden toparlanma:
   - kayıp anında son bilinen yerin çevresinde genişleyen dal-ve-sınır araması;
   - birden çok adayı tutup robot ilerledikçe eleme;
   - ticari robotların (MiR, OTTO, Locus, Fetch, SICK LiDAR-LOC) yaklaşımları.
10. Özelliksiz koridorda konum:
    - LiDAR'ın göremediği yönü ne tutar?
    - Sürüş komutu, D435 görsel odometrisi (ön kamera, aşağı eğik), zemin akış (optical flow) sensörü (ör. PMW3901), ucuz IMU (BNO085, ICM-42688) ya da enkoder.
    - Her birinin maliyet / emek / kazanç tablosu. Danışman enkoder istemedi; IMU ya da optik akış sensörü makul bir ara çözüm mü?
11. Yapay işaretler: koridor başlarına AprilTag ya da yansıtıcı (Hokuyo yoğunluk değeri) koymak; tek kamerayla ya da LiDAR yoğunluğuyla işaret tabanlı düzeltme.

### D. Harita güncelleme ve konumlama etkileşimi

12. "Haritaya işle" ile ana haritaya yeni engel yazmak konumlamayı bozabilir mi? Ne zaman güvenli? Hangi ölçütlerle otomatik reddedilmeli (ör. konum güveni, çift duvar oluşması)?
13. Değişen depoda (koliler, insanlar) uzun süre çalışan konumlama için öneriler: hangi nesneler haritada olmalı, hangileri olmamalı.

### E. Bize öneri

14. Yukarıdakileri kısıtlarımıza göre süz:
    - ROS yok; Python/NumPy;
    - Orin Nano CPU;
    - enkoder / IMU yok (eklenebilir mi, ayrıca değerlendir);
    - ~6 hafta, 2 kişi;
    - final demosu: laboratuvarda 2–3 raf, tam tur.
15. Somut, sıralı eylem planı:
    - önce ne ölçülmeli;
    - harita nasıl yeniden çıkarılmalı (sahada adım adım talimat);
    - kodda ne değişmeli (eşikler, yöntem);
    - hangi donanım eklenmeli.
    Gün tahminiyle ve her adımın başarı ölçütüyle.
16. Test planı:
    - Yer gerçeği (ground truth) için bantla işaretlenmiş noktalar, metre, ölçüm protokolü.
    - Kayıp oranı, varış hatası, tur başına kayıp sayısı.
    - Hangi senaryolar: koridor, kapı geçişi, insan geçişi, eşya değişimi.

## 7. Rapor biçimi

1. Yönetici özeti: sorunun en olası 3 nedeni, en etkili 5 öneri.
2. Her başlık için güncel durum → seçenekler tablosu (yöntem, olgunluk, bize uygunluk, işlemci yükü, emek, risk, kaynak) → bize öneri.
3. Önerilen mimari (değişen parçalar, veri akışı).
4. Eylem planı (gün tahminiyle) ve test protokolü.
5. Tuzaklar listesi.
6. Kaynakça (bağlantılarla).
