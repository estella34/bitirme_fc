# Hareketli okuma önerileri

> **Durum: öneri, karar değil.** Bunların yapılacağı kesin değil; daha sonra incelenecek. Buradaki hiçbir madde yapılacak iş ya da alınmış karar sayılmamalı; uygulamaya geçmeden önce ekip karar verir ve gerekiyorsa `KARARLAR.md`'ye yazılır.
>
> **24 Kasım 2026, Ömerhan.** İnternette bulunan, kaynağı belirtilmemiş bir öneri metni projemize göre değerlendirildi. İncelenen kod: `ozellik/sade-ayarlar` (`c646789`). **Kod değiştirilmedi, robotta denenmedi.**
>
> Dayanak işaretleri: **[kod]** satırı okundu · **[ölçüm]** çalıştırıldı (nerede olduğu yazılı) · **[hesap]** varsayımları §8'de · **[bilgi]** genel bilgi, bizde doğrulanmadı.
> İlgili: [OKUMA_ZAYIFLIKLARI.md](OKUMA_ZAYIFLIKLARI.md), [KARARLAR.md](KARARLAR.md) K-007 ve K-011.

## 1. Sonuç

**İlk değerlendirme: durmadan okuma mümkün görünüyor ama tek adımda değil.** Önerilerin yönü doğru; üç sayı bizim düzende tutmuyor (640×480 tespit, tek bir pozlama değeri, 3–5 saniyelik tekrar süresi). En büyük kazanç, yapay zekâ ya da kırpmadan önce **önizlemeyi büyütmek, pozlamayı kısaltıp aydınlatmak ve etikete yaklaşmaktan** gelmesi beklenir (ölçülmedi).

| Öneri | Bizim için | İncelenirse sırası | Kısa neden |
|---|---|---|---|
| Yalnız parlaklık (Y) kanalı | **Faydalı, ucuz** | Önce | Orin tarafında birkaç satır; açma adımı 82 → 34 ms (dizüstü) |
| Pozlamayı sabitlemek | **Faydalı, hareketli okumada şart** | Önce | Değer koda göre değişir; kodda olası bir tuzak var (§4.2) |
| Sabit odak | **Faydalı, çoğu hazır** | Önce | Ajan açılışta odaklayıp sabitliyor; değeri elle vermek daha güvenli |
| Difüzörlü LED | **Faydalı, hareketli okumada şart** | Önce | Listemizde var ama "yalnız çekim anında" yanacak biçimde; sürekli okuma için değişmeli |
| Robot hızı 15–25 cm/s | **Uygun** | Hazır | Arama hızımız zaten 15 cm/s |
| Yakalama / çözme ayrımı | **Çoğu hazır** | Küçük ek | Son kare tutuluyor; eksik olan karenin yaşı ve konumu |
| İki aşamalı okuma (ROI) | **Faydalı olabilir** | Sonra | 640×480 bize yetmez; Pi/Orin iş bölümünü değiştirir |
| Süreye göre tekrar eleme | **Uygun değil** | — | Kod kadrajda 3–5 sn'den uzun kalıyor; aynı kodlu iki koliyi de birleştirir |
| Konuma göre tekrar eleme | **Doğru fikir, erken** | En son | Enkoder bağlı değil |

## 2. Bugün nasıl çalışıyor

1. Robot 0,15 m/s ile ilerlerken **960 piksellik önizlemede** kod arar (B0). Önizlemede görülen kod kayda geçmez, yalnız "dur" demeye yarar. **[kod]**
2. Yeni kod görünce durur, 0,6 sn bekler, 16 MP çeker. Çekim fotoğraf kipine geçip geri döndüğü için **~1,3–1,45 sn** sürer **[ölçüm: Pi 4, 22 Kasım]**; bu sırada önizleme durur **[kod: `_io` kilidi]**.
3. Kod çözme Orin'de yapılır (K-011).

**Sonuç:** Bugünkü 16 MP yolu hareket hâlinde kullanılamaz: 1,3 sn'de robot 0,15 m/s ile ~20 cm gider ve o sırada kare gelmez. Hareketli okuma ya **önizleme akışından** ya da kip değiştirmeyen yeni bir çekim düzeninden yapılmalı.

## 3. "8 FPS, 125 ms yeter" doğru mu?

Kısmen.

