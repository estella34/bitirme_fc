# Devir notu (son güncelleme 30 Aralık 2026)

> Bu not, işi devralacak kişi ya da yapay zekâ içindir. **Önce bunu okuyun.**
> Yazılım ve donanım doğrudan **`main`**'de ilerler (26 Kasım kararı); mekanik (direk) `ozellik/direk-sigma` dalında, ayrı yürür. Aşağıda önce bugünkü durum, sonra robot başındaki günlerin tarih sırasıyla kaydı (27 Kasım → 6 Aralık), en altta 15–19 Kasım'daki ilk kurulumun ekleri var. Eklerdeki "doğrulanmadı" notları yazıldıkları güne aittir; bugünkü doğru durum bu ilk bölümde ve [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md)'dedir.

**Tek cümleyle:** Robot laboratuvarda elle sürülüyor, LiDAR ile harita çıkarıyor, haritada yerini bulup hedefe gidiyor ve **30 Kasım'da ilk tam turu yaptı**; açık kalanlar: yavaş okuma ve tek bağlı kamera (motor rölesinin çözüldüğünü Emre 26 Aralık'ta söyledi, turla yeniden denenmedi) ve 4–6 Aralık yazılımı henüz Jetson'a gönderilmedi.

## ÖNCE TESLİM (son an: 28 Aralık 2026 15:10)

