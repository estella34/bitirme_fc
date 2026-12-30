# DepoGöz tanıtım videosu

**Teslim edilecek film ikinci sürüm (v2): `cikti/DepoGoz_Promo_EN_v2.mp4`, 2:31.** Altyazısı `cikti/DepoGoz_Promo_EN_v2.srt`. Kaynağı `kurgu2/`. İlk sürüm (2:29) yedek olarak duruyor; onu anlatan bölümler aşağıda, "İlk sürüm" başlığının altında.

## v2: Emre neyi neden değiştirtti (26 Aralık 2026)
- **Arayüzün görünümü yok:** turuncu, arayüz yazı tipi, kutu ve kart kullanılmaz; altyazı dahil. Yazı tipi Geist, kutusuz.
- **Tek görsel fikir:** karanlık = görülmemiş, ışık = görülmüş ya da okunmuş. Koyu koliler, parlayan etiketler. Kırmızı yalnız "yanlış".
- **Galaksi ve uzay sahnesi yok.** Depo hemen karanlık koridorla açılır; ürkütücü QR kalabalığı korunur.
- **Kör nokta:** "yavaş gider" denmez, "gördüğü yerden gider, yalnız mecbur kalınca geri çıkar" denir.
- **Etiket kamerası** etikete tam karşıdan, yere paralel bakar.
- **Buruşuk etiket** tek akış: göster, okur, buruştur, yine göster, yine okur.
- **Durma sahnesi** gerçek görüntüdür: karartma, boyama, halka ve raf yoktur; yalnız renk düzeltilir. Solda dışarısı, sağda kokpitin tamamı durur; ikisi tek saate bağlıdır.
- **Depo gerçek dursun (ikinci tur, 26 Aralık akşamı):** mukavva koliler, çelik raf, üst ışık. Koliler farklı boyda, kimi göz boş, kimi koli iki göz genişliğinde. Etiketlerin ışığı ve kalabalığı kalır.
- **İlk filmden geri gelenler:** "Depo / Göz" açıklaması ve sanal depodan gerçek koridora geçiş; 3B modelde lazer, kör nokta ve derinlik kamerası çizgileri (turuncusu buz beyazına çevrildi).
- **Kapanışta yalnız robot** (üçüncü tur): "Two students built it" derken gerçek direk yükselip alçalır, kişiler görünmez. YTÜ amblemi sade açılır: ortada netleşir, üstünden bir ışık geçer, yana süzülür; dönerek ya da süpürerek açılma yok (eski sunum gibi duruyordu).
- **Durma sahnesinde iki kişi de var:** kahverengi üstlü Emre, lila tişörtlü kişi büyük olasılıkla Ömerhan (Emre "diğer arkadaşım" dedi). Ekranda kimsenin üstünde isim yazmaz.