- **Kare sayısı yeter.** 0,5 m'de 5 cm'lik etiket 15–25 cm/s hızda 19–32 tam kareye girer; 0,9 m'de 36–60. **[hesap]** Metindeki "15–20" kendi sayılarına göre düşük kalıyor.
- **Asıl soru kare sayısı değil, karelerin okunabilir olması:** piksel/modül, bulanıklık, odak, ışık. Bulanık 30 kare bir net kare etmez.
- **16 MP'de 8 FPS bizde gösterilmedi.** Sensör kipi 16 MP için 9 kare/sn listeliyor **[ölçüm: Pi 4]**; ama Pi'de işleme, JPEG ve ağ dahil zincir hiç ölçülmedi.
- **"İşlemciyi çok aşar" iddiası da ölçülmeli.** K-007'deki 7–9 ms (1080p) piksel sayısıyla doğrusal artarsa 16 MP tek geçiş ~55–71 ms, 4 MP ~14–18 ms eder. **[hesap]** Asıl pahalı olan, okunamayan karede B1–B3'ün de 16 MP'de çalışmasıdır. Hareketli okumada yalnız B0 kullanılmalı.
- **Elimizde gerçek veri var:** her çekimin çözme süresi `captures.decode_ms`'e yazılıyor **[kod]**. Jetson'daki veritabanından ortanca ve en kötü değer okunarak tartışma kapatılabilir.

## 4. Önerilerin tek tek değerlendirmesi

### 4.1 İki aşamalı okuma (küçük görüntüde bul, büyükten kırp)

**Fikir doğru, 640×480 yanlış ölçek.** 0,9 m'de 640 piksel genişlik: **[hesap]**

| Genişlik | 30 mm QR eni | Piksel/modül (0,9 m) | Piksel/modül (0,5 m) | 0,9 m'de 2,7 için QR |
|---|---|---|---|---|
| 640 | 16 px | 0,66 | 1,18 | 123 mm |
| 960 (bugün) | 25 px | 0,99 | 1,77 | 82 mm |
| 1920 | 49 px | 1,97 | 3,55 | 41 mm |
| **2328** (sensörün 2×2 kipi) | 60 px | 2,39 | **4,30** | 34 mm |
| 4656 (tam) | 120 px | 4,78 | 8,60 | 17 mm |

- 640'ta EAN-13'ün 0,33 mm'lik çizgisi 0,9 m'de 0,18, 0,5 m'de 0,33 piksele düşer. Çizgiler gri lekeye dönüşür; **morfolojik gradyan barkodu bulamaz.** Bulunabilecek şey kod değil, **beyaz etiketin kendisidir** (dikdörtgen ya da küçük bir dedektör; K-007'deki A1).
- `decode_image(crop=…)` hazır **[kod]**: kırpılan bölge çözülüyor, koordinatlar özgün kareye dönüyor.
- "5–10 kat" kazancı ölçmeden alıntılamayın.

**Nerede çalışacak?** Ham Y kanalı 16 MP × 8 FPS ≈ 130 MB/s; gigabit ağın kuramsal sınırı 125 MB/s. **[hesap]** Yani ham akış Orin'e sığmaz. Ya Pi JPEG yollar (Orin kırpar) ya da Pi bölgeyi bulup yalnız kırpıntıyı yollar. İkincisi K-011'i ("Pi yalnız kare verir") değiştirir; önce karar gerekir.

**Daha ucuz ara adım:** 2328×1748 tam görüş alanlı kipi doğrudan çözmek. Ajan sensörü zaten bu kipte çalıştırıyor (`raw=half`), yalnız çıktıyı 1152×864'e küçültüyor **[kod]**. 0,9 m'de ~34 mm, 0,5 m'de ~19 mm QR yeter; kırpma ve model gerekmez. Önce bu denenmeli.

### 4.2 Pozlama

**Şart, ama tek değer yok.** Bulanıklık = hız × pozlama. En ince modülün %30'unu geçmemesini hedeflersek **[hesap; %30 bizim seçtiğimiz pay]**:

| Kod | En ince çizgi/modül | 0,15 m/s | 0,20 m/s |
|---|---|---|---|
| 30 mm QR | 1,2 mm | 1/417 sn | 1/556 sn |
| 50 mm QR | 2,0 mm | 1/250 sn | 1/334 sn |
| EAN-13 (standart) | 0,33 mm | 1/1516 sn | 1/2021 sn |