**Video, poster ya da raporla ilgileniyorsanız buradan başlayın: [DEVIR_TESLIM_2026-12-26.md](DEVIR_TESLIM_2026-12-26.md).** Film [YouTube'da](https://youtu.be/Nlo7P7mAObs), poster bitti; kalan iş rapor. Son işler `main`'e alındı.

## YAZILIMDA SIRADAKİ (25 Aralık 2026)

- **Ayrıntılı not: [INCELEME_2026-12-25.md](INCELEME_2026-12-25.md).** Kod ve arayüz baştan sona incelendi, sorunlar simülasyonda ve tarayıcıda denendi. **Hiçbiri henüz düzeltilmedi, hiçbiri gerçek robotta denenmedi.**
- **En önemlisi:** ekrandaki STOP düğmesi başka depo seçiliyken, veritabanı kilitliyken ya da disk doluyken robotu durdurmuyor ya da geç durduruyor. Fiziksel acil stop bundan etkilenmez.
- **Yarım kalan:** benzer ürünlerin arayüz araştırması, önce/sonra taslağı ve düzeltmeler. Sıradaki adımlar notun §8'inde.
- **Teslim:** 28 Aralık 2026 15:10 (Turnitin); rapor, poster ve video.

## VİDEO ÇEKİMİ (26 Aralık 2026, Emre)

- **Neden:** teslimde (28 Aralık 15:10) rapor ve posterin yanında İngilizce tanıtım videosu isteniyor. Plan: robotun gerçek çekimleri, arayüz kayıtları ve ElevenLabs seslendirmesiyle sinematik bir film.
- **Sahne:** üç QR; biri başta, ikincisi ileride, üçüncüsü ikincinin üstünde. Robot kabinden **elle** sürülür, ikinci QR okununca direk yükselir ve üçüncü okunur. Elle sürüş filmde otonom diye gösterilmemeli; otonom sahne ayrıca çekilmeli.
- **Eldekiler (depoda değil, Emre'nin Mac'inde İndirilenler):** 26 Aralık gecesi robotla çekilen dört arayüz videosu; onarılmış hâlleri `-duzeltildi.mp4` ile biter. En uzunu `021326` (5 dk 51 sn), içinde KL-3 kodunun okunduğu an var. Ham kayıtlardan ikisi (`20261226-012327`, `20261226-013340`) Mac'te `var.nosync/video/` altında; uzun sürüşünki hâlâ Jetson'da, `~/depogoz-veri/cekimler/`. Robotun ölçüleri ve lab haritası Mac'te `var.nosync/video/robot/`.
- **Motor rölesi (S-012) ve kamera:** Emre 26 Aralık'ta rölenin çözüldüğünü ve robotta tek kamera takılı olduğunu söyledi. Rölenin nasıl çözüldüğü yazılmadı; rapora girmeden sorulacak.
- **Film kuruldu (26 Aralık akşam):** 2 dk 29 sn, 1080p, İngilizce, kadın sesli, altyazılı. Plan, sahneler ve neyin gerçek neyin sanal olduğu: [tanitim_videosu/PLAN.md](../tanitim_videosu/PLAN.md). Video dosyası git'e girmez: Emre'nin Mac'inde `tanitim_videosu/cikti/DepoGoz_Promo_EN.mp4`. Emre'nin onayı bekleniyor. Sıradaki: poster (videoya giden QR şart), sonra rapor.
- **Film yenilendi (26 Aralık, v2):** arayüz görünümünden bağımsız yeni tasarım, iki kişi de var, durma sahnesi gerçek görüntü + kokpit yan yana. Dosya: `tanitim_videosu/cikti/DepoGoz_Promo_EN_v2.mp4` (2:31, git'e girmez), kaynak `tanitim_videosu/kurgu2/`. Teslimde bu sürüm kullanılacak.
- **Dik sürüm (30 Aralık, Furkan Hoca istedi):** filmin telefonda dik izlenen 1080×1920 hâli, `tanitim_videosu/cikti/DepoGoz_Reels_EN.mp4` (2:31, git'e girmez), kaynak `tanitim_videosu/dik/`. Hız ve ters oynatma yazıları Emre'nin isteğiyle yok; direk sahneleri yine hızlandırılmıştır. Ayrıntı: [PLAN.md](../tanitim_videosu/PLAN.md), "Dik sürüm".
- **Kalan (video dışında):** yeni kodu robota yüklemek, ham kayıtları indirmek. Direğin kaldırdığı yol (ayarda 0) ve raf kamerasının yüksekliği (eski değer 185,9 cm) ölçülmeli.
- Tanıtım videosu için kayıt eklendi: **Shift + R** ya da **Sistem → Video çekimi**. Arayüz mp4'ü tarayıcıda, robotun ham görüntüsü ve verisi Jetson'da (`<veri>/cekimler/`). Kullanım: [VIDEO_CEKIMI.md](VIDEO_CEKIMI.md). Kod: `web/src/cekim.ts`, `services/cekim.py`, `araclar/cekim_indir.py`.
- Kabindeki QR ekranı artık okunan kodu çerçeveler, **OKUNDU** yazar, sayar (`GET /api/cameras/{id}/kare`; stoğa yazmaz).
- Çekim, arayüze giden bütün veriyi de saklar; `depogoz oynat <çekim>` aynı sürüşü Haritalama ve Dijital ikiz sayfalarında robotsuz yeniden oynatır (`oynatici.py`). Dijital ikizin görünümü video için ayrıca güzelleştirilecek.
- **Robotta ilk çekimler (26 Aralık gece):** kayıt çalıştı ama mp4'ler ilk karede donuyordu: Chrome sekmenin boyutu değişince yeni boyutu mp4'e yazmıyor. Kayıt artık boyut değişince yeni dosya açıyor; eski dört video `araclar/video_onar.py` ile kayıpsız kurtarıldı. Robotta kalan yarım kayıt yeni kaydı engellemiyor. Bu düzeltme robota `araclar/jetsona_yukle.command` ile yüklenecek (henüz yüklenmedi).
- **Doğrulandı:** simülasyonda, Chrome'da 3840 piksel genişlikte H.264 mp4; ham kayıt ve mp4'e çevirme; testler. **Doğrulanmadı:** robotta boyut değişimi düzeltmesi; Pi ve RealSense yüksek çözünürlükteyken sürüş gecikmesi.

## DİREK VE KAMERA DEĞİŞTİ (25 Aralık 2026, Ömerhan)

**Dal:** `ozellik/direk-dugmeleri` (26 Aralık'ta `main`'e alındı).

**26 Aralık gecesi, robot başında (Emre):**
- Jetson ikinci Arduino'yu (CH340) görmüyordu: çekirdekte `ch341` sürücüsü yoktu, kartı da `brltty` tutuyordu. Sürücü derlenip kuruldu, `brltty` kapatıldı. Betik ve kaynak Jetson'da `~/surucu-ch341/` (`kur.sh`, geri almak için `--kaldir`). **Çekirdek güncellenirse sürücü yeniden derlenmeli.**
- `firmware/direk` 1.0.0 `direk_yukle.py` ile gerçek karta yüklendi; sunucu karta bağlandı, **düğmeler gerçek motoru döndürdü.**
- "Yukarı" direği indiriyordu: `mast_invert` varsayılanı açık yapıldı. Emre robotta denedi: Yukarı artık direği kaldırıyor. İp tamamen boşalıp ters sarılırsa yön yine ters görünür; ayarı değil ipi düzeltin.
- Kabindeki iki boş anahtar direğe bağlandı: **YUKARI (Ğ)**, **AŞAĞI (Ü)**. Panel ile aynı kod: `web/src/direk.ts`. Kabinde **yalnız basılı tutuldukça** döner (Emre'nin isteği); bırakmak, pencere değiştirmek ya da kabinden çıkmak durdurur. Cihazlar panelinde ise bir kez basınca Dur'a kadar sürer.
- **Boşluk** Cihazlar sayfasında da acil dur; kabinde canlı bağlantı kopuksa acil dur HTTP ile gider. Bunlar simülasyonda denendi, robotta denenmedi.
- Motor zaten tam güçte (PWM 255/255, ~0,5 sn rampa); daha hızlısı yazılımla olmaz.

**Donanımda yapılanlar (kullanıcının anlattığı, ölçü alınmadı):**
- Direğin **en üstteki kısa katı çıkarıldı.** Eskiden ortada olan kat artık en üst kat.
- **Raspberry Pi bu yeni en üst kata taşındı.**
- Yeni vinç basıldı ve takılıyor: taban, oluklu tambur, ayrı motor plakası, baskı kaplin. Motor tarafında 6 pimli kaplin; öbür uçta 608 rulman, M8×25 cıvata ve tamburun içindeki M8 somun. Kaplin pimi olarak takılan vidaların başları plakaya sürtüyordu, başlar kesilecekti (kesildiği doğrulanmadı).
- Motor JGY-370 (12 V 6 RPM) + BTS7960 + **ayrı bir Arduino Uno** (CH340). Tekerleri süren Uno'dan ayrıdır. Bağlantı: D7 R_EN, D8 L_EN, D9 RPWM, D10 LPWM; motor gücü modeme giden 12 V hattından.

**Bu yüzden eskiyen bilgiler, robotta ölçülüp düzeltilecek:**

| Ne | Nerede |
|---|---|
| Kamera 1'in yerden yüksekliği (belgelerdeki ~1,86 m eski) | Ayarlar → Kameralar. Adet izdüşümü (K-026) ve kapsama planı bunu kullanır |
| Kameranın yanı (sağ/sol) ve bakış sapması, Pi taşınırken değiştiyse | Ayarlar → Kameralar |
| Direğin kapalı ve açık boyu, vincin kaldırdığı yol | Ayarlar → Robot (`mast_travel_m`, şu an 0 = sabit) |
| Hangi rafların görüldüğü (R1 eskiden kameranın altındaydı) | Ölçüler girilince kapsama planı |
| Direk çizimleri: üst kat çıkınca çizimdeki kat ve ip düzeni robottakiyle aynı değil | Ömerhan'ın bilgisayarında `direk_50lik/` (depoda değil) |

**Kodda yapılanlar:**
- **Cihazlar → Direk motoru denemesi** (operatör): Yukarı / Aşağı bir kez basılınca Dur'a ya da aynı düğmeye basılana kadar sürer. Uçlar: `GET/POST /api/robot/mast`; sunucu `robot/mast.py`, firmware `firmware/direk`.
- Motoru durduranlar: Dur; ekrandaki STOP ve öbür acil duruşlar; ekranın 3 sn susması (sayfadan çıkmak, sekmeyi gizlemek, ağ kopması); kartın 0,6 sn'lik bekçisi.
- Ayarlar → Robot ve sürüş: direk kartının portu ve "Direk yönünü ters çevir".
- Firmware Jetson'dan yüklenir: `jetson/scripts/direk_yukle.py`. Kartların kimliğine bakar, sürüş kartına yazmaz ([firmware/README.md](../firmware/README.md) "Direk kartı").

**Doğrulandı:** testler (Windows), düğmeler simülasyonda, firmware Uno için derlendi ve bilgisayarda sahte pinlerle sınandı. 24 Aralık'ta eski deneme koduyla (`firmware/direk_test`, bilgisayardan) motor boştaki tamburu son hızda döndürdü.

**Doğrulanmadı:** Boşluk ve STOP'un gerçek motoru durdurması; ipli ve yüklü çalışma; Pi'nin yeni yerinde kamera görüntüsü ve kod okuma.

**Dikkat:**
- **Limit anahtarı yok:** direk uca gelince motor durmaz, ipi ya da kaplini kırabilir. Hesapta motorun zorlanma torku baskı kaplinin sınırında. Elinizi 12 V'ta tutun.
- Motor modemle aynı 12 V'u kullanıyor; zorlanınca gerilim düşerse modem kapanıp Wi-Fi kopabilir.
- Jetson'daki eski sürüm güncellenince Aralık'ın robotta denenmemiş öteki değişiklikleri de gelir: ilk sürüş tekerler havada.
- INCELEME notundaki STOP sorunları düzeltilmedi; STOP direk motorunu da durdurduğu için orada da geçerli.

**Sıradaki:** Jetson'a gönder ve firmware'i yükle → ipsiz Yukarı/Aşağı/Dur/STOP denemesi → limit anahtarları (öneri: D4 alt, D5 üst; NC, GND'ye) → ipli, sonra yüklü deneme → yukarıdaki ölçüler → K-010'u yazmak (kontrolcü fiilen ikinci Arduino oldu).

## ŞU AN (6 Aralık): nerede kaldık

**Robotta çalışanlar** (Jetson'daki 30 Kasım sürümüyle):
- Elle sürüş: kabin görünümü, klavye, PS4 kolu (L1 ölü adam). Engel koruması LiDAR + RealSense.
- Haritalama (enkodersiz, yalnız LiDAR), kayıtlı haritada konum bulma ve izleme, haritada hedefe gidiş, başlangıca dönüş.
- Raflar haritaya iki köşeyle yerleştiriliyor; **tam tur** rafa gidip gözlerde durdu, kodu okudu (30 Kasım, bir kez).
- Tek kamera: kit IMX519 + CamArray HAT + Raspberry Pi 4 (Kamera 1, sağ yan), Pi ajanı 1.2.1. Telefon ekranındaki QR %100 okundu.

**Açık sorunlar, önem sırasıyla:**
1. **Motor rölesi yerinde dönüşte düşüyor (S-012):** akım 5,6 A'ya fırlıyor, röle kapanıyor, sürüş kartı ve LiDAR'ın USB'si kopuyor. Donanımda çözülmeli (ayrı besleme ya da 1000–2200 µF kondansatör, topraklama). Ayrıntı aşağıda "30 Kasım (6)".
2. **Okuma yavaş:** göz başına 20–30 sn. 8 Aralık'ta bulundu: 18–19 sn'si her karenin PNG'ye çevrilmesiydi, düzeltildi; robotta yeniden ölçülmeli.
3. **Acil stop rölesi yazılımdan görülmüyor (S-011):** yardımcı kontak `ESTOP_PIN`'e bağlanmalı.
4. **En alt raf (R1) kameranın altında;** Kamera 2–4 bağlı değil (ayarlarda devre dışı bırakılmalı, yoksa robot rafa yanlış yanını döner).

**Jetson'a gönderilmeyenler (testlerde doğrulandı, robotta denenmedi):** motor gücü kesilince duraklama (4 Aralık), okuma süre parçaları ve deney kaydı, canlı okuma, başlangıca dönülemezse uyarıyla bitiş, PDF tarama raporu, `depogoz doctor`, koli kodu biçimi (K-025), ürün adedi izdüşümle (K-026). Pi ajanı 1.3.0 (süre başlıkları) Pi'ye kurulmadı. Gönderme komutları aşağıdaki "Dallar" paragrafında ve [GUNCEL_DURUM.md](GUNCEL_DURUM.md)'de.

**Son kararlar:** kolilerde Code 128 (K-022); yalnız `KL-` + rakam koli sayılır, kargo / üretici barkodları "yok sayılan" (K-025); **KL numarası ürünü gösterir**, aynı koddan kaç ayrı koli görüldüyse o kadar adet; kodun hangi göze ait olduğu ve aynı kolinin iki kez sayılmaması robotun konumu + kamera geometrisiyle (izdüşüm) bulunuyor (K-026, S-002 kapandı; robotta denenmedi). Enkoder ilk aşamada takılmıyor (K-016). Robotta çalışan gezinme ROS'suz; ROS 2 köprüsü depoda yedek (K-013 "Fiilî durum").

**Sıradaki işler:** [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md) §5 (araç eldeyken / kod tarafında / ekip kararları). Kısaca: röle → Jetson'ı güncelle + `depogoz doctor` → KL etiketlerini basıp tam turda okuma oranı ve süre → izdüşüm için kamera ölçüleri (yükseklik, görüş açısı, bakış sapması; K-026), "bu göze git", direk hız zarfı. Final raporu 28 Aralık 2026 15:10; deney ölçümleri Taramalar sayfasının altında.

## Robot başındaki günler (27 Kasım – 6 Aralık, tarih sırasıyla)

**25 Aralık (Ömerhan), direk motoru düğmeleri, üst katın çıkarılması ve Pi'nin taşınması:** yukarıdaki "Direk ve kamera değişti" bölümünde.

**12 Aralık (Ömerhan), direk motoru ve sürücüsü alındı:** Robotistan'dan **JGY-370 L tipi 12 V 6 RPM** sonsuz vidalı motor ve **BTS7960B** sürücü alındı (5840-31ZY Türkiye'de stokta yoktu). Seçim hesabı: hareketli kısım 2 × 140 cm + 2 × 50 cm 20x20 sigma profil + parçalar ≈ 3 kg (tahmin, tartılmadı); orta çift 2 kat yol aldığı için ip kuvveti ≈ 4–5 kg, Ø20 tamburda sürtünmeyle ~6,5 kg·cm; motorun çalışma torku 10–15 kg·cm (satıcı). **Bağlantı:** akü (6S, 22–25 V) doğrudan değil, eldeki 12 V dönüştürücüden BTS7960'ın B+/B−'sine; motor M+/M−'ye (bir kez bağlanır, yönü RPWM/LPWM seçer); Pico GP2 → RPWM (yukarı), GP3 → LPWM (aşağı), GP4 → R_EN + L_EN, Pico 3V3 → VCC, GND'ler ortak. Kontrolcü Arduino Nano olursa VCC 5 V. RPWM ile LPWM aynı anda verilmez. **Yapılacak:** tamburun 8 mm yuvası motorun 6 mm D miline göre (ya da adaptör) ve motorun M3 yuvası (`ozellik/direk-sigma`, ayrı sohbet); ip bağlı değilken yön denemesi; motor ipine el kantarı takıp gerçek kuvveti ölçmek. **Doğrulanmadı:** motorun direği kaldırması, kendini kilitlemesi (tambura ~6 kg asıp güç kesilecek), kontrolcü yazılımı (yazılmadı).

**8–9 Aralık (Emre), tam turda raf seçimi; okumadaki 18 sn bulundu:** Tam tur hemen bitiyordu: üç rafın ön yüzü de duvara dönük çizilmişti, duruş noktaları kapının arkasına ya da bilinmeyen alana düşüyordu. Haritalama → Raflar kartına **Ters çevir** (raf yerinde kalır, ön yüzü döner), tam tur formuna **Gezilecek raflar** (işaretsizse hepsi) eklendi. Robotta okuma günlüğü: toplam ~20 sn, bunun 18–19 sn'si "kayıt". Sebep: `_store_image` görüntü biçimine `exif_transpose`'dan sonra bakıyordu; Pillow 12'de bu kopya döndürür ve kopyanın biçimi yoktur. Her 16 MP JPEG kare **PNG olarak yeniden sıkıştırılıyordu** (çekim başına ~18 sn, 14 MB). Düzeltildi: özgün JPEG baytları saklanıyor, küçük resim JPEG küçültülerek çözülüyor. Kameranın **döndürme ayarı** yalnız kaydedilen çekime uygulanıyordu; artık canlı görüntü ve anlık karede de uygulanıyor. Yerinde dönüş R3'e giderken "takıldı" diye durdu: sürüş kaydında 0,8 rad/s istenirken güç ±0,35'te kalmış, robot 2 sn'de 4° dönmüş. Robotta kayıtlı **Yerinde dönüşte en az güç = 0,35** (kodun varsayılanı 0,45); Ayarlar → Robot ve sürüş'ten 0,5'e çıkarılması önerildi. Testler: `tests/test_cameras.py` (+2). Robotta doğrulandı (9 Aralık 00:18): okuma **2,9 sn** (çekim 1,3, çözme 1,2, kayıt 0,5); dönüş gücü 0,5'e çıkarıldı, robot dönüyor.

**9 Aralık (Emre), R3'te sağa sola dönme; rafın önü haritada:** R3 doğru çevrilince robot rafa giriş noktasına (ilk gözün 0,5 m gerisi) gitmek istedi; o nokta R3'ün ucunu geçip R2'nin 0,4 m önüne düşüyordu. Robot R2'ye burnunu dönüp ilerlerken engel koruması 0,24 m'de durdurdu, yol izleyici dönme ile ilerleme arasında gidip geldi. Kullanıcı bunu rafın yanlış yönde olduğuna yorup R3'ü geri çevirdi. Düzeltme: giriş noktası haritadaki en yakın duvara / rafa (gövde yarı boyu + durma mesafesi + 5 cm)'den yakınsa 0,3, 0,15 m'ye, olmazsa ilk gözün kendisine kısalır (`missions._sweep.lead_in`, `Gezgin.clearance`). Haritada rafın önü kalın turuncu çizgi ve ok, robotun duracağı yer yeşil halka; o yer boş değilse kırmızı halka ve Raflar kartında "Önüne gidilemez" uyarısı (ters tarafı boşsa "Ters çevir"e basın). Test: `test_tam_tur_akarak.py::test_sweep_lead_in_is_shortened_next_to_an_obstacle`. **Robotta yapılacak:** R3'ü yeniden "Ters çevir" (şu an önü duvara dönük; haritada kırmızı halka görünmeli, çevirince yeşil). **Doğrulanmadı:** robotta R3 turu.

**10 Aralık (Emre), yeni kabin (kaynak-kabin-5):** Kabin, kullanıcının istemlerle ürettirdiği altı görselden yeniden kuruldu (`prototipler/kokpit/kaynak-kabin-5*.jpg`: ana, parçasız, lambalar yanık, LED yanık, düğmeler solda, düğmeler sağda; hepsi piksel piksel üst üste) ve `katmanlar4.py` ile kesildi. Metalik, sürücüyü saran konsol; yanlarda perde var. **Ekranlar:** ortada büyük radar/harita, solda raf kamerası (QR). Tuşların işi ekranın alt kenarında yazar; yazıya da altındaki gerçek tuşa da basılır. BÜYÜT (K, ya da raf kamerasına dokunmak) iki ekranın içeriğini yer değiştirir (ekranlar kararır, yeni içerik aynı camın içinde açılır, ~0,6 sn): raf kamerası ortaya, radar/harita sola geçer, tuşlar içerikle taşınır; tekrar basınca ya da Esc ile eski hâline döner. Ön cam hep ön kamera kalır. **Kumandalar:** döner düğmeler (GERİ · N · İLERİ: Q/E; HASSAS · NORMAL · HIZLI: V; yazıya ya da düğmenin soluna/sağına basınca), joystick, acil stop, altı lamba (yanık hâlleri gerçek fotoğraf). Üç siyah anahtarın ilki DERİNLİK (L): basınca kapağı içeri çöker ve ışığı yanar (basılı hâli `katmanlar4.py` ana görselden çıkarır); öbür ikisi yedek (aday: "BURADA VAR", "ŞİMDİ OKU"). Ekran altı yazıları ekranı eşit böler; dört gerçek tuştan her biri üstüne düşen yazının işini yapar (solda iki tuş KAMERA, iki tuş BÜYÜT). **Durum şeridi (LED; renkler kullanıcının kararı):** boşta beyaz, ileri yeşil, engel görünce turuncu (saniyede 1), engelden durunca kırmızı (saniyede 2), geri kırmızı (saniyede 1), acil duruş / sürücü arızası / motor gücü kesik sabit kırmızı, otonom mavi ve akan, haritalama turkuaz, bağlantı yok sönük; kod okununca bir kez beyaza yakın parlar. Dururken nefes alır. Sıra: `Kabin.tsx` → `led`. Simülasyonda denendi: yön, hız, sürüş (W/S ve joystick), engele yaklaşıp durma, acil stop ve kaldırma, haritala → kaydet → başa dön, ekranların yer değiştirmesi, bağlantı kopması, 1600×900 ve 844×390. **Doğrulanmadı:** robotta, gerçek RealSense ve Pi görüntüsüyle, gerçek telefonda (telefonda ekran ve düğme yazıları çok küçük). Jetson'a gönderilmedi (yalnız `web/dist` yeter). Eski kabin: `git checkout 36ffcd4 -- web/public/kabin web/src/pages/drive`.

**10 Aralık (Emre), salınım (osilasyon) engelin önünde:** Hocaya gösterirken de robot engelin önünde sağa sola dönüp durdu; hoca parametreleri değiştirmeyi önerdi. Robot ağda değildi, o denemenin kaydı okunamadı; simülasyonda konuma gerçekçi gecikme ve gürültü (0,3 sn, 1,5 cm, 0,6°; varsayım, robotta ölçülmedi) eklenince aynı hareket çıktı. Sebep: engel koruması ileri hızı sıfırlayınca yol izleyicinin küçük dönüş payı kalıyor, **Yerinde dönüşte en az güç** onu %50 güçte yerinde dönüşe çeviriyor; konum geç geldiği için robot yönü geçip öbür yana dönüyor. Dönmek ilerleme sayıldığından "ilerleyemiyor" süresi de dolmuyor. Parametreler tek tek denendi (60 durum): bakış uzaklığı, dönüş hızı, durma ve yavaşlama mesafesi salınımı bitirmedi; yalnız en az güç = 0 bitirdi, o da robotta kullanılamaz (0,35'te bile dönemedi). Düzeltme: otonomda ileri hız ne kadar kısılırsa yayın dönüş payı da o kadar kısılır (`runtime`; bilerek yerinde dönüş kısılmaz); önü kapalıyken yerinde dönüş 25°'de başlar; hedefe 30 cm'den yakında önü 2 sn kapalı kalan robot varmış sayılır (hassas varış dışında); 15 sn'de 25 cm'den az yer değiştirip 5 kez yön değiştiren robot hedefi "salınım" diye bırakır. Aynı dört koşulda 240 denemede yerinde salınan: eski 15, yeni 0; çarpma yok. Testler: `tests/test_salinim.py` (4). **Doğrulanmadı:** robotta; robotun gerçek konum gecikmesi.

**7 Aralık (Ömerhan), raf kamerası RX3'e alındı:** Robotta kamera cevap vermez olmuştu. Sebep: başta hem RX1'in hem RX2'nin kablosu/kamerası bozuktu (I2C'den tanınıyor, kare gelmiyor); ajan RX2'ye ayarlı olduğu için hiç görüntü alınamadı, iki bozuk giriş HAT'i de kilitliyordu. RX1'in kablosu değiştirildi, düzeldi; yalnız RX2 bozuk kaldı, söküldü. RX0, RX1, RX3 tek tek kare veriyor. Pi'de yapıldı (7 Aralık): `DEPOGOZ_HAT_CHANNEL=3`, servis yeniden etkin (`enabled`, açık; `/api/status` → `hat_channel: 3`, 22 kare/sn). Pi 4 kartı değişti, SD kart aynı (`depogoz-pi1`, MAC `dc:a6:32:ae:72:f4`). Ethernet'e sabit `192.168.137.11/24` eklendi (DHCP de açık). Jetson tarafında değişiklik yok; **Cihazlar**'da `cam1` görünmeli. **Doğrulanmadı:** Orin'in robotta kamerayı RX3 ile bulması; RX2'nin kamera mı kablo mu olduğu (yedek kablo yok).

**27 Kasım, kalınan yer:** Jetson `main`'de (27 Kasım 14:10 gönderildi, arayüz `web/dist` Mac'ten kopyalandı; Jetson'da Node yok). Servis yeniden başlatılmalı: `sudo systemctl restart depogoz`. Robotta denenecekler, sırayla:
1. Başlangıca dön: ekranda "fark x cm" yazmalı; yere bant + metreyle gerçek farkı ölç. Son yarım metrede robot kıpırdamıyorsa (0,035 m/s, `min_pwm` 45) `FINE_V_MIN` yükseltilir.
2. Haritalama → kayıtlı harita → Raflar → iki köşeyle yerleştir → Kaydet (Ayarlar → Depo düzeni'ndeki raflar laboratuvardaki gerçek nesnelere göre girilmiş olmalı).
3. Haritada konumlan → Sürüş ve görev → Tam tur: her gözde dur-çek, başlangıca dönüş.
4. Duvar dibinde yerinde dönüş ("Dönüş alanında engel var" artık sonsuz beklememeli).
**27 Kasım öğleden sonra, robotta:** "Bu haritada konumlan" bulamadı (uyum %65–67) ve arada "LiDAR verisi gelmiyor" dedi. Nedenler: (1) ipucusuz arama %75 istiyordu, laboratuvar 25.11'deki haritadan beri değiştiği için uyum ~%65; (2) bütün haritada arama Jetson'da 1 sn'den uzun sürüyor (işlemci %335), ekran bunu "LiDAR gelmiyor" sanıyordu; (3) gösterilen yer 3 denemeden sonra bırakılıp yine bütün haritada aranıyordu. Düzeltme: harita seçilince eşik %60 (ikinci aday açık farkla geride olmalı), "hangi haritada?" aramasında %75 kaldı; gösterilen yer bırakılmıyor, 3 denemeden sonra çevresi 2 m / ±90° genişliyor (eşik %50); LiDAR uyarısı artık gelen tura göre. **Robotta denenmedi.** Ortam çok değiştiyse en sağlamı haritayı yeniden çıkarmak.
**28 Kasım:** "Robot hangi haritada? Otomatik bul" bulamıyordu (sıkı %75, laboratuvar ~%67). Artık robot izlerken son yerini 2 sn'de bir `<veri>/haritalar/son_konum.json`'a yazıyor; otomatik bul önce oranın 1 m çevresine bakıyor (robot taşınmadıysa hemen bulur), olmazsa her haritada sıkı arama; o da olmazsa "en yakın: <harita>, uyum %x; haritayı açıp yerini gösterin" der. **Robotta denenmedi.** Araştırma raporu (`DepoGöz Konumlama ve Dinamik Haritalama.pdf`) önerileri, sırayla: (1) bütün haritada aramayı Cartographer'ın dal-ve-sınır (branch-and-bound) yöntemiyle hızlandırmak (Jetson'daki >1 sn ve %335 işlemci); (2) ham uyum yüzdesi yerine görünürlüğe duyarlı kabul: duvarın içinden geçen ışın oranı ≤ %10–15, haritaya oturan ışın ≥ %35–40, oturan ışınların açısal yayılımı ≥ 120° (eşiği düşürmekten daha güvenli; 27 Kasım'da %60'a indirmek "kör gevşetme"); (3) izlemede Gauss-Newton'a Cauchy ağırlığı (yeni kutu konumu çekmesin, ~10 satır); (4) benzer koridorlarda birden çok adayı tutup robot ilerledikçe elemek; (5) koridor başına AprilTag; (6) katmanlı harita: duvar/raf dikmesi kilitli, koliler ve taşınan eşya ayrı katmanda, ana harita yalnız operatör onayıyla güncellenir.
**28 Kasım (2):** raporun (1) ve (2) numaralı önerileri yapıldı (K-019): bütün haritada arama dal-ve-sınır (oda 22 ms, 30×40 m depo 163 ms, Mac'te; Jetson'da ölçülmedi), kabul ışın ışın (`slam.visibility`). Robotta denenince Jetson'daki süre ve konum hatası ölçülmeli. Sıradaki konumlama işleri: Cauchy ağırlığı, benzer koridorda aday eleme, AprilTag.
**28 Kasım (3), robotta:** "Lab Koridor -1" haritası (55 m, 7 dk, uyum %91) kaydedildi ama listede görünmedi: kayıttan sonra robot yeni haritada izlemeye geçtiği için arayüz listeyi tazelemiyordu (yalnız "bos" durumuna bakıyordu). Düzeltildi; harita Jetson'da `~/depogoz-veri/haritalar/` altında olmalı.
**28 Kasım (4):** Haritalama → Raflar → **"Haritada raf çiz"**: rafın önünde durup bakıyormuş gibi önce sol, sonra sağ ön köşeye dokunulur; kod, göz, kat, derinlik yazılır, "Rafı ekle". Raf seçili depoya oluşturulur (`POST /api/racks`), harita bu depoya henüz oturtulmamışsa depo ekseni haritanın sol alt köşesi alınır ve depo ölçüsü harita boyuna ayarlanır. Laboratuvarda ölçmeden raf tanımlamak için. Robotun deposu farklıysa kart uyarır (Ayarlar → Genel → Depo). Simülasyonda denendi; robotta denenmedi.
**28 Kasım (5), robotta görülen ve düzeltilen:** tam tur her göze ayrı hassas yaklaşıyordu (göz başına ~1 dk) ve robot rafa **sol** yanını döndü: Jetson'da Kamera 1 "sağ" ama bağlı olmayan Kamera 2–4 "sol" ve etkin; yan çoğunluk oyuyla seçiliyor. **Robotta yapılacak: Ayarlar → Kameralar → Kamera 2–4'ü devre dışı bırak** (yoksa sağ yanı dönmez). Yapılanlar (K-020): tam tur artık rafın önünden **akarak** (rafın başına bir kez gider, çizgide düz ilerler; `scan.read_speed_mps` 0 ise gözlerde kısa durur, değilse durmadan çeker ve önizlemenin gördüğü ama okunamayan kod için durup yeniden çeker); **Hız ölçümü** görevi (Sürüş → Yeni görev; aynı etiketten 5–7 tane 1 m arayla, robot ilkinin önünde, paralel); **kapsama planı** (Haritalama → Raflar: her katı hangi kamera görüyor; kameraya "dikey görüş açısı" (varsayılan 50°, ölçülmeli), robota "kamera direği kaldırma boyu", rafa kat yüksekliği / taban yüksekliği / etiket bölgesi; "Üstüne raf ekle"); haritadaki raflar gezgin için +10 cm **yasak alan**; tarama yanı Sürüş kartında yazıyor, kameralar bölünmüşse uyarı. Laboratuvardaki R1 rafı 1 kat × 0,5 m kayıtlı: 1,86 m'deki Kamera 1 onu görmüyor; Raflar kartında "Yükseklikler" ile kat yüksekliğini ya da kat sayısını gerçeğe göre düzeltin. **Simülasyonda doğrulandı** (300 test; canlı simülasyonda üst üste rafla tam tur); **robotta denenmedi.** Robotta sırayla: kameraları kapat → Pi'yi aç → test sayfası/etiketlerle Hız ölçümü (önce "Sonucu ayara yaz" kapalı) → tam tur.
**28 Kasım (6), ikinci araştırma raporu** (`DepoGöz Envanter Robotu Teknik Analizi.pdf`; değerlendirme: [ARASTIRMA_TEKNIK_ANALIZ.md](ARASTIRMA_TEKNIK_ANALIZ.md), K-021): kameraya **odak uzaklığı / pozlama süresi / kazanç** (Ayarlar → Kameralar; Pi görülünce gönderilir, varsayılan 0 = dokunma), durma mesafesi **hıza bağlı** (ISO 3691-4; 0,30 m/s'de 0,34 m), otonom en çok **0,30 m/s**, izlemede **Cauchy ağırlığı**. **Robotta yapılacak:** Kamera 1'e odak 0,9 m; Hız ölçümünü önce otomatik pozlamayla, sonra 1500 ve 1000 µs ile (görüntü kararırsa kazanç 4–8) karşılaştır. Pi'de `i2cdetect -y 10` (ya da ilgili veriyolu) ile 0x0c odak motoru görünüyor mu bak. Rapora göre donanım: PWM'siz LED bar, ≥ 0,5 mm çizgili barkod, direğe 2 × VL53L8CX, donanımsal acil durdurma. **Robotta denenmedi.**
**29 Kasım (Ömerhan), barkod kararı ve okunacak kod türleri (K-022):** Kolilerde QR yerine **Code 128** etiket kullanılacak (aynı üründe kod aynı; aynı karede aynı kod iki yerde = iki koli, adet sayımı henüz yazılmadı). Hesaba göre X ≈ 1,0 mm ile 0,9 m mesafe korunur; etiket ölçüsü test sayfasıyla doğrulanacak. Yapılan: **Ayarlar → Tarama → Okunacak kod türleri** (`scan.barcode_formats`, boş = bütün türler). Çözücünün bütün aşamaları, robot çekimi, okuma testi ve önizleme araması bu listeye uyar; kolideki üretici barkodu (EAN-13, ITF-14) böylece koli kodu sanılmaz. Testler: `tests/test_barkod_turleri.py` (8 test); ayar simülasyon arayüzünde kaydedildi. **Robotta yapılacak:** Okunacak kod türleri = Code 128 (raf adres etiketleri QR ise QR da). **Doğrulanmadı:** robotta okuma, 16 MP'de süre kazancı, Jetson'daki zxing-cpp sürümüyle tür birleştirme. Tam test takımında iki test bu değişiklikten bağımsız olarak düşüyor: `test_tam_tur_akarak.py::test_sweep_stops_at_every_bay_and_is_much_faster_than_precise` değişikliksiz `main`'de de düşüyor (Windows, Python 3.12); `test_drive.py::test_commands_are_repeated_and_go_stale` bir kez düştü, yeniden çalışınca geçti.
**29 Kasım:** kamera odağı artık hesaplanıyor (Ayarlar → Kameralar → "Odağı otomatik hesapla", varsayılan açık): rafa uzaklık (robotun ortasından) − (gövde yarı genişliği − merceğin kenardan içeride olduğu uzaklık) + etiket derinliği (Ayarlar → Tarama, varsayılan 0,10 m). Örnek: 0,90 − (0,25 − 0,05) + 0,10 = 0,80 m. Değer değişince Pi'ye yeniden gönderilir. Bir gözde hiç kod okunamazsa kamera bir kez otomatik odaklanıp (6 sn sınır) yeniden çeker, sonra sabit odağa döner (Tarama → "Okuyamazsa yeniden odaklan"). Raflar kartında raf silme; "Kaldır" → "Yerleşimi kaldır". **Robotta denenmedi;** Kamera 1'in "kenardan içeride" değeri ölçülüp girilmeli.
**30 Kasım, robotta:** boş görünen yolda "Yol kapalı, açılması bekleniyor" deyip 58 sn sonra bıraktı (Harita 25.11, uyum %69). Kayıtlı haritada aynı hedefe yol var (Jetson'da çevrimdışı 1,9 m); engel koruması önü boş görüyordu; kapatan, robotun yola kattığı haritada olmayan engellerdi (laboratuvar değişmiş; derinlik kamerası 8 sn hatırlıyor). Yapılan: (1) bu engeller Haritalama sayfasında kırmızı kare (`nav.obstacles`); (2) mesaj sebebi söyler (haritada yol yok / hedefin yanında engel / haritada olmayan engeller); (3) yol 3 sn kapalı kalınca son 0,6 sn'de görülmeyen geçici engeller silinip yeniden plan (en çok 2 kez; gerçek engel kalır). Yol kapalıyken robotun başka yönden gitmemesinin sebebi: A* zaten bütün yolları dener, "yol kapalı" hiçbir yol yok demek. **Robotta denenmedi.** Kalıcı çözüm: harita güncelleme katmanı (araştırma istemi `docs/ARASTIRMA_PROMPTU_HARITA_GUNCELLEME.md`) ya da haritayı yeniden çıkarmak.
**30 Kasım (2), robotta:** başlangıca dönerken yerinde dönüşte solundaki bir şeye çarptı ve fark etmedi. Sebep: dönüş kontrolü yalnız o anki sensörlere bakıyordu; alçak nesne LiDAR'ın (57 cm) altında, derinlik kamerası yalnız önde. Yapılan: (1) dönüş kontrolü robotun 1,2 m çevresinde daha önce görülmüş geçici engelleri de sayar (`Gezgin._remembered`); LiDAR düzleminin altındaki (z < 0,5 m) kamera engelleri 60 sn hatırlanır; (2) yerinde dönmesi istenip 1,5 sn'de istenenin %30'undan az döndüyse durur: "Dönerken takıldı: görülmeyen bir engele değmiş olabilir" (`_watch_turn`); (3) derinlik kamerasında tek başına kalan tek nokta engel sayılmaz. Denenip geri alınan: hedefin üstü engelliyse en yakın boş noktaya gitme (kutunun yüzleri kısa süre görülüp unutulunca robot kutunun çevresinde dolaşıyordu; harita güncelleme katmanıyla yeniden ele alınacak). **Robotta denenmedi.** Arka kör dilim için kalıcı çözüm arka ToF sensörleri (2× VL53L5CX, ilk araştırma raporu).
**30 Kasım (3), robotta:** açık alanda düz bir hedefte "Dönerken takıldı" yanlış alarmı. Takılma, gezginin istediği dönüş hızına göre ölçülüyordu; sürüş katmanı hızı kısıp yavaş artırdığı ve kızaklı teker yavaş döndüğü için gerçek dönüş istenenin %30'unun altında kaldı. Artık mutlak açı: 2 sn yerinde dönmesi istenip 6°'den az döndüyse takıldı sayılır (`STALL_S`, `STALL_MIN`).
**30 Kasım (4), harita güncelleme raporu uygulandı (K-023).** Robot kayıtlı haritada dolaşırken öğrenir:
- kalkan eşyayı (en az iki yönden 5 sn boyunca içinden ışın geçince);
- sonradan konan engeli (3 sn sabit görülünce);
- yalnız RealSense'in gördüğü alçak koliyi.

Bunları kendi katmanında tutar (`<harita>/harita_delta.npz`); yol bunlara göre bulunur. Konum güvenilir değilken, dönerken ya da konum yeni bulunmuşken yazmaz; nedeni Haritalama → **Harita değişiklikleri** kartında yazar. Kartta renkli alanlar ve **Haritaya işle** (eski harita `harita_v{N}.pgm` olarak saklanır) / **Sil** var. Konumlama her zaman kayıtlı haritayı kullanır.

Ulaşılamayan hedefte (duvar, raf içi, engelli ya da bilinmeyen yer) önizleme "Hedefe yol yok: …" der ve mavi **bakış** noktasını gösterir. "Git" denince robot oraya gider, hedefe döner, 6 sn bakar. Yol açıldıysa devam eder; açılmadıysa nedeniyle durur. Hedef duvarın / rafın içindeyse beklemeden söyler.

**Haritayı genişletme:** robotu haritanın dışına ya da gri (bilinmeyen) yerlere sürünce oraları da çizer; kartta **"Haritaya eklenecek yeni alan"** (mavi) artar. Haritaya işle haritayı büyütür, raflar yerinde kalır. Robot eski duvarların bir kısmını (ışınların ~dörtte biri) görmeye devam etmeli. Tamamen yeni yerde konum tutulamaz; önce yakın kısmı ekleyip işleyin, sonra ileri gidin.

Simülasyonda doğrulandı (17 test, canlı simülasyonda raf içi hedef); **robotta denenmedi.** Robotta denenecekler:
1. Bir sandalyeyi haritalayıp kaldırın, robotu çevresinde iki yönden gezdirin: kartta yeşil alan çıkmalı.
2. Yeni bir koli koyun: 3 sn'de turuncu olmalı.
3. Koli koyduğunuz yere hedef verin: bakış noktasına gidip "Hedefte engel var" demeli. Koliyi kaldırıp yeniden verin: gitmeli.
4. Jetson'da işlemci yükü (`top`): konum izleme iş parçacığı.
5. Haritanın kenarından dışarı doğru yavaşça sürün: mavi yeni alan çıkmalı; Haritaya işle'den sonra harita büyümeli, raflar yerinde kalmalı.

**30 Kasım (5), robotta: "Lab Koridor -1"de sürerken konum sık kayboluyordu.** Sebep enkoder yokluğu + uzun düz koridor: LiDAR koridor boyunca ilerlemeyi ayırt edemez; izleyici yalnız önceki eşleşmelerden hız tahmin ediyordu, koridorda bu sıfıra iniyor, konum geride kalıp kayboluyordu (sim: 24 m koridorda 22 m hata). Yapılan: sürüş katmanının ileri hızı tahmine katılır, tahmine 8 cm güvenle (`Tracker.feed(cmd=)`, `CMD_SIGMA`; dönüş hızı kullanılmaz, kızaklı teker yavaş döner) → aynı koridorda 2 cm; odada gerçek hız ±%30 farklıyken ≤ 4 cm. Ayrıca tek kötü tarama yeri dondurmuyor (son hızla ilerletiliyor), kayıp için noktaların %35'inden azının duvara oturması da gerekiyor, gösterilen yerde ışınların %65'i oturuyorsa kabul. Kayıpta günlüğe puan ve oturan nokta oranı yazılır (`journalctl -u depogoz | grep "Konum kayboldu"`). **Robotta denenmedi.** Not: aynı gün robotta iki kez Haritaya işle yapıldı (171 + 8 hücre yeni engel); konum kayarken öğrenildiyse harita bozulmuş olabilir, yedekler `harita_v1.pgm`, `harita_v2.pgm`.

**30 Kasım (6) (Ömerhan), stok listesinden göz bulma (K-024):** Görev göz bildirmiyor ve raf etiketi okunmuyorsa kod stok listesindeki gözüne yazılıyordu; aynı ürün birden çok gözde kayıtlıysa göz veritabanı sırasına göre seçiliyordu. Artık tahmin yok: karedeki öteki kodlar tek bir aday gözü gösteriyorsa ona, yoksa okuma konumsuz. Stoktan bağlanan okuma "doğrulandı" değil **"okundu"** ("yeri stok listesinden alındı, doğrulanmadı"); bir göz ancak her kodu görev/operatör ya da raf etiketiyle de görüldüyse doğrulanır. Çekimlere `captures.location_source` sütunu eklendi (eski veritabanına açılışta kendiliğinden eklenir). Haritalı tam tur etkilenmez. Testler: `tests/test_stok_eslestirme.py` (9). **Doğrulanmadı:** robotta.
**30 Kasım (6), robotta ilk başarılı tam tur, KALINAN YER.** Lab'da yeni küçük haritalar çıkarıldı. Raflar üst üste: R1 0–1,48 m (kameranın altında, "görülmüyor"), R2/R3 1,48–2,23 m (Kamera 1'in bandı, 1,86 m'de). QR telefon ekranında.
- **Çalışan:**
  - Tur rafa gitti, göze 2,4–6 cm ile vardı, çekip kodu okudu ("Kutu-1"; görev kaydında 1 çekim, 1 kod).
  - Okuma testinde aynı QR %100; odak hesabı (0,74 m) ölçülen kamera–raf mesafesiyle (~0,75 m) uyuşuyor.
  - Pi kamera ajanı 1.2.1 kuruldu (`/opt/depogoz-cam`).
- **Bugün yapılanlar (hepsi Jetson'da, 271467e):**
  - Enkodersiz izlemede sürüş komutunun ileri hızı tahmine katılıyor (koridorda konum kaybı).
  - Yerinde dönüşte en az motor gücü (`spin_min_duty`, 0,45).
  - Tur gözlerinde 5 cm kabul (gereksiz yeniden yaklaşma yok).
  - Pi ajanında otomatik odakta 4 sn sınırı: kamera donuyordu; `AF_TRIGGER ... not Auto` sonrası `autofocus_cycle()` sonsuza dek bekliyordu.
  - Tur bitişte haritanın başlangıç noktasına (0, 0, 0) dönüyor; yol yoksa turun başladığı yere.
  - Görevin konum sorunu mesajı haritaya göre (eskiden yanıltıcı "ROS 2 köprüsü").
- **Açık sorunlar, önem sırasıyla:**
  1. **Motor rölesi kendi kendine kapanıyor (S-012), en önemlisi.**
     - Yerinde dönüş başlarken motor akımı 5,6 A'ya fırlıyor, sonra 0'a düşüyor; normal 1,8–3,7 A.
     - Röle (uzaktan kumandalı modül, S-011) düşüyor ve butona basılana kadar motorlara güç gitmiyor. Sürüş kaydında komut %45, akım 0 A. Yazılım bunu "Dönerken takıldı: görülmeyen engel" diye bildiriyor.
     - Aynı anlarda **sürüş kartı ve LiDAR'ın USB bağlantısı da koptu** (18:55:42–53): gerilim düşüşü mantık tarafını da etkiliyor.
     - Yapılacak: röle modülünü ve USB hub'ı motor hattından ayrı, kararlı bir hattan besleyin ya da modülün beslemesine 1000–2200 µF kondansatör ekleyin. Dönüş başında bobin / modül gerilimini multimetreyle ölçün. Topraklamayı kontrol edin. Modülde "güç kesilince durumu hatırla" ayarı varsa açın.
     - Yazılımda yapıldı (30 Kasım gece, Ömerhan): kart bir tarafta ≥ %25 güç uyguladığı hâlde iki motorun akım tepesi 0,6 sn boyunca 0,2 A'nın altındaysa "Motor gücü kesildi (röle düşmüş olabilir)" denir. Görev **duraklatılır, bitirilmez** ve robot durur. Bu, gezginin 2 sn'lik "Dönerken takıldı" kararından önce gelir. Röleye basıp "Sürdür" denince görev kalınan yerden devam eder; güç hâlâ yoksa yeniden duraklar. Uyarı akım yeniden görülünce kalkar. Kabinde ve Sürüş sayfasında "MOTOR GÜCÜ KESİK" yazar, olay akışında hata olarak görünür. Akım ölçmeyen kartta (firmware < 1.1) bu denetim çalışmaz. Eşikler `runtime.py`'de (`POWER_CUT_*`). Simülasyon artık akım bildiriyor ve `world.power_cut` ile röle düşmesi taklit ediliyor. Testler: `test_runtime.py` (2). **Robotta denenmedi:** eşikler gerçek akım ölçümüne göre ayarlanmalı (düz sürüşte düşük güçte 0,2 A'nın altına iniyor mu, sürüş kaydından bakın).
     - Geçici: Ayarlar → Robot → "Yerinde dönüşte en az güç" 0,35, "Dönüş ivmesi" 1,0.
  2. **Tur kendi kendine bitti:** başlangıca dönerken iki kez "Dönerken takıldı" (2 sn'de 4,3° / 7,4°). Hem harita başlangıcına hem turun başladığı yere dönüş başarısız oldu, görev "Tamamlandı" ile kapandı. Sebep 1. madde; ayrıca sarı hissedilebilir zemin şeritleri dönüşü zorlaştırıyor olabilir.
  3. **Okuma yavaş:** rafa varıştan çekimin bitmesine ~24–30 sn (18:57:10 → 18:57:34).
     - Olası sebepler: 16 MP çekimin Pi'de alınması ve 2,4 GHz Wi‑Fi'dan aktarılması (LINK 143 ms görüldü); Jetson'da çözücünün bütün aşamaları; okunamazsa otomatik odak + yeniden çekim.
     - Yapılacak: çekim, aktarım ve çözme sürelerini ayrı ayrı ölçüp günlüğe yazmak; kod önizlemede zaten görüldüyse çözücüyü o bölgeye sınırlamak; gerekirse 8 MP ya da kırpılmış çekim.
  4. **Ekranda okuma anı belli değil:** çekim sürerken sayaç 0 kalıyor, operatör takıldı sanıyor. Turda "çekiliyor (x sn)", "çözülüyor", "okundu: Kutu-1" gibi canlı adım ve son okunan kod gösterilmeli.
  5. **Konum arada kötüleşiyor gibi** (operatör gözlemi, ölçülmedi). Konumlama araştırması sürüyor: `docs/ARASTIRMA_PROMPTU_KONUMLAMA_2.md`.
  6. R1 kameranın altında kalıyor: direk ya da kamerayı alçaltmak gerekiyor.

**5 Aralık (Ömerhan), okuma süresi parçaları ve deney kaydı.** Hepsi simülasyonda ve testlerle doğrulandı, **robotta denenmedi.**
- **Okuma süresi parçalara ayrıldı (açık sorun 3 için ölçüm):** Pi kamera ajanı **1.3.0** tam çekimde `X-Capture-Ms` (kamerada geçen), `X-Sensor-Ms` (kip değişimi + pozlama) ve `X-Encode-Ms` (JPEG) başlıklarını gönderir. Jetson isteğin tamamını ölçüp aradaki farkı **aktarım** (Wi‑Fi) sayar; çözme, bulanıkta yeniden çekim ve yeniden odak ayrı ölçülür. Her çekimde günlüğe tek satır düşer (`journalctl -u depogoz | grep "Okuma süreleri"`), çek-ve-oku sonucunda `timing` alanı var. Eski ajanda yalnız toplam bilinir. **Robotta yapılacak:** Pi'lere ajanı yeniden kurun (`pi/kur.sh`), bir tur atın, günlükte hangi parçanın 24–30 sn'yi yediğine bakın.
- **Deney kaydı (rapor için):** her görev bitince sonucuna `metrics` yazılır: süre (etkin / duraklama), yol, göz (çekilen / atlanan, göz başına sn), çekim sayısı, okuma oranı (kod okunan çekim / çekim), robotun çekim için beklediği süre, okuma parçalarının ortalaması, hassas varış hatası (cm, °), simülasyonda anomali yakalama ve o anki ayarlar (tur kipi, hız, rafa uzaklık, kod türleri, kameraların odak / pozlama / kazancı). Taramalar sayfasının altında **Deney kaydı** tablosu, satıra not ("R2 rafı, pozlama 1000 µs"), **CSV indir** (`/api/missions/metrics.csv`, `;` ayraçlı, ondalık virgül, Excel'de Türkçe açılır). Not görev bittikten sonra yazılmalı (sürerken yazılan not bitişte silinir). Ölçütler yalnız bundan sonraki görevlerde var.

**5 Aralık akşam (Ömerhan), canlı okuma, tur bitişi, tarama raporu, `depogoz doctor`, GitHub Actions.** Simülasyonda ve testlerle doğrulandı, **robotta denenmedi.**
- **Turda canlı okuma:** çekim sürerken Sürüş sayfasındaki görev kartında aşamalar (Çekiliyor → Çözülüyor → Kaydediliyor, geçen sn) ve son okunan kodlar (koli kodu ve işlendiği göz, okuma süresi) görünür; üst çubukta da "Tam tur · çözülüyor (3 sn)". `capture_and_read(on_stage=…)`, görev durumunda `reading` ve `last_read` alanları. Sayaç 0'da kalınca robotun takıldığı sanılmasın diye.
- **Tur bitişi (açık sorun 2):** başlangıca (harita başlangıcı ve turun başladığı yer) dönülemezse görev "Raflar tarandı, başlangıca dönülemedi: … Robotu elle geri götürün." mesajıyla ve uyarı düzeyinde biter; sonuçta `home: {ok: false, target, message}`. Atlanan göz varsa "Tamamlandı (2 göz atlandı)". Genel bakışta "Son tur başlangıca dönemedi" maddesi.
- **Tarama raporu (PDF):** tarama ayrıntısında **PDF rapor**: tek sayfa; eksik koliler (başka gözde bulunduysa yazar), yanlış yerdeki koliler (stokta başka gözde beklenen), kayıt dışı koliler, okunamayan gözler, özet kutuları. "Yazdır / PDF" tarayıcının yazdırma penceresini açar, hedef "PDF olarak kaydet". `GET /api/scans/{id}/report`. Gerçek yazdırma penceresi denenmedi (görünüm tarayıcıda denetlendi).
- **`depogoz doctor`:** Jetson'da tek komutla servis, API, git sürümü, disk, veritabanı, kip, kameralar, USB seri (sürüş kartı, LiDAR), RealSense ve her Pi (erişim, ajan sürümü, sıcaklık, düşük voltaj uyarısı, kamera hatası) denetlenir; sorunlu satırın altında ne yapılacağı yazar, sorun varsa 1 ile çıkar (`--json`, `--url`, `--dinle`). Seri portları açmaz, servis çalışırken kullanılabilir. Jetson'da denenmedi (Windows'ta simülasyon kipinde çalıştırıldı).
- **GitHub Actions (`.github/workflows/denetim.yml`):** her push'ta ve çekme isteğinde GitHub'ın sunucusunda (Ubuntu, Python 3.10) `pytest` + `ruff check`, ayrıca arayüzde `npm ci`, tip denetimi ve derleme. Yalnız belge / mekanik değişen push'larda çalışmaz. Sonuç commit'in yanında ✓/✗.
- **Eski düşen test düzeltildi:** `test_tam_tur_akarak.py::test_sweep_stops_at_every_bay…` akarak taramanın hassas kipten 3 kat hızlı olmasını istiyordu; testin yazıldığı commit'te de düşüyordu (rafa gidiş süresi iki kipte de sayılıyor, raf 4 gözlü: ölçülen 2,3–2,5 kat). Eşik 2 kata indirildi, açıklama teste yazıldı. Güvenlik testi değil.

**6 Aralık (Ömerhan), koli kodu biçimi (K-025).** Artık yalnız `KL-` ve rakamlardan oluşan kodlar koli sayılıyor (Ayarlar → Tarama → Koli kodu biçimi, varsayılan `KL-\d+`). Kolideki kargo barkodu, kargo QR'ı ve üretici barkodu çelişki ya da kayıt dışı koli yaratmıyor; taramada **Yok sayılan kodlar** listesinde, PDF raporda ve CSV'de ayrı görünüyor. Raf etiketleri etkilenmez. Testlerle ve simülasyon arayüzünde doğrulandı, **robotta denenmedi.** **Dikkat:** robot başında telefon ekranındaki "Kutu-1" gibi deneme kodları artık sayılmaz; KL- biçiminde basın ya da ayarı geçici boşaltın. Veritabanına `observations.ignored` sütunu eklenir (sunucu açılırken kendiliğinden).

**6 Aralık (2), belgeler.** Belgeler (GUNCEL_DURUM, DURUM_VE_PLAN, bu notun başı) robotun gerçek durumuna göre güncellendi.

**6 Aralık (3), KL numarası ürünü gösterir; adet sayımı izdüşümle (K-026).** Önce yanlış anlaşılıp "KL koliye özel" yazılmıştı, doğrusu: KL numarası ürünü gösterir, aynı üründen 32 koli varsa 32'sinde de aynı kod yazar ve tarama 32 ayrı koli saymalıdır. Yazılan:
- `services/izdusum.py`: robotun konumu + kameranın takılışı + görüş açısıyla her kodun raf yüzündeki yeri (rafın başından uzaklık, yükseklik) ve düştüğü göz. Komşu gözün kolisi kendi gözüne yazılır.
- Aynı kodun okumaları raf yüzünde 0,15 m'den yakınsa aynı koli (ayar: Tarama → Aynı koli sayılma uzaklığı), uzaksa ayrı koli. Gözdeki adet stoktaki adetle (`quantity`) karşılaştırılır: `observations.counts`, `count_diff`; PDF raporda "Ürün sayımı" ve "Adet farkları", CSV'de `sayılan_adet`.
- Çözücü aynı metni bir karede artık yalnız aynı yerdeyse tekler (yan yana aynı kodlu koliler ayrı kalır).
- Simülasyon gözlere stoktaki adet kadar koli çizer (en çok 6).
- Konum güvenilir değilse eski yol: kod kameranın baktığı göze yazılır.

Birim testleri ve simülasyonda doğrulandı (aynı kodlu 3 koli 3 sayılıyor, göz iki kez çekilince 6 olmuyor), **robotta denenmedi.** Robotta yapılacak: kamera yüksekliği, dikey görüş açısı, Kameralar → "Bakış açısı sapması", `robot.mast_x_m` ve gövde genişliğini ölçüp girmek; bir gözde aynı KL'li 2–3 koliyle tam turda adedi kontrol etmek. Veritabanına `observations.counts / count_diff` ve `code_reads.along_m / height_m` sütunları eklenir (sunucu açılırken kendiliğinden).

Sonra sıradaki yazılım işi: arayüzde "bu göze git", direk hız zarfı, RPP, YOLO ile insan algılama.

Dallar: yazılım ve donanım doğrudan **`main`**'de ilerler; mekanik (direk) **`ozellik/direk-sigma`**'da, ayrı sohbette, `main`'e katılmaz. Jetson'a gönderme (Mac robot ağındayken, depo kökünden):
```bash
git push ssh://depogoz_fc@depogoz.local/home/depogoz_fc/bitirme main:refs/remotes/mac/main
ssh depogoz_fc@depogoz.local 'cd ~/bitirme && git merge --ff-only mac/main && git log --oneline -1'
cd web && npm run build && rsync -a --delete dist/ depogoz_fc@depogoz.local:bitirme/web/dist/
```

### 22–26 Kasım'dan kalan notlar (bir kısmı eskidi: Pi ajanı robotta 1.2.1, Jetson `main`'de; bugünkü durum en üstte)

22–25 Kasım işleri `ozellik/sade-ayarlar` dalında yapıldı (26 Kasım'da `main`'e alındı). Bu dal `ozellik/pi-kapat`'ın üstündedir (içinde `ozellik/pi-hat-kanal` da var). **Jetson bu dalda çalışıyor** (22 Kasım 21:21'de gönderildi, servis yeniden başlatıldı; testler Jetson'ın Python 3.10'unda geçti, kayıtlı ayarlar yeni kodla okunuyor). Bu dalda neler var: aşağıdaki "Ek 8" ve "Ek 7". Robotta hâlâ yapılacak: Ayarlar → Derinlik kamerası → Kare hızı 30 (kayıtlı değer 15), Robot sayfasına gerçek ölçüler.

**Pi (`depogoz-pi1`, Pi 4, modemde `192.168.1.217`, kullanıcı `depogoz`) açılınca, sırayla:**
1. Pi iki kez gücü kesilerek kapandı (pil bitti). Önce sağlam mı bak: `ssh depogoz@depogoz-pi1.local 'vcgencmd get_throttled; rpicam-hello --list-cameras; systemctl is-active depogoz-cam'` → `throttled=0x0`, `imx519 [4656x3496]`, `active`.
2. Yeni ajanı (1.2.0, `/api/shutdown`) kopyala ve kurulumu yeniden çalıştır (Mac'te depo kökünden):
   ```bash
   scp -r pi/* depogoz@depogoz-pi1.local:~/depogoz-pi/
   ssh -t depogoz@depogoz-pi1.local 'cd ~/depogoz-pi && sudo ./kur.sh cam1 --hat-kanal 2'
   ```
   Bu, otomatik odak dosyasını ve **kapatma iznini** (`/etc/sudoers.d/depogoz-cam`) de kurar.
3. Denetim: `curl -s http://depogoz-pi1.local:8080/api/status` → `"version": "1.2.0"`, `"hat_channel": 2`, `focus.supported: true`.
4. Jetson'da kapatmayı dene: Jetson'ın **güç tuşuna** bas. Önce Pi'nin yeşil ışığı sönmeli, sonra Jetson kapanmalı. (Jetson'da `depogoz-pi-kapat` birimi kurulu ve etkin.)
5. DepoGöz → Ayarlar → Kameralar: **Kamera 1 yan Sağ, yükseklik ~2000 mm** (ölçülünce düzelt); **Kamera 2–4 devre dışı** (bağlı değiller, her çekimde hata sayıyorlar).
6. QR testi: Kameralar → cam1 → Otomatik odakla → Çek ve oku; 30 cm / 50 cm / 1 m. Sonra raf ya da duvardaki QR etiketleriyle koridor taraması.

**Bilinenler / dikkat:**
- Pi'nin gücünü çalışırken çekme: önce `sudo poweroff` (ya da Jetson'ı kapat, Pi'yi o kapatır). Bir SD kart böyle bozuldu.
- HAT'ten gelen şerit kablo Pi'de **CAMERA** yuvasına (mikro HDMI'lar ile ses jakı arası) takılmalı; DISPLAY'e takılıyken hiçbir şey görünmüyor.
- Pi'de `config.txt`'de `dtoverlay=camarray-guc` satırı var (kamera güç hattını sürekli açık tutar, hata ararken eklendi). Gerekmiyor, zararsız; kaldırmak istenirse satırı silip yeniden başlat.
- Pi'de saat yanlış (modemin interneti yok); kamerayı etkilemez.
- Koridor taramasında sürüş kartı iki kez kısa süre sustu ve bir kez "LiDAR verisi kesildi" ile duraklandı; ikinci denemede olmadı. Tekrarlarsa: `journalctl -u depogoz | grep -E "Sürüş kartı|LiDAR"` ve aynı anda Arduino'nun kendiliğinden yeniden başlayıp başlamadığı (motor gürültüsü/besleme) incelenmeli.
- Jetson'da kalıcı günlük yok (`journalctl -b -1` çalışmıyor); kapanıştaki `pi-kapat` çıktısı sonradan görülemez. İstenirse `/var/log/journal` açılır.

## Ek 13 (25 Kasım akşam): haritada konum ve otonom hedefe gidiş; ilk gerçek haritalar

- **Gerçek haritalama çalıştı (enkodersiz, robotta):** aynı odada iki harita: 22,1 m / 17 döngü / başa dönüş 1,7 cm 0,41°; 20,4 m / 9 döngü / 4,2 cm 0,01°. İkisi birbirine uyuyor. Yer: laboratuvar, ~9 × 12 m, eşyalı.
- **Haritada konum:** `slam.Tracker` (harita değişmez). Yer bütün haritada aranır; birbirine benzeyen yerler ayırt edilemezse operatörden yer istenir. Kaydedince o haritada izlemeye geçilir (`haritaci` durumu "izliyor").
- **Otonom hedefe gidiş:** `robot/gezgin.py`: 10 cm ızgarada A* (bilinmeyen yere girilmez), saniyede bir yeniden plan, 2 sn aynı yerde duran yeni engelin çevresinden dolanma, yol kapalıysa 30 sn bekleme. Kaynaklar LiDAR + RealSense. Durur: operatör sürüşü devralınca, acil duruş, LiDAR ya da **RealSense kesilince** (bu kipte şart), konum 8 sn kayıpsa, ilerleyemezse. Sunucudaki engel koruması bağımsız çalışır. En çok 0,35 m/s; Ayarlar'daki otonom hız ve dönüş geçerli.
- **Arayüz:** Haritalama sayfasında "Bu haritada konumlan" → haritaya dokun → yol önizleme → **Git** / **DUR**; "Robotun yerini göster" (bas-sürükle). Kabinde tuşlar monitörün alt çerçevesine gömüldü (RADAR, HARİTA, HARİTALA, OTONOM); otonomda joystick robotun hareketini gösterir, engel ışıkları eskisi gibi yanar.
- **Hangi harita:** `track` harita kimliği verilmezse robot hangi haritada olduğunu kendisi bulur (uyum ≥ %75; aynı yerin haritaları arasında en yenisi). Kabinde HARİTA tuşu harita seçme ekranını açar (ikinci basışta değiştirir); OTONOM açık harita yoksa otomatik bulur.
- **Başlangıca dönüş:** haritanın sıfırına, başlangıç yönüyle (`goto` `yaw`). Kabinde OTONOM → BAŞA DÖN, sayfada "Başlangıca dön". Varış payı 12 cm, 4°.
- **Uçlar:** `/api/mapping/track|untrack|plan|goto|stop`.
- **Düzeltme (25.11):** harita silme 204 döndürüyor, arayüz boş gövdeyi JSON sanıp hata gösteriyordu; silme aslında oluyordu. Laboratuvarın iki haritası bu sırada robottan silindi; kopyaları Emre'nin Mac'inde `var.nosync/harita-yedek/` içinde.
- **Doğrulandı:** 22 test; simülasyonda kabinden uçtan uca (haritala → kaydet → hedefe dokun → git → varış). **Robotta denendi (25.11, laboratuvar):** haritada konum izleme, hedefe gidiş (1–2 m) ve başlangıca dönüş çalıştı; operatör başlangıca dönüşte 2–3 cm fark gördü (göz ölçüsü, tekrarlanmadı). **Doğrulanmadı:** uzun yol, yolda insan/yeni engel, dar alanda yerinde dönüş, camlar.
- **Yerinde dönüş (26 Kasım):** önceden robotun çevresindeki bütün daireye bakılıyor, içinde 3 nokta varsa beklenip duruluyordu (demoda duvar dibinde "Dönüş alanında engel var" ile sonsuza dek bekledi). Artık gövde dikdörtgeni gereken açı kadar adım adım döndürülüp yalnız süpürülen alana bakılıyor (LiDAR + gövde yüksekliğinde RealSense); kısa yön kapalıysa uzun yön deneniyor (gövde merkezinden dönen dikdörtgen olduğu için çoğu zaman aynı alanı süpürür). İkisi de kapalıysa 10–20 cm ileri ya da geri kıpırdayıp oradan dönüyor (hedefte en çok 4 kez; kıpırdama ilerleme sayılmaz). **Geri yalnız LiDAR arkayı görüyorsa** (`_rear_visible`, görüş ≥ 300°) gidilir: gerçek LiDAR 270° olduğu için robotta geri kıpırdama devreye girmez, yalnız ileri. Varış noktasında yön düzeltirken kıpırdanmaz (konum bozulmasın). Testler: duvara 8 cm kala dönük (arka görünürse geri çekilip varır, görünmezse geri gitmez, 20 sn sonra bırakır), köşe, yanda duvar, 0,82 m koridor (değmeden bırakır). **Robotta denenmedi.** Kapalı yolda vazgeçme artık daha geç (bir senaryoda ~48 → ~84 sn), çünkü robot dönebildiği için yol aramayı sürdürüyor.
- **Raflar haritaya (27 Kasım, K-018):** Haritalama sayfasında kayıtlı harita açıkken (ya da robot o haritada konumluyken) **Raflar** kartı → "Rafları haritaya yerleştir": depo düzenindeki raflar mavi plan olarak çizilir; plandan bir köşeye, sonra o köşenin haritadaki yerine dokunulur, ikinci köşe için de aynısı; plan haritaya oturur, oklarla 5 cm / 0,5° ince ayar, **Kaydet**. Dönüşüm haritanın `bilgi.json`'unda `depo` (`PUT/DELETE /api/mapping/maps/{id}/depo`). Ölçek farkı %3'ü aşarsa uyarı (raf ölçüleri yanlış). Robot bu haritada konumluyken (`runtime.map_depo()`): tam tur izinsiz başlar ve her gözün önüne gezginle gider (`missions._map_goto`, hassas yaklaşma dahil), gidilemeyen göz atlanır (olay), hepsi atlanırsa görev düşer, LiDAR / RealSense / konum kaybında düşer; başlangıca hassas döner. Görev parametreleri: `racks` (raf kodları), `location` ("A01-2-3": yalnız o göze gidip çeker). Gerçek robotta dijital ikizdeki konum haritadan gelir (`pose_ref: "harita"`); durumda `map_tour`. **Doğrulandı (simülasyon):** testler (`tests/test_raf_haritasi.py`: her göz 3 cm / 2,5° içinde, başlangıca 3 cm, çarpışma yok; tek göz; API); arayüzde döndürülmüş sanal haritada iki noktayla yerleştirme (gerçek dönüşümden 0,5 / 1,3 cm, 0,08° fark), konumlanma (%100 uyum), tam tur (her göze 0,1–0,7 cm). **Doğrulanmadı:** gerçek robotta; gerçek LiDAR haritasında raf köşesinin seçilebilirliği; arayüzde "bu göze git" düğmesi yok (yalnız API'de `location`); direk yüksekliği katlara göre ayarlanmıyor.
- **Hassas yaklaşma (27 Kasım, yapıldı):** varışta yön istenen hedeflerde (başlangıca dönüş; `goto` `yaw`) robot önce hedefin 50 cm gerisine (kapalıysa 35 / 25 cm; gerisi duvarsa yandan ya da önden) gidip yönünü oturtur, son parçayı 0,035–0,07 m/s'de düz ve yan sapmayı düzelterek gider, yönü 1,5° içine getirir, 0,6 sn durup konumu ortalayarak farkı ölçer. Fark 2 cm'den büyükse bir kez yeniden yaklaşır. Fark mesajda (`Hedefe varıldı (fark 0,9 cm, 0,5°)`, kabin ve Haritalama sayfası gösterir), durumda (`arrival`: pos/along/side cm, yaw°, deneme) ve günlükte. Yönsüz hedeflerde 12 cm payı aynı, mesajda fark yazıyor. Simülasyon (±5 mm konum titreşimi, %5 teker hatası, yana kayma; 8 gidiş): eski ortalama 11,5 cm / 3,5°, yeni 0,8 cm / 0,7° (en çok 0,9 cm, 1,4°). **Robotta denenmedi:** çok düşük hızda (0,035 m/s, `min_pwm` 45) motorların dönüp dönmediği, kızaklı tekerle küçük yön düzeltmesinin titreşip titreşmediği ve gerçek konum tahmininin titreşimi bilinmiyor; ölçülen fark konum tahminine göredir, metreyle de doğrulanmalı.
- **K-013 ile ilişki:** bu gezinme ROS'suzdur; Nav2 yolu (K-008/K-013) duruyor, haritalar ROS biçiminde. Ekip kararı gerekir.
- **Sürüş kaydından tam güçte hız ~0,29–0,37 m/s** (12 V regülatörle, iki haritalamanın yolu / güç·süre). Ayardaki 0,6 yanlış; metreyle ölçülüp girilmeli.

## Ek 12 (25 Kasım): haritalama (enkodersiz de çalışır), robot kamerasıyla canlı okuma

- **Haritalama:** elle sürerken LiDAR'dan 2B harita. `robot/slam.py` (tarama eşleştirme: kaba arama + Gauss-Newton, doluluk ızgarası, düz koridor algılama, bitince döngü kapatma + poz grafiği; yalnız numpy), `robot/haritaci.py` (ayrı iş parçacığı, oturum, kayıt), `api/haritalama.py` (`/api/mapping/*`). Arayüz: **Haritalama** sayfası ve kabinin büyük ekranında RADAR / HARİTA / HARİTALA tuşları. Kaynak: LiDAR + enkoder (enkoder yoksa kendiliğinden yalnız LiDAR) ya da yalnız LiDAR. "Yalnız enkoder" 26 Kasım'da kaldırıldı (enkoder ilk aşamada takılmıyor). Kabin hep "LiDAR + enkoder" ile başlatır, seçim sormaz; enkodersiz robotta bu yalnız LiDAR demektir.
- **Kayıt:** `<veri>/haritalar/<kimlik>/` (`harita.pgm` + `harita.yaml` ROS map_server biçimi, `harita.png`, `bilgi.json`); sayfadan zip indirilir. Haritalama robotu hareket ettirmez.
- **Ölçüm (sahte ortam, 0,25 m/s, kayan teker):** depo: harita ortalama hata ~11 cm (70 m tur), başa dönüş ~2 cm; kapı girintili 21 m koridor: ~6 cm; yanda yürüyen insanla depo ~16 cm. **Özelliksiz dümdüz koridorda enkodersiz tutmuyor** (metrelerce hata; uyarı çıkar), enkoderle ~0,5 m. Gerçek LiDAR'la **denenmedi**.
- **Sınırlar:** harita ve konum yalnız oturum içindir; kayıtlı haritada konum bulma (AMCL / Nav2) bağlanmadı. Raf hizalama ve 3B ikizde gösterme yapılmadı.
- **Okuma testi → Robot kamerası:** Pi'den canlı okuma, okuma oranı, elle odak (HTTPS gerekmez). 25 Kasım'da robotta telefondaki QR %100 okundu. **Pi'de otomatik odak çalışmıyor** ("no AF algorithm"; `kur.sh` ile `imx519_af.json` kurulmalı) ve denenince kamera 15 sn kilitleniyor.
- **Motor beslemesi:** regülatör 12 V veriyor (kullanıcı, 25 Kasım); hız bu yüzden düşük. Motor etiketi ve regülatörün neleri beslediği öğrenilmeden yükseltilmemeli (LiDAR 12 V, Uno VIN sınırı).

## Ek 11 (25 Kasım): enkoderler Pico ile çalışıyor (K-016)

- **Donanım:** Raspberry Pi Pico WH (RP2040); sol ön ve sağ ön enkoder, her sinyalde bölücü. Bağlantı ve ölçümler: [pico/ENKODER.md](pico/ENKODER.md). Pico şu an Mac'te denendi; **robotun Jetson'ına takılmadı**.
- **Yazılım:** `pico/main.py` (MicroPython, PIO ile 4× sayım, 50 Hz), `backend/envanter/robot/encoder.py` (`PicoEncoder`), odometri `runtime._odometry` (epoch ile Pico yeniden başlarsa konum sıçramaz; 32 bit taşma `wrap_delta`), Cihazlar'da "Enkoder sayacı (Pico)". Ayarlar: `encoder_source` (pico/drive), `encoder_port`, `encoder_invert_left/right` (sağ ters, robotta ölçüldü), `encoder_ticks_per_rev` artık 10 milyona kadar.
- **Güvenlik:** motorlara bir şey göndermez. Veri 0,3 sn'den eskiyse konum komut tahminine döner ve otonom görev duraklar.
- **Pico'nun portu** USB kimliğiyle (`2e8a`) ayrılır; sürüş kartı ve LiDAR onu yoklamaz.
- **Doğrulandı:** Pico kendi ürettiği sinyalde 2 milyon kenar/s; sol ve sağ enkoder elle çevrilerek; sunucunun okuyucusu gerçek Pico ile (47–50 Hz, bozuk satır 0); program durdurulmuş Pico'yu yeniden başlatma.
- **Doğrulanmadı:** motor çalışırken sayım (parazit), Jetson'da çalışma, 2 m ileri-geri ve tam tur ölçümü, ayarlanacak sayım değeri robotta girilmedi (`encoder_ticks_per_rev` = 0).
- **26 Kasım: ilk aşamada enkoder takılmıyor** (danışman istemedi; duruma göre sonra). Robot enkodersiz çalışır: `encoder_ticks_per_rev` = 0 iken kod enkoderi hiç okumaz, haritalama ve otonom gidiş yalnız LiDAR (+ RealSense) ile robotta çalıştı. Kod ve Pico hazır duruyor.
- **Takılırsa:** Pico'yu Jetson'a tak → Ayarlar'da 1269350 gir → tekerler havada sür → 2 m testi. Sonra RealSense'in Nav2 maliyet haritasına girmesi, AprilTag ile park ve konum, haritalama.

## Ek 10 (23 Kasım gece): Robot sayfasında bataryalar, ön koruma ve plaka; batarya ölçümü

- **Robot sayfası:** bataryalar listesi (ad, hücre sayısı, yer, ölçü, enine; ekle/sil), ön koruma (öne iki kısa çubuk + lastikten lastiğe çubuk) ve plaka. Ayarlar: `robot.batteries`, `robot.front_bumper`. Batarya 1: 14 × 6,5 × 4,3 cm (şişman), Batarya 2: 16 × 4,7 × 4,8 cm (uzun, Jetson'a bağlı). **Yerleri varsayılan, ölçülüp girilecek.** Plaka ve çubukların yüksekliği de varsayılan.
- LiDAR'ın tarama düzlemine denk gelen bataryanın noktaları da atılır (`mask_posts`). Ön koruma yalnız çizimdir: engel koruması `robot_length_m`'ye bakar; **gövde boyu ön koruma dahil ölçülüp girilmeli**, yoksa durma mesafesi öne taşan parça kadar kısalır.
- **Kule iki dik profil** (2 cm): öndeki LiDAR'ın arkasında (`mast_x_m`), öteki `mast_gap_m` (varsayılan 11,25 cm, kullanıcının isteği) geride. LiDAR platformun üstündeyse bu profillere düşen noktalar atılır. Robotta kayıtlı (23 Kasım gece): LiDAR ileri 6 cm, yükseklik 57 cm; RealSense ileri 10, yükseklik 40, eğim 14,42°; teker çapı 18 cm. **LiDAR yükseldi: RealSense koparsa alçak engel görülmez; "RealSense yoksa otonom sürme" şartı henüz yazılmadı.** En dış genişlik 52 cm olarak düzeltildi (iz 44 + teker 8).
- **Görüş alanları** modelde noktalarla: LiDAR turuncu (kör dilim kırmızı), RealSense derinlik (87° × 58°) camgöbeği, zemine kadar; sol üstten kapatılır. Çizilen uzunluk temsilidir (LiDAR 0,6 m, kamera 0,8 m). Raf kameraları modelden kaldırıldı.
- **Elle sürüş ivmeleri:** Ayarlar → Robot ve sürüş → Kalkış ve duruş: `manual_accel_mps2` (yeni, 0,6) ve `release_decel_mps2` (1,0; artık otonom ivmeden küçük de olabilir, en az 0,4). Fren (engel, kısmi yavaşlama) `accel_mps2` × 3 olarak aynı kaldı. Robotta denenmedi.
- **Batarya gerilimi ölçülemiyor:** Jetson yalnız 5 V girişini, Pi 4 yalnız düşük voltaj uyarısını görüyor. Plan: Pico'nun ADC'si ile gerilim bölücü, sürüş ekranı ve ana sayfada gösterge (yapılmadı).
- **Kullanıcının multimetre ölçümü (kesin değil):** uzun batarya 23–23,1 V (6S için ~%55). Şişman batarya 16,2 V: 6S ise aşırı boşalmış/bozuk (2,7 V/hücre), 4S ise dolu (4,05 V/hücre). Etiketi ve denge soketi hücre hücre ölçülmeden şarj edilmemeli, kullanılmamalı.
- Arayüz simülasyonda denendi; kod Jetson'a gönderildi (23 Kasım gece).

## Ek 9 (23 Kasım akşamı): sürüş tuşları, genel bakış, envanter (WMS), veri biçimleri, canlı kamera okuma

- **Sürüş:** İLERİ↔GERİ sürerken de değişir (sunucudaki engel kalktı; robot ivme sınırıyla yavaşlayıp döner). 60 sn sürülmezse yön N'e döner (`runtime.GEAR_IDLE_S`, görev sürerken dokunulmaz). Boşluk: acil dur; 0,5 sn içinde iki kez: acil duruşu kaldırır (yetki sunucuda, `teleop.ts`).
- **Genel bakış:** robot/donanım ayrıntısı kalktı. Durum kutuları (tıklayınca envanter o duruma süzülür, `#envanter/<durum>`), "Dikkat gerektirenler" (acil duruş, pil, bağlantı, kopuk cihaz, sorunlu gözler; önem sırasıyla), raf haritası, son taramalar, olaylar.
- **Üst çubuk:** robot durum hapı artık yalnız durum (Sürüş kısayolu değil).
- **Dijital ikiz:** yan panelde iş listesi (göz/koli kodu arama, Sorunlu / İnceleme / Tümü), göz ayrıntısında "Sonraki sorun →".
- **Envanter:** "Gözler" (varsayılan; raf, kat, beklenen/okunan, fark, durum, inceleme; raf ve durum süzgeci, satırdan Onayla/Düzeltildi) ve "Koliler" görünümü. Dışa aktar menüsü ve "Biçimler ve sütunlar" penceresi.
- **Veri biçimleri:** `services/veri_bicimleri.py` tek tanım; `GET /api/formats`, `GET /api/export/{stok|goz_durumu|sayim_farki}.csv?warehouse_id=&ayrac=;|,|tab`. İçe aktarma WMS başlık karşılıklarını tanır (bin, sku, barcode, qty…). Belge: [VERI_BICIMLERI.md](VERI_BICIMLERI.md).
- **Okuma testi:** "Kamera" (canlı okuma: kareler `/api/decode?robust=false` ile sürekli çözülür, kodlar görüntüde işaretlenir; "Fotoğraf çek ve oku" ayrıntılı) ve "Dosya yükle". Kamera yalnız HTTPS ya da localhost'ta açılır; robot adresinde HTTPS yoksa uyarı çıkar. Sahte kamerayla (Chrome) uçtan uca denendi.
- **Bırakınca yumuşak duruş:** elle sürüşte W/kol bırakılınca robot `robot.release_decel_mps2` (varsayılan 1,0 m/s²) ile durur; önce 6× frenle şak diye duruyordu. Önde engel varken (slow/stop), acil duruşta ve sürücü arızasında fren sert kalır; dönüşü bırakınca dönme yine hemen kesilir. Ölü adam testi (1 sn içinde dur) aynen geçiyor.
- **Jetson'da test notu:** simülasyon testleri sensör bayatlığını duvar saatiyle ölçüyor; servis çalışırken Jetson'da çalıştırılınca (dosya 50 sn yerine 10 dk) engel ve hedefli koridor testleri rastgele kayabiliyor. Tek başına geçiyorlar; testleri robotta servis durdurulmuşken ya da Mac'te çalıştırın.
- **Doğrulanmadı:** robotta; gerçek telefon kamerasıyla canlı okuma.

## Ek 8 (23 Kasım): sürüş ekranında takılma, harita donması, gövde profilleri, gerçek mesafe çizgileri

- **Sorun:** sürüş ekranında görüntü, robottaki kolla sürerken hafif takılır gibi akıyordu; robot ve komutlar sorunsuzdu. Sebep: tarayıcı ön kamerayı sabit aralıkla (~30/sn) yokluyordu, kamera 15 kare/sn veriyordu; kareler ikilenip atlanıyordu (robotun kaydında saniyede 14–30 düzensiz istek). Ekrandaki FPS de ikilenen kareleri sayıyordu.
- **Düzeltme:** kameraya kare sıra numarası (`depth._seq`, `frame_seq`, `jpeg_frame`); `GET /api/robot/front.jpg?after=N` N'den yeni kare çıkınca döner (en çok 1 sn bekler), numara `X-Frame` başlığında. `useFrontFrame` her kareyi bir kez ister, göstermeden önce çözer (`img.decode()`), FPS yalnız yeni kareleri sayar. Çevre haritası (`SurroundView`) her ekran karesinde değil, yalnız veri değişince çizilir.
- **Ölçüm** (simülasyon, görünmez Chrome, 10 sn kabinden sürüş): ikilenen kare 268 → 0, yeni kareler arası sapma 17 → 5 ms, tarayıcının ana iş parçacığı 99 → 50 ms/sn; sürüş sayfasında 69 → 18 ms/sn.
- **Sistem sayfası:** Jetson'da kapalı görü hızlandırıcılarının sıcaklık dosyası (cv0–cv2) okunurken `TypeError` geliyordu ve `/api/system` 500 dönüyordu; artık o sensör atlanıyor.
- **Doğrulanmadı:** gerçek robotta akıcılık (kullanıcı görmedi), Wi-Fi'de 30 kare/sn.
- **Sunucunun periyodik donması (asıl takılma sebebi):** robottaki harita (`map-1.npy`) ~2 milyon hücreye büyümüştü (enkodersiz konum kaydıkça 80 m'ye yayılmış); her ~3 sn baştan diske yazılıyor ve sunucu ~230 ms donuyordu (ölçüldü: 3,5–7 sn arayla 230–240 ms). Artık yeni hücreler `map-N.ek.bin`'in sonuna eklenir, açılışta birleştirilir. `/warehouses/{id}/map` en çok 300 bin hücre verir, JSON'u iş parçacığında hazırlar (önce her sayfa açılışında ~5 sn donma: 27,6 MB JSON + sıkıştırma). **Robottaki harita bozuk:** dijital ikizde sıfırlanmalı, enkoder gelene kadar "Noktaları haritaya ekle" kapatılmalı (kullanıcıya önerildi, yapılmadı).
- **Gövde profilleri** (`robot.posts`, 23 Kasım): üst plakada 2 cm sigma profiller (varsayılan sağda 2, solda 2, arkada 1; 30 cm), üstlerinde platform, kule platformun üstünde. Robot sayfasında tablo; LiDAR'ın tarama düzlemini ve görüş açısını kesen profil "LiDAR" işaretli, modelde turuncu ve arkasındaki kör dilim kırmızı. `runtime.mask_posts`: gövde içinde profilin ±(kesit/2+3 cm) çevresindeki LiDAR noktaları atılır (engel koruması gövde dışına baktığı için etkilenmez). **Gerçek yerler girilmeli.**
- **Mesafe çizgileri gerçek** (23 Kasım): `front.jpg` kameranın iç parametrelerini `X-Intrinsics` başlığında yollar; `Kabin.projector` yerdeki mesafeyi (tampondan) kameranın yeri ve eğimiyle (Robot sayfası) görüntüye izdüşürür. Görünüm aynı kaldı (kullanıcı istedi); yalnız eşik çizgilerinin yüksekliği ve renk geçişi gerçek. Kameranın göremediği kadar yakın eşik çizilmez. Kamera eğimi tahmini 10° girildi; telefonun eğim ölçeriyle ölçülmeli.
- **Jetson'a gönderilmedi** (Jetson kapalıydı): açılınca dalı gönder, `web`'i derle, servisi yeniden başlat.
- **Yeni kabin fotoğrafı** (23 Kasım): `prototipler/kokpit/kaynak-kabin-3.jpg` (kullanıcının verdiği istemle üretildi: ön cam yeşil, büyük ekran mavi, küçük ekran macenta, plakalar yazısız), `katmanlar2.py` ile üretiliyor; ekranlar ve ön cam renklerden otomatik bulunuyor. Ön cam maskesi geometriyle kuruluyor (uydurulan dört kenar + yuvarlatılmış köşeler; pikselden alınınca kenar tırtıklıydı). İlk deneme (silecekli `kaynak-kabin-2.jpg`) `1059e74`'te. Sağ konsol (joystick, yön/hız düğmeleri, anahtar, acil stop) eski kabinden aktarılıyor (iki fotoğrafta konsol aynı yerde; yeni fotoğraftan kesilen düğmeler dönünce bozuluyordu); mantarın basınca açılan üst şeridi panelden dolduruluyor. Geri gidişte (vitese değil gerçek gidişe bakılır: İLERİ'de S, GERİ'de W) sağ üstteki kırmızı lamba yanıp söner; mesafe çizgileri geri giderken de kalır. Büyük ekran radar (LiDAR çevre görünümü, `SurroundView`), küçük ekran QR kameraları: dokundukça sıradakine geçer, açılışta sinyali olan ilkinden başlar, sinyal yoksa "SİNYAL YOK". Kumandalar aynı; açılar, yazılar ve dokunma alanları artık `kabin-yerlesim.json`'da. Eski ekranlardaki "dokununca elle taramada çek" kalktı. Simülasyonda görünmez Chrome'la denendi (sürüş, yön, hız, anahtar, QR geçişi, acil stop). **Eskiye dönmek:** `git checkout 3cbbd20 -- web/public/kabin web/src/pages/drive/kabin-yerlesim.json web/src/pages/drive/Kabin.tsx web/src/pages/drive/kabin.css` (ve `oncam-maske.png`'yi sil).

## Ek 7 (22 Kasım gece): sade ayarlar, kol ataması, Robot sayfası, hedefli tarama, dal `ozellik/sade-ayarlar`

Kullanıcının isteğiyle, araç kapalıyken (batarya şarjda) yapıldı. **Hepsi yalnız simülasyonda denendi; robotta denenmedi.** 237 test geçti.
- **Hesaplar:** kullanıcı adı serbest (Türkçe harf, boşluk, büyük harf; karşılaştırma küçük harfle, Türkçe İ dahil: `security.canonical_username`). Parolada tek kural en az 8 karakter (Ayarlar → Oturum güvenliği). Yöneticinin verdiği parola zorla değiştirtilmez.
- **Üst çubuk:** "Canlı" ayrı yazı değil, robot durumunun içinde ("Bağlantı koptu"). **Mantar acil stop her sayfada üst çubukta** aynı yerde (sürüş sayfasındaki kendi düğmesi kalktı).
- **Simülasyon arayüzden kaldırıldı** (üst çubuk etiketi, ayar düğmesi, genel bakıştaki tur, giriş ekranı). Sunucudaki `--sim` geliştirme ve testler için duruyor.
- **Dijital ikiz:** "Serbest" kamera; W/A/S/D gezin, Q/E alçal-yüksel, Shift hızlı, sağ fare tuşuyla bak.
- **RealSense 30 kare/sn** (önce ayar 15 ve sayfa en çok ~15 kare istiyordu). Robotta kayıtlı ayar 15 kaldıysa Ayarlar → Derinlik kamerası → Kare hızı 30 yapılmalı.
- **Kol tuş ataması** (Ayarlar → Oyun kolu → Tuş ataması): PS4 çizimi; koldaki tuşa basınca seçilir, işi listeden atanır. İşler: hareket izni (ölü adam), acil dur, kaldır, kaldırma değiştiricisi (R1+R2), yön ileri/geri, hız +/−, ön görüntü. Sürüş çubuğu sol/sağ, ok tuşlarıyla sürüş açılıp kapanır. Ölü adam ve acil dur atanmadan kaydedilmez, bir tuş tek işe atanır (`GamepadSettings.bindings`). Robottaki kol (`runtime._pad_buttons`) ve tarayıcıdaki kol (`teleop.ts`) aynı atamaları kullanır.
- **Robot sayfası** (Donanım → Robot): ölçülerden üretilen nokta bulutu robot modeli; gövde, tekerler, LiDAR, ön kamera değerleri cm/° olarak, robot/koruma/LiDAR/derinlik ayarlarına birlikte kaydedilir. Görünüm için `wheelbase_m`, `wheel_width_m`, `deck_height_m`, `mast_x_m` eklendi (hesaplara girmez). **Gerçek ölçüler girilmeli** (şu an varsayılanlar: teker 10 cm, LiDAR 25 cm, kamera 20 cm…).
- **Hedefli koridor taraması** (varsayılan): robot yavaşça (`creep_speed_mps` 0,15) ilerlerken kameraların önizlemesinde kod arar (`runtime.submit_detect`, `decoder.quick_texts`), yeni kod görünce durup tam çözünürlükte çeker; kod görülmese de en çok `max_gap_m` (2 m) aralıkla çeker; önizleme gecikirse `detect_max_travel_m`'den (0,12 m) fazla kör ilerlemez. Simülasyonda aynı 15 gözü 14 yerine 6 çekimle okudu. Eski kip "Sabit aralıkla" seçilebilir. **Robotta doğrulanacak:** Pi önizlemesinin (960 px) gerçek etiketleri seçip seçemediği, önizleme süresi.

## Ek 6 (22 Kasım akşamı): Jetson kapanınca kamera Pi'leri de kapanıyor, dal `ozellik/pi-kapat`

- Pi ajanına `POST /api/shutdown` (sürüm 1.2.0); `kur.sh` yalnız `systemctl poweroff` için parolasız sudo izni yazar. Jetson'da `depogoz pi-kapat` komutu ve `jetson/depogoz-pi-kapat.service` birimi: Jetson kapanırken (güç butonu dahil) Pi'lere kapatma isteği gider; yeniden başlatmada gitmez. Ayrıntı: [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md) §9b.
- Sebep: bir SD kart Pi çalışırken güç çekildiği için bozuldu.
- Aynı dalda arayüz: sürüş sayfasında tek acil dur (eski paneldeki mantar düğme; üst çubuktaki bu sayfada gizli), kumanda paneli (hız kipi, WASD anlatımı) kaldırıldı. **Sürüş yalnız kabinden:** `teleop.driveEnabled` kabin açıkken true; ana sayfada klavye ve bilgisayardaki kol robotu yürütmez, Boşluk ve koldaki R2 acil dur her yerde çalışır. Sayfa başlığında kiple aynı olan durum yazılmaz (önce "Hazır Hazır"). Ekranda görülmedi (tarayıcı girişi yapılamadı); Jetson'da derlendi.
- Koridor taraması robotta denendi (22 Kasım, 19,8 m, 33 çekim, "raf bitti"). İlk denemede sürüş kartı iki kez sustu (1,5 sn veri yok, sonra "Write timeout"; USB düşmedi) ve görev "LiDAR verisi kesildi" diye duraklayıp durdu; ikinci denemede hiç olmadı, Jetson VDD_IN 4,95 V'ta sabitti. Sebep bulunmadı; Arduino'nun motor gürültüsüyle yeniden başlaması şüphesi var. Kamera ayarlarında yan hâlâ varsayılan (sol) olduğu için robot rafı solda aradı; Kamera 1 sağ ve 2000 mm yapılmalı.
- Doğrulanan: testler (sahte ajanla gerçek HTTP; anahtar, izin, deneme kipi, ayar ve duyuru yolları, yeniden başlatmayı ayırt etme). Jetson'da `depogoz-pi-kapat` birimi kuruldu ve etkin (22 Kasım); sunucu çalışırken yayın duyurusunun komuta ulaştığı Jetson'da denendi. **Doğrulanmadı:** gerçek Pi'nin bu uçla kapanması (Pi'de `kur.sh` yeniden çalıştırılmadı) ve Jetson'ın gerçek kapanışında birimin çalışması.

## Ek 5 (22 Kasım, Ömerhan): kit kameraları Pi 4 + CamArray HAT ile çalıştı

Dal `ozellik/pi-hat-kanal` (GitHub'a itilmedi; `main`'e almadan önce sorun).

- **Kit kameraları HAT'siz çalışmıyor, kesinleşti (S-006).** Kart UC-873 Rev.D; Arducam şemasına göre sensörün 24 MHz saati 3 pedli bir 0 Ω direnç yerinden seçiliyor (R3: karttaki osilatör, R4: kablonun 18. bacağı = HAT'ten gelen saat). Kit kartlarında direnç R4'te. Pi 3'te I2C taraması: 0x0c (odak) ve 0x50 (EEPROM) cevap veriyor, 0x1a (sensör) saat olmadığı için vermiyor. Yazılımla çözümü yok; direnci R3'e taşımak (lehim) ya da HAT kullanmak gerekiyor. Ekip lehim yapmamaya ve şimdilik HAT kullanmaya karar verdi.
- **Düzen (deneysel):** CamArray HAT → **Raspberry Pi 4 Model B (2 GB)**, 3 kamera RX0–RX2'de, yalnız **RX2** kullanılıyor (tek kamera). Pi 4'te aynı SD kart (Raspberry Pi OS 2026-10-06, 64 bit, trixie), `camera_auto_detect=0` + `dtoverlay=imx519`. HAT'in 2×3 yuvası Pi'nin GPIO başlığının **1–6. pinlerine** (SD kart ucu; 3,3 V, +5 V ×2, GND, I2C) oturuyor ve gücünü oradan alıyor; HAT'in Type-C girişine güç verilmedi, gerek olmadı. Bu yüzden HAT takılıyken Pi'nin 5 V pinleri boşta değil. **HAT'in kendi USB-C girişine verilen 5 V Pi'yi de besliyor** (22 Kasım, 5 V adaptörle denendi; Pi'nin USB-C'si boşken Pi açıldı): robotta regülatör buraya bağlanabilir. Bu yolda Pi'nin giriş koruması atlanır; 5,1 V'a ayarlayın, 5,25 V'u geçmeyin ve Pi'nin USB-C'sine aynı anda ikinci bir kaynak takmayın.
- **Ajan:** `DEPOGOZ_HAT_CHANNEL` (0..3) eklendi; açılışta HAT'i tek kanal kipine alır (`i2c-10`, 0x24, yazmaç 0x24 = `(kanal<<4)|0x02`). i2c-tools ve sudo gerekmez (kullanıcı `i2c` grubunda). Kurulum: `sudo ./kur.sh cam1 --hat-kanal 2`. `kur.sh` paketler kuruluysa artık internet aramıyor.
- **Doğrulanan (gerçek donanım):** servis açılışta kendiliğinden RX2'yi seçip başlıyor (güç kesip verilerek denendi); dizüstünden (Orin'in yaptığı gibi) 16 MP kare **~1,35 sn**, önizleme ~0,07 sn; UDP 45454 duyurusu dizüstünde alındı. Voltaj düşüşü yok, ~50 °C.
- **Dikkat:** HAT'te **boş bir kanal seçilip kamera başlatılırsa** çekim zaman aşımına düşüyor ve HAT ondan sonra hiçbir kanaldan (dörtlü kip dahil) kare vermiyor; **yalnız gücü kesip vermek** düzeltiyor. Boş kanal seçmeyin.
- **Odak çalışmıyor:** stok `imx519.json`'da `rpi.af` yok; libcamera `AfMode`/`LensPosition`'ı listeliyor ama merceği sürmüyor (0–32 taraması netliği değiştirmedi). Ajan artık bunu kare üst verisinde `AfState` olmamasından anlıyor ve "Odak denetimi yok" uyarısı veriyor. Çözüm adayı: `rpi.af` bölümlü kendi ayar dosyası ya da Arducam paketleri. Kod okuma oranı bundan etkilenir. **Aynı gün akşam çözüldü:** `pi/imx519_af.json` (stok dosya + `rpi.af`), `kur.sh` kuruyor; ayrıntı KAMERA_DUGUMU §3.
- **Doğrulanmadı:** Pi'nin modem üzerinden Orin'e bağlanması (Pi dizüstüne ICS ile bağlıydı, `192.168.137.214`); Orin'in duyuruyu alıp `cam1`'i bulması; Orin'de kod okuma.
- **Son durum (22 Kasım akşamı):** Pi modeme takıldı ama ilk açılışta yeşil ışık sürekli yandı (Pi 4'te genelde SD kart okunamıyor demek); sebep bakılmadı. Gün içinde Pi'nin gücü çalışırken birkaç kez çekildi; kart yerinden oynamış ya da dosya sistemi bozulmuş olabilir. Önce kartı yeniden takın, çalışan 5 V 3 A adaptörle deneyin.
- **Robotta besleme (öneri, ölçülmedi):** 24 V bataryadan direğe çekilen hatta 5 V regülatör var, 4,8 V'a ayarlı. Pi 4 ~4,63 V altında düşük voltaj bildirir; kablo kaybıyla 4,8 V sınırda kalır. Pi'nin girişinde yük altında **5,1 V** ölçülecek şekilde ayarlanmalı (5,25 V'u geçmeden); regülatör ≥3 A sürekli vermeli, beslemede USB-C tercih edilmeli. Sonra çekim sırasında `vcgencmd get_throttled` `0x0` kalmalı.
- **Önerilen düzen (karar değil):** Pi kodu çözmez, kareyi Orin çeker ve çözer (K-011 aynen). Normal taramada HAT'in dördü-bir-arada kipi (3 kamera tek karede, ~4 MP'şer), okunamayan kolide tek kanal 16 MP önerildi; ajan şimdilik yalnız tek kanal destekliyor.

## Ek 4 (21 Kasım): kabin görünümü, tek çubuklu kol, ilk Pi kamera denemesi

**Kabin görünümü** (dal `ozellik/kabin-surus`, 22 Kasım'da kullanıcının isteğiyle `main`'e alındı):
- "Sürüşe başla" artık kabin fotoğrafı üzerinde tam ekran sürüş açar (`web/src/pages/drive/Kabin.tsx`). Ön cam gerçek ön kamera (RealSense) ve fren eşikli yol çizgileri; dört ekran raf kameraları (dokununca elle taramada çeker); joystick (sürükle ya da W/A/S/D: yukarı gaz, aşağı fren, yanlar dönüş), yön seçici GERİ·N·İLERİ (Q/E; N'de yürümez, hareket hâlinde ters yöne geçilmez), hız düğmesi HASSAS·NORMAL·HIZLI (V), anahtar renkli/derinlik (L), mantar gerçek acil stop (acil duruştayken basmak kaldırır, operatör). Lambalar yalnız gösterge: STOP, ENGEL·DUR, ENGEL·YAVAŞ, LiDAR, HAZIR, BAĞLANTI.
- Komutlar teleop'un ekran kumandası girişinden gider (`teleop.stick`); kabin açıkken teleop'un kendi W/A/S/D'si kapalıdır (`teleop.keyDrive`), Boşluk acil dur her zaman çalışır. Eski endüstriyel panel ve dokunmatik kollar 22 Kasım akşamı kaldırıldı (aşağıda).
- "Sürünce tam ekrana geç" ve 10 sn sonra kendiliğinden kapanma kaldırıldı: tam ekran yalnız düğmeyle açılır.
- Aynı gün ikinci tur: joystick aşağı artık fren değil, seçili yönün tersine gider (İLERİ'de geri, GERİ'de ileri); hareket hâlinde ya da kol tutulurken yön seçici yalnız N'e alınır. Ön camda prototipteki gibi kırmızı/sarı/yeşil, dönüşe göre bükülen yol çizgileri (gerçek dur/yavaşla eşikleri; çizgilerin zemine doğru oturması için Ayarlar → Derinlik kamerası montaj değerleri ölçülmeli). Yan camlar karartma perdesiyle kapalı. Üst bilgi şeridi büyütüldü.
- **Ön görüş ~6 → ~15 kare/sn** (`robot/depth.py`): renkli kare her RealSense karesinde saklanıyor; nokta bulutu (engel koruması) yine ~6 Hz. JPEG aynı kare için önbellekte. Kamera kopunca son kare artık sunulmaz. Sunucu yeniden başlatılınca etkinleşir; gerçek RealSense'le ölçülmedi.
- Katmanlar `prototipler/kokpit/katmanlar.py` ile kabin fotoğrafından üretilir (README orada).
- **Kol tek çubuk:** robottaki (Jetson, `gamepad.py`) ve tarayıcıdaki kolda sağ çubuk kullanılmaz; sol çubuk hem ileri-geri hem dönüş. L1 ölü adam anahtarı aynen.
- Doğrulanan: simülasyonda (Mac) kabinden sürüş, N kilidi, bırakınca durma, acil stop ve kaldırma, Panel'e geçiş, Esc. 218 test geçti; kol testleri Jetson'da Python 3.10'da da geçti. Jetson'da arayüz derlendi ve servis ediliyor.
- **Doğrulanmadı:** kabinden gerçek robotu sürmek, gerçek RealSense görüntüsünün ön cama oturuşu, gerçek telefonda dokunmatik joystick, tek çubuklu kolun robotta denenmesi (Jetson'da `sudo systemctl restart depogoz` gerekir; sunucu 20 Kasım'dan beri açıktı).

**Sürüş düzeltmeleri (21–22 Kasım, `e560c68`):**
- Dönüş bırakılınca dönüş hızı da ileri hız gibi 6 kat hızlı söner (önce bırakınca robot 6–20° daha dönüyordu; Emre'nin hissi).
- **İleri + dönüş = yay** (22 Kasım, ikinci sürüm): birlikteyken dönüş = o anki ileri hız / yarıçap, **Ayarlar → Robot → İleri + dönüşte yay yarıçapı** (`manual_arc_radius_m`, varsayılan 0,7 m; az yan verilince yay genişler). İkisi birlikte başlar (önce W+D'de robot önce ileri gidip sonra ~20 cm yarıçapla neredeyse yerinde dönüyordu). Yalnız dönüşte yerinde tam dönüş. İlk denenen `manual_arc` (dönüşü oranla yumuşatma) kaldırıldı. Gerçek robotta denenmedi.
- **Sürücü arızası:** firmware 1.3.0 arıza görünce iki tarafı birlikte durdurur; sunucu da durdurur, görevi duraklatır, arıza kalkıp kol / tuş bırakılana kadar sürmez. Kabinde kırmızı uyarı. Firmware Jetson'da derlendi, **Arduino'ya yüklenmedi**.
- **Açık donanım sorusu:** Pololu VNH5019 en çok 24 V içindir; 6S tam dolu 25,2 V. Kartın VIN girişindeki gerilim (regülatör çıkışı) ölçülmedi.
- Kabin: yol çizgileri prototiptekiyle aynı (görüntü üzerinde sabit, kamera montajına bağlı değil); yan camlar bulanık koyu film.
- Hassas kip artık elle sürüş hızının 0,12'si (robottaki 0,6 m/s · 2 rad/s ayarında ~0,07 m/s, 0,24 rad/s); Normal 0,45. Hassasta robot hiç kıpırdamıyorsa (özellikle yerinde dönüşte) Ayarlar → Robot → En küçük PWM artırılmalı; gerçek robotta denenmedi. Yol çizgilerinin eşiklerinde metreler var (konumları temsilî).

**Kolun yeni tuş düzeni (22 Kasım, dal `ozellik/kol-tuslari`, aynı gün `main`'e alındı; robotta denendi, sorun yok):**
- R2 acil dur (tetik sonuna yakın, ~%80 basılmalı) · R1+R2 kaldırır (R2'den ≥1 sn sonra, önce R1 sonra R2; L1 ve çubuk bırakılmış) · OPTIONS da kaldırır · ○/□ yön ileri/geri (GERİ · N · İLERİ) · △/✕ hız kademesi · L2 ön görüntü renkli ↔ derinlik. Koldan "şimdi çek" ve L2 hassas kip kalktı.
- Yön, hız kademesi ve ön görüntü sunucuda (`runtime.gear`, `pad_scale`, `front_view`): kol ve kabin aynısını görür ve değiştirir. Kol kabin gibi yön seçiciye uyar (N'de yürümez). Kabindeki joystick robottaki kolun çubuğunu izler (`pad_stick`, yalnız gösterir). Kolun varsayılan kademesi Normal.
- R2 analog tetiği hafif basılınca ya da bırakılırken titreyince acil dur sayılmıyor (önce R1+R2 ile kaldırır kaldırmaz yeniden düşüyordu).

**22 Kasım akşamı (dal `ozellik/kabin-ana-sayfa`):**
- **Sürüş sırasında giriş ekranına düşme:** sebep kol değil Jetson'ın saatiydi. Jetson saat pilsiz açılıyor, saat ~2 gün geride başlıyor; internet gelince NTP saati bir anda ileri aldı (15:36:53) ve oturum "12 saatten uzun boşta" sayılıp silindi. R2'ye basmak aynı saniyeye denk gelmişti. Artık duvar saati ile `CLOCK_BOOTTIME` farkı birden değişirse oturum zamanları aynı miktar kaydırılıyor (`api/deps.py`); gerçekten boşta kalan oturum yine kapanıyor (iki test). Kalıcı çözüm: Jetson'a saat pili.
- **Ana sayfadaki ön görüş kabin ön camı gibi:** renkli yol çizgileri ve metreler, üstte görüntü/FPS, kip, kumanda kaynağı, LINK; altta hız, G/N/İ, dönüş, engel durumu; acil duruş ve sürücü arızası ortada. Renkli/derinlik seçimi kabin ve kolun L2'siyle ortak (izleyici rolü yalnız kendi ekranında değiştirir). Eski kamera-modelli kılavuz (`Guides`) kaldırıldı.
- **Eski endüstriyel panel (`Cockpit.tsx`) ve dokunmatik kollar (`TouchDrive.tsx`) kaldırıldı**; kabindeki "Panel" düğmesi de.
- Kabin: joystick geri çekilince yukarı uzamak yerine kısalıyor; renkli/derinlik anahtarının kolu kalkınca altındaki yuva koyu (puslu gri dolgu düzeltildi). Joystick topuzunun açık renkli kapağı katmana alınmamıştı (tepede saydam delik) ve solundaki anahtar plakasının kenarı kolla birlikte kayıyordu; yön düğmesi katmanı yanındaki plaka parçasını ve alt kenarı da içeriyordu (dönünce siyah uç). Üçü `katmanlar.py`'de düzeltildi. Ama Safari eski görselleri önbellekten göstermeye devam etti (dosya adları aynı, önbellek başlığı yoktu): artık görsel adreslerinde içerik özeti var (`?v=`, `kabin-yerlesim.json` → `surum`) ve sunucu `dist` altındaki adı değişmeyen dosyaları `Cache-Control: no-cache` ile sunuyor.
- **Portsuz ve adla erişim:** `jetson/depogoz-port80.service` 80. portu 8000'e yönlendirir (iptables; kurulumu dosyanın başında, `sudo` ister). Modem OpenWrt olduğu için `DepoGoz` Wi-Fi'sinde `depogoz.fc` adı modemin DNS'ine eklenebilir ve Jetson'a sabit adres verilebilir (Jetson Ethernet MAC `3c:6d:66:b3:9e:36`); komutlar aşağıdaki "Ağ" maddesinde. Kurulup kurulmadığı orada yazar.
- **Doğrulanmadı:** yeni ön görüş ve kabin değişiklikleri ekranda görülmedi (yalnız tip denetimi, derleme ve 229 test); saat sıçraması düzeltmesi gerçek bir NTP sıçramasında denenmedi.

**İlk Pi kamera denemesi** (`depogoz-pi1`, Raspberry Pi 3 B, Debian 13 trixie, kullanıcı `depogoz`, Mac'e USB-Ethernet ile):
- `config.txt`'de `camera_auto_detect=0` + `dtoverlay=imx519` vardı; kamera **görünmüyor**: `imx519 10-001a: failed to read chip id 519, error -5`.
- Kameranın güç hattı elle açılıp I2C taranınca kartta **odak motoru (0x0c) ve EEPROM (0x50) cevap veriyor, görüntü yongası (0x1a) vermiyor**. Yani kablo ve Pi'nin CSI girişi çalışıyor; sorun kamera kartında ya da beslemesinde.
- Her açılışta **düşük gerilim** (`throttled=0x50005`); iki şarj aleti ve Mac USB'si yetmedi, deneme sırasında Pi bir kez çöktü. Önce 5,1 V / 2,5 A+ kaynakla yeniden denenmeli; düzelmezse kamera başka Pi'de (ya da başka kamera bu Pi'de) denenerek ayrılmalı.
- Pi'de `picamera2`, `pillow`, `numpy`, `rpicam-apps` kurulu; `pi/` klasörü `~/depogoz-pi`'ye kopyalandı, ajan **kurulmadı** (Pi'nin interneti yoktu, `kur.sh` `apt-get update` ile başlıyor).

## Ek 3 (19 Kasım, Emre robotun başında): ilk donanım denemesi

> Ek 1 ve Ek 2'deki dallar 19 Kasım'da `main`'e alındı; artık tek `main` var.

**Bağlantı:** Jetson, Mac'e Ethernet ile bağlandı; Mac'in İnternet Paylaşımı açık. Jetson `192.168.2.2` (`depogoz.local`). GitHub deposu gizli olduğu için Jetson `git pull` yapamıyor: kod Mac'ten SSH ile itiliyor (`git push ssh://depogoz_fc@192.168.2.2/home/depogoz_fc/bitirme main:refs/remotes/mac/main`, Jetson'da `git merge --ff-only mac/main`). Jetson'da `arduino-cli` `~/.local/bin` altında; Node `~/.local/node/bin` altında.

**Belirlenen donanım** (ayrıntı: `donanim/DONANIM_ENVANTERI.md`): motor sürücü **Pololu Dual VNH5019** kalkanı (Arduino'nun üstünde), Arduino **orijinal Uno**, LiDAR **Hokuyo UTM-30LX**, PS4 kolu Bluetooth ile Jetson'a eşli. Batarya 6S (anma 22,2 V, ölçülen ~24 V); araya regülatör konmuş, çıkışı ölçülmedi.

**Çalışan (gerçek donanımda doğrulandı):**
- Firmware Jetson'da derlenip Arduino'ya yüklendi; kart kendini `style=4` (VNH5019) olarak tanıtıyor, sunucu bağlanıyor.
- **Motorlar dört teker de dönüyor** (tekerler havada, klavyeyle ve kolla). LiDAR ve kol sunucuya bağlı.

**Bulunup düzeltilen hatalar:**
1. Motorlar dönmüyor, röle tık tık ediyordu → firmware ~490 Hz PWM veriyordu; hocanın eski kodu (Pololu kütüphanesi) 20 kHz kullanıyordu. VNH5019 için 20 kHz yapıldı (`PWM_20K`).
2. Sürüş kartı 15 sn'de bir kopuyor, arayüz donuyordu → takılı olmayan RealSense için `pipeline.start()` GIL'i bırakmadan 15 sn bekliyordu. Kamera önce sysfs'ten aranıyor; kareler `poll_for_frames()` ile alınıyor.
3. Kolun tuşları kayıktı → Jetson çekirdeğinde PS4 sürücüsü yok (hid-generic). Tuş düzeni artık otomatik seçiliyor.
4. Kol testi ekranı 1,5 sn gecikmeliydi → kol bağlıyken 150 ms'de bir yenileniyor.
5. Dönüş yalnız sağ çubuktaydı; sol çubuğun sağ-solu da dönüş yapıyor (Jetson'a **henüz yüklenmedi**, bir sonraki açılışta `git merge` + `sudo systemctl restart depogoz`).

**Aynı gün, ikinci oturum:**
- Kol düzgün sürüyor (sol çubukla dönüş yüklendi). Deneme sırasında iki kez koldan ○ ile acil duruş kaydı var; ○ acil durdur, OPTIONS kaldırır.
- **Güç kesmesi:** tekerler havada, motor gücü %55'e kadar sorunsuz; **%58'de birkaç saniye sonra tekerler duruyor**, yazılım %58 göndermeye devam ediyor (arıza, bekçi ya da kart sıfırlanması kaydı yok). Bırakınca tekerler bir an daha dönüyor. En olası sebep: batarya ile kalkan arasındaki **regülatörün akım sınırı** (modeli bilinmiyor). Kol, Sürüş ekranındaki "Hız sınırı"nı değil **Ayarlar → Elle sürüş hızı**nı kullanır: 0,35 m/s = %58. **Geçici önlem: elle sürüş hızı 0,30 m/s (%50).** Yerde akım artacağı için eşik düşebilir. Kalıcı çözüm: motor beslemesini akıma yetecek hâle getirmek (regülatörün modeli öğrenilecek).
- Sunucu artık kartın kendiliğinden yeniden başlamasını, sürücü arızasını ve bekçiyi günlüğe yazıyor; kart sıfırlanırsa motorları yeniden açıyor.

**20 Kasım (gece, Emre robotun başında):**
- **RealSense D435 takıldı**: USB 3.2'de tanındı, derinlik ve renkli görüntü geliyor (el yaklaşınca renk değişiyor). Montaj değerleri girilmedi (varsayılan x 0,30 · z 0,20 m · eğim 0°).
- Ön görüş Safari'de ara sıra siyah kalıyor, sayfa yenilenince geliyordu (akış kopunca tarayıcı hata bildirmiyor). Arayüz artık kareleri tek tek çekiyor (`front.jpg`, ~6/sn) ve kopunca kendiliğinden toparlanıyor; Emre Safari'de denedi, **düzgün geliyor**.
- Tekerler bir kez sol, bir kez sağ tarafta durdu, sonra düzeldi. Sürücü arızası, kart sıfırlanması ya da bekçi kaydı yok. Gevşek motor kablosu şüphesi var, doğrulanmadı.
- Engel koruması **yeniden açık**, elle sürüşte de (0,25 m'de dur, 0,9 m'de yavaşla). LiDAR montaj değerleri hâlâ varsayılan. RealSense takıldıktan sonra robot önünde 0,24 m'de engel gördü; LiDAR kameranın kendisini ya da tutucusunu görüyor olabilir. Bu doğrulanmadı.
- Mac'in İnternet Paylaşımı takılınca Jetson adres alıyor ama cevap vermiyor ("Host is down"). Paylaşımı kapatıp açmak çözdü.
- **Tam ekran sürüş** (`web/src/pages/drive/`): sürmeye başlayınca açılır, 10 sn sürülmeyince ya da Esc ile kapanır; Sürüş sayfasında "Tam ekran sür" düğmesi ve "Sürünce tam ekrana geç" anahtarı var. Kamera üstündeki yol çizgileri Ayarlar → Derinlik kamerası montaj değerleriyle hesaplanır (ölçülmedi, varsayılan). LiDAR görünümü kat planı gibi: açık zemin = görülen boş alan, çizgi = duvar/engel, koyu = görülmeyen. Yalnız simülasyonda denendi; **Jetson'a yüklenmedi** (kapalıydı): açılınca `git merge --ff-only mac/main` + `npm run build`.
- **Sürüş sayfası yenilendi** (20 Kasım akşam): ortada ön kamera, altında raf kameraları ve gösterge paneli, sağda çevre ve görev. Hız sınırı 4 kademe ve tarayıcıda hatırlanıyor (yalnız arayüzden sürüşü etkiler; robottaki kol Ayarlar → Elle sürüş hızı'nı kullanır). Ekran joystick'i kaldırıldı; dokunmatik sürüş tam ekranda: sol gaz pedalı, sağ direksiyon (`web/src/pages/drive/TouchDrive.tsx`). Renkli ön görüş 848×480 (Ayarlar → Derinlik kamerası → çözünürlük); servis yeniden başlatıldı ve görüntü robotta netleşti. Telefonla robotta sürüş **denenmedi**.
- **Tam ekran sürüş endüstriyel panel oldu** (20 Kasım gece): mantar acil stop, LINK/DEADMAN/CAM göstergeleri, tork barlarında %58 güç sınırı çizgisi (`DUTY_LIMIT`, güç kaynağı düzelince güncellenmeli), yakınlık yayları, ince yol çizgisi + fren eşikleri. Hız üç kip (Hassas/Normal/Hızlı = elle sürüş hızının 1/3, 2/3, tamamı); **robottaki kol da bu kipe uyar** (sürüş kanalında `pad_scale`, sunucu yeniden başlayınca 1'e döner). Dokunmatikte dikey yön kolu + yatay dönüş kolu; ileri+dönüş birlikteyse geniş yay (`ARC_BLEND`, `web/src/teleop.ts`). Telefon dikeyken panel CSS ile 90° döndürülür (iPhone tarayıcısı ekranı kendisi döndüremez). Gerçek robotta ve gerçek telefonda **denenmedi**; sunucu değiştiği için Jetson'da servis yeniden başlatılmalı.
- **Yerde ileri+sağ denemesi:** robot önce sağa döner gibi yapıp düz, sonra hafif sola gitti; Emre güç gelip kesiliyormuş gibi hissetti. Kayıtta sürücü arızası, kart sıfırlanması ya da bekçi yok. Hesap (elle hız 0,25, dönüş 1 rad/s, Normal kip): yayda dış (sol) taraf görev oranı ~%43, iç taraf ~%13; yerde kayarak dönmek havadakinden çok akım ister, havada %58'de kesme görülmüştü. En olası sebep yine güç kaynağının akım sınırı (doğrulanmadı). Yazılım önlemi: **Ayarlar → Robot → En yüksek motor gücü** (`max_duty`, varsayılan 1); 0,5 yapılırsa iki taraf aynı oranda kısılır, dönüş yayı korunur. Kalıcı çözüm güç kaynağı; teşhis için VNH5019'un akım ölçüm çıkışları (A0/A1) firmware'de okunup telemetriye eklenebilir (yapılmadı).
- **Motor akımı ölçülüyor** (firmware 1.1.0, Arduino'ya **henüz yüklenmedi**): VNH5019'un akım çıkışları (A0 sol, A1 sağ, ~140 mV/A) okunup telemetriye eklendi; tam ekranda tork barlarının altında ve gösterge panelinde amper görünür. Gerçek robotta **sürüş kaydı**: `~/depogoz-veri/surus_kaydi.csv` (hareket varken saniyede 10 satır: kip, kaynak, v, w, sol/sağ güç, akım, tepe akım, engel, arıza/bekçi; 5 MB'ta `.1.csv`'ye döner). Güç kesmesi teşhisi için ileri+sağ denemesinden sonra bu dosyaya bakılacak.
- **"%58'de güç kesmesi" çözüldü: regülatör değil, firmware hatasıymış.** 20 kHz PWM'e geçerken yazılan `(uint16_t)value * 400 / 255` AVR'de 16 bit int ile taşıyordu: PWM değeri 163'ü (görev oranı ~%57) geçince karşılaştırma değeri sarıp neredeyse sıfıra iniyordu. Akım kaydında kanıtı: 15:45:50'de ileri+sağda sol taraf %53 güçte 2,7 A çekerken %63'e çıkınca 0,2–0,3 A'e düştü, sağ taraf (%19) 1,3 A çekmeye devam etti; robot sola kaydı. Firmware 1.1.1'de çarpım 32 bitte (`pwm20kTicks`), host testi ve kaynak koruması eklendi. Arayüzdeki "%58 sınır" çizgisi kaldırıldı. **1.1.1 karta yüklendi ve doğrulandı** (15:53: sol %64,7 güçte 1,8 A). Elle sürüş hızı (0,25) ve `max_duty` artık güç kaynağı yüzünden kısılmak zorunda değil; önerilen 0,45 m/s, yükseltirken akım kaydına bakın.
- **İlk akım kaydı (20 Kasım 15:31–15:40, Hassas/Normal kip):** güç kesmesi görülmedi (güç verilip akımın sıfırlandığı an yok). Düz ileri ~1,1 A/taraf, yerinde dönüş 1,5–1,9 A, kalkışlarda anlık 10–17 A. Asıl bulgu: **engel koruması kayıt boyunca önde 0,37–0,59 m'de engel görüyor** (robot ilerlerken de sabit → gerçek engel değil; sensör gövdeyi ya da zemini görüyor, büyük olasılıkla RealSense montaj yüksekliği/eğimi girilmediği için zemin noktaları). Bu yüzden ileri hız ~0,08 m/s'ye kısılıyordu ve dönüş kısılmadığı için ileri+sağ neredeyse yerinde dönüşe dönüyordu. Düzeltme: yavaşlamada elle sürüşte dönüş de aynı oranda kısılır (yay korunur). Sürüş kaydının `engel` sütunu artık kaynağı da yazar (`slow:derinlik` / `slow:lidar`). **Sıradaki:** hayalet engelin kaynağını bul, montaj değerlerini gir.
- **Virajda yavaşla, tam dön; bırakınca çabuk dur** (firmware 1.2.0): Elle sürüş hızı 0,6'ya çıkarılınca klavyede ileri+dönüş neredeyse düz gidiyordu (kayıt: 0,6 m/s'de sol/sağ güç %62/%100), çünkü dönüş sabit kalırken ileri hız büyüyordu. Artık klavyede ve kolun ok tuşlarında ileri+dönüş birlikteyse ileri hız %60'a iner, dönüş tamdır (`TURN_SPEED`, `DPAD_TURN_SPEED`); çubuklar ve dokunmatik kollar orantılı. Tuşu bırakınca ~0,5 sn gitmeye devam ediyordu: firmware'de sıfıra doğru rampa 3 kat hızlı (`DECEL_FACTOR`), sunucuda elle sürüşte bırakınca fren ivmesi 6 kat. **Hız:** 0,6 m/s ayarında düz giderken güç %100'e çıkıyor; robot buna rağmen yavaşsa gerçek en yüksek hızı (tam güçte) 0,6'dan düşüktür. Metreyle ölçülüp Ayarlar → Robot → "Tam güçte hız"a (`max_speed_mps`) girilmeli; daha hızlısı için motor/dişli ya da gerilim gerekir.
- **PS4 kolu düzeni değişti:** sol çubuk yalnız ileri-geri, sağ çubuk yalnız dönüş; ok tuşları klavyedeki WASD gibi (ileri+sağ birlikte yay, `DPAD_ARC` = 0,65; klavyede `ARC_BLEND` = 0,35 → aynı yay). L1 yine şart.
- **Dört motorda enkoder var.** Enkoder pinleri 23 Kasım'da A2–A5'e taşındı (önce A1–A4'tü, VNH5019'un A1 akım ölçümüyle çakışıyordu): sol A → A2, sol B → A3, sağ A → A4, sağ B → A5; her taraftan bir motor yeter. Takılınca `config.h`'de `ENCODERS 1`. **Doğrulanmadı:** gerçek enkoderle sayım (motor ve enkoder modeli henüz öğrenilmedi). **Ölçüldü (23 Kasım, sol enkoder, motor gücü kesik, teker elle çevrildi; firmware yedeği Jetson'da `~/firmware-yedek/surus-1.3.0-yedek.hex`, denemeden sonra geri yüklendi):** 10 pinli Maxon kablosu, pin sırası 2 VCC · 3 GND · 6 A · 8 B · 10 I (index); ileri çevirince sayı artıyor. İki index arası hep 2048 A kenarı, yani **1024 CPT** (3 kanallı MR tip L ile uyumlu; etiketten doğrulanmadı). Tekerin bir turu 2x çözmede ~634 bin (ileri 636.513, geri 632.837), yani motor:teker oranı **~310:1** ve teker turunda ~310 index. **4x sayım Uno'yu boğuyor:** elle çevirirken bile ana döngü 1–2 sn durdu; `ENCODERS 1` ile sürmeyin (bekçi ve durdurma komutu da durur). **Karar (23 Kasım):** enkoderleri ayrı bir **Raspberry Pi Pico** sayacak (PIO, Jetson'a USB); Uno yalnız motor sürer, enkoder kabloları Uno'ya takılmaz. Plan: her enkoderden 2, 3, 6, 8; sol A/B → GP2/GP3, sağ A/B → GP4/GP5. Enkoder sinyali 5 V, Pico (RP2040) 3,3 V: seviye dönüştürücü ya da 1 kΩ + 2 kΩ bölücü gerekir (Pico 2 ise gerekmez); önce enkoderi 3V3 ile besleyip index'le (tur başına 4096) doğrulama denenecek. Pico'nun 24 Kasım'da gelmesi bekleniyor; Pico yazılımı ve sunucu tarafı henüz yazılmadı. Yalnız index + komuttan yön seçeneği (Uno'da) yedek: yönü gerçekten ölçmediği için seçilmedi. **Doğrulanmadı:** sağ enkoder, motor çalışırken (parazitli) sayım, teker çapı ve tam hızdaki sinyal hızı. Dişli oranı 310:1 ise `max_speed_mps` 0,6 ayarı fazla yüksek olabilir; metreyle ölçülecek. Not: enkoder ilk takıldığında Arduino sıfırlama sinyaline yanıt vermedi, kablolar elden geçirilince düzeldi (sebep görülmedi).

**20 Kasım (öğleden sonra): ağ**
- Modem **TP-Link Archer C7 v2** (TP-Link yazılımı 3.13.34, 2013). Şifresi bilinmediği için sıfırlandı. Bu yazılımda mavi (WAN) portu LAN yapma seçeneği olmadığından **OpenWrt 25.12.6** yüklendi (`...archer-c7-v2-squashfs-factory.bin`, sağlama doğrulandı). Mavi port anahtarlama çipinde LAN VLAN'ına alındı, `wan`/`wan6` arayüzleri silindi; önceki ayar modemde `/etc/config/network.ilk`. Yönetici şifresi Emre'de. Wi-Fi: 2.4 GHz'de `DepoGoz` ağı açık (WPA2, şifresi Emre'de); operatörler buradan `http://192.168.1.112:8000`'e girer. Portsuz ve adla erişim için (22 Kasım, modem şifresiyle `ssh root@192.168.1.1`): `uci add dhcp domain; uci set dhcp.@domain[-1].name='depogoz.fc'; uci set dhcp.@domain[-1].ip='192.168.1.112'; uci add dhcp host; uci set dhcp.@host[-1].name='depogoz'; uci set dhcp.@host[-1].mac='3c:6d:66:b3:9e:36'; uci set dhcp.@host[-1].ip='192.168.1.112'; uci commit dhcp; /etc/init.d/dnsmasq restart`, Jetson'da `depogoz-port80` birimi; sonra adres `http://depogoz.fc`. Jetson'daki `depogoz-port80` birimi 22 Kasım'da kuruldu (`http://depogoz.local/` ve `http://192.168.1.112/` portsuz açılıyor, doğrulandı); modemdeki `depogoz.fc` kaydı ve Jetson'un sabit adresi de aynı gün yapıldı; modem `depogoz.fc → 192.168.1.112` cevabını veriyor (doğrulandı). Başka Wi-Fi'ye de bağlı olan cihaz (ör. Mac hem okul Wi-Fi'sinde hem modeme kabloyla) adı o ağın DNS'ine sorar ve bulamaz; telefonda `DepoGoz` Wi-Fi'sinden tarayıcıyla açılışı henüz denenmedi. 5 GHz kapalı (OpenWrt sayfasına göre bu modelde birkaç saat sonra bağlantı düşürebiliyor).
- Ağ: modem `192.168.1.1` (DHCP). Jetson `192.168.1.112` (mavi port, 1 Gbit, doğrulandı), Mac `192.168.1.x`. Jetson'a `ssh depogoz_fc@depogoz.local`. Jetson ayrıca telefonun erişim noktasına Wi-Fi ile bağlı.
- Mac'te **İnternet Paylaşımı kapatılmalı** (modemle aynı kabloda ikinci DHCP sunucusu olur) ve Ağ ayarlarında **Wi-Fi servis sırasında en üstte** olmalı; yoksa interneti olmayan modem Mac'in internetini keser.
- Eski Mac paylaşımlı düzen (`192.168.2.2`) artık kullanılmıyor; Jetson'a kod yine `git push ssh://depogoz_fc@depogoz.local/...` ile gönderilir.

**Açık kalanlar (sırayla, 20 Kasım akşamı güncel):**
1. **Şasi kalibrasyonu** (Emre yapıyor): iz genişliği, teker çapı, tam güçte hız (2 m testi; 0,6 ayarında robot %100 güce çıkıyor ama yavaş, gerçek hız daha düşük), dönüş verimi (yerinde tam tur süresi + ekrandaki °/s). Adımlar: [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §8. Sonra dönüş zayıfsa **Elle dönüş hızı** 1,0 → 1,5–2,0 (şu an Normal kipte yerinde dönüş gücü ~%35, yerde kaymayı yenmeye yetmiyor gibi).
2. **Hayalet engel:** engel koruması robot hareket ederken de önde sabit 0,4–0,6 m'de engel görüyordu (ileri hızı kısıyor). Sürüş kaydının `engel` sütunu artık kaynağı yazar (`slow:derinlik` / `slow:lidar`); büyük olasılık RealSense montaj yüksekliği/eğimi girilmediği için zemini görüyor. Montaj değerleri (Ayarlar → Derinlik kamerası, Ayarlar → LiDAR) ölçülüp girilmeli, koruma yeniden açılmalı.
3. **Kolda iki çubuk birlikte:** Emre sağ çubukla dönüp sol çubukla ileri gidince yalnız birinin algılandığını söyledi. Kodda iki eksen bağımsız; sebep (hayalet engel ileri hızı sıfırlıyor olabilir ya da ölü bölge) sürüş kaydından (`kaynak=kol` satırları) bakılacak — Jetson o an ağda değildi.
4. Yönler: M1 = sol varsayıldı ve sürüşte doğru görünüyor; ileri komutunda araç dönerse **Sol ve sağı değiştir**.
5. Regülatör çıkış gerilimi (kalkan Arduino'yu VIN'den besliyor; Uno 20 V üstüne dayanmaz). Güç kesmesi firmware hatasıymış; regülatör artık şüpheli değil ama gerilimi ölçülmedi.
6. Rölenin B tuşu ne yapıyor; röle kumandayla güvenilir kesiyor mu.
7. Jetson'ın USB çoğaltıcısında `1-2.2` (ve bir ara `1-2.1`) girişi aygıt tanımadı (`error -71`).
8. **Enkoderler** (4 motorda var): pinleri A2–A5'e taşı (A0/A1 akım ölçümünde), motor/enkoder modeli öğrenilecek. Kalıcı hız/dönüş doğruluğu ve konumlama için şart.
9. Sonra: Pi kameraları sarı portlara, ilk raf taraması, gerçek depo tanımı (demo deposu gerçek robotta yanlış), telefondan sürüşün gerçek telefonda denenmesi.

## Ek (16 Kasım, Ömerhan'ın oturumu): konumlama, dal `ozellik/konumlama`

> Emre otonomluk ve ROS tarafını Ömerhan'a bıraktı. Bu çalışma `ozellik/konumlama` dalında yapıldı; 19 Kasım'da `main`'e alındı.

**Yapılan (arka uç):**
- `backend/envanter/robot/localization.py`: LiDAR taramasını depo düzeniyle eşleştiren Monte Carlo konumlama (parçacık süzgeci; AMCL ile aynı aile). Harita raf tabanlarından ve dış duvarlardan kurulur. Yalnız izleme yapar: başlangıç konumu son kayıttan ya da "Konumu ayarla"dan gelir.
- Çalışma zamanı konumu tahmine yumuşakça çeker. Durumlar: `init / ok / weak / lost`. Konum güvenilmezse tam tur durur; operatör konumu düzeltmeden sürdürülemez.
- Gerçek robotta tam tur ayrı izinle açılır: ayar `localization.allow_real_tour`, varsayılan **kapalı**.
- Simülasyonda "gerçekçi konum" kipi (`localization.sim_realistic`): tekerler kayar, konum gerçek robottaki gibi komuttan tahmin edilip yalnız LiDAR ile düzeltilir. Varsayılan simülasyon değişmedi.
- Küçük düzeltmeler: Windows'ta kalan 11 test (firmware testleri atlanıyor, `/api/system` hatası giderildi), LiDAR tarama hızı hesabında sıfıra bölme.

**Doğrulanan (yalnız simülasyon, Windows + Python 3.12):** 172 test geçti, 10 firmware testi Windows'ta atlandı. Gerçekçi kipte tam tur: 72 göz, 7/7 anomali, 0 yanlış alarm, 0 çarpışma, en kötü konum hatası 0,2 m'nin altında. Konumlama kapalıyken aynı sürüşte hata 0,5 m'yi aşıyor.

**Doğrulanmayan:** gerçek LiDAR, açık çerçeveli gerçek raf, yanlış ölçüyle girilmiş depo düzeni, Jetson'daki işlemci yükü, Python 3.10'da test koşusu.

**Kalan (bu daldan devam):**
1. **Arayüz yapılmadı:** Ayarlar'da "Konumlama" bölümü yok (`web/src/pages/settings/sections.ts` ve `SettingsPage.tsx` menüsü), konumlama durumu gösterilmiyor (`public_state.localization`, `pose_error`; `types.ts`, `Overlay.tsx`, `OverviewPage.tsx`), `DrivePage.tsx` ve `format.ts` içindeki "gerçek robotta henüz yok" metinleri eski. Ayarlar şimdilik yalnız API ile değişir: `PUT /api/settings/localization`.
2. `YAZILIM.md`, `DURUM_VE_PLAN.md` (§3, §5.2 madde 1–2), `GUNCEL_DURUM.md` ve `robot/DEVREYE_ALMA.md` (konumlamayı sahada doğrulama adımları) henüz güncellenmedi.
3. K-013 kararı (aşağıdaki öneriyle) ve Ara Rapor 2.

## Ek 2 (16 Kasım, Ömerhan'ın oturumu): UTM-30LX ve ROS 2, dal `ozellik/ros2-utm30lx`

> Ömerhan'ın kararı: **ROS'suz devam edilmeyecek** (K-013 → (a) katmanlı). LiDAR'ın etiketi okundu: **Hokuyo UTM-30LX** (CODE UUTM001, Aralık 2013). Bu dal `ozellik/konumlama`nın üstündedir; 19 Kasım'da Emre'nin isteğiyle `main`'e alındı (ileri sarma, 202 test geçti). Bundan sonra tek `main` üzerinden ilerlenir.

**Yapılan**
- **LiDAR:** varsayılanlar UTM-30LX'e göre (270°, 0,1–30 m), sanal LiDAR da öyle (1081 ışın, 25 ms). Sürücü zaten modele özgü sabit taşımıyordu; sahte UTM-30LX ile test eklendi. Sensör USB'den beslenmez: **12 V DC** ister (kahverengi +12 V, mavi 0 V, ~1 A); yeşil/beyaz kullanılmaz. 6S bataryadan doğrudan beslemeyin.
- **Sunucu ucu:** `backend/envanter/robot/ros.py`, `api/ros.py` (`/api/ros/config|map|state|update`). Sunucu LiDAR turunu, odometriyi (`odom` ekseni), hedefi ve depo düzeninden haritayı verir; ROS map→odom (AMCL), hız komutu (Nav2) ve hedef durumunu geri yollar. Donanım, engel koruması, acil duruş ve görevler sunucuda kalır. Ayar: `localization.mode` = `ros` (varsayılan) | `builtin` (ROS'suz yedek süzgeç) | `off`.
- **ROS 2 paketi:** `ros2/src/depogoz_ros` (köprü düğümü `kopru`; `kopru`, `haritalama`, `gezinme` başlatıcıları; `config/nav2.yaml`, `slam.yaml`, `gezinme_bt.xml`). Kurulum: `sudo bash ros2/kur.sh` (Ubuntu 22.04: Jetson ya da WSL), sonra `cd ros2 && colcon build --symlink-install`. Köprü operatör yetkili API anahtarı ister (`api_key:=` ya da `DEPOGOZ_API_KEY`).
- **Deneme betiği:** `ros2/deneme/sim_tur.py` (simülasyonda tam turu başlatıp izler).

**Doğrulanan**
- Windows (Python 3.12): LiDAR değişikliğinden sonra tam koşu 174 geçti, 10 atlandı. ROS ucu testleri (`tests/test_ros.py`) 17 geçti; uzun süren `test_tour_is_driven_by_nav_commands` son değişiklikten (belirsizlik toleransı) önce geçmişti, sonra yeniden koşulmadı.
- WSL Ubuntu 22.04 + Python 3.10 (Jetson'a eş): tam koşu 200 geçti, 1 kaldı (`test_robot_api.py::test_mission_lifecycle_over_api`; tek başına geçiyor, sıraya bağlı; nedeni bulunmadı). Firmware testleri burada koştu.
- WSL'de gerçek ROS 2 Humble + AMCL + Nav2, sanal robotla ("gerçekçi konum" kipi): paket derlendi, bütün Nav2 düğümleri etkinleşti, AMCL sanal robotu ~1–4 cm hatayla konumladı, Nav2 robotu başlangıçtan ilk raf gözünün önüne götürdü.

**Doğrulanmayan / yarım kalan**
- **Tam tur ROS ile baştan sona koşulmadı.** İlk denemede görev, dönüşte AMCL'nin yön belirsizliği bir an eşiği aşınca durakladı. İki düzeltme yapıldı ama **yeniden denenmedi**: kısa süreli aşıma tolerans (`ros.py`, `lost_after_s`) ve AMCL'nin `alpha1–4` değerlerinin düşürülmesi (`nav2.yaml`).
- `haritalama.launch.py` (slam_toolbox) hiç çalıştırılmadı. Harita dosyasıyla (`harita:=`) gezinme denenmedi.
- Gerçek UTM-30LX, gerçek robot, Jetson: hiçbiri denenmedi.
- Arayüz: Konumlama ayar bölümü ve ROS durumu hâlâ yok (Ek 1'deki madde geçerli). `ros2/README.md` yazılmadı. `YAZILIM.md`, `DURUM_VE_PLAN.md`, `GUNCEL_DURUM.md`, `DEVREYE_ALMA.md`, `DONANIM_ENVANTERI.md` (LiDAR modeli) güncellenmedi.

**Devam etmek için (WSL deneme ortamı Ömerhan'ın bilgisayarında kurulu: dağıtım `depogoz-ros`)**
1. Sunucu: `ENVANTER_DATA_DIR=... depogoz serve --port 8000 --sim`, Ayarlar'dan (ya da API ile) `localization.sim_realistic = true`.
2. `ros2 launch depogoz_ros gezinme.launch.py api_key:=dg_...`
3. `python3 ros2/deneme/sim_tur.py --key dg_...` ve sonucu bu nota yazın.

## Sırayla okunacaklar

1. Bu dosya.
2. [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md): robot ne kadar otonom, neler ters gidebilir, neler yapılacak (araç gerektirenler ve araç olmadan kod tarafında yapılabilecekler ayrı).
3. [GUNCEL_DURUM.md](GUNCEL_DURUM.md): proje nerede, donanım nasıl bağlı, sıradaki işler.
4. [YAZILIM.md](YAZILIM.md): mimari, kipler, yetkiler, API, kod haritası, bilinen sınırlar.
5. [robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md): araç eldeyken yapılacak sıralı denemeler.
6. [KARARLAR.md](KARARLAR.md): son kararlar K-018–K-026; K-013'ün "Fiilî durum" notu (robotta ROS'suz yol çalışıyor).
7. Gerektikçe: [pi/KAMERA_DUGUMU.md](pi/KAMERA_DUGUMU.md), [../firmware/README.md](../firmware/README.md), [CALISMA_REHBERI.md](CALISMA_REHBERI.md) (Jetson'a bağlanma, tuzaklar).

## Donanım (6 Aralık)

Ayrıntı: [donanim/DONANIM_ENVANTERI.md](donanim/DONANIM_ENVANTERI.md), özet: [GUNCEL_DURUM.md](GUNCEL_DURUM.md) "Donanım şu an".

- **Kamera:** kit IMX519 kameraları HAT'siz çalışmıyor (S-006). Şu an tek kamera: CamArray HAT → Raspberry Pi 4 (RX2 kanalı), modeme Ethernet. 15 Kasım'daki "4 × Pi 3" düzeni bu yüzden kurulamadı.
- **LiDAR:** Hokuyo UTM-30LX (12 V). **RealSense D435:** önde. **PS4 kolu:** Bluetooth, Jetson'a eşli.
- **Sürüş:** Arduino Uno + Pololu Dual VNH5019 (20 kHz PWM), 4 motor, skid-steer; motor hattında 12 V regülatör (hız ~0,3 m/s).
- **Enkoder:** Maxon, Pico ile sayılacak (K-016); takılmadı. **IMU yok.**
- **Acil durdurma:** uzaktan kumandalı röle + anahtar; yazılım göremiyor (S-011); röle dönüşte düşüyor (S-012).
- **Direk:** sabit. **Batarya:** 6S LiPo, gerilim ölçülmüyor.

## Yazılımın parçaları (16 Kasım tablosu, 6 Aralık'ta güncellendi)

| Alan | Ne | Nerede |
|---|---|---|
| Kimlik | Giriş, ilk kurulum, roller (izleyici / operatör / yönetici), oturum çerezi, API anahtarı, giriş kilidi, köken denetimi | `backend/envanter/security.py`, `api/auth.py`, `api/deps.py` |
| Yönetim | Kullanıcılar, arayüzden değişen ayarlar (9 bölüm), denetim kaydı, sistem bilgisi / günlük / yedek | `api/admin.py`, `api/system.py`, `services/settings_store.py`, `services/audit.py` |
| Robot | 20 Hz denetim döngüsü, skid-steer kinematiği, engel koruması (geri gidişte kör hareket sınırı dahil), acil duruş, konum tahmini | `backend/envanter/robot/` (`runtime.py`'nin başındaki açıklamayı okuyun) |
| Sürücüler | Arduino sürüş kartı (seri), Hokuyo SCIP 2.0, RPLIDAR A serisi, RealSense, PS4 kolu (evdev) | `robot/drive.py`, `robot/lidar/`, `robot/depth.py`, `robot/gamepad.py` |
| Simülasyon | Sanal depo + sanal robot / LiDAR / derinlik / kameralar; gerçek donanımla aynı kod yolu | `robot/world.py` |
| Görevler | Elle tarama, koridor taraması (LiDAR ile raf takibi), tam tur (haritayla, akarak; robotta çalıştı), başlangıca dönüş, deney ölçümleri | `robot/missions.py`, `api/missions.py` |
| Haritalama ve gezinme | LiDAR haritası, kayıtlı haritada konum, A* gezgin, hassas yaklaşma, raflar haritaya, harita değişiklik katmanı | `robot/slam.py`, `robot/haritaci.py`, `robot/gezgin.py`, `robot/degisim.py`, `api/haritalama.py` |
| Raporlar ve araçlar | PDF tarama raporu, WMS CSV biçimleri, `depogoz doctor` | `services/scan_report.py`, `services/veri_bicimleri.py`, `services/doctor.py` |
| Kameralar | Kamera merkezi (Pi / Jetson CSI / sanal), ağ duyurusuyla bulma | `robot/cameras/hub.py`, `api/cameras.py` |
| Pi ajanı | Tek dosyalık HTTP kamera sunucusu (`--mock` ile kamerasız denenir), kurulum betiği, servis | `pi/` |
| Göz eşleme | Kod → raf gözü: robot konumu + kamera geometrisiyle izdüşüm (K-026) / görev / adres etiketi / stok listesi; çok gözlü kare; koli kodu biçimi (K-025); ürün adedi | `services/izdusum.py`, `services/association.py`, `services/capture.py`, `services/inventory.py` |
| Firmware | Arduino Uno sürüş kartı; robotta VNH5019 (ayrıca BTS7960 / L298N / PWM+DIR); bekçi, rampa, sağlama, akım ölçümü. Enkoder sayacı Pico'da | `firmware/surus/` (ayarlar `config.h`), `pico/` |
| Arayüz | Giriş ekranı, sol menü, Genel bakış, Dijital ikiz, Sürüş ve görev, Taramalar, İnceleme, Envanter, Kameralar, Cihazlar, Okuma testi, Ayarlar | `web/src/` |
| Kurulum | Jetson servisine seri port / kol / kamera grupları | `jetson/depogoz.service` |
| Belgeler | Yazılım, devreye alma listesi, Pi kamera düğümü, firmware, kararlar K-011–K-015, proje günlüğü | `docs/`, `firmware/README.md` |

Eski "Demo taramayı başlat" kaldırıldı; yerine simülasyon kipi ve **Genel bakış → Simülasyon turunu başlat** var.

## Doğrulananlar ve doğrulanmayanlar (6 Aralık)

**Robotta doğrulandı**
- Firmware Arduino'ya yüklendi (19 Kasım), dört teker dönüyor; elle sürüş klavye, kabin ve PS4 koluyla.
- LiDAR (UTM-30LX) ve RealSense bağlı; engel koruması çalışıyor.
- Koridor taraması (22 Kasım, 19,8 m, 33 çekim).
- Haritalama enkodersiz (25 Kasım; iki harita birbirine uyuyor, başa dönüş 1,7–4,2 cm), haritada konum, hedefe gidiş ve başlangıca dönüş (2–3 cm, göz ölçüsü).
- Kit kamerası Pi 4 + HAT ile; Orin Pi'yi buluyor, görüntü ve otomatik odak çalışıyor; telefondaki QR %100; odak hesabı (0,74 m) ölçülen uzaklıkla (~0,75 m) uyuşuyor.
- Tam tur: rafa gitti, göze 2,4–6 cm ile vardı, çekip kodu okudu (30 Kasım, bir kez).

**Yalnız testlerde ve simülasyonda doğrulandı**
- 357 test; GitHub Actions'ta (Ubuntu, Python 3.10) her push'ta geçiyor. `test_drive.py::test_commands_are_repeated_and_go_stale` zamanlamaya bağlı, ara sıra düşüp yeniden koşunca geçiyor.
- Simülasyonda tam tur: senaryodaki sorunlu gözlerin hepsi yakalanıyor, yanlış alarm yok.
- 4–6 Aralık işlerinin hepsi (yukarıdaki "Jetson'a gönderilmeyenler").
- Harita değişiklik katmanı (K-023), Cauchy ağırlığı, dal-ve-sınır aramasının Jetson'daki süresi.

**Doğrulanmadı**
- Basılı Code 128 (KL-) etiketle okuma oranı ve mesafe.
- Röle sorunu giderildikten sonra başlangıca dönüş ve uzun tur.
- Birden çok kamera; R1 rafının okunması.
- Enkoderle sürüş (takılmadı); motor çalışırken Pico sayımı.
- ROS 2 + Nav2 yolunun robotta çalışması (yalnız WSL'de sanal robotla).
- Açık çerçeveli gerçek rafta koridor taraması (laboratuvar rafları üst üste).
- Pi ajanı 1.3.0 ve `depogoz doctor` Jetson'da.

## Kalan işler

Sıralı ve gerekçeli liste: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md) §5. Ekip kararları §5.3'te (K-013'ün kalıcı yolu, enkoder, dört kamera düzeni, direk kontrolcüsü).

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

Gerçek donanımla: `depogoz serve --real` (ya da **Ayarlar → Robot ve sürüş → Simülasyon** kapalı; Jetson'da varsayılan budur). Yönetici hesabı tarayıcıdaki ilk kurulum ekranından ya da `depogoz create-admin <ad>` ile oluşturulur. `.claude/launch.json`'daki `depogoz-sim` aynı sunucuyu önizleme için başlatır.

## Çalışma kuralları

- Kullanıcı Türkçe yazar; belgeler, arayüz metinleri, kod açıklamaları ve commit mesajları Türkçedir.
- Commit biçimi `alan: ne yapıldı`. Yazılım ve donanım doğrudan `main`'de (26 Kasım kararı); push'tan önce `git fetch` ile öteki kişinin işine bakın. Her push'ta GitHub Actions testleri çalıştırır.
- Oturum sonunda proje günlüğünü güncelleyin: `docs/veri.js`'e kayıt ekleyin, commit'ten sonra `python3 araclar/commitleri_guncelle.py` çalıştırıp `docs/commitler.js`'i ayrıca commit'leyin (README → Çalışma düzeni).
- Verilen her teknik karar `docs/KARARLAR.md`'ye ve `docs/veri.js`'teki `kararlar` listesine yazılır.
- **Parola, anahtar, IP dışındaki kişisel bilgi depoya girmez.** Belgelerde "ayrıca söylenir" denir.
- Jetson Python 3.10 kullanır: 3.11'e özgü sözdizimi kullanmayın. Yeni Python bağımlılığı eklemeden önce aarch64 paketinin varlığına bakın.
- Doğrulanmayan şeyi doğrulanmış gibi yazmayın; bu dosyadaki "Doğrulanmadı" listesini güncel tutun.
- Robotu hareket ettiren kodda değişiklikten sonra `backend/tests/test_runtime.py` ve `test_robot_core.py` geçmeli; bekçi ve engel koruması testlerini gevşetmeyin.

## Bu bilgisayarda yapılan değişiklikler (depo dışı)

- Homebrew ile `python@3.11` (eski sanal ortam buna bakıyordu), `uv` ve `arduino-cli` kuruldu; `arduino-cli` AVR çekirdeğini `~/Library/Arduino15` altına indirdi (Rosetta olmadan derleyemiyor).
- `var.nosync/sim/` oluşturuldu (simülasyon verisi; git'e girmez). Buradaki yerel yönetici hesabı kullanıcıya aittir; parolası hiçbir dosyada yazılı değildir.
