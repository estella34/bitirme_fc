# Okuma ve sayımdaki zayıf noktalar

> **24 Kasım 2026, Ömerhan.** İncelenen kod: `ozellik/sade-ayarlar` (`c646789`). Yalnız inceleme; **kod değiştirilmedi.**
> Her maddede dayanağın türü yazılıdır: **kod** (satırı okundu), **çalıştırıldı** (ilgili fonksiyon denendi), **hesap** (varsayımları §6'da). **Hiçbiri gerçek robotta denenmedi.**

| # | Zayıflık | Sonucu | Dayanak | Kod değişmeden yapılabilecek |
|---|---|---|---|---|
| 1 | Boş göz ve eksik koli ayırt edilemiyor | Eksik koli kesin söylenemez; boş göz bazen hiç kaydedilmez | kod, çalıştırıldı | Yok (kısmen raf etiketi) |
| 2 | Yanlış gözdeki koli "doğrulandı" çıkabilir | Yanlış yerleştirme gözden kaçar | kod | Eşleştirmeyi "Yalnız raf adres etiketi" yapmak |
| 3 | Tam turda komşu kat karışabilir | Yanlış "beklenmeyen koli" | kod, hesap | Gerçek robotta tam tur zaten kapalı |
| 4 | Önizleme küçük kodu göremez | Robot kod için durmaz | hesap | Sabit aralıklı kip |
| 5 | Koridor taramasında kör boşluk | Rafın bir kısmı hiç tam çözünürlükte çekilmez | kod, hesap | "En uzun çekimsiz yol" → 0,8 m |

1–3 sonucu **yanlış gösterebilir**, 4–5 kodu **kaçırabilir**.

---

## 1. Boş göz ve eksik koli ayırt edilemiyor

**Nerede:** `backend/envanter/services/reconcile.py` (`reconcile`), `robot/runtime.py` (`sim_box_counts`), `services/association.py` (`associate`), `services/capture.py` (`if assignments:`)

**Neden:** "Göz boş" ve "koli eksik" hükümleri görünen koli sayısına (`box_count`) dayanır. Bu sayıyı yalnız `sim_box_counts()` üretir ve gerçek robotta `None` döner. Gerçek görüntüden koli sayan bir model yok.

`reconcile` çalıştırılarak alınan sonuçlar:

| Durum | Gerçek robot (`box_count=None`) | Simülasyon (sayı biliniyor) |
|---|---|---|
| Göz boş, boş bekleniyor | okunamadı: "Kod bulunamadı; boşluk doğrulanamadı" | **boş** |
| Göz boş, K1 bekleniyor | okunamadı: "Kimlik okunamadı" | **çelişki:** "Göz boş, koli bekleniyordu" |
| K1 okundu, K2 **gerçekten yok** | okunamadı: "Bazı koliler okunamadı veya eksik" | **çelişki:** "Beklenen koli eksik" |
| K1 okundu, K2 orada ama **okunamadı** | okunamadı: "Bazı koliler okunamadı veya eksik" | okunamadı: aynı metin |

Gerçek robotta son iki satır birebir aynıdır: eksik koli, okunamayan koliden ayrılamaz.

**Koridor taramasında daha sessiz:** Görev göz bildirmez. Karede ne koli kodu ne raf etiketi okunursa `associate` boş liste döner, `capture.py` hiçbir şey kaydetmez. Göz "okunamadı" bile olmaz; **eski durumu ekranda kalır.**

**Dikkat:** Simülasyondaki "7/7 sorunlu göz, 0 yanlış alarm" sonucu koli sayısı hazır verilerek alındı. Gerçek robotun başarısı olarak sunulmamalı. Simülasyonu gerçeğe yaklaştırmak için `sim_box_count` kapatılıp yeniden ölçülebilir.

**Çözüm önerileri:**
1. Göz bölgesinde koli var/yok bilgisini üretmek (koli tespit modeli ya da derinlik). Öndeki RealSense rafa bakmadığı için bugünkü yeriyle bu işe yaramaz; yan bakan bir derinlik kaynağı gerekir.
2. Taranan ama kod okunmayan gözü "tarandı, kod yok" diye kaydetmek. Bunun için gözün etiketten ya da konumdan bilinmesi gerekir.
3. Ara çözüm: arayüz ve raporda "okunamadı"nın boş göz ve eksik koliyi de kapsadığını yazmak.

**Doğrulama:** Boş bir göz, bir kolisi eksik bir göz ve bir etiketi kapatılmış bir göz taranır; üçünün farklı sonuç vermesi beklenir.

## 2. Yanlış gözdeki koli "doğrulandı" çıkabilir

**Nerede:** `services/association.py` (`associate`, `_by_stock`); ayar `association`, varsayılan `auto`

**Neden:** `auto` kipinde karede raf etiketi okunursa o kullanılır. Okunmazsa kod, **stok listesinde kayıtlı olduğu göze** yazılır; kolinin nerede görüldüğüne bakılmaz.

**Örnek:** K1 stokta `A01-1-1`'de kayıtlı, gerçekte `A01-1-3`'te. `A01-1-3`'ün etiketi okunmazsa K1 `A01-1-1`'e yazılır. O gözün beklenen kodları tamamsa sonuç **"Beklenen stokla birebir eşleşti"** olur. Karşılaştırma, doğrulaması gereken bilgiyi varsayım olarak kullanmış olur.

**Ek durum:** Aynı kod stokta iki gözde kayıtlıysa `_by_stock` sözlüğü yalnız birini tutar; kod tek göze gider. Stok listesinde olmayan kod, karedeki kodların çoğunun bağlandığı göze "beklenmeyen" diye eklenir.

**Kod değişmeden:** Ayarlar → Tarama → "Kod hangi göze ait?" → **"Yalnız raf adres etiketi"**. Etiket okunmayan karedeki kodlar konumsuz kalır, yanlış "doğrulandı" üretmez. Her gözün etiketi olmalı ve okunmalıdır.

**Çözüm önerileri:**
1. Stok listesinden bağlanan okumayı "doğrulandı" yerine "okundu, yeri doğrulanmadı" saymak.
2. Sonuçta hangi yolla bağlandığını (etiket / stok / görev) saklayıp göstermek.

**Doğrulama:** Bir koli bilerek yanlış göze konur ve o gözün etiketi kapatılır. Sonuç "doğrulandı" olmamalıdır.

## 3. Tam turda komşu kat karışabilir

**Nerede:** `robot/missions.py` (`_tour`, `hints`), `services/association.py` (`associate`, `if explicit:`)

**Neden:** Tam tur her kameraya baktığı gözü bildirir. Göz bildirildiğinde `associate` **karedeki bütün koli kodlarını** o göze yazar; karede okunan öteki raf etiketleri eşleştirmede kullanılmaz.

Hesaba göre kare 0,9 m'den ~0,88 m yükseklik görür; `level_height_m` varsayılanı 0,5 m'dir. Üst ya da alt kat kareye girer, oradaki koli yanlış göze "beklenmeyen kod" olarak düşer. Yatayda kare ~1,17 m, `bay_width_m` varsayılanı 1,2 m: robot tam ortalanırsa sığar, konum kayınca komşu göz de girer.

**Kapsam:** Gerçek robotta tam tur varsayılan olarak **kapalıdır** (`allow_real_tour`). Aynı davranış bir gözü elle belirterek yapılan okumada da geçerlidir.

**Çözüm önerileri:**
1. Göz bildirilse de karede başka etiket okunmuşsa kolileri en yakın etikete bağlamak.
2. Etiket yoksa karenin yalnız hedef kata düşen bölgesini kullanmak (`decode_image`'deki `crop` hazır).

**Doğrulama:** Üst üste iki dolu göz taranır; alttaki gözün sonucunda üst gözün kodu olmamalıdır.

## 4. Önizleme küçük kodu göremez

**Nerede:** `robot/runtime.py` (`_detect_codes`), `services/decoder.py` (`quick_texts`), ayar `preview_width` = 960

**Neden:** Hedefli koridor taraması (varsayılan) durma kararını 960 piksel genişliğindeki önizlemeden verir ve yalnız ham çözmeyi (B0) kullanır.

0,9 m'den, 25 modüllü QR için hesap:

| QR kenarı | Önizleme (960 px) | Tam çekim (4656 px) |
|---|---|---|
| 30 mm | 0,99 piksel/modül | 4,78 |
| 50 mm | 1,64 | 7,97 |
| 80 mm | 2,63 | 12,75 |
| 100 mm | 3,29 | 15,93 |

K-007'deki sentetik testte kodların okunduğu değer 2,7 piksel/modüldü; bu değer sınır alınırsa önizlemede **~82 mm** QR gerekir. Daha küçük kodda robot durmaz, okuma yalnız "ara çekim"e kalır (madde 5). Devir notu da 960 pikselin yetip yetmediğini "robotta doğrulanacak" diye anar.

**Kod değişmeden:** "Nerede çeksin?" → **"Sabit aralıkla"** (`step_m` = 0,60 m; kareler örtüşür). Daha yavaştır.

**Çözüm önerileri:**
1. Önizlemeyi büyütmek. İki yer birlikte değişmeli: sunucuda `preview_width` (en çok 1920) ve Pi'de `DEPOGOZ_PREVIEW` (varsayılan 1152x864). Ajan görüntüyü yalnız küçültür, yani yalnız sunucu ayarı 1152'den fazlasını getirmez. 1920 pikselde 30 mm QR yine ~2 piksel/modülde kalır.
2. Etiketi büyütmek ya da rafa yaklaşmak.
3. Kodu çözmek yerine "burada kod olabilir" diyen bir bölge bulucu kullanmak.

**Doğrulama:** Kullanılacak etiket 0,9 m'de önizlemede denenir; kaçının görüldüğü yazılır.

## 5. Koridor taramasında kör boşluk

**Nerede:** `robot/missions.py` (`_aisle_targeted`), ayar `max_gap_m` = 2,0 m

**Neden:** Önizleme kod görmezse robot 2,0 m'de bir çeker. Bir kare ~1,17 m görür. İki çekim arasında **~0,83 m hiç tam çözünürlükte çekilmez**; önizlemenin hiç kod görmediği bir rafta bu, yolun yaklaşık %42'sidir. Önizleme kod görüp robotu durdurursa boşluk küçülür.

`settings_store.py`'deki "kod yoksa durmaz, **kod kaçmaz**" açıklaması bu yüzden doğru değildir. Madde 4 ile birlikte: küçük etiketli rafta önizleme robotu durdurmaz, çekim aralığı da rafı kaplamaz.

**Kod değişmeden:** Ayarlar → Tarama → Koridor taraması → **"En uzun çekimsiz yol" = 0,8 m** (kareler ~%30 örtüşür). Çekim sayısı artar, tarama yavaşlar.

**Çözüm önerileri:**
1. Varsayılanı düşürmek ve açıklamayı düzeltmek.
2. Aralığı rafa mesafe ve görüş açısından hesaplamak: `0,7 × 2 × mesafe × tan(görüş açısı / 2)`.

**Doğrulama:** Önizlemenin göremeyeceği boyda etiketler 20 cm arayla dizilir; taramada hepsinin en az bir tam karede yer aldığına bakılır.

---

## 6. Hesapların varsayımları

- Yatay görüş açısı **66°** (`docs/pi/KAMERA_DUGUMU.md`; **ölçülmedi**). Açı değişirse 3, 4 ve 5'teki bütün sayılar değişir.
- Rafa mesafe 0,90 m (`rack_distance_m` varsayılanı), kamera rafa dik ve yatay, 4656×3496.
- QR 25 modül (sürüm 2), kenar boşluğu hariç. Daha çok veri taşıyan QR'da modül küçülür, sınır yükselir.
- Odak tam, hareket ve parlama yok. Gerçekte sınırlar daha kötü olur.
- 0,9 m'de görülen alan: `2 × 0,9 × tan(33°)` = 1,17 m × 0,88 m.

## 7. Öncelik önerisi

1. Görüş açısını ve gerçek etiketle okuma oranını ölçmek (0,5 / 0,9 / 1,2 m). Gerçek kamerayla oran henüz ölçülmedi.
2. Kod gerektirmeyen iki ayar: "En uzun çekimsiz yol" 0,8 m (5), raflar etiketliyse "Yalnız raf adres etiketi" (2).
3. Stoktan bağlanan okumanın "doğrulandı" sayılmaması (2).
4. Boş göz / eksik koli ayrımı (1): en büyük iş. O zamana kadar sınırı raporda ve sunumda belirtmek.