- **QR için 1/500 sn, rahat olmak için 1/1000 sn yeter.** Metindeki 1/1000–1/2000 ince Code 128 içindir; 20 cm/s'de 1/1000 sn 0,2 mm kayma yapar, bu standart EAN çizgisinin %61'idir. Yani o barkod için 1/1000 **yetmez**.
- Işık ihtiyacı pozlamayla doğru orantılı: 1/2000 yerine 1/500 kullanmak dörtte bir ışık ister. QR'a geçmek LED bütçesini de küçültür.
- **Etiket yönü bedava kazançtır:** kayma yataydır. 1D barkod çizgileri **yatay** duracak şekilde (merdiven yönü) basılırsa kayma çizgi boyunca olur, çizgileri karıştırmaz. Çözücünün 90° dönük kodu okuduğu denenmeli.

**Kodda tuzak [kod, cihazda doğrulanmalı]:** Ajanda `POST /api/controls` pozlamayı ayarlıyor ama `_controls()` yalnız odağı taşıyor. Önizleme ↔ tam çekim geçişinde yapılandırma yeniden kuruluyor; verilen pozlamanın **geçişte kaybolması beklenir**. Ayrıca sunucuda bu ucu çağıran kod yok. Pozlama ve kazanç da `_controls()`'a ve `/etc/default/depogoz-cam`'e eklenmeli.

### 4.3 Robot hızı

Arama hızı 0,15 m/s, otonom üst sınır 0,20 m/s **[kod]**; önerilen aralıkta. 0,25'e çıkmanın okumaya katkısı yok, bulanıklığı %67 artırır. **Önce 0,10–0,15'te çalıştırıp sonra hızlandırın.**

### 4.4 Sabit odak

Ajan açılışta bir kez odaklayıp mercek konumunu sabitliyor **[kod]**; sürekli odak zaten yok. Risk, açılışta rafa bakmıyor olması. `DEPOGOZ_FOCUS` verilirse o değer kullanılır: 0,9 m ≈ **1,11**, 0,5 m ≈ **2,0** diyoptri (1/mesafe). Emre'nin odak dosyasının yakın mesafe doğruluğu henüz doğrulanmadı (DEVIR_NOTU); değer bir etikette denenip seçilmeli.

**Mesafe payı:** f = 4,28 mm, f/1,75, 1,22 µm değerleriyle 0,9 m'de net aralık ~**0,82–1,00 m** (1 piksel ölçütü), ~0,74–1,14 m (2 piksel). **[hesap; mercek değerleri [bilgi]]** Yani raf mesafesi ±10 cm tutulmalı. LiDAR raf takibi bunu hedefliyor, gerçek sapma ölçülmedi. Derin duran koli odak dışında kalabilir.

### 4.5 Aydınlatma

Kısa pozlamanın bedeli ışıktır; LED olmadan 4.2 uygulanamaz. Malzeme listesinde LED şerit ve difüzör var, **"yalnız çekim anında yakan" MOSFET ile** (MALZEME_LISTESI C4–C5). Bu dur-çek içindir.

- Hareketli okumada LED görev boyunca **sürekli** yanmalı. Isı ve güç buna göre hesaplanmalı (12 V hattı; LiDAR ile aynı kaynağa bağlanacaksa akım payı).
- **PWM ile kısmayın:** IMX519 satır satır okur (rolling shutter); kısa pozlamada PWM görüntüde bantlar yapar. Sabit akım kullanın. **[bilgi]**
- LED'i merceğe bitişik değil yana ve 30–45° açılı koyun; parlak bantta yansıma azalır. B2 (parlama ön işlemesi) hareketli yolda çalışmayacağı için ışık açısı daha önemli. **[bilgi]**

### 4.6 Yalnız Y kanalı

**En ucuz kazanç.** Çözücü zaten griye çeviriyor; bugün JPEG önce renkli açılıyor. Aynı dört gerçek karemizde **[ölçüm: dizüstü, Orin değil]**:

| Adım | Süre | Fark |
|---|---|---|
| Bugün: renkli aç + griye çevir | 82 ms | — |
| JPEG'den yalnız Y aç | **34 ms** | gri değer farkı en çok 2/255 |
| Yalnız Y, yarım boy | 28 ms | |

