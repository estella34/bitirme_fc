# Sigma profilli teleskopik direk (3 kademe)

> **Durum (26 Kasım akşam):** "40'lık" denen profiller ölçülünce **35×35** çıktı; çizim 35'liğe göre ayarlandı (`P40[0] = 35`). **35'liğin kanal ölçüsü bilinmiyor:** 40'lık deneme dilleri kanala girmedi. Kalın profilin kanalına giren parçalar (`ayak20`'nin 35'liğe giren dilleri, `durdurucu40`, kalın profile giden vidalar) ölçü gelene kadar basılmamalı. 20'lik denemesi başarılı: dil en geniş ölçüde (`NECK_CL = 0.2`), başlıklar 4,8 mm pim + yan kanala havşa başlı M4 (çekiç başlı somun) ile.


Kare boru yerine eldeki sigma (T kanallı) profillerle yapılan direk. Profiller iç içe değil **yan yana** kayar; aracın ortasında, simetriktir (forklift direği gibi).

![kapalı](onizleme/montaj_e0.png) ![açık](onizleme/montaj_e1310.png)

```
Üstten (önden arkaya):   40 | 20 | 20 | 20 | 40      aralar 5 mm, toplam 160 mm
                         sabit  20 çifti  orta  sabit
```

- **İki 40'lık** araca sabit: biri merkezden 4 cm önde, biri 4 cm arkada (iç yüzleri arası 80 mm).
- **20 çifti** iki 40'lığın iç yüzlerinde kayar; iki profil yakası ve ayağıyla tek parça gibi bağlıdır.
- **Ortadaki 20'lik** 20 çiftinin arasında kayar.
- **Kaldırma:** motor ipi (A) 40'ın tepesindeki makaradan 20 çiftinin dibine iner, 20 çifti `x` çıkar. İkinci ipin (B) ucu şasiye bağlı; 20 çiftinin tepesindeki makaradan ortadaki 20'liğin dibine iner, ortadaki `2x` çıkar. İpler önde ve arkada birer takım (çift eğik çekilip sıkışmasın diye).
- **Kayma:** her başlıktaki T biçimli dil karşıdaki profilin kanalına girer; aradaki 5 mm'lik blok karşı yüze dayanır. Dil kanaldan çıkamaz, yalnız yukarı aşağı kayar.
- **Durma ve kilit:** tam açıklıkta ayak, kanala vidalı **durdurucu takoza** dayanır; ayağın üstündeki kama takozun V oluğuna oturur ve boşluğu alır. Takoz kanalda kaydırılarak yerine ayarlanır, bu yüzden profil boyları birkaç mm farklı olsa da çalışır. Aradaki yüksekliklerde direği sonsuz vidalı motor tutar (elektrik kesilince dönmez).
- Sağ tarafta (raf yönü) bağlantı plakaları ve kameralar, sol tarafta ipler, makaralar ve motor.

Profil boyu 1650 mm iken (aracın üst plakasından): kapalı tepe ~1,71 m, açık tepe ~4,33 m; 20 çiftinin yolu 1310 mm. Profil boyu değişirse yalnız yükseklik değişir, parçalar değişmez.

**3B görüntüleyici:** `goruntuleyici/index.html` (araç üstünde direk, açıp kapatma, parçaya tıklayınca açıklama). Yerelde `python3 -m http.server -d goruntuleyici` ile açılır; tasarım değişince `goruntuleyici/disa_aktar.sh`.

## Ölçüler: önce bunları düzeltin

`direk_sigma.scad`'ın başındaki değerler **standart katalog ölçüleri**, sizin profilinizde ölçülmedi:

| Değer | 20'lik | 40'lık | Nasıl ölçülür |
|---|---|---|---|
| Kanal ağzı | 6,2 | 8,2 | Kumpas, kanalın dış açıklığı |
| Dudak kalınlığı | 1,8 | 2,2 | Ağızdaki duvarın kalınlığı |
| Kanal içi genişlik | 11,0 | 14,0 | Dudakların arkasındaki boşluk |
| Kanal derinliği | 6,1 | 12,2 | Yüzden kanal dibine |
| `L` profil boyu | 1650 | 1650 | Metre |

Değiştirip `./build.sh` çalıştırın; bütün STL'ler ve resimler yeniden üretilir. (OpenSCAD: `brew install --cask openscad@snapshot`)

## Basılacaklar

