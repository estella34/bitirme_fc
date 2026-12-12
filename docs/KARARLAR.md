# Teknik karar kaydı

Projede verilen her önemli teknik kararı burada tutuyoruz: ne seçildi, neden, hangi alternatifler elendi. Tez yazımında "neden böyle yaptınız" sorusunun cevabı bu dosyadan çıkar.

Yeni kararı en üste ekleyin. Durum: `açık` (henüz verilmedi), `kabul`, `değişti → K-xxx`.

| No | Tarih | Konu | Durum |
|---|---|---|---|
| K-026 | 2026-12-06 | KL numarası ürünü gösterir: aynı kod N ayrı yerde = N koli, sayım izdüşümle | kabul |
| K-025 | 2026-12-06 | Yalnız "KL-" ve rakamlar koli kodu; kalanlar "yok sayılan" | kabul |
| K-024 | 2026-11-30 | Stok listesinden göz bulma: tahmin yok, sonuç "okundu" | kabul |
| K-023 | 2026-11-30 | Harita değişiklik katmanı; ulaşılamayan hedefte en yakın bakış noktası | kabul |
| K-022 | 2026-11-29 | Okunacak kod türleri ayardan seçilir; koli etiketi Code 128 | kabul |
| K-021 | 2026-11-28 | Teknik analiz raporu: odak kilidi ve pozlama, hıza bağlı koruma alanı, 0,30 m/s, izlemede Cauchy | kabul |
| K-020 | 2026-11-28 | Tam tur rafın önünden akarak; kapsama planı, okuma hızı ölçümü, raf yasak alanı | kabul |
| K-019 | 2026-11-28 | Haritada konum bulma: dal-ve-sınır araması ve ışın ışın kabul | kabul |
| K-018 | 2026-11-27 | Rafların LiDAR haritasına iki noktayla yerleştirilmesi; tam tur haritayla | kabul |
| K-016 | 2026-11-25 | Enkoderi ayrı bir Raspberry Pi Pico sayar | kabul, ilk aşamada takılmıyor |
| K-015 | 2026-11-15 | Kodun raf gözüne bağlanması ve konumsuz tarama | kabul |
| K-014 | 2026-11-15 | Sürüş kartı: Arduino Uno + satır tabanlı seri protokol | kabul |
| K-013 | 2026-11-16 | Robot denetim katmanı sunucunun içinde; ROS 2 ile ilişkisi | kabul: (a) katmanlı |
| K-012 | 2026-11-15 | Kimlik doğrulama ve yetki | kabul |
| K-011 | 2026-11-15 | Kamera düğümleri: Pi'de HTTP ajanı, kareyi Jetson çeker | kabul |
| K-010 | 2026-11-15 | Direk ve taban kontrolcüsü | açık (taban: K-014) |
| K-009 | 2026-11-15 | Hareket eden kameraların Jetson'a bağlanması | kabul |
| K-008 | 2026-11-02 | Robot yazılımı: ROS 2 Humble + Nav2 | kabul |
| K-007 | 2026-11-02 | Barkod/QR çözücü | kabul |
| K-006 | 2026-10-07 | Kamera dizisi ve dikey mekanizma | kabul |
| K-005 | 2026-10-03 | Geliştirme ortamı iCloud dışında | kabul |
| K-004 | 2026-10-03 | Yazılım yığını: FastAPI + SQLite + React/three.js | kabul |
| K-003 | 2026-10-12 | Jetson depolama düzeni | kabul |
| K-002 | 2026-10-03 | Jetson JetPack sürümü | kabul |
| K-001 | 2026-10-03 | Depo yapısı ve dokümantasyon düzeni | kabul |

---

## K-026 — KL numarası ürünü gösterir: aynı kod N ayrı yerde = N koli, sayım izdüşümle

**Durum:** kabul (6 Aralık 2026, Ömerhan; birim testleri ve simülasyonda doğrulandı, robotta denenmedi). S-002'yi kapatır. Aynı gün önce yanlış anlaşılıp "KL koliye özel" diye yazılmıştı; Ömerhan düzeltti, bu kayıt doğrusudur.

**Karar:** Her kolide tek bir ürün vardır ve **KL numarası koliyi değil içindeki ürünü gösterir**. Aynı üründen 32 koli varsa 32 kolinin hepsinde aynı KL numarası yazar; bütün tarama boyunca o koddan 32 ayrı koli görülürse stokta o üründen 32 koli var demektir. Stok kaydında bir gözdeki ürünün adedi `expected_items.quantity`'dir.

**Zorluk:** aynı kod birden çok kez okunur: yan yana iki koli (iki ayrı koli), aynı koli iki karede (tek koli), komşu gözün kolisi karenin kenarında (başka gözün kolisi). Metin aynı olduğu için yalnız koda bakarak bunlar ayrılamaz.

**Yöntem (izdüşüm, `services/izdusum.py`):** Robotun depodaki yeri (haritada konum, güvenilirse), kameranın robot üstündeki yeri (yükseklik, baktığı yan, gövde yarı genişliği − kenardan içeride, direğin ileri konumu) ve görüş açısı biliniyor; her raf gözünün genişliği, yüksekliği ve rafın yeri haritada kayıtlı. Bu yüzden görüntüdeki her piksel kameradan çıkan bir ışındır; ışın rafın ön yüzüyle (etiket derinliği kadar içeride) kesiştirilir:
- kesişme noktasının rafın başından uzaklığı ve yerden yüksekliği **hangi göz** olduğunu verir: kod, kameranın "baktığı" gözde değil, düştüğü gözde sayılır (komşu gözün kolisi kendi gözüne yazılır, çelişki çıkmaz);
- aynı kodun okumaları raf yüzünde birbirine `scan.same_box_m`'den (varsayılan 0,15 m) yakınsa **aynı koli** (iki kare, iki kamera), uzaksa **ayrı koli** sayılır. Okunan her kodun raf yüzündeki yeri `code_reads.along_m / height_m`'de saklanır;
- gözdeki adet (`observations.counts`) stoktaki adetle karşılaştırılır: fazla → çelişki; az → koli sayımı doğruluyorsa çelişki, yoksa "okunamadı veya eksik" (`observations.count_diff`, raporda "Adet farkları" ve "Ürün sayımı").

Robotun yeri güvenilir değilse (haritada konum yok) eski yol kullanılır: kod kameranın baktığı göze yazılır, aynı karede ayrı yerlerde görülen aynı kod ayrı koli sayılır, iki karede görülenler için karelerin en büyüğü alınır (iki kez çekim adedi ikiye katlamaz).

**Çözücü değişikliği:** `decoder._dedupe` aynı metni bir karede tek tutuyordu; artık yalnız **aynı yerdeki** çift okumayı atar, yan yana aynı kodlu koliler ayrı kalır.

**Ayarlar:** Tarama → "Aynı koli sayılma uzaklığı"; Kameralar → "Bakış açısı sapması" (kamera yana tam dik bakmıyorsa, derece). Kamera yüksekliği, dikey görüş açısı, gövde genişliği ve direğin ileri konumu (`robot.mast_x_m`) doğru girilmezse kod komşu göze kayar: **robotta ölçülmeli.**