Orin'de oran benzer olabilir, süre farklıdır; orada ölçülmeli. Bu kareler odaksızdı; net karelerde JPEG daha büyük, süreler biraz daha uzun olabilir.

```python
# decoder / capture: JPEG'i renk dönüşümü yapmadan aç (denenmedi)
img = Image.open(io.BytesIO(data))
img.draft("L", img.size)   # yalnız parlaklık
```

Pi'de `YUV420` almak ayrı bir kazanç: 16 MP kare 48,8 MB yerine 24,4 MB **[hesap]**, bellek baskısı azalır. Ama kanıt fotoğrafları griye döner. **Öneri:** hareketli akış gri, durup çekilen kanıt fotoğrafı renkli kalsın.

### 4.7 Yakalama ve çözmeyi ayırmak

**Çoğu zaten var [kod]:**
- Ajan kareyi ayrı iş parçacığında alıyor, yalnız **son kareyi** tutuyor (eski ezilir), JPEG'i kareye göre önbelliyor.
- Sunucu bir önizleme çözülmeden yenisini istemiyor; kuyruk birikmiyor. Sonuç gecikirse robot 0,12 m'den fazla ilerlemiyor (`detect_max_travel_m`).

**Eksik olan:** Karenin **ne zaman** çekildiği bilinmiyor. 200 ms gecikme 0,15 m/s'de 3 cm kaymadır; kodu göze ya da konuma bağlarken önemlidir. Duvar saati kullanılmamalı: Jetson saati pilsiz ve ~2 gün sıçrayabiliyor (DEVIR_NOTU), Pi'nin de saat pili yok. Ajan yanıtta karenin **yaşını** vermeli:

```text
X-Frame-Seq: 1842
X-Frame-Age-Ms: 47     # çekimden yanıta kadar, Pi'nin monotonic saatiyle
```

Sunucu konumunu "istek dönüşü − yaş" anına göre geri alır. Pozlama bitişine dek geçen süre ve ağ süresi küçük ama sıfır değildir.

### 4.8 Çift sayım

**Bugün çift sayım yok:** aynı taramada aynı gözdeki okumalar metne göre kümelenir **[kod]**. Hareketli okuma bunu bozmaz. Sorun tersidir: **aynı metinli iki koli 1 sayılır.**

- **3–5 saniye kuralı bize uymaz.** 0,9 m'de 0,15 m/s ile 5 cm'lik bir etiket kadrajda **~7,5 sn** kalır. Süre ilk görülmeden sayılırsa aynı koli ikinci kez sayılır; son görülmeden sayılırsa robot durunca ya da yavaşlayınca sonuç değişir. Yan yana aynı kodlu iki koliyi de birleştirir.
- **Konum kuralı doğru**, ama robotun konumu enkodersiz (güçten tahmin) kayıyor. Enkoder bağlanıp konum doğrulanmadan sayım buna dayanmamalı.
- **En sağlam ve kodsuz çözüm: her koliye benzersiz QR** (`URUN-A|0001`). O zaman küme mantığı olduğu gibi yeter.
- Etiket değişmeyecekse ilk adım: **aynı karedeki en yüksek adet** (aynı metin, çakışmayan iki dörtgen). Konum gerektirmez; iki kolinin bir kez birlikte görünmesi yeter.

## 5. Metnin değinmediği, bizim için önemli noktalar

1. **Direk sallanması.** Kamera ~2 m yükseklikte (DEVIR_NOTU, ölçülecek). Direğin yalpası yol hızına eklenir: 0,1 m/s yalpa, 0,15 m/s hızda kaymayı 0,25 m/s'ye çıkarır. Dur-çekteki 0,6 sn bekleme bunun içindi; hareketli okumada bekleme yok. **Pozlamayı yol hızına göre değil, yol + yalpa hızına göre seçin.**
2. **Rolling shutter.** Küçük etikette etkisi az: en kötü okuma süresi 111 ms (9 kare/sn) varsayılırsa 30 mm'lik QR'da 0,2 m/s ile ~0,8 mm kayma (~1,5°) olur. **[hesap]** QR için sorun beklenmez.
3. **Boş göz yine bulunmaz.** Hareketli okuma yalnız kodu hızlandırır; OKUMA_ZAYIFLIKLARI §1 aynen kalır.
4. **Göz bağlama.** Akışta raf etiketiyle koli kodu aynı karede görünmeyebilir. Etiketin "son görülen" göz olarak taşınması yeni bir kural gerektirir; yanlış göze yazma riski vardır.
5. **Tek kamera, tek kat.** HAT'in "dördü bir arada" kipi dört girişi tek karede ve **her biri 2328×1748** verir. Bu, §4.1'deki ara adımın çözünürlüğüdür; üç kamerayı aynı anda taramanın doğal yolu olabilir. Ajan bu kipi henüz desteklemiyor.
6. **Güvenlik.** Durmadan tarama engel korumasını, bekçiyi ve hız sınırını değiştirmemeli.