| Saniye | Sahne | Görüntü | Not |
|---|---|---|---|
| 0 | Etiketler | Tek koli → ışıklı gerçekçi depo koridoru → yüz binlerce etiket, %65'i kızarır | Kaynak ekranda: DeHoratius ve Raman, 2008 |
| 16,6 | El feneri | Karanlık depoda elle arama | Çizim |
| 23,1 | Göz ve isim | Kameranın merceği → sanal depoda robot, "Depo / Göz" → çizgi süpürür, aynı yerde gerçek robot | `kesit.js`; ilk filmin kareleri `arka/w3b`, `s3h`, `s34` |
| 35,3 | Lazer ve kör nokta çizgileri | Robotun 3B modeli, ilk filmin kareleri `render/w4k` | "3D model, real laser readings" |
| 48,3 | Derinlik kamerası çizgileri | Aynı model, lazerin altında kalan alçak engel | Aynı yazı |
| 42,7 | Kör nokta, kuş bakışı | Robotun gerçek haritası ve lazer verisi | "Animation on the robot's own map"; hareket temsilî |
| 53,2 | Plaka, direk, etiket kamerası | Robotun 3B modeli | Plakada üç açıklama: Istanbul (city code 34), Our advisor (Furkan Çakmak), Our university (founded in 1911) |
| 69 | Çalışırken | Telefon çekimi olduğu gibi: direk yükselir, okur, iner, okur; cetvel ve ışık huzmesi görüntüye bağlı. "Every reading" sözünde etiketten yayılan halka duvarı sanal rafa çevirir | "Real footage", "30× speed"; yükseliş iniş çekiminin tersidir ve "50× speed, reversed" yazar |
| 80,5 | Buruşuk etiket | Robotun kamerasının ham görüntüsü | KL-2 iki seferde de okundu (denendi) |
| 87,6 | Kokpit ve durma | Telefon çekimi + kokpit kaydı, aynı an | Film = kaynak − 156,6 sn (arkadaş), − 231,5 sn (Emre) |
| 107,2 | Harita | Robotun gerçek haritası ve lazer verisi | "Animation on the robot's own map" |
| 119,6 | Dijital ikiz, 20 tur | Çizim; tur izleri ve 140 göz gerçek simülasyon dosyalarından. Robot yanlış kolinin tam karşısında durur, kamera ile koli aynı yükseklikte; kuşbakışında dört koridorlu depo | "Simulation. Warehouse drawn larger than simulated." Simülasyonun kendisi 6 raf, 72 gözdü |
| 136,3 | Kapanış | Gerçek direk yükselip alçalır, depo koridorunda isim, YTÜ amblemi | "Real footage", "25× speed" (`klip/ters` saniyede 10 kare, saniyede 250 kare geçilir; yükselişte "reversed") |

**Dürüstlük:** aşağıdaki çizgi v2'de de geçerli. v2'den "1,7 / 4,2 cm" ve "beş santimetre" iddiaları çıkarıldı, çünkü başka bir ölçüme aitti.

### v2 nasıl yeniden üretilir
`kurgu2/` klasöründe (yalnız Emre'nin Mac'inde; ara dosyalar `var.nosync/tanitim/v2/`):
- `./dene.sh s7 92.8,93.8 deneme` seçilen saniyeleri çizer → `var.nosync/tanitim/v2/dene/deneme.jpg`.
- `./ciz.sh p09` bir parçayı tam boy çizer (12 parça, `ciz.sh` içinde kare aralıkları; hepsi üç kolda yaklaşık 20–25 dakika).
- Küçük düzeltmede parçanın tamamı çizilmez: `node cek.js yama 2482-2509 <film/yama>` yalnız o kareleri çizer, `paketle.sh` yamaları doğru yere kendisi yerleştirir. `yama.py` altyazı geçişlerinin aralıklarını listeler.
- Kaynak görüntüden kare seçerken `Math.round(x * 30 + .25)` kullanılır: sahne başı yarım kareye denk gelince düz yuvarlama aynı kareyi iki kez geçiriyordu.
- `ezik.py`, ardından `ezik_akis.py`: buruşuk etiket kareleri. İkincisi, etiket kamerası saniyede ~11 kare verdiği için tekleyen buruşturma planının ara karelerini üretir.
- `ses/karistir.py b` sesi karıştırır, `altyazi.py` SRT'yi yazar, `./paketle.sh` son dosyayı üretir.
- Sahneler: `s1` (açılış, fener), `s3` (mercek, plaka, direk), `kesit` (isim, gerçeğe geçiş, lazer, derinlik), `s5` (okuma), `s6` (buruşuk), `s7` (durma), `s8` (harita), `s9` (ikiz), `s10` (kapanış). Motor `motor.js`, yazılar `yazi.js`, zamanlar `zaman.json`.

## Dik sürüm (reels, 30 Aralık 2026)

