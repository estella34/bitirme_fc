# Araştırma istemi: elle gezerken okuma, değişen depoda konum bulma, RealSense ve salınım

> 10 Aralık 2026'da hazırlandı. Derin araştırma aracına (Gemini / ChatGPT Deep Research vb.) `---` altından itibaren olduğu gibi yapıştırılır. Sonuç gelince özeti `docs/KARARLAR.md`'ye ve devir notuna işlenir. Önceki istemler: [OTONOMI](ARASTIRMA_PROMPTU_OTONOMI.md), [HARITA_GUNCELLEME](ARASTIRMA_PROMPTU_HARITA_GUNCELLEME.md), [KONUMLAMA_2](ARASTIRMA_PROMPTU_KONUMLAMA_2.md).

---

Sen mobil robotik (konumlama, sensör füzyonu, hareket denetimi), makine görmesiyle barkod okuma ve insan-robot arayüzü konusunda uzman bir araştırmacısın. Aşağıdaki robot için kaynaklı, güncel (2018–2026, özellikle 2023–2026) ve doğrudan uygulanabilir bir rapor istiyorum.

**Biçim kuralları:**
- Cevabı **Türkçe** yaz; teknik terimlerin İngilizcesini parantez içinde ver.
- Uydurma kaynak verme; bulamadığını "bulamadım" diye yaz.
- Üretici beyanını, hakemli bulguyu ve forum / blog deneyimini ayrı ayrı işaretle.
- "ROS 2 kurun, Nav2 kullanın" gibi genel tavsiye verme. ROS'suz Python/NumPy kodumuza **ne eklenmeli**, onu söyle.
- Bizim yaptığımız ya da düşündüğümüz bir şey yanlışsa açıkça söyle ve nedenini yaz.

## 1. Proje ve donanım