## 6. Yapılmasına karar verilirse: olası aşamalar

Her aşamanın ölçüsü var; tutmazsa sonrakine geçilmez. **Dur-çek kipi varsayılan ve yedek olarak kalır.**

**Aşama 0: Ölçüm (kod yok, ~yarım gün)**
- Görüş açısı: 0,9 m'de cetvel fotoğrafı (bugünkü 66° tahmin).
- Jetson'da `captures.decode_ms` dağılımı.
- Dur-çek okuma oranı: 20 etiket, 0,5 / 0,9 m. **Karşılaştırma tabanı budur.**

**Aşama 1: Hazırlık (küçük kod)**
- Pozlama/kazanç `_controls()` ve ayar dosyasına; kip geçişinde kaybolmadığı cihazda doğrulanır.
- `DEPOGOZ_FOCUS` sabit; LED sürekli.
- Çözücüde yalnız Y.
- *Geçme ölçüsü:* dur-çek oranı düşmez, çözme süresi Orin'de azalır.

**Aşama 2: Büyük önizlemeyle hareketli okuma (asıl adım)**
- Pi: `DEPOGOZ_PREVIEW=2328x1748`. Sunucu: `preview_width` en çok 1920 olduğundan algılama için ayrı genişlik. Canlı görüntü küçük kalmalı.
- Önizlemede okunan kod **kaydedilir** (bugün yalnız "dur" diyor), kanıt olarak o kare saklanır. Aynı kod en az 2 karede okunursa kesin sayılır.
- Yalnız B0; B1–B3 yalnız durunca.
- Yanıtta `X-Frame-Age-Ms`.
- *Geçme ölçüsü:* 0,10 ve 0,15 m/s'de 20 etiketin okunma oranı dur-çekten en çok 5 puan düşük; Pi'de ≥8 kare/sn; yanlış kod yok.
- Robot yine de okunamayan bölgede (beklenen sayı eksikse) durup 16 MP çeker.

**Aşama 3: Gerekirse kırpma**
- Yalnız 2. aşama küçük etikette yetmezse. Picamera2'de aynı anda tam boy `main` ve küçük `lores` akışı **[bilgi]**: `lores`'te etiket bulunur, `main`'den kırpılır. 16 MP akışın Pi 4'te hızı ve belleği önce ölçülmeli.
- Kırpma Pi'de yapılacaksa KARARLAR'a K-011 değişikliği yazılır.

**Aşama 4: Sayım**
- Benzersiz QR yoksa aynı karedeki en yüksek adet; enkoderden sonra konum tabanlı eleme.

## 7. İncelenirse önerilen sıra

1. Etiket seçimi: **benzersiz QR**, mümkünse ≥40 mm. Hem okumayı hem sayımı çözer.
2. **Rafa yaklaşmak:** 0,9 → 0,5 m piksel/modülü 1,8 kat artırır ama görülen alan ve net aralık küçülür, çarpışma payı azalır. 0,7 m ara değer denenmeli.
3. LED + pozlama + sabit odak.
4. Büyük önizleme (Aşama 2).
5. Kırpma ve dedektör en son.

## 8. Varsayımlar

Yatay görüş açısı 66° (ölçülmedi; mercek değerlerinden hesaplanan 67,1° ile uyumlu), kamera yatay ve rafa dik, QR 25 modül, 2,7 piksel/modül sınırı K-007'nin sentetik testinden. Dizüstü ölçümleri Orin'e aynen taşınmaz. Ölçülen dört kare 22 Kasım'da odaksız çekildi; net karelerde dosya daha büyük, açma biraz daha yavaş olabilir.