**`cikti/DepoGoz_Reels_EN.mp4`, 1080×1920, 2:31 (git'e girmez).** Furkan Hoca filmin telefonda dik izlenecek hâlini istedi. Kaynağı `dik/`. Süre, söz zamanları ve ses yatay v2 filmiyle aynıdır; ses oradan olduğu gibi alınır.

- **Kırpılmadı, yeniden kadrajlandı:** 3B sahneler dik kamerayla yeniden çizildi, telefon çekimi 4K aslından yeniden kesildi, altyazılar büyüdü ve iki kısa satıra bölündü. Yatay filmi ortadan kesmek robotu ve yazıları yarım bırakıyordu.
- **Hız yazısı yok (Emre istedi):** "30× speed", "50× speed, reversed" ve "25× speed" kalktı. Direk sahneleri yine hızlandırılmıştır, yükseliş de iniş çekiminin tersidir; soran olursa söylenir. "Real footage", "Simulation", "Animation…" ve "3D model…" yazıları durur.
- **Durma sahnesi:** üstte kokpitin tamamı, altta aynı anın dışarıdan görüntüsü. Sıra yatay filmdeki gibi: önce arkadaşı, sonra Emre.
- **Harita:** koridor ekranın boyuna uzanır (yatay filmde enineydi).
- **İsim:** "Depo" ve "Göz" harfleri robotun arkasından geçer; maske `blender/w3b.py` (`DIK=1 MASKE=1`) çıktısıdır.
- **Altyazı karartması tek parça:** art arda gelen cümlelerde sönmez (`dik/yazi.js`, `karartma`). Her cümlede ayrı ayrı yanıp sönünce aydınlık sahneler göz kırpıyordu.
- **Küçük resim:** `cikti/DepoGoz_Reels_Cover.jpg` (1080×1920), `dik/kapak.sh` çizer; sahnesi `dik/kapak.js`, filme girmez.
- **YTÜ amblemi:** `dik/logo.py` amblemi altın halkanın dışından tam daire keser. Asıl resimde halkanın dışında beyaz pay var; o pay tuvale sığmayınca amblem dört yandan düz görünüyordu.
- **Son denetim:** 4530 karenin hepsi takılma, donma ve ani parlaklık değişimi için tarandı, bulunanlar yatay filmle karşılaştırıldı. Buruşturma çekiminin 70. ve 213. kareleri bozuk olduğundan atlanır (`dik/s6.js`).

Yeniden üretmek için telefon çekiminin aslı (`IMG_1528.MOV`) İndirilenler'de olmalı. Sıra: `dik/veri_hazirla.py`, `ciz_depo.sh`, `cek_klip.sh`, `cek_s5.sh`, `maske_s5.py`, `direk_olc.py`, `ezik_hazirla.sh` (`DIK=1`), `logo.py` → `dene.sh` ile seçilen saniyelere bakılır → `ciz.sh` (iki kolda yaklaşık 40 dakika) → `paketle.sh`. Küçük düzeltme için `DIK=1 node kurgu2/cek.js yama <ilk-son> <film/yama>`; `paketle.sh` yamayı yerine kendisi koyar (iki yama aynı kareyi kapsıyorsa sonra çizilen geçerlidir).

# İlk sürüm

Hocanın istediği: en fazla 3 dakika, 16:9, 1080p, İngilizce, ürün tanıtımı gibi. **Süre 2:29.**
Teslim: 28 Aralık 2026 15:10. Film: `cikti/DepoGoz_Promo_EN.mp4` (git'e girmez), altyazı: `cikti/DepoGoz_Promo_EN.srt`.

## Anlatım
Sorun → çözüm → robotun içi → çalışırken → sonuçlar → kapanış. Tek bir kadın sesi (ElevenLabs, "Elara"), ekranda en çok 3–5 kelimelik etiket, altta söylendikçe parlayan altyazı.

| Saniye | Sahne | Görüntü | Ne anlatıyor |
|---|---|---|---|
| 0 | Sanal depo | Blender koridoru, kolilerin %65'i kızarıyor | Kayıtlar yanlış (DeHoratius ve Raman, 2008) |
| 17 | Merdiven | Blender, yüksek raf | Sayım bugün elle yapılıyor |
| 24 | Tanıtım | Etiketten geri çekiliş; sanal depodaki robot gerçek koridora dönüyor | İsim ve anlamı |
| 35 | Robotun içi | Gerçek kare → 3B model → gerçek | LiDAR ve kör dilim, derinlik kamerası, bilgisayar, plaka, ipli direk |
| 72 | Çalışırken | Telefon çekimi + robotun kendi ekranı; arkadaki raf sanal | Yüksekteki etiketi oku, in, alttakini oku, ilerle |
| 90 | Buruşuk ve yırtık etiket | Robotun kamerasının ham görüntüsü | Ezilmiş, yırtılmış kodu da okuyor |
| 98 | Güvenlik | Telefon çekimi, gerçek hız; soldaki raf ve duvardaki STOP / GO sanal | Önüne geçilince duruyor |
| 105 | Harita | Robotun gerçek haritası ve izi (27 Kasım) | Konum hatası 1,7 ve 4,2 cm; ilk otonom tur 30 Kasım |
| 118 | Dijital ikiz | Blender rafı, yanlış koli turuncu | Simülasyon: 20/20 tur, 140/140 göz |
| 134 | Kapanış | Blender, gece deposu | Fayda, ekip, danışman |

## Dürüstlük çizgisi
- Uzun sürüş elle yapıldı. "ELLE SÜRÜŞ" yazısı ekrandan kaldırıldı, ama o görüntünün üstünde "autonomous" yazmıyor ve ses de öyle demiyor. Otonomluk harita sahnesinde, 30 Kasım'da gerçekten yapılan turla anlatılıyor.
- Robotun önüne geçilince durması gerçek: robotun kendi ekranı aynı anda kırmızıya dönüyor. Sahne gerçek hızda ("Real time").
- 30 Kasım turunda robotun okuduğu kod "Kutu-1"di (telefon ekranında). Animasyondaki koli temsilîdir; bu yüzden ekranda kod değil "Label read" yazıyor.
- 20/20 ve 140/140 simülasyon sonucu; ekranda "Simulation" yazıyor. Harita sahnesinde "Animation on the robot's real map" yazıyor.
- Direğin yükseldiği görüntü, inişin ters oynatılmış hâli (Emre'nin kararı). Hızlandırılan yerlerde "Speed ×N" yazıyor.
- Etiketlerin ikisi kameraya ters tutulmuştu; düz görünsün diye çevrildi. Okuma sonuçları gerçek.
- Direk yüksekliği (yaklaşık 3 m) telefon görüntüsünden ölçüldü.
- Ses: robotun yürüyüş sesi gerçek (telefon kaydı), öbür efektler üretildi.

## Görünüm
Zemin `#0b0d10`, kırık beyaz `#f5f2ec`, tek vurgu turuncu `#f58220`. Yeşil yalnız "okundu" ve "GO", kırmızı yalnız "dur" ve kör dilim. Başlık Archivo, etiket Barlow Condensed, altyazı Barlow (hepsi açık lisanslı, `kurgu/yazi/`).

## Dosyalar
- `ses/`: `metin.json` (metin), `okuma.py` (ElevenLabs ile okutur), `kes.py`, `denetle.py` (sesi yazıya geri çevirip karşılaştırır), `muzik.py`, `efekt.py`, `karistir.py` (son karışım). Anahtar depoda değil, `~/.config/elevenlabs/` altında.
- `blender/`: robotun 3B modeli, sanal depo ve sahneler.
- `kurgu/`: `arka_*.py` (gerçek çekimleri işler), `veri_hazirla.py`, `sahne.js` + `video.html` (yazılar ve çizimler), `render.sh` (kareler), `paketle.sh` (son dosya), `altyazi.py` (SRT).
- `yardimci/`: hizalama, maske ve denetim betiklerinin yedeği; çalışan kopya `var.nosync/tanitim/calisma/`.
- Ağır ara dosyalar git dışında: `var.nosync/tanitim/`.
- Kaldığımız yer ve sıradaki işler: [docs/DEVIR_TESLIM_2026-12-26.md](../docs/DEVIR_TESLIM_2026-12-26.md).

## Yeniden üretmek
```bash
python3 ses/karistir.py; python3 kurgu/veri_hazirla.py; bash kurgu/render.sh son; bash kurgu/paketle.sh son cikti/DepoGoz_Promo_EN.mp4
```
Yalnız Emre'nin Mac'inde çalışır: ham çekimler ve ara dosyalar git'te değil. Python olarak OpenCV, SciPy ve NumPy kurulu bir ortam gerekir. Tam render yaklaşık 3 dakika sürer.