- **Proje:** DepoGöz. Depo raflarındaki koli etiketlerini kamerayla okuyup stok kaydıyla karşılaştıran robot; lisans bitirme projesi. 2 öğrenci, final 15 Ocak 2027 (~5 hafta). Demo: laboratuvarda 2–3 raf.
- **İşlemci:** Jetson Orin Nano 8 GB (JetPack 6.2.1, Python 3.10, aarch64). ROS yok; FastAPI sunucusu + NumPy + React arayüz.
- **LiDAR:** Hokuyo UTM-30LX, 2B, 270°, 40 Hz, yerden 57 cm. Arkada 90° kör dilim.
- **Derinlik kamerası:** Intel RealSense D435 (**IMU'suz**), önde, yerden 40 cm, 14° aşağı eğik. Derinlik 424×240, renkli 848×480.
- **Raf kamerası:** Sony IMX519 (16 MP, 4656×3496, rolling shutter, otomatik odaklı), yaklaşık 66° × 49,5° görüş. Arducam CamArray HAT ile Raspberry Pi 4'e bağlı; Pi kareyi ağdan Jetson'a gönderiyor. Şu an **tek kamera** var, robotun **sağ yanına** bakıyor, ~1,86 m yükseklikte. Rafa uzaklık ~0,8–0,9 m. Ek aydınlatma yok.
- **Gövde:** kızaklı yönlendirme (skid-steer), 65 × 52 cm, en çok ~0,30 m/s. **Enkoder ve IMU yok** (danışman ilk aşamada enkoder istemedi).
- **Sürüş:** klavye, ekran ya da PS4 koluyla elle sürüş (ölü adam anahtarlı) ve kayıtlı haritada otonom gidiş çalışıyor. LiDAR + RealSense engel koruması iki kipte de açık.
- **Etiketler:** kolilerde Code 128, `KL-` + rakam; planlanan dar çubuk genişliği X ≈ 1,0 mm. Numara **ürünü** gösterir, yani aynı üründen 5 kolide aynı kod vardır. Raf gözlerinin adres etiketi QR olabilir. Çözücü: zxing-cpp.

## 2. Konu A: sürücü gezerken otomatik okuma ("manuel depo gezintisi")

### Ne istiyoruz

Otonom tur kalsın, ama ayrıca şu kip olsun: **operatör robotu elle sürer, robot arka planda kendiliğinden okur ve her şeyi kaydeder.**

1. Sürerken görünen QR ve barkodları otomatik okusun; operatör hiçbir tuşa basmasın.
2. Odağı kendisi ayarlasın.
3. Her okuma için **o andaki hız**, konum, rafa uzaklık, odak, pozlama ve keskinlik kaydedilsin. Gezinti bitince "hangi hızda yüzde kaç okuduk" çıksın.
4. Robot bir kodu göremezse operatör tek tuşla "**burada kod var**" desin. Bu işaret konumu ve görüntüsüyle kaydedilsin, sonra incelensin ya da robot o noktaya dönüp yeniden okusun.
5. Arayüzde ayrı bir görev olarak, ayrıca sürüş kabini görüntüsünde (canlı kamera üstünde) görünsün: okunan kodlar, kaçan yerler, "çok hızlısın" uyarısı.

### Elimizde ne var

- **"Elle tarama" görevi:** operatör sürerken sabit aralıkla (varsayılan 2 sn) 16 MP çekip çözüyor. Hız kaydetmiyor, kod olup olmadığına bakmıyor, kaçanı işaretlemiyor.
- **Süre:** 16 MP çek-ve-oku robotta ölçüldü: toplam 2,9 sn (çekim 1,3, çözme 1,2, kayıt 0,5). 0,3 m/s'de bu sürede 0,9 m yol gidilir.
- **Önizleme akışı:** 1152 × 864, ~8 kare/sn. Hesabımız (0,8 m uzaklıkta görüş genişliği ~1,04 m): önizlemede ~1,1 piksel/mm, 2×2 birleştirilmiş (binned, ~2328 × 1748) kipte ~2,2 piksel/mm, tam çözünürlükte ~4,5 piksel/mm. Yani X = 1 mm'lik Code 128 önizlemede modül başına ~1 piksel kalıyor; büyük olasılıkla okunmaz.
- **Odak:** otonom turda rafa uzaklıktan hesaplanıp kilitleniyor (diyoptri = 1/uzaklık). Sürekli otomatik odak kapalı, çünkü hareket hâlinde odak ararken kare bulanıyor. Göz okunamazsa bir kez otomatik odak yapılıyor (1–2 sn).
- **Pozlama:** elle ayarlanabiliyor (1–2 ms planlandı), varsayılanı otomatik.
- **Hız ölçümü görevi:** aynı etiketleri 0,05–0,30 m/s arası sekiz hıza kadar otonom geçip okunabilen en yüksek hızı buluyor. Yalnız otonom çalışıyor, robotta henüz denenmedi.
- **Sayım:** kodun görüntüdeki yeri + robot konumu + kamera geometrisiyle raf yüzündeki noktası bulunuyor; 15 cm'den yakın aynı kodlar tek koli sayılıyor.

### Araştırma soruları

1. **Hareket bulanıklığı bütçesi.** Bulanıklık = hız × pozlama. Code 128 ve QR için dar çubuğun / modülün kaçta kaçına kadar bulanıklık tolere edilir (hakemli ya da üretici verisi)? 0,05–0,30 m/s için gereken pozlama tablosu; IMX519'da bu pozlama için gereken ışık (lüks) ve LED seçimi (sürekli / flaş, güç, açı, parlama). Motor titreşimi ve direk sallanması hesaba nasıl katılır?
2. **Etiketin yönü.** Robot yatay giderken çubukları dikey olan (picket fence) ve yatay olan (ladder) Code 128 arasında bulanıklık açısından fark ne? Etiketi 90° çevirerek basmak bu işi kolaylaştırır mı, sakıncası nedir?
3. **Rolling shutter.** IMX519'un satır okuma süresi ne? 0,3 m/s'de 0,8 m'den eğilme (skew) kod okumayı etkiler mi? Global shutter kameraya (ör. IMX296) geçmek gerekir mi, piksel sayısı yeter mi?
4. **Hangi çözünürlükte akış?** Kod bulma ve çözme için modül başına kaç piksel gerekir? 2328 × 1748 kipinde Pi 4 + CamArray HAT kaç kare/sn verir? Seçenekleri karşılaştır:
   - (a) orta çözünürlükte sürekli akışta doğrudan çözmek;
   - (b) düşük çözünürlükte etiketi bulup tam çözünürlükte yalnız o bölgeyi çekmek / kırpmak;
   - (c) sürekli 16 MP çekmek;
   - (d) çözmeyi Pi'de yapıp yalnız sonucu göndermek.
   Her biri için gecikme, ağ yükü, Pi ve Jetson yükü.
5. **Etiket bulma.** "Burada etiket var ama çözemedim" diyebilmek için hafif yöntemler (klasik gradyan, YOLO nano + TensorRT, zxing-cpp'nin "hata döndür" seçeneği). Bu sayede operatör işaretlemeden de kaçanları otomatik kaydedebilir miyiz?
6. **Odak.** Elle sürüşte rafa uzaklık sürekli değişir (0,6–1,5 m). Yöntemleri karşılaştır:
   - LiDAR'ın yan ışınlarından uzaklığı ölçüp merceği ona göre sürmek (bizim önerimiz);
   - sürekli otomatik odak (PDAF / kontrast);
   - sabit odak + alan derinliği.
   IMX519'un alan derinliğini (f/1.75 civarı, 4,28 mm) 0,6–1,5 m için hesapla. VCM merceğin yerleşme süresi, histerezisi ve sıcaklıkla kayması ne kadar? Diyoptri kalibrasyonu nasıl yapılır? LiDAR 57 cm yükseklikte, kamera 1,86 m'de: raf yüzü düz değilse ne olur?
7. **Çok kareli birleştirme.** Aynı etiketi art arda 5–10 karede görünce okuma olasılığı nasıl artar? Oylama, en keskin kareyi seçme, süper çözünürlük: hangisi gerçekten işe yarar?
8. **Aynı koliyi iki kez saymamak.** Elle sürüşte robot ileri geri gider, aynı rafı iki kez geçer. Kod metni de aynı ürünün bütün kolilerinde aynı. Konum hatası 3–5 cm iken "aynı koli mi, yanındaki koli mi" kararı için yöntemler (izleme, izdüşüm, veri ilişkilendirme).
9. **Operatörün "burada kod var" işareti.** Ticari envanter ve saha denetim uygulamalarında istisna işaretleme nasıl tasarlanmış? Sürücünün dikkatini dağıtmayan arayüz (PS4 kolunda tek tuş, ses, titreşim, ekranda en az bilgi)? İşaret anında neler kaydedilmeli (önceki 2–3 sn'nin kareleri dahil)? İşaretlenen yerler sonradan otonom "geri dön ve oku" görevine nasıl çevrilir?
10. **Hız geri bildirimi.** Sürücüye "bu hızda okuyamıyorum" demek mi, hızı otomatik sınırlamak mı daha doğru? Benzer sistem var mı (elle itilen tarama arabası, forklifte takılan envanter kamerası, Gather AI, Dexory, Simbe Tally)?
11. **Enkodersiz hız.** Hız yalnız LiDAR konum izlemesinden ya da sürüş komutundan geliyor. Okuma başına hız kaydı için bu yeterli mi, hatası ne olur, nasıl süzülmeli?
12. **Deney tasarımı.** Hız – okuma oranı eğrisini tez için nasıl çıkarırız? Kaç etiket, kaç tekrar, hangi hızlar, uzaklıklar, açılar, ışık; güven aralığı (ör. Wilson) ve lojistik regresyon. "Okunması gereken kod sayısı"nı (yer gerçeği) nasıl belirleriz? Otonom ve elle gezinti adil biçimde nasıl karşılaştırılır?

## 3. Konu B: değişen ve birbirine benzeyen depoda konum bulma

### Sorun

Robot açılınca ya da kaybolunca kayıtlı haritada yerini çoğu zaman kendisi bulamıyor; operatör haritada yerini gösteriyor. İki ayrı sebep var:
- **Ortam değişmiş:** yeni koliler ve eşyalar geldi, tarama eski haritaya uymuyor.
- **Benzer yerler (perceptual aliasing):** raf koridorları birbirine benziyor, iki aday da iyi oturuyor. Sistem bilerek karar vermiyor ve "robotun yerini gösterin" diyor.

### Şu anki yöntem

- Bütün haritada dal-ve-sınır (branch-and-bound) tarama eşleştirme, tek tarama ile.
- Aday kabulü ışın ışın: duvara oturan, haritadaki yüzeyden önce biten (yeni eşya olabilir, hoş görülür) ve duvarın içinden geçen (yanlış yer sayılır) ışınların oranı. İlk iki aday arasındaki fark 0,08'den azsa reddediliyor.
- Son bilinen konum diske yazılıyor ve önce oraya bakılıyor.
- İzleme tek hipotezli (Gauss-Newton, Cauchy ağırlıklı). AMCL / parçacık filtresi yok.
- Kayıtlı harita donuk; değişiklikler ayrı katmanda. Konumlama yalnız kayıtlı haritayı kullanıyor.
- RealSense konumlamada **hiç** kullanılmıyor.

### Bizim fikrimiz (eleştir)

RealSense ile de bir harita çıkaralım; robot yerini ararken LiDAR taramasının yanında RealSense'in gördüğünü de önceki RealSense haritasıyla karşılaştırsın.

Kuşkumuz: RealSense'in gördüğü alçak eşyalar (koli, palet, sandalye) depoda **en çok yer değiştiren** şeyler; görüşü de dar (~2–4 m). Geometrisi benzer koridorları ayırmaya yetmeyebilir. Renkli görüntüsü (tabela, işaret, raf etiketi) daha ayırt edici olabilir.

### Araştırma soruları

13. RealSense'i konum bulmada kullanmanın yolları; her biri için kazanç, Orin Nano'daki yük, ROS'suz kurulabilirlik ve gün tahmini:
    - (a) derinlikten 2,5B / 3B harita ile eşleştirme (ör. nvblox, OctoMap, çok katmanlı 2B ızgara);
    - (b) renkli görüntüyle yer tanıma (visual place recognition: NetVLAD, MixVPR, AnyLoc, DINOv2 tabanlı, DBoW); benzer koridorlarda başarısı;
    - (c) görsel odometri / görsel SLAM (cuVSLAM, RTAB-Map, ORB-SLAM3); IMU'suz D435 ve dokusuz zeminle gerçekçi mi?
    - (d) duvara AprilTag / ArUco yapıştırıp renkli kamerayla okumak: gereken boy, okunma uzaklığı ve açısı, 40 cm'den aşağı eğik kamerada nereye asılmalı, konum hatası, kaç tane gerekir?
14. **Raf adres etiketlerini işaret gibi kullanmak.** Yana bakan 16 MP kamera raf gözünün QR adresini okuyunca robotun hangi rafın hangi gözünde olduğu kesin biliniyor. Bunu konum bulmaya ("iki adaydan hangisi") ve izleme düzeltmesine nasıl katarız? Literatürde örnek var mı?
15. **Bakıp karar vermek yerine hareket edip elemek.** Birden çok adayı tutup robot döndükçe / ilerledikçe eleme (multi-hypothesis tracking, parçacık filtresi, etkin konumlama / active localization). 5–20 adayla NumPy'de en basit sağlam uygulama nasıl olur? Robot kaç metre gitmeli ya da kaç derece dönmeli? Konumu bilinmeyen robotun kısa hareketi nasıl güvenli yapılır?
16. **Değişmiş ortam.** Tarama eşleştirmede yalnız kalıcı yapıya (duvar, raf dikmesi, kolon) güvenmek: haritada kalıcı / geçici ayrımı, uzun süreli haritalama, "kısa kalan ışın"ı yeni eşya sayma. Ortamın ne kadarı değişince 2B eşleştirme çöker (yayımlanmış sayılar)? Konumlamanın güncellenmiş katmanı da kullanması ne zaman güvenli, ne zaman haritayı zehirler?
17. **En ucuz çözümler.** Robotu hep aynı park noktasından başlatmak, kapanmadan önce konumu kaydetmek, park yerine bir işaret koymak. Ticari robotlar (MiR, OTTO, Locus) açılışta ne yapıyor?
18. **Karar:** 5 haftamız varsa yukarıdakilerden hangi ikisini, hangi sırayla yapalım? Başarı nasıl ölçülür (kaç yerden, kaç deneme, doğru bulma / yanlış bulma / "bilmiyorum" oranları)? Yanlış yerde "buldum" demek "bulamadım" demekten çok daha tehlikeli; eşikler buna göre nasıl seçilir?

## 4. Konu C: RealSense'i haritalamada kullanmak

- **Durum:** haritayı yalnız LiDAR çıkarıyor. Haritalama sırasında RealSense verisi kullanılmıyor. Kayıtlı haritada gezerken RealSense'in gördüğü alçak engeller (yer düzleminden 6–52 cm) ayrı bir katmana yazılıyor ve haritayla saklanıyor; yol planlama bunu engel sayıyor, konumlama kullanmıyor.
- **Planımız:** haritalarken de alçak engelleri, LiDAR SLAM'in bulduğu konumla aynı ayrı katmana yazmak. Ana haritaya karıştırmamak.

19. Bu plan doğru mu? 2B LiDAR haritası + ayrı alçak engel katmanı yaklaşımının literatürdeki adı ve örnekleri. Döngü kapatma konumları sonradan düzeltince derinlik katmanı nasıl yeniden çizilmeli?
20. D435'in 0,5–4 m'deki gerçek hatası, parlak beton zeminde ve strech filmli palette davranışı, zemin ayırma, eğim kalibrasyonu (kamera 14° eğik).
21. Sunum için renkli 3B harita (nokta bulutu / TSDF) çıkarmanın en az emekli yolu; LiDAR konumunu kullanıp yalnız birleştirme yapmak (kendi SLAM'ini çalıştırmadan). Open3D aarch64 + Python 3.10'da çalışıyor mu?

## 5. Konu D: engel önünde salınım (osilasyon)

### Yaşanan

Otonom giderken robot engelin önünde sağa sola dönüp duruyordu. Danışman parametreleri değiştirmeyi önerdi. Simülasyonda konuma gecikme (0,3 sn) ve gürültü (1,5 cm, 0,6°) ekleyince benzer bir hareket oluştu. Gecikme ve gürültü **varsayım**, robotta ölçülmedi; gerçek robottaki sebebin aynı olduğu henüz doğrulanmadı.

- **Bulduğumuz sebep:** yol izleyici (pure pursuit) ileri + küçük dönüş istiyor. Engel koruması ileri hızı sıfırlıyor, dönüş payı kalıyor. Kızaklı robot düşük güçte dönemediği için koyduğumuz "en az dönüş gücü" (%50) bu küçük payı tam bir yerinde dönüşe çeviriyor. Konum geç geldiğinden robot yönü geçiyor, ters yöne dönüyor: sınır çevrimi (limit cycle).
- **Denenen parametreler (60 durum):** bakış uzaklığı, dönüş hızı, durma ve yavaşlama mesafesi sorunu bitirmedi. Yalnız en az gücü sıfırlamak bitirdi; gerçek robotta bu mümkün değil (%35 güçte bile dönemiyor).
- **Yaptığımız düzeltme:** engel koruması ileri hızı ne oranda kısıyorsa dönüş payı da o oranda kısılır; önü kapalıyken yerinde dönüş 38° yerine 25°'de başlar, 12°'de biter (histerezis); hedefe 30 cm'den yakın ve önü 2 sn kapalıysa varmış sayılır; 15 sn'de 25 cm'den az yer değiştirip 5 kez yön değiştirirse hedef bırakılır. Simülasyonda 240 denemede yerinde salınan 15'ten 0'a indi. Robotta denenmedi.

### Araştırma soruları

22. Teşhisimiz denetim kuramı açısından doğru mu? Ölü bölge (deadband / stiction) telafisi + gecikme + anahtarlamanın sınır çevrimi üretmesi için kaynak göster. Tanımlayıcı fonksiyon (describing function) ile salınımın genliği ve periyodu kabaca hesaplanabilir mi?
23. Düzeltmemiz literatürdeki yaklaşımlarla karşılaştırınca nasıl (Regulated Pure Pursuit'in çarpışma ve yakınlık ölçekleri, Rotation Shim, DWB'nin salınım ölçütü / oscillation critic, Nav2 ilerleme denetleyicisi, eski move_base'in salınım kurtarması)? Eksik ya da gereksiz ne var?
24. Enkodersiz ve IMU'suz kızaklı robotta küçük açılı dönüş nasıl yapılır? Darbeli dönüş (pulse), statik sürtünme telafisi, gecikmeyi tahminle kapatma (Smith predictor, komutla ileri tahmin). Ucuz bir jiroskop (ör. BNO085) bu sorunu ne kadar azaltır?
25. Gerçek konum gecikmesini robotta, ek sensör olmadan nasıl ölçeriz?
26. Hedef noktası engele çok yakın düştüğünde doğru davranış ne: hedefi kaydırmak mı, erken varış saymak mı, toleransı büyütmek mi?

## 6. Konu E: teleskopik direğin motoru

- **Direk:** sigma alüminyum profil, ip ve makarayla kalkıyor; 20'lik profil çifti `x` çıkınca ortadaki çift `2x` çıkıyor. Kapalı ~1,7 m, açık ~4,3 m. Motor ipindeki yük ~70–100 N, Ø20 mm tamburda ~1 N·m (~10 kg·cm).
- **Alınan motor:** 12 V, 6 dev/dk, sonsuz vidalı (L tipi) redüktörlü küçük DC motor; enkodersiz. Satıcı sayfasında tork değerini bulamadık. Sürücü BTS7960, kontrolcü Raspberry Pi Pico, batarya 6S LiPo (araya 24→12 V düşürücü planlandı).
- **Planlanan deneme:** motor miline 10 cm kol, ucuna 1 L ve 1,5 L su (10 ve 15 kg·cm); kol yatayken gücü kesip 5 dk kayma var mı bakmak.

27. Bu sınıftaki motorun (JGY-370 benzeri, 12 V 6 dev/dk) ölçülmüş sürekli ve kilitlenme (stall) torku, akımı ve dişli dayanımı. Satıcıların yazdığı 25 kg·cm gerçekçi mi, sürekli çalışmada ne kadarı kullanılmalı?
28. Sonsuz vidalı redüktörün kendini kilitlemesine (self-locking) düşey yükte ne kadar güvenilir? Titreşimde kayma, ek fren ya da mandal gereksinimi, insan yanında güvenlik payı.
29. Deneme düzeneğimiz yeterli mi? Ne eklenmeli (akım ölçümü, ısınma, çevrim sayısı)?
30. Ø20 mm tamburda 1,2 mm Dyneema için en küçük sarım çapı, düğüm ve bağlantıda dayanım kaybı, güvenlik katsayısı.

## 7. Rapor biçimi

1. **Yönetici özeti:** en önemli 5 bulgu; bizim yanlış ya da eksik düşündüğümüz noktalar.
2. **Her konu için:** güncel durum → seçenekler tablosu (yöntem, olgunluk, bize uygunluk, yük, emek, risk, kaynak) → bize tek bir öneri.
3. **"Manuel depo gezintisi" için tasarım:** veri akışı, kaydedilecek alanlar tablosu, ekranda gösterilecekler, sürücünün tuşları, hız – okuma oranı raporu.
4. **Konum bulma için karar ağacı:** açılışta, kaybolunca ve iki aday benzer olunca ne yapılır.
5. **5 haftalık plan:** gün tahmini ve her adımın ölçülebilir başarı ölçütüyle. "Final sonrasına kalsın" listesi ayrı.
6. **Deney protokolleri:** hız – okuma oranı, konum bulma başarısı, salınım, motor torku.
7. **Tuzaklar listesi** ve **kaynakça** (bağlantılarla).