| Dosya | Adet | Not |
|---|---|---|
| `deneme20`, `deneme40` | 1'er | **İlk basın.** Üç dil, boyun genişliği 0,2 mm farklı (çıkıntı sayısı 1 = en dar). Profilin ucundan kanala sokup kaydırın; boşluksuz ama rahat kayanı seçin, `NECK_CL` değerini ona göre düzeltin |
| `baslik_deneme20`, `baslik_deneme40` | 1'er | Profilin ucuna geçen başlık denemesi: orta deliğe pim (3 çap, kenardaki çıkıntı sayısı 1 = en ince), iki yan kanala dil. Ortadakinde yan kanaldaki çekiç başlı T somuna vida için kulak (20'likte M4, 40'lıkta M6). Hangisi sıkı ama kırılmadan oturuyor, vida ile birlikte ne kadar sağlam? Gerçek başlıkların sabitlenmesi buna göre seçilecek |
| `yaka40_on`, `yaka40_arka` | 1'er | 40'ların tepesi: 20'liğin kanalına dil, A makarası, M8 ile profilin orta deliğine |
| `ayak20` | 1 | 20 çiftinin dibi, tek parça; 40'ların kanalına diller, A ipinin bağlantısı, kama |
| `yaka20` | 1 | 20 çiftinin tepesi, tek parça; ortadakinin kanallarına diller, B makaraları |
| `ayak_orta` | 1 | Ortadaki 20'liğin dibi; B ipinin bağlantısı, kama |
| `kapak_orta` | 1 | Ortadaki 20'liğin tepesi, kamera kulağı (kamera tutucusu sonra) |
| `durdurucu40` | 2 | 40'ların iç kanalına, M5 havşa + T somun |
| `durdurucu20` | 2 | 20 çiftinin iç kanalına, M4 havşa + T somun |
| `baglanti40` | 2 | İki 40'lığı sağ yüzden bağlar (tepe ve dip), M6 + T somun |
| `taban` | 1 | 40'ların sol yüzüne: A yönlendirme makaraları, B ip bağlantıları, tambur yatağı, motor duvarı |
| `tambur` | 1 | Çift oluk, D kesitli 8 mm mil yuvası |
| `makara` | 6 | 623ZZ preslenir (2 yaka40, 2 yaka20, 2 taban) |

Bütün parçalar baskı yönünde hazır, destek gerekmez (yatay delikler küçük). Dillerin kaydığı yüzler dikey basıldığı için katman çizgisi kayma yönüne diktir; gerekirse ince zımpara.

## ABS ile baskı (Bambu Lab A1)

`tablalar/` içindeki dört dosya **dilimlenmiş Bambu Studio projesidir**: aç, filamenti seç, yazdır. Ayarlar içinde gömülü (makine A1 0.4, işlem `DepoGoz ABS direk @BBL A1`, filament `DepoGoz ABS @BBL A1`, dokulu PEI tabla).

| Dosya | İçinde | Süre (tahmin) | ABS |
|---|---|---|---|
| `tabla_hepsi.3mf` | **Bağlantı plakaları hariç her şey tek tablada** (20 parça) | ~10 sa 55 dk | 255 g |
| `tabla1_deneme.3mf` | 2 dil seti (6 dil) + 2 başlık seti (6 başlık), hızlı ayar (2 duvar, %15) | ~1 sa 36 dk | 27 g |
| `tabla2_yakalar_ayaklar.3mf` | 2 yaka40, yaka20, ayak20, ayak_orta, kapak, 4 durdurucu | ~5 sa 50 dk | 132 g |
| `tabla3_taban_tambur.3mf` | taban, tambur, 6 makara | ~4 sa 25 dk | 110 g |
| `tabla4_baglanti.3mf` | 2 bağlantı plakası | ~1 sa 10 dk | 33 g |