**Doğrulanmadı:** robotta denenmedi; konum hatası ve kamera eğimi hesaba girmiyor (koliler 20 cm'den geniş, birkaç santimlik hata iki koliyi karıştırmaz varsayımı).

## K-025 — Yalnız "KL-" ve rakamlar koli kodu; kalanlar "yok sayılan"

**Durum:** kabul (6 Aralık 2026, Ömerhan; birim testleriyle doğrulandı, robotta denenmedi). K-022'yi tamamlar.

**Sorun:** Kolinin üstünde bizim etiketimizden başka kodlar da olabiliyor: eski kargo barkodu (çoğu Code 128, yani K-022'deki tür süzgecinden geçer), kargo QR'ı, üretici barkodu. Hepsi koli kodu sayılıyordu: stokta olmadıkları için göz **çelişki**, tarama raporunda **kayıt dışı koli** çıkıyordu.

**Karar:**
- Ayarlar → Tarama → **Koli kodu biçimi** (`scan.item_code_pattern`, düzenli ifade, kodun tamamı uymalı). Varsayılan `KL-\d+`: "KL-" ve rakamlar (KL-100047). Boş: her kod koli sayılır (eski davranış).
- Biçime uymayan kod koli sayılmaz: stokla karşılaştırılmaz, okuma sayacına girmez. Kanıt olarak saklanır (`code_reads.method = "IGN"`, görüntüde soluk çerçeve) ve göze **yok sayılan** diye yazılır (`observations.ignored`).
- Raf adres etiketleri bu süzgeçten etkilenmez (göz adından tanınırlar, K-015).
- Arayüz: tarama ayrıntısında "Yok sayılan" sütunu ve **Yok sayılan kodlar** listesi (kod, görüldüğü göz); göz panelinde ayrı başlık; PDF raporda ayrı bölüm; CSV'de `yok_sayılan` sütunu; turda "N kod yok sayıldı".

**Etkisi:** Kendi etiketlerimiz hep `KL-` + rakam biçiminde basılmalı. Robot başındaki denemelerde kullanılan "Kutu-1" gibi kodlar artık koli sayılmaz; gerekirse biçim geçici olarak boşaltılır.

**Doğrulama:** `tests/test_koli_kodu_bicimi.py` (5 test).

## K-024 — Stok listesinden göz bulma: tahmin yok, sonuç "okundu"

**Durum:** kabul (30 Kasım 2026; birim testleriyle doğrulandı, robotta denenmedi). K-015'in 3. adımını daraltır.

**Sorun:** K-015'e göre görev göz bildirmiyor ve karede raf adres etiketi okunmuyorsa kod, stok listesinde kayıtlı olduğu göze yazılıyordu. İki kusuru vardı:
1. **Aynı ürün birden çok gözde kayıtlıysa** sorgu sonucu bir sözlüğe çevrildiği için gözlerden biri veritabanının döndürdüğü sıraya göre seçiliyordu. Barkoda geçince (K-022) aynı ürünün aynı kodu taşıması olağan oldu; örneğin A01-1-1'in önünde okunan ürün B02-2-4'e yazılabiliyor, biri "eksik", öteki "fazla" görünüyordu.
2. **Stoktan bağlanan okuma "doğrulandı" olabiliyordu.** Kod listede o gözde yazdığı için o göze konmuştu; kolinin orada durduğu yerinde görülmemişti. Yanlış göze konmuş koli de "doğrulandı" çıkıyordu.

**Karar:**
- Aynı ürün birden çok gözde kayıtlıysa tahmin yapılmaz. Aynı karedeki öteki (tek gözde kayıtlı) kodlar bu gözlerden **yalnız birini** gösteriyorsa ona yazılır; hiçbirini ya da birden fazlasını gösteriyorsa okuma **konumsuz** kalır (görüntü ve kod saklanır). Eski Jetson CSI yolunda da bu ürünler göz seçiminde oy kullanmaz.
- Her çekime gözün nereden bulunduğu yazılır (`captures.location_source`: `explicit` görev ya da operatör, `label` raf etiketi, `stock` stok listesi). Bir gözün sonucu ancak her kodu en az bir kez `explicit` ya da `label` ile görüldüyse **doğrulandı** olur; aksi hâlde aynı karşılaştırma sonucu **okundu** ("Beklenen kodlar okundu; yeri stok listesinden alındı, doğrulanmadı") olarak yazılır. Çelişki, eksik ve okunamadı sonuçları değişmez. Sütun eski veritabanına kendiliğinden eklenir; önceki kayıtlarda boştur ve eski davranışla sayılır.
- API ile yüklemede verilen göz operatör bildirimidir (`explicit`).

**Etkisi:** Haritalı tam tur gözü konumdan bildirdiği için değişmez. Etkilenenler: haritasız koridor taraması, elle "çek ve oku", raf etiketi okunamayan kareler. Bu kiplerde güvenilir "doğrulandı" için raf adres etiketleri gerekir.

**Doğrulama:** `tests/test_stok_eslestirme.py` (9 test) ve mevcut eşleştirme testleri.

**Bırakılan:** Konumdan göz bulma (kare → raf koordinatı) ayrı iş; bu karar yalnız stok listesine düşüldüğünde yapılanı düzeltir.

## K-023 — Harita değişiklik katmanı; ulaşılamayan hedefte en yakın bakış noktası

**Durum:** kabul (30 Kasım 2026; birim testleri, kapalı çevrim benzetim ve canlı simülasyonda doğrulandı, **robotta denenmedi**). İlgili: K-018, K-019, K-021. Dayanak: üçüncü araştırma raporu "DepoGöz Harita Güncelleme ve Gezinme" (istem: [ARASTIRMA_PROMPTU_HARITA_GUNCELLEME.md](ARASTIRMA_PROMPTU_HARITA_GUNCELLEME.md)).

**Sorun:**
1. *Harita donuk.* Haritalarken orada duran sandalye kayıtlı haritada sonsuza kadar duvar kalıyordu. Sonradan konan koli yalnız birkaç saniyelik geçici engeldi.
2. *Ulaşılamayan hedef.* Hedef dolu ya da bilinmeyen yerdeyse robot "yol yok" deyip hiç yola çıkmıyordu.
3. *Önceki deneme geri alınmıştı.* 30 Kasım'daki "en yakın boş noktaya git" denemesinde robot kutunun çevresinde dolaştı. Kutunun görülen yüzleri kısa sürede unutuluyordu.

**Karar:** katmanlı harita. Kod: `robot/degisim.py`, bağlantı `Haritaci` ve `Gezgin`. Hepsi haritanın 5 cm'lik ızgarasında.

- **L0 çapa: kayıtlı harita, burada değişmez.**
  - Konumlama yalnız bunu kullanır; harita kendini zehirleyemez.
  - Raporun "doğrulanmış L1'i 0,25 ağırlıkla konumlamaya kat" önerisi şimdilik yapılmadı.
  - 1,5 m'den uzun bitişik dolu bölgeler (duvar, uzun raf) kilitlidir. Haritaya yerleştirilmiş raf gövdeleri de kilitlidir. Bunlar hiçbir kanıtla boşaltılmaz.
- **L1 LiDAR değişikliği: 0,5 sn'lik pencerelerde kanıt.**
  - Pencerede tek vuruş "dolu" sayılır, boş geçişin önüne geçer.
  - *Ekleme:* tek yönlü CUSUM (+1,253 / −0,981, tavan 8, eşik 5). En az 6 dolu pencere (3 sn) ve dolu bir komşu gerekir. Haritadaki yüzeye 10 cm'den yakın vuruş sayılmaz.
  - *Boşaltma:* art arda temiz pencereler. Haritadaki eşya için ≥ 10 pencere (5 sn) ve ≥ 2 farklı 45°'lik bakış yönü. Katmanın kendi eklediği engel için 6 pencere.
  - *Kazıma kalkanları:* 15 cm uç kırpma, 7 m kazıma tavanı, 8 m'den uzun dönüş yok. Sıyıran ışın kalkanı (> 65°) yalnız 60 cm'den uzun eşyalarda; küçük eşyada köşeler baskın, yüzey yönü belirsiz. Robotun gövdesine düşen noktalar atılır.
- **L2 alçak engel: RealSense, yer düzleminden 6–52 cm.**
  - Yer düzlemi her karede 25 adımlı RANSAC ile bulunur.
  - Yalnız iç görüş konisinde (0,55–2,2 m, ±35°) yer görülür ve engel görülmezse silinir.
  - Haritaya işlenmez: LiDAR görmediği için ışınlar "duvardan geçiyor" görünür, konumlama şaşırır.
- **Yazma kapısı: hepsi birden sağlanmalı.**
  - Pencerenin son taramasında haritaya oturan ışın ≥ %55.
  - Kilitli yapının içinden geçen ışın ≤ %5.
  - Düz koridor değil (raporun Hessian ölçütünün karşılığı, `SlamState.degenerate`).
  - Dönmüyor: istenen ve gerçek ≤ 0,15 rad/sn.
  - Konum bulunalı ya da kayıptan dönülelı ≥ 2 sn.
  - Kapı kapalıyken ekranda nedeni yazar.
- **Kayıt.**
  - `harita_delta.npz` (geçici dosya + `fsync` + `os.replace`) ve `harita_delta_meta.json`. Meta, `harita.pgm`'nin SHA-256'sını tutar; başka haritaya yüklenmez.
  - 60 sn'de bir ve harita kapanınca yazılır.
  - **Haritaya işle** (operatör onayı): eski harita `harita_v{N}.pgm` olarak saklanır. `bilgi.json`'da `revision` artar, konum izleme yeni haritada sürer.
- **Yol planlama.** `Haritaci.snapshot()` birleşik haritayı verir (L0 − kalkan + eklenen + alçak). Katman değişince gezgin yol ızgarasını yeniler (`Costmap.set_map`); algılanan geçici engeller korunur.
- **Ulaşılamayan hedef** (operatörün seçtiği hedef; görev / tam tur eskisi gibi atlar).
  - A* yol bulamazsa robotun ulaşabildiği hücreler 4-komşu dalgayla çıkarılır.
  - Bakış noktası: hedefe 0,55–1,8 m uzaktakiler arasında ~0,9 m'ye en yakın ve az yol isteyen. Hedefle arasından kilitli duvar ya da raf geçen nokta +5 cezalıdır: rafın öbür koridoruna gitmesin.
  - Robot oraya gider (engel koruması 50 cm önünde durdurursa da varılmış sayılır), hedefe döner ve 6 sn bakar. Bu şeritte boşaltma tek bakış yönünden ve 3 sn'de olur; sıyıran ışın kalkanı yok (robot durgun).
  - Yol açılırsa asıl hedefe devam eder: bakarken bir yeniden planda doğrulanınca, giderken 3 sn açık kalınca.
  - Hareketli engel varsa 20 sn bekler. Aksi hâlde neden koduyla durur: `HEDEF_DUVARDA` (beklemeden), `HEDEF_BILINMIYOR`, `HEDEF_DOLU`, `HEDEF_DAR`, `YOL_KAPALI`, `HAREKETLI_ENGEL`.
  - Önizleme (`/plan`) bakış noktasını ve nedeni döndürür; arayüz mavi "bakış" işareti ve açıklamayla gösterir.

**Haritayı genişletme (30 Kasım, aynı gün eklendi).** Ayrı bir "genişlet" kipi yok; **Haritaya işle** haritayı büyütür.
- Robot konumluyken, değişiklik katmanının yanında haritalamadaki gibi büyüyen bir log-odds ızgarası tutulur (`slam.Grid`, haritanın ızgara örgüsüyle hizalı).
- Şu koşullarda yarım saniyede bir çizilir: ışınların ≥ %25'i bilinen duvarlara oturuyor, duvardan geçen ışın ≤ %5, robot dönmüyor ve ≥ 5 cm yer değiştirdi (ya da 2 sn geçti). 12 m'ye kadar.
- Haritaya işlenince yalnız haritada bilinmeyen ya da harita dışında kalan hücreler eklenir. Görüntü, `harita.yaml` ve `bilgi.json` çerçevesi büyür. Harita ekseni aynı kaldığı için raf yerleşimi (`depo`) geçerli kalır. Alçak engel katmanı yeni ızgaraya kaydırılır.
- **Sınır:** konum yalnız eski haritadan gelir. Eski duvarları hiç görmeyen yerde çizim durur ("bilinen duvarlardan çok uzaklaşılmış"). Haritaya işledikten sonra yeni kısım bilinen yer olur, sonraki sefer daha ileri gidilir.
- Gerçek SLAM ile devam etmek (kayıtlı haritadan haritalama oturumu) daha güçlü ama daha riskli olurdu; şimdilik yapılmadı.
- Testler: yarım haritada sağa ilerleyince harita sağ duvara kadar büyür, eski bilinen hücreler aynı kalır. Bilinen duvar görülmeyen yerde çizilmez.

**Elenen:**
- *Hücre başına log-odds + unutma:* görülmeyen duvarı zamanla eritir.
- *D\* Lite:* 10 cm ızgarada her saniye çok hücre değişiyor, artımlı kazanç erir. Rapor da A* + bakış noktası öneriyor.
- *Bilinmeyeni iyimser saymak:* güvensiz.
- *Değişikliği doğrudan haritaya yazmak:* onaysız harita zehirlenmesi.
- *Kameranın alçak engelini haritaya işlemek:* konumlamayı bozar.

**Doğrulama:** `tests/test_harita_degisim.py`, 15 test.
- Sandalye tek yönden bakılınca silinmez, ikinci yönden bakılınca silinir; duvara dokunulmaz.
- Yeni koli 2 sn'de eklenmez, 4,5 sn'de eklenir; kaldırılınca silinir. Yürüyen insan eklenmez.
- Kaymış konum, dönme ve yeni bulunmuş konumla hiçbir şey yazılmaz.
- Yer düzlemi 2° eğikken bulunur. Alçak koli hatırlanır ve silinir, haritaya yazılmaz.
- Kayıt SHA'yla, onay ve yedekle işleme çalışır. API yetkisi denetlenir.
- Dolap içindeki hedefte en yakın noktaya gidip `HEDEF_DUVARDA` der. Bakış noktası dolabın arkasından seçilmez. Koruma önünde durdurunca bakış noktasına varılmış sayılır.
- Hedefteki sandalye kalkmışken robot bakış noktasına gider (15 sn), bakar (2,6 sn'de yol açılır) ve hedefe varır (kapalı çevrim, gerçek katmanla).
- Canlı simülasyonda raf içine verilen hedefte robot rafın önüne gidip 23 sn'de nedenini söyledi.
- 332 arka uç testi geçti.

**Ölçülmedi:** Jetson'da katmanın işlemci yükü. Beklenen: penceresi başına ~3 tarama × 540 ışın kazıma + görünürlük denetimi; raporda x86'da tarama başına ~8 ms.

**Sonraya:**
- Doğrulanmış L1'i düşük ağırlıkla konumlamaya katmak.
- Cam için kilit: Hokuyo USB'de yoğunluk / çoklu yankı yok.
- Durunca D435 görüntüsünü bildirime eklemek.
- Değişiklikleri kümeler hâlinde tek tek onaylamak.

---

## K-022 — Okunacak kod türleri ayardan seçilir; koli etiketi Code 128

**Durum:** kabul (29 Kasım 2026; birim testleri ve simülasyon arayüzünde doğrulandı, robotta denenmedi). İlgili: K-007, [OKUMA_ZAYIFLIKLARI.md](OKUMA_ZAYIFLIKLARI.md).

**Bağlam:** (6 Aralık notu: "aynı üründe kod aynıdır" doğru, K-026 bunu kesinleştirdi; adet sayımı raf yüzündeki yere göre yapılıyor.) Kolilerde QR yerine barkod kullanılacak; her koliye kendi etiketimiz yapıştırılır. Aynı üründe kod aynıdır, aynı karede aynı kod iki yerde görülürse iki koli sayılacaktır (adet sayımı ayrıca yapılacak). Etiket türü olarak **Code 128** seçildi: aynı içeriği Code 39'dan çok daha kısa yazar (14 haneli kod X = 1,0 mm'de kenar boşluklarıyla ~132 mm; Code 39 ~214 mm, 200 mm'lik etikete sığmaz) ve zorunlu sağlama karakteri taşır. Hesaba göre X ≈ 1,0 mm ile 0,9 m'den çizgi başına ~4 piksel düşer, yani raf mesafesi 0,9 m kalabilir (standart 0,33 mm'lik EAN-13 bu mesafede ~1,3 piksele düşer, okunmaz). Etiket ölçüsü bir test sayfasıyla robot kamerasında doğrulanacak.

**Sorun:** Çözücü (`services/decoder.py`) zxing-cpp'yi tür belirtmeden çağırıyordu. zxing-cpp'de boş tür listesi "bütün türler" demektir (`ReaderOptions::hasAnyFormat`) ve her tür için ayrı bir okuyucu bütün kareyi baştan tarar: QR, DataMatrix, Aztec, PDF417, MaxiCode okuyucuları kendi bulucu desenlerini arar; 1B okuyucu kareyi satır satır tarayıp her satırdaki çizgi dizisini açık olan ~12 1B çözücünün hepsine verir, sonra kareyi 90° döndürüp yineler (kaynak: `MultiFormatReader.cpp`, `oned/ODReader.cpp`). Bunun üç sonucu vardı:
1. **Yanlış sayım:** Kolinin üstündeki üretici barkodu (EAN-13, ITF-14) da okunur ve koli kodu sanılır; adet sayımında fazladan koli ya da "stokta olmayan kod" çıkar.
2. **Rastgele okuma riski:** Codabar'ın standart sağlaması yok, Code 39'unki isteğe bağlı; kolinin üstündeki yazı ve desenler bu türlerde yanlış okunabilir. Code 128'in 103'e göre sağlaması zorunludur ve 1B kodlar en az iki satırda aynı sonucu vermezse atılır.
3. **Boşa süre:** Kod olmayan karede de bütün okuyucular 16 MP kareyi tarar.

**Karar:** Ayarlar → Tarama → **Okunacak kod türleri** (`scan.barcode_formats`, zxing-cpp tür adları; boş liste = bütün türler, eski davranış). Liste çözücünün bütün aşamalarına (B0–B3), robot çekimine, eski Jetson CSI yoluna, API ile yüklemeye, okuma testine ve önizlemedeki hızlı aramaya aynen geçer. Bilinmeyen tür adı ayar kaydında reddedilir. Sahada **Code 128** seçilecek; raf adres etiketleri başka türdeyse (ör. QR) o da açık kalmalı.

**Doğrulama:** Testler (`tests/test_barkod_turleri.py`): Code 128 + EAN-13 + QR içeren bir koli yüzünde boş liste üçünü, `["Code128"]` yalnız Code 128'i, `["Code128", "QRCode"]` ikisini okur; tür listesi B1–B3'te de geçerli; önizleme araması ve okuma testi ucu ayara uyar; ayar bilinmeyen türü reddeder. Ayar simülasyon arayüzünde seçilip kaydedildi. **Ölçülmedi:** 16 MP karede süre kazancı; robotta okuma.

**Sonraya:** İçerik kuralı (ör. "14 hane, şu önekle başlar"): kolide başka bir Code 128 (kargo etiketi) olacaksa gerekir; raf adres etiketlerini dışarıda bırakmamak için göz eşleme aşamasında uygulanmalı. zxing-cpp 3.2'de tür birleştirmede `|` kullanımdan kalkıyor; kod önce liste kurucusunu, olmazsa `|`'yi kullanır (Jetson'daki sürüm denenmedi).

**Tez için:** Tür sınırlaması bir başarım ayarı değil, doğruluk kararıdır: sistem yalnız kendi etiketini "koli" sayar, kolideki diğer barkodlar ölçümü bozmaz.

## K-021 — Teknik analiz raporu: odak kilidi ve pozlama, hıza bağlı koruma alanı, 0,30 m/s, izlemede Cauchy

**Durum:** kabul (28 Kasım 2026; simülasyonda doğrulandı, robotta denenmedi). Değerlendirme: [ARASTIRMA_TEKNIK_ANALIZ.md](ARASTIRMA_TEKNIK_ANALIZ.md).

**Karar:**
- **Kamera:** her kameraya odak uzaklığı, pozlama süresi ve kazanç ayarı eklendi. Sunucu Pi ajanını görünce (ve ajan yeniden başlayınca) mercek konumunu 1/uzaklık diyoptriye kilitler, `AeEnable=0` + `ExposureTime` (+ `AnalogueGain`) gönderir. Varsayılan 0: dokunulmaz. Sürekli otomatik odak hiç açılmaz. Raporun önerisi: odak ~0,9 m, pozlama 1–2 ms, ışık yetmezse LED (donanım).
- **Hıza bağlı koruma alanı (ISO 3691-4):** durma mesafesi `max(stop_distance_m, v·t_tepki + v²/(2·a_fren) + pay)` (varsayılan 0,15 sn, 0,5 m/s², 0,20 m); yavaşlama bölgesi en az durma + 0,1 m. Mevcut koruma yalnız sıkılaştı; eski testlerin hepsi geçiyor.
- **Kısıtlı hız:** haritada otonom gidiş ve akarak tarama en çok 0,30 m/s (önce 0,35).
- **İzlemede Cauchy ağırlığı:** kayıtlı haritada konum izlemenin Gauss-Newton adımında her nokta `1 / (1 + (artık/0,35)²)` ile tartılır (IRLS). Haritalama (ScanSlam) değişmedi.

**Ölçüm (simülasyon, duvar diplerinde 6 yeni koli, 3 tohum):** en kötü konum hatası 5,0–6,3 → 4,2–4,3 cm; ortalama ~2 cm, değişmedi.

**Bırakılan / sonraya:** küresel perdeli kamera ve flaş (rapor: bu kamerada zarar); YOLO etiket bulucu ve şüpheli tetikleyici (model ve veri gerekir); AprilTag, katmanlı harita, koridor yozlaşma kilidi; direk hız zarfı (direk yüksekliği ölçülemiyor).

## K-020 — Tam tur rafın önünden akarak; kapsama planı, okuma hızı ölçümü, raf yasak alanı

**Durum:** kabul (28 Kasım 2026; simülasyonda doğrulandı, robotta denenmedi).

**Sorun:** 28 Kasım'da robotta tam tur her göze ayrı ayrı hassas yaklaşıyordu (gözün 50 cm gerisine git, 3,5–7 cm/s ile süzül, 2 cm'yi tutturamazsa yeniden dene); göz başına ~45–60 sn sürdü. Robot rafa sol yanını döndü: bağlı olmayan 3 kamera ayarda "sol" ve etkin kalmıştı, yan çoğunluk oyuyla seçiliyordu. Her kamera yalnız merceğinin hizasındaki katı görüyor sayılıyordu (görüş açısı yok); haritada çizilen rafların kat yüksekliği 0,5 m'ye sabitti, bu yüzden 1,86 m'deki kamera 1 katlı rafı hiçbir kata bağlayamıyordu. Gezgin haritaya yerleştirilen rafları bilmiyordu; LiDAR yalnız 57 cm'de, RealSense robotun yakınında ~65 cm'ye kadar görüyor.

**Karar:**
- **Akarak tarama** (`scan.tour_mode = sweep`, varsayılan): robot rafın başına (ilk gözün 50 cm önüne) gezginle bir kez gider, sonra rafın 0,9 m önündeki çizgide düz ilerler, yan sapmayı düzeltir. `scan.read_speed_mps` 0 ise her gözün ortasında kısa durup çeker; değilse durmadan çeker, ayrıca önizlemede yeni kod görülünce çeker ve önizlemenin gördüğü kod tam çekimde okunamadıysa durup yeniden çeker. Yol kapanır, robot ilerleyemez ya da çizgiden 40 cm saparsa sıradaki göze gezginle dolaşır. Eski kip `precise` olarak duruyor; tek göz (`location`) hep hassas.
- **Hız ölçümü görevi** (`speed`): aynı etiketler duvara eşit aralıkla yapıştırılır; robot ilkini durarak okur (referans), sonra her etiketi bir öncekinden hızlı geçerek hareket hâlinde bir kez çeker (tam turdaki gibi). Referansın hepsini okuduğu en yüksek hız (yavaşlarının hepsi de geçmiş olmalı) `read_speed_mps`'e yazılır; QR ve 1B barkod ayrı raporlanır. Simülasyonda bulanıklık olmadığı için yazılmaz.
- **Kapsama planı** (`services/kapsama.py`, `GET /api/warehouses/{id}/coverage`): kameranın gördüğü bant = yükseklik ± mesafe·tan(dikey açı/2), iki uçtan 4 cm daraltılmış. Rafa taban yüksekliği ve etiket bölgesi eklendi; her kat için "tam / kısmen / görülmüyor / etiket yok". Direk boyu (`robot.mast_travel_m`) girilirse etiket bölgesini en az durakla örten direk yükseklikleri açgözlü seçimle bulunur. Tam tur ipuçları (kamera → göz) bununla verilir; üst üste raflar (aynı ön kenar) tek yığın olarak bir kez gezilir ve her kamera merceğinin hizasındaki rafa bağlanır.
- **Raf yasak alanı:** haritaya yerleştirilmiş rafların gövdesi + 10 cm gezginin ızgarasında duvar sayılır.
- **Tarama yanı uyarısı:** kameralar iki yana bölünmüşse durum ve görev başında uyarı.

**Ölçüm (simülasyon, 4 gözlük raf, çekim süresi hariç hareket):** hassas 168 sn → akarak 47 sn; göz başına en büyük konum hatası 0,7 / 0,8 cm.

**Bırakılan seçenekler:** her gözde hassas yaklaşma (yavaş; etiket okumak için 2 cm gerekmiyor); hız ölçümünde aynı etiketi ileri-geri geçmek (robot arkayı görmüyor, kör geri gitmek gerekir); sabit "yeterince yavaş" hız (kamera, ışık ve etiket boyuna bağlı, ölçülmeli); kod bölgesini önizlemede çözmeden "kod var mı" diye sezmek (ileride yapay zekâ ile).

**Doğrulanmadı:** robotta; gerçek kameranın dikey görüş açısı (varsayılan 50°, ölçülmeli); hareket hâlinde gerçek okuma hızı; direk sürme (direk takılı değil, plan yalnız gösteriliyor).

## K-019 — Haritada konum bulma: dal-ve-sınır araması ve ışın ışın kabul

**Durum:** kabul (28 Kasım 2026; simülasyonda ölçüldü, robotta denenmedi).

**Sorun:** 27 Kasım'da robot değişmiş laboratuvarda yerini bulamadı (uyum %65–67); bütün haritada kaba ızgara araması Jetson'da 1 sn'yi aşıp işlemciyi %335'e çıkarıyordu. Eşiği düşürmek (27 Kasım: %60) yanlış yere kilitlenme riskini büyütür.

**Karar:** (1) Bütün haritada arama Cartographer'ın (Hess vd. 2016) en büyük-havuz piramidi üzerinde en-iyi-önce dal-ve-sınırla yapılır (`slam.Pyramid`, `Tracker._bnb`; 6 düzey, 1,5° açı adımı, 8 m içindeki ~140 nokta); üst sınırı en iyi adayın 0,10 altında kalan karelere bakılmaz. (2) Kabul ham uyum yüzdesine değil ışın ışın tutarlılığa dayanır (`slam.visibility`): yüzeye oturan, kısa kalan (yeni eşya/insan; hoş görülür) ve haritadaki duvarın içinden geçen ışınlar ayrılır. Seçilen haritada kabul: kısa kalanlar dışında uyum ≥ %72, oturan ≥ %35, duvardan geçen ≤ %15, oturanların açısal yayılımı ≥ 120°, ikinci aday karışık puanda 0,08 geride. "Hangi haritada?" (sıkı): eski %75 kuralı + duvardan geçen ≤ %10. Gösterilen yerde: %50 + duvardan geçen ≤ %20. (3) Robot izlerken son yerini kaydeder; "hangi haritada?" önce oraya bakar.

**Ölçüm (Mac, simülasyon):** 9×6 m oda 152 → 22 ms; eşya eklenmiş oda 192 → 71 ms; 30×40 m depo 990 → 163 ms; doğruluk aynı (≤ 3 cm). Özdeş raf koridorlarında iki yöntem de "benzer yerler var" der (doğru davranış; çözüm AprilTag ya da ilerledikçe aday eleme).

**Bırakılan seçenekler:** eşiği düşürmek; AMCL (ROS gerekir, ilk konumda yavaş yakınsar); görsel yer tanıma (Orin Nano'da GPU/RAM, tekrarlı raflarda yanılır).

## K-018 — Rafların LiDAR haritasına iki noktayla yerleştirilmesi; tam tur haritayla

**Durum:** kabul (27 Kasım 2026; simülasyonda uçtan uca doğrulandı, robotta denenmedi). (K-017 numarası mekanik dalında direk kararına verildi.)

**Sorun:** Raflar depo düzeninde kendi ekseninde (köşesi sıfır) tanımlı, LiDAR haritası ise robotun haritalamaya başladığı yere göre. Robot haritada nerede olduğunu biliyor, ama rafın haritada nerede olduğunu bilmiyordu; tam tur bu yüzden gerçek robotta kapalıydı.

**Karar:** İki eksen bir dönme ve kaydırmayla bağlanır (ölçek yok): `harita = R(yaw) · depo + (x, y)`. Operatör Haritalama sayfasında iki raf köşesinin haritadaki gerçek yerini gösterir; dönüşüm iki noktadan bulunur, ölçek oranı ölçü hatasını göstermek için raporlanır (%3'ü aşarsa uyarı). Dönüşüm haritanın `bilgi.json`'unda `depo` alanında, depo kimliğiyle saklanır (`robot/hizalama.py`). Robot o haritada konumluyken tam tur her gözün önüne gezginle gider (A*, engelden dolanma, hassas yaklaşma); bir göze yol yoksa o göz atlanır, hepsi atlanırsa görev düşer; sensör ya da konum kaybında görev düşer. Dijital ikizdeki robot konumu da haritadan gelir.

**Bırakılan seçenekler:** rafları doğrudan haritanın üstüne çizmek (depo düzeni ve WMS kodları ikinci kez girilirdi); LiDAR noktalarına otomatik oturtma (ICP; ilk sürüm için elle iki nokta daha güvenilir, sonra eklenebilir); eski düzen-tabanlı konumlama (`localization.py`, raf ölçülerine bağımlı).

## K-016 — Enkoderi ayrı bir Raspberry Pi Pico sayar

**Durum:** kabul, **ilk aşamada takılmıyor** (25 Kasım 2026'da masa başında doğrulandı; 26 Kasım'da danışman ilk aşamada enkoder istemedi, duruma göre sonra takılacak)

**Sorun:** Robottaki Maxon enkoderler (1024 CPT, dişli ~310:1) tekerin bir turunda ~1,27 milyon kenar üretiyor. Arduino Uno bunları kesmeyle sayarken (kesme ~12,6 µs) ana döngüsü durdu: durdurma komutu ve bekçi de işlenmiyordu.

**Karar:** Sinyalleri Raspberry Pi Pico WH'nin PIO'su sayar, USB seriyle Jetson'a yollar (`pico/main.py`, `backend/envanter/robot/encoder.py`). Uno yalnız motor sürer, firmware değişmez. Enkoder verisi kesilirse odometri komut tahminine döner ve otonom görev duraklar.

**Bırakılan seçenekler:** yalnız index sinyalini Uno'da saymak (yönü gerçekten ölçmez); ikinci Uno ya da Nano (aynı işlemci); sürücü kartında değişiklik.

## K-015 — Kodun raf gözüne bağlanması ve konumsuz tarama

**Durum:** kabul (15 Kasım 2026; gerçek rafta doğrulanacak)

**Sorun:** Robot bir kare çektiğinde içindeki koli kodlarının hangi göze ait olduğu bilinmeli. Enkoder takılı değil, IMU yok, harita tabanlı konumlama henüz yok (K-013): gerçek robot depodaki yerini güvenilir bilmiyor.

**Karar:** Kod şu sırayla göze bağlanır:
1. Görevin açıkça bildirdiği göz (konuma dayalı tur, elle "bu göze işle").
2. Aynı karede okunan **raf adres etiketi**: gözün kirişine yapıştırılan, göz kodunu (`A01-2-3`) taşıyan QR. Etiketler arayüzden basılır.
3. Kodun **stok listesinde** kayıtlı olduğu göz.

(30 Kasım: 3. adım K-024 ile daraltıldı: birden çok gözde kayıtlı üründe tahmin yok, stoktan bağlanan okuma "doğrulandı" değil "okundu".) Hiçbiri sonuç vermezse okuma "konumsuz" saklanır: görüntü ve kod durur, stok kaydına kesin bilgi olarak işlenmez. Gerçek robotta ilk otonom kip **koridor taraması**dır: robot LiDAR ile rafın ön yüzüne sabit mesafede ilerler, adım adım durup çeker; depodaki konumunu bilmesi gerekmez.

**Gerekçe:** Konumlama olmadan da doğru göze işleme sağlar. Adres etiketi yanlış göze konmuş koliyi de yakalar; stok listesi yöntemi kolinin kayıtlı yerinde durduğunu varsaydığı için yakalayamaz. Gerçek depolarda kirişlerde adres etiketi zaten bulunur.

**Elenen:** Yalnız robot konumuna dayalı eşleme (açık çevrim konum kayar; yanlış göze yazma riski).

**Ayrıntı:** `backend/envanter/services/association.py`, `backend/envanter/robot/missions.py`, `docs/YAZILIM.md`.

## K-014 — Sürüş kartı: Arduino Uno + satır tabanlı seri protokol

**Durum:** kabul (15 Kasım 2026; firmware karta henüz yüklenmedi). K-010'un taban kısmını kapatır.

**Karar:** Taban kontrolcüsü, motor sürücülerinin üstündeki mevcut Arduino Uno'dur. İki sürücü sol ve sağ tarafı sürer (dört motor, direksiyonsuz: skid-steer). Jetson ile kart USB seri üzerinden konuşur: 115200 baud, ASCII satırlar, isteğe bağlı XOR sağlama. Kart yalnız sol/sağ görev oranını uygular; kinematik, hız sınırları ve engel koruması Jetson'dadır. Durdurma üç katmanlıdır (denetim döngüsü, seri sürücü, karttaki bekçi). Sürücü kartının modeli bilinmediği için firmware üç türü destekler (BTS7960, L298N türü, PWM + DIR).

**Gerekçe:** K-008'deki "USB seri ve basit metin protokolü" ile uyumlu. Seri Monitör'den elle denenebilir. Firmware'in aynı kaynağı bilgisayarda derlenip Jetson tarafındaki sürücüyle birlikte test edilebiliyor.

**Elenen:** rosserial / micro-ROS (Uno'nun belleği dar, ROS bağımlılığı getirir), ikili protokol (elle hata ayıklaması zor), hız denetimini kartta yapmak (enkoder takılı değil).

**Ayrıntı:** `firmware/README.md`, `backend/envanter/robot/protocol.py`.

## K-013 — Robot denetim katmanı sunucunun içinde; ROS 2 ile ilişkisi

**Durum:** açık. Uygulama depoda hazır (16 Kasım'da `main`'e alındı); K-008 ile nasıl birleşeceğine ekipçe karar verilecek ve Ara Rapor 2 buna göre yazılacak.

**Fiilî durum (6 Aralık 2026):** Karar metni aşağıda (a) katmanlı diyor ve ROS 2 köprüsü depoda duruyor (`ros2/`, `robot/ros.py`, ayar `localization.mode`). Ama **robotta bugün çalışan yol ROS'suzdur**: haritalama (`robot/slam.py`, `robot/haritaci.py`), kayıtlı haritada konum izleme (`slam.Tracker`, K-019), A* ile gezinme (`robot/gezgin.py`) ve rafların haritaya yerleştirilmesi (K-018) sunucunun içinde. Tam tur gerçek robotta bu yolla koştu (30 Kasım). ROS 2 + Nav2 yolu yalnız WSL'de sanal robotla denendi, robotta hiç çalıştırılmadı. Hangisinin kalıcı olacağı ve tezde nasıl anlatılacağı ekipçe netleştirilmeli.

**16 Kasım eki (Ömerhan'ın oturumu, karar değil öneri):** Emre otonomluk ve ROS tarafını Ömerhan'a bıraktı. `ozellik/konumlama` dalında konumlama sunucunun içine, ROS'suz yazıldı ve simülasyonda doğrulandı (`robot/localization.py`). Bu, (c) seçeneğinin yazılım kısmıdır; (a) için de engel değildir. **Öneri: (c).** Gerekçe: yöntem Ara Rapor 1'de anılan Monte Carlo konumlama ailesindendir (AMCL), yani raporda değişecek olan yöntem değil çatıdır (ROS 2 / Nav2 yerine kendi denetim katmanımız). Ömerhan onaylayınca durum `kabul` yapılacak ve K-008 `değişti → K-013` olacak.

**Karar (16 Kasım 2026, Ömerhan):** ROS'suz devam edilmeyecek; **(a) katmanlı** seçildi. Donanım, engel koruması ve görevler sunucuda kalır; harita, konumlama (AMCL) ve gezinme (Nav2) ROS 2 Humble'da. Köprü: `ros2/src/depogoz_ros` ve `backend/envanter/robot/ros.py` (dal `ozellik/ros2-utm30lx`). Sunucunun içindeki süzgeç yalnız ROS'suz deneme için yedek. Yukarıdaki (c) önerisi geçersizdir. Simülasyonda AMCL + Nav2 ile ilk hedefe gidildi; tam tur henüz baştan sona koşulmadı.

**Sorun:** K-008 robot yazılımı için ROS 2 Humble + Nav2 diyor (Ara Rapor 1). 15–16 Kasım'da, araç elde değilken, sürüş, güvenlik ve görev katmanı FastAPI sunucusunun içinde, ROS kullanmadan yazıldı ve simülasyonda test edildi. İki yaklaşım örtüşüyor.

**Dalda yapılan (ROS'suz):** 20 Hz denetim döngüsü (`backend/envanter/robot/runtime.py`); arayüzden, klavyeden ve PS4 koluyla elle sürüş; üç katmanlı bekçi; LiDAR ve derinlik kamerasıyla engel koruması; yazılımsal acil duruş; görevler (elle tarama, LiDAR ile koridor taraması); cihaz sürücüleri (Arduino, Hokuyo SCIP 2.0, RPLIDAR, RealSense) ve hepsinin sanal karşılığı (simülasyon).

**Yapılmayan (K-008'in asıl kapsamı):** Harita tabanlı konumlama ve raflar arası otonom gezinme (SLAM Toolbox, AMCL, Nav2). Gerçek robotta konum, verilen komuttan açık çevrim tahmindir; "tam tur" görevi bu yüzden yalnız simülasyonda açıktır.

**Seçenekler:**
- **(a) Katmanlı:** Mevcut çalışma zamanı sürüşü, güvenliği ve taramayı tutar; ROS 2 yalnız konumlama ve rota için eklenir. Seri port tek süreçte kalır. Gereken köprü henüz yok: sunucuda sürekli konum girişi ve hız komutu için uçlar yazılmalı (şu an yalnız operatörün elle konum düzeltmesi var: `POST /api/robot/pose`).
- **(b) ROS 2 sürer:** Seri port, LiDAR ve gezinme ROS düğümlerinde. Sunucu `ENVANTER_ROBOT_ENABLED=false` ile yalnız envanter + arayüz olarak çalışır; ROS tarafı `POST /api/robot/telemetry` ve tarama uçlarını kullanır (bu kip bugün de çalışıyor). Arayüzdeki sürüş, engel koruması ve görev ekranları devre dışı kalır; karşılıkları ROS'ta yeniden yazılır.
- **(c) ROS'suz devam:** Enkoderler takılır, konumlama sunucuya eklenir; K-008 Ara Rapor 2'de değiştirilir.

**Öneri (dalı yazan oturumdan, bağlayıcı değil):** (a). Çalışan ve test edilmiş güvenlik katmanı korunur; Nav2 yalnız eksik olan işi üstlenir.

## K-012 — Kimlik doğrulama ve yetki

**Durum:** kabul (15 Kasım 2026)

**Sorun:** Arayüz girişsizdi; robotu süren ve envanteri değiştiren uçlar ağdaki herkese açıktı. Sistem gerçek depoda denenecek.

**Karar:**
- Kullanıcı adı ve parola. Parola özeti scrypt (N=2^15, r=8, p=3), yalnız Python standart kütüphanesiyle.
- Oturum: sunucuda saklanan rastgele belirteç (veritabanında yalnız özeti durur), `HttpOnly` + `SameSite=Lax` çerez. Oturumlar tek tek kapatılabilir.
- Roller: izleyici < operatör < yönetici. Acil duruşa izleyici dahil herkes basabilir; kaldırmak operatör işidir.
- Makineler için API anahtarı (`X-API-Key`).
- Hatalı giriş sınırı ve katlanarak uzayan kilit; çerezli değişiklik isteklerinde köken (Origin) denetimi; güvenlik başlıkları ve içerik güvenlik politikası; denetim kaydı.
- İlk açılışta kurulum ekranı yönetici hesabını oluşturur; komut satırından `depogoz create-admin` ve `depogoz reset-password`.

**Gerekçe:** Jetson'da ek derlenmiş paket gerektirmez; internetsiz depo ağında çalışır.

**Elenen:** JWT (iptali zor, bu ölçekte yararı yok), harici kimlik sağlayıcı (internetsiz ağda çalışmaz), yalnız ağa güvenmek (önceki durum).

**Sınır:** Varsayılan bağlantı HTTP'dir; parola yerel ağda şifresiz gider. HTTPS için `depogoz serve --ssl-certfile … --ssl-keyfile …`.

## K-011 — Kamera düğümleri: Pi'de HTTP ajanı, kareyi Jetson çeker

**Durum:** kabul (15 Kasım 2026; gerçek kamerayla henüz denenmedi). K-009'da seçilen düzenin yazılım tarafı.

**Karar:** Her Raspberry Pi 3'te tek dosyalık bir ajan çalışır (`pi/depogoz_cam.py`, tek bağımlılığı picamera2): canlı önizleme, tam çözünürlüklü çekim ve odak denetimi sunar. Kod çözme ve mutabakat Jetson'da yapılır. Bağlantıyı hep Jetson açar; Pi'ler UDP duyurusuyla bulunur ya da adresleri elle yazılır. Sunucudaki kamera merkezi üç türü tek arayüzde toplar: Pi düğümü, Jetson'daki CamArray kanalı (eski düzen; hâlâ destekleniyor) ve simülasyondaki sanal kamera.

**Gerekçe:** Pi 3, 16 MP karede kod çözmek için yavaş. Çekme (pull) modeli NAT'lı router'da da çalışır (ağ testindeki `NAT_CEKME` durumu). Ajan tek dosya olduğu için dört Pi'ye kurmak ve güncellemek kolay.

**Elenen:** RTSP / H.264 video akışı (sıkıştırma kod okumayı zorlaştırır, tam çözünürlük vermez), Pi'de kod çözme (yavaş; dört yerde güncelleme), ROS 2 görüntü aktarımı (K-013 açıkken ek bağımlılık).

**Ayrıntı:** `docs/pi/KAMERA_DUGUMU.md`.

## K-010 — Direk ve taban kontrolcüsü

**Durum:** açık (direk kontrolcüsü). **Taban karara bağlandı:** mevcut Arduino Uno, `firmware/surus` ile (K-014). Direk 15 Kasım itibarıyla sabit kullanılıyor; teleskopik direğe geçilince kontrolcü seçilecek.

**Sorun:** Ara rapor hareket kontrolcüsü için "Arduino sınıfı kart ve motor sürücüleri" diyor. Çalışma rehberi ise direk kontrolcüsü olarak ESP32'yi yazıyor (motor, enkoder, limit anahtarları, akım koruması, LED). Elde Arduino var.

**Seçenekler:** Tek kart (taban + direk) ya da iki kart (taban Arduino, direk ESP32). İkisi de Jetson'a USB seri ve metin protokolüyle bağlanır (K-008).

**Karar verilince:** Ara Rapor 2 ve `docs/CALISMA_REHBERI.md` §8 buna göre düzeltilecek.

## K-009 — Hareket eden kameraların Jetson'a bağlanması

**Durum:** kabul (15 Kasım 2026): **4 × Raspberry Pi 3 + Ethernet.** Emre'nin bildirdiğine göre kameralar CSI ile Pi 3'lere, Pi'ler Ethernet ile router'a, router Jetson'a bağlandı. Yazılım tarafı K-011. Açık kalanlar: kit kameralarının HAT'siz çalışıp çalışmadığı (S-006). Router'ın beşinci portu 20 Kasım'da çözüldü: modem (Archer C7 v2) OpenWrt'ye geçirildi, mavi port LAN'a alındı; Jetson mavi portta 1 Gbit ile çalıştı. Direk şimdilik sabit; teleskopik direğe geçilince kablo düzenine yeniden bakılacak.

Karar öncesi durum:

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

**Açık nokta:** Mevcut FastAPI sunucusu (K-004) ile ROS 2 düğümlerinin nasıl konuşacağı henüz yazılmadı. 16 Kasım: sürüş, güvenlik ve tarama katmanı sunucunun içinde ROS'suz yazıldı; ikisinin ilişkisi **K-013**'te açık karar olarak duruyor.

## K-007 — Barkod/QR çözücü

**Durum:** kabul (gerçek kamerayla doğrulanacak)

**Karar:** zxing-cpp ana çözücü; okuyamadığı karelerde OpenCV WeChat (CNN modelli) yedek. Sonra YOLO ile etiket bölgesi bulma (A1) ve OCR yedeği (A2) eklenecek; hepsi aynı test kümesinde B0/B1 ile karşılaştırılır.

**Gerekçe:** 1080p sentetik testte zxing-cpp 7–9 ms/kare ile en hızlı ve en dayanıklıydı, 0,8 m / 2,7 piksel/modülde tüm kodları okudu. WeChat yedeği en bulanık koşulda okumayı %0'dan %40'a çıkardı.

**Elenen:** Google ML Kit (yalnız Android/iOS), OpenCV QRCodeDetector (~8 kat yavaş), Dynamsoft (lisans ücreti).

**Not (29 Kasım):** WeChat yedeği, A1 ve A2 henüz kodda yok. Okunacak kod türleri K-022 ile ayardan seçilir.

## K-006 — Kamera dizisi ve dikey mekanizma

**Durum:** kabul (7 Ekim 2026)

**Karar:** Dört kamera rafa bakan tek yüzde. Kameraları 4 kademeli teleskopik alüminyum direk taşır (60 / 45 / 30 / 15 mm kare boru). Halat-makara düzeniyle tek motor bütün kademeleri birlikte açar; kameralar arası mesafe hep eşit kalır. Kapalıyken ~1 m, açıkken ~2,9 m. Motor 5840-31ZY enkoderli sonsuz vidalı (kendini kilitler), sürücü BTS7960, ip 1,2 mm Dyneema. Plastik parçalar Bambu A1'de basılıyor.

**Elenen:** 2+2 kamera düzeni ve tek kızaklı lift; makas (lazy-tongs) mekanizması (3 Ekim'de konuşuldu, depoya hiç girmedi); direkte plastik profil (alüminyumdan ~20 kat esnek).

**Güncelleme (12 Aralık 2026):** Motor **JGY-370 L tipi 12 V 6 RPM** oldu (sonsuz vidalı, kendini kilitler, enkodersiz). 5840-31ZY Türkiye'de stokta yoktu. Direk artık sigma profilli (`ozellik/direk-sigma`), hareketli kütle ~3 kg tahmini; gereken tork ~6,5 kg·cm, motorun çalışma torku 10–15 kg·cm (satıcı). Bedeli yavaşlık: 2 m çıkış ~2,5 dk. Yetmezse yedek: 5840-31ZY 12 V 27–40 RPM (yurt dışı) ya da silecek motoru KRL-5039 (12 V 45 RPM, 2,5 N·m, Keskinler). Düz ya da planet redüktörlü step motor (NEMA 17) elendi: güç kesilince direği tutmaz.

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
