# "DepoGöz Envanter Robotu Teknik Analizi" raporunun değerlendirmesi (28 Kasım 2026)

Rapor (43 sayfa, kullanıcının bilgisayarında `DepoGöz Envanter Robotu Teknik Analizi.pdf`): hareket hâlinde barkod/QR okuma, yapay zekâyla etiket bölgesi bulma, enkodersiz konumlama, üst kör bölge, 6 m direk dinamiği ve güvenlik, tez deneyleri. Aşağıda her öneri bizim koda göre ayıklandı. Sayılar raporun hesaplarıdır, **bizim ölçümümüz değildir.**

## Raporun ana sayıları (bizi ilgilendirenler)

- **IMX519 stok lens:** 66° yatay × 49,5° dikey. 0,95 m'de piksel başına ~0,27 mm, kare 1,26 × 0,94 m.
- **5 cm QR:** tam çözünürlükte modül başına 5,6–7,4 piksel, rahat okunur. **0,30 mm çizgili Code 128:** durarak bile ~1,1 piksel/çizgi, zxing-cpp'nin ~2 piksel eşiğinin altında, yani okunmaz. 0,50 mm çizgili Code 128 tam sınırda (~1,9).
- **Hareket bulanıklığı:** 0,15–0,20 m/s'de QR için pozlama ≤ 1–2 ms. 0,50 mm Code 128 için 0,10–0,15 m/s ve ≤ 1 ms ya da dur-çek.
- **Dönen perde (rolling shutter)** 5 cm etikette 0,30 m/s'de bile < 2° eğim yapar, darboğaz değil. **Küresel perdeli kameraya geçmek** çözünürlüğü düşürdüğü için zarar verir.
- **Işık:** depo ortam ışığı (150–200 lux), 1–2 ms pozlama için 5–20 kat yetersiz. Robota kırpışmasız (PWM'siz) sabit akımlı ~2 × 10 W LED bar, kameranın iki yanında 30–45° açıyla, difüzörlü.
- **Odak:** sürekli otomatik odak kapalı. Odak ~0,88–0,90 m'ye (mercek ≈ 1,11 diyoptri) kilitlenir; 0,66–1,42 m arası net kalır.
- **Jetson:** YOLOv8n/YOLO11n TensorRT FP16 4–8 ms. Asıl darboğaz Pi'den tam kareyi aktarmak. Önizleme kesik + yalnız etiket bölgesini kırpıp göndermek trafiği ~100 kat azaltır.
- **Güvenlik (ISO 3691-4):** koruma alanı = hız × tepki süresi + hız² / (2 × fren) + pay. 0,30 m/s'de ≥ 0,34 m. Kişi algılama zayıfken hız ≤ 0,30 m/s. UTM-30LX bir emniyet sensörü değildir (tezde açıkça yazılmalı). Yapay zekâ ile insan algılama yalnız yavaşlatır, durdurmaz.
- **6 m direk:** 6 m'de doğal frekans ~1,3–2 Hz, ani duruştan sonra sallantı 9–23 sn sürebilir. Direk yüksekliğine bağlı hız/ivme zarfı ve yumuşak (S-eğrisi) duruş gerekir.

## Yapılanlar (28 Kasım, K-021; simülasyonda doğrulandı, robotta denenmedi)

| Öneri | Ne yapıldı |
|---|---|
| Odak kilidi, sürekli AF kapalı | Ayarlar → Kameralar → **Odak uzaklığı** (m). Pi görülünce mercek 1/uzaklık diyoptriye kilitlenir. Pi ajanı zaten sürekli AF kullanmıyordu (açılışta bir kez). |
| Kısa pozlama | Ayarlar → Kameralar → **Pozlama süresi** (µs) ve **Kazanç**. Pi görülünce `AeEnable=0`, `ExposureTime`, `AnalogueGain` gönderilir. Pi ajanında değişiklik gerekmedi. |
| IMX519 dikey açısı | Kapsama planındaki varsayılan 50° → 49,5°. |
| ISO 3691-4 koruma alanı | Durma mesafesi artık hıza bağlı: `max(durma mesafesi, v·0,15 + v²/(2·0,5) + 0,20)`. Yavaşlama bölgesi de buna göre genişler. Ayarlar → Engel koruması'nda üç değer. **Koruma yalnız sıkılaştı.** |
| 0,30 m/s kısıtlı hız | Haritada otonom gidişin ve akarak taramanın en yüksek hızı 0,35 → 0,30 m/s. |
| İzlemede Cauchy ağırlığı (IRLS) | Kayıtlı haritada konum izlenirken noktalar Cauchy ağırlığıyla tartılır. Duvar diplerine haritada olmayan koliler konmuş odada en kötü hata 5,0–6,3 cm → 4,2–4,3 cm (3 tohum, simülasyon); ortalama değişmedi (~2 cm). |
| "Şüpheli kod" ile dur-çek, en güncel kare | 28 Kasım'da zaten yapıldı (K-020): önizlemede görülen ama okunamayan kod için durup yeniden çekilir; önizleme tek iş (kuyruk yok). |

## Donanım gerektiren (satın alma / montaj; kod sonra)

1. **LED aydınlatma:** 2 × 10 W, 60° lensli, 5000–6500 K, sabit akım DC (PWM'li karartıcı **olmasın**), kameranın iki yanında 30–45° eksen dışı, mat difüzör. Raporun en çok vurguladığı kalem: hareket hâlinde okuma ancak bununla 1–2 ms pozlamaya iner.
2. **Etiket boyu:** 1B barkod kullanılacaksa en dar çizgi ≥ 0,5 mm (≥ 20 mil) basılmalı. 0,3 mm çizgili barkodlar 0,9 m'den okunmaz. Ya robot ~0,55–0,60 m'den geçer ya da 8 mm lens takılır (görüş alanı yarıya iner).
3. **Üst kör bölge (70–190 cm):** direğin ön yüzüne 2 × ST VL53L8CX (z = 1,00 ve 1,55 m; 4×4 kip, 30 Hz; ~50 USD). İkisi aynı I²C adresiyle gelir, LPn pinleriyle sırayla adres atanır.
4. **Donanımsal acil durdurma:** yazılımdan bağımsız, motor gücünü kesen mantar buton (ISO 13850).
5. Pi'de otomatik odak: `i2cdetect` ile 0x0c görünüyor mu bakılmalı. Görünmüyorsa modül sabit odaklıdır, mercek konumu ayarı işe yaramaz (Kameralar sayfası uyarır).

## Sonraki yazılım işleri (rapordaki sırayla)

- **YOLO etiket bulucu** (Piero2411/YOLOv8s-Barcode-Detection ağırlığı; hareket bulanıklığıyla 15–25 epoch ince ayar, ~200–300 kendi karemiz). Önizlemede bulunan kutu tam kareden **%10–15 sessiz bölge payıyla** kırpılıp zxing-cpp'ye verilir. Şüpheli tetikleyici: kutu 3–4 karede görülüp okunamazsa dur-çek. TensorRT FP16; INT8 ve SAHI gereksiz.
- **Pi'de çift akış:** lores 640×480 önizleme + kırpma için yüksek çözünürlük; akarak taramada 2328×1748 @ 30 FPS, tam 16 MP yalnız dur-çekte.
- **Konumlama:** koridor yozlaşma kilidi (Hessian özdeğeri, koridor boyunca düzeltmeyi kilitleme), birkaç adayı birlikte izleme, koridor başına AprilTag 36h11 (IPPE_SQUARE, sığ açıda reddet), statik/dinamik katmanlı harita.
- **Direk:** yükseklik sensörü gelince hız zarfı (≤ 2,2 m: 0,30 m/s; 2,2–4 m: 0,17–0,20 m/s, yerinde dönüş yok; 4–6 m: dönmeden önce indir, ≤ 0,10–0,12 m/s) ve S-eğrisi duruş. Gerçek frekans direk ucuna bantlanan bir telefonla ölçülür.
- **YOLO insan algılama** (D435 RGB): yalnız 1,5–3,5 m'de yavaşlatır ve uyarır; durdurma deterministik katmanda kalır.
- **Deneme:** D435'in aşağı bakan IR görüntüsünden zemin optik akışı (enkodersiz ilerleme tahmini).

## Rapora göre girilmeyecekler

Küresel perdeli kamera (OV9281 / IMX296), senkronize flaş (dönen perdede karenin çoğu karanlık kalır), TensorRT INT8, RT-DETR, akarak taramada SAHI, derin öğrenmeyle bulanıklık giderme, emniyet sertifikalı lazer tarayıcı satın almak.

## Tez deneyleri (raporun önerisi)

- **Deney 1: dur-çek / akarak / hibrit.** ≥ 100 etiketli göz, her kipte 5 tur. Ölçülecekler: tur süresi, göz/dk, okuma oranı (Wilson %95 güven aralığı), yanlış göz eşleme. Kipler aynı etiketlerde karşılaştırıldığı için McNemar testi kullanılır.
- **Deney 2: 1B / 2B.** Code 128 (0,3 / 0,5 mm), EAN-13, 5 cm QR, 3 cm DataMatrix × 0,7 / 0,9 / 1,1 m × 0 / 0,1 / 0,2 / 0,3 m/s × temiz / streç parlaması / çizik / 25° eğim; her hücrede ≥ 20 tekrar. Bizdeki **Hız ölçümü** görevi bunun hız eksenini ölçüyor.
- **Deney 3: ham / ön işleme / YOLO kırpma / kırpma + kurtarma** aynı 200 kare üzerinde. Ölçülecekler: okuma oranı, gecikme (p50 / p95 / p99), ağ trafiği, Jetson yükü.
- Tezde Dexory ile saatlik palet sayısı yarıştırılmaz. Kamera başına verim ve maliyet başına doğruluk karşılaştırılır.