Her şeyi birden basmak için `tabla_hepsi` + `tabla4_baglanti` yeter (iki 160 mm'lik bağlantı plakası tek tablaya sığmıyor; 5 mm alüminyum lamadan da kesilebilir). Ayrı tablalar (1–4) aynı parçaların bölünmüş hâli: önce denemeyi basıp kanal ölçüsünü düzeltmek isteyen için.

Ayarlar (Bambu'nun `0.20mm Standard @BBL A1` ve `Generic ABS @BBL A1` ön ayarları temel): nozul 260 °C, tabla 100 °C (dokulu PEI), ilk 3 katman fan kapalı, fan en çok %15; 0,2 mm katman, 3 duvar, üst 4 / alt 3 katman, %25 dolgu, dış duvar 120 mm/s; 5 mm kenar (brim); delikler 0,15 mm büyütülmüş (ABS çeker; rulman ve cıvata yuvaları için). Hava kalkanı süreyi uzattığı için kapalı; yerine karton kutu.

**A1 kapalı kasalı değil; Bambu ABS'yi A1 için önermiyor.** Çarpılma (köşelerin kalkması) ve katman ayrılması riski var, en çok büyük düz parçalarda (`taban`, `baglanti40`). Bunun için:
- Yazıcının üstüne bir karton kutu kapat ya da odayı kapalı ve sıcak tut; cereyan olmasın.
- Tablayı yıka (bulaşık deterjanı), parmakla dokunma. Kalkma olursa yapıştırıcı çubuk sür.
- ABS buharı (stiren) kokar ve sağlıksızdır: odayı havalandır, yazıcının başında oturma.
- Baskı bitince parçayı tabla soğumadan sökme.
- Önce `tabla1_deneme` bas: hem kanal oturuşunu hem ABS'nin yazıcıda tutup tutmadığını görürsün. Büyük parçalar çarpılırsa `taban` ve `baglanti40` için PETG daha güvenli.

Ön ayarlar Bambu Studio'nun kullanıcı klasörüne de eklendi (uygulama yeniden açılınca listede görünür). Profil ölçüsü değişince: `./build.sh` (STL) ve `python3 bambu/tablalar.py` (tablalar).

## Hırdavat

| Malzeme | Adet |
|---|---|
| 20x20 sigma profil (diğer ikisiyle aynı boyda) | 1 (elde 2 var, 3 gerekir) |
| Dyneema 1,2 mm | ≥ 20 m (A ve B ipleri ikişer, her biri ~2 profil boyu) |
| 623ZZ rulman | 6 |
| 608ZZ rulman + M8 cıvata (tamburun sol mili) | 1 |
| M8 kılavuz (40'ların orta deliği), M5 kılavuz (20'lerin orta deliği) | 1'er |
| M8 cıvata (yaka40), M5 cıvata (ayak/yaka/kapak) | 2 / 6 |
| T somun: 8'lik kanal M6 (bağlantı, taban, yaka40), M5 (durdurucu40); 6'lık kanal M4 (durdurucu20) | ~16 / 2 / 2 |
| M3 cıvata + somun (makara milleri) | 6 |
| 40'lık köşebent + T somun (40'ları aracın profillerine) | 8 |
| Motor 5840-31ZY (12 V, 40 dev/dk, enkoderli) + BTS7960 | 1 |
| Limit anahtarı (alt / üst) | 2 |

## Kurma sırası

1. **Deneme dilleri:** kanal ölçüsünü ve boyun boşluğunu ayarla.
2. **İki 40'lık + taban + bağlantı plakaları:** araca köşebentlerle bağla, aralarının 80 mm ve paralel olduğunu kontrol et.
3. **20 çifti, ayak ve yaka ile:** iplersiz elle kaydır. Takılma, sallanma?
4. **Ortadaki 20'lik:** elle; çift tepedeyken ortadaki rahat kayıyor mu?
5. **Durdurucular:** tam açıklıkta (bindirme ~30 cm) yerlerine vidala; kama oturuyor mu?
6. **İpler ve motor:** önce A (20 çifti x), sonra B (ortadaki 2x). B'nin boyu sabittir; gerginliği tabandaki vidadan ayarlanır.
7. **Limit anahtarları ve yazılım** (DepoGöz tarafı ayrıca yazılacak).

## Bilinen eksikler / doğrulanmadı

- Hiçbir parça basılmadı, gerçek profille denenmedi; ölçüler standart değer.
- **Motorun bağlantı delikleri** bilinmiyor: tabanın sağ duvarında yalnız mil deliği (Ø16) var. Motor gelince eklenecek. Tamburun mil yuvası 8 mm D kesit varsayıldı.
- Kamera tutucuları, limit anahtarı yuvaları, kablo yolu çizilmedi.
- Araca bağlantı köşebentle düşünüldü; aracın üstündeki profillerin ölçüsü ve yönü öğrenilince taban buna göre değişebilir. Yanlardan çapraz destek gerekebilir.
- Yük hesabı kabaca: 20 çifti + ortadaki + parçalar ~4 kg; motor ipine ~40–60 N, Ø20 tamburda ~0,6 N·m. 40 dev/dk'da 20 çifti ~4 cm/s, tepe ~8 cm/s; tam açılma ~30 sn.
- 4,3 m'de tepe sallanması ve açıkken sürüş güvenliği ölçülmedi.
