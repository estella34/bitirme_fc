# Sigma profilli teleskopik direk (3 kademe, ortası çift)

Kare boru yerine eldeki sigma (T kanallı) profillerle yapılan direk. Profiller iç içe değil **yan yana** kayar; aracın ortasında ve simetrik (forklift direği gibi). Her kademenin kendi kamerası var.

**Montaj sırası (resimli, 11 adım):** [montaj_rehberi/index.html](montaj_rehberi/index.html) (yayımlanmış hâli: https://claude.ai/artifact/VFkbHSiFjKYMNexLdBNJdx). Resimler `montaj_rehberi/adimlar.scad` ile üretilir (`-D adim=2…10`).

**Hangi baskı parçası nereye:** [montaj_rehberi/parcalar.html](montaj_rehberi/parcalar.html) (yayımlanmış hâli: https://claude.ai/artifact/LDwz1nRuHNMdxHfrzx5vDj): 6 makara ve 6 takozun yeri, her parça için yer resmi (`parcalar.scad`, `yakin.scad`).

**3B görüntüleyici:** [goruntuleyici/index.html](goruntuleyici/index.html) (yayımlanmış hâli: https://claude.ai/artifact/DEKniUvUidhYVMycQh3LRb). Araç üstünde direk, açıp kapatma, parçaya tıklayınca açıklama. Gezinme: tekerlek imlecin altına yaklaşır, çift tık oraya odaklanır, W A S D E Q kaydırır; **F** uçuş kipi (sol sürükle bak, W baktığın yöne), **R** başa döner. Yerelde `python3 -m http.server -d goruntuleyici`; tasarım değişince `goruntuleyici/disa_aktar.sh`.

> **29 Kasım (4):** kamera kutusu yeniden: **kolun tam ortasında**, altındaki semer kolun iki yan kanalına girer ve iki yandan ikişer M4 + çekiç somunla sıkılır, kol boyunca kaydırılır. Kutu 31 mm dar (Pi yan duvarda dik), üstü kapaklı, üç kutu aynı; 52 g / 2 sa 33 dk (önce ~83 g / ~3 sa). Plastiğe vida giren her yer **ısıyla gömülen M3 burç**. Baskılar **sıra numaralı, her dosya tek tabla** (`tablalar/1_…` → `6_…`).
>
> **29 Kasım (3):** baskı yönü düzeltmeleri: `yaka20` iki yüzlüydü (makara kulakları yukarı, diller aşağı) ve tablaya yalnız kulak uçlarıyla oturuyordu (destek kapalı → basılamazdı); kulaklar ayrı parça oldu (`kablo_kulagi`, iki havşa M3). Kablo makarası iki eş yarım (`kablo_makara_yarim` ×2; oluğun üst kenarı sarkıyordu). Takozlar V oluk yukarı basılıyor. Tablalar 35'e göre ayrıldı (aşağıdaki tablo). **Eski `tabla_hepsi` / `tabla_35siz` dosyalarını açtıysan kapatıp yeniden aç.**
>
> **29 Kasım (2):** direğin denetimi çizildi: alt takoz (en alt nokta), alt limit anahtarı, iki gevşek ip anahtarı, tamburda 8 mıknatıslı tur sayacı (Hall sensörü tabanda), B ipi gergisi. Bağlantı şeması aşağıda. **Yarın basılabilir: `tabla_35siz` (tambur değişti, yeniden dilimlendi) ve `tabla_kamera`.**
>
> **30 Kasım:** 35'lik kumpasla ölçüldü (dış 35; ağız 10; dudak 2,5; iç genişlik 20; derinlik 11; orta delik 8). Ağzın iki kenarında dudağın altına 2–2,5 mm sarkan, 4 mm genişliğinde çıkıntı var: eski dil başı (2,6 mm derinde) bu çıkıntıya çarpıyordu, deneme dillerinin girmemesinin sebebi buydu. Dil başı artık çıkıntıların altında (5,3 mm), 13 × 2,5 mm; pim 7,8. Bilgisayarda kesit kesişimiyle denendi (eski dil çarpıyor, yeni dil kavisli dibin en kötü hâlinde de değmiyor); **basılıp denenmedi.** Önce `ek_deneme_dilleri` (deneme40, baslik_deneme40), sonra 2 ve 3.

> **29 Kasım:** kamera kolları demirden 20x20 sigmaya geçti (kutu kolun ucuna arkadaki yuvayla geçer), kablolar Ethernet + güç olarak çözüldü (kamera 2 için kablo zinciri), kablo yolları iki kabloya göre genişletildi, 35'liği beklemeyen parçalar için `tabla_35siz`. Ayrıntı aşağıda; hiçbiri basılmadı.
>
> **Durum (26 Kasım gece):** Hiçbir parça basılmadı (yalnız deneme tablası). 20'lik denemesi başarılı: kayan dil `NECK_CL = 0.2`, başlıklar 4,8 mm pim + yan kanala havşa başlı M4 (çekiç başlı somun). **"40'lık" denen profiller 35×35 çıktı ve 35'liğin kanal ölçüsü bilinmiyor** (40'lık deneme dilleri girmedi). 35'liğin kanalına giren parçalar (`ayak20`'nin dilleri, `durdurucu40`) ve 35'liğe giden vidalar ölçü gelene kadar basılmamalı.

![kapalı](onizleme/montaj_e0.png) ![açık](onizleme/montaj_e1310.png)

```
Üstten, önden arkaya:  35 | 20 | 20 | (boş) | 20 | 20 | 35      aralar 5 mm, toplam 200 mm
                      sabit 20 çifti  orta çift  20 çifti sabit
```

## Nasıl çalışır

- **İki 35'lik** aracın üst çerçevesindeki iki çubuğa oturur (altta kart var, aşağı inmez). İç yüzleri arası 130 mm.
- **20 çifti** 35'liklerin iç yüzlerinde birlikte kayar. **Orta çift** (iki 20'lik) 20 çiftinin iç yüzlerinde kayar. Orta çiftin arasındaki 30 mm boşluk ileride eklenecek **4. kademe** için.
- **Kaldırma:** motor ipi (A) 35'liğin tepesindeki makaradan 20 çiftinin dibine iner, 20 çifti `x` çıkar. B ipinin ucu tabana bağlı; 20 çiftinin tepesindeki makaradan orta çiftin dibine iner, orta çift `2x` çıkar. İpler önde ve arkada birer takım.
- **Kayma:** her geçişte baskı parçanın T biçimli dili karşı profilin kanalına girer; 5 mm'lik aradaki blok karşı yüze dayanır.
- **Durma:** tam açıklıkta ayaklar kanala vidalı **durdurucu takozlara** kama ile oturur; kapalıyken 20 çiftinin ayağı 35'liklerin kanalındaki **alt takozlara**, orta çiftin ayağı 20 çiftinin ayağına oturur. Takozlar kanalda kaydırılarak ayarlanır; profil boyları birkaç mm farklı olsa da çalışır. İpler kesilse de üç kademe üst üste oturur.
- **Havada tutma ve iniş:** motor sonsuz vidalı: yük tamburu geri çeviremez (kendini kilitler), motor durunca direk olduğu yerde kalır. İnerken motor ters döner, ip ancak motor saldıkça uzar; iniş hızı motorun hızıdır, ağırlık ipi gergin tutar. **Kendini kilitlemeyi masada dene:** tambura ~6 kg as, gücü kes, birkaç dakika kayıyor mu bak.
- **Sabitleme:** başlıklar profilin orta deliğine pimle oturur, **sol** kanala havşa başlı M4 + çekiç başlı somunla vidalanır. Profillere diş açmak gerekmez.
- **Sağ taraf (raf) boş.** Her kademenin kamerası bir **kamera kolunun** ucunda: kol 20x20 sigma (20'liklerde 200 mm, 35'likte 192,5 mm; mercekler aynı düzlemde), kendi profilinin **sağ** kanalına **iki metal 90° köşe bağlantısıyla** (biri kolun üstünde, biri altında; çekiç somunlu) bağlı. Gevşetip kanalda kaydırınca kameranın yüksekliği değişir. İki köşe üçgen gibi çalışır, kol menteşe gibi oynamaz; 20 cm'lik 20x20 alüminyum 300 g'lık kutuyla ~0,02 mm eğilir, sallanmanın asıl kaynağı direğin kendisidir.
- **Kutu kolun üstüne semerle oturur:** kutunun altındaki semerin iki yan duvarı kolun iki yan yüzünü sarar; duvarlardaki diller kolun yan kanallarının ağzına girer (hizalar), iki yandan ikişer havşa M4 kanaldaki çekiç somuna sıkılır. Kutu kolun **tam ortasında**, kol boyunca istenen yere kaydırılır (önü kolun ucunda olunca mercekler aynı düzlemde). Kutu 31 mm dar: Pi 4 sol yan duvarın iç yüzünde dik (dört M2,5 × 5 mm dişi-dişi ara parça, vidalar dışarıdan), portları aşağıda; regülatör Pi'nin üstünde aynı duvarda, Pi'yi GPIO'nun 5 V bacaklarından besler (USB-C fişine yer yok); kamera ön duvarda. Üstü açık gövde ağzı tablada ters basılır, üstteki kapakta fan yeri; kapak dört havşa M3 ile gövdedeki ısıyla gömülen burçlara. Kablolar arka duvarın altındaki yarıktan çıkıp kolun alt kanalından gider. Üç kutu aynı; kameralar önden arkaya ayrı şeritlerde olduğundan (kamera 1 önde, 3 ortada, 2 arkada) dar kutular kayarken birbirine değmez.
- Bu yüzden kademeleri bağlayan köprüler, ipler, makaralar, motor ve 3. kameranın kablosu **solda**. 35'likler sağdan yalnız en altta bağlı (kameralar oraya inmez), tepeden soldan bir çubukla bağlı.
- **Kablolar:** her kamerada Ethernet + güç yan yana tek demet (30 cm'de bir ince kelepçe). Kutuya alttaki yuvadan girer, kolun alt kanalından `kablo_klips`lerle profile gelir.
  - **Kamera 1** (35'likte, sabit): boyu değişmez, 35'liğin kanalından tabana iner (35 klipsi ölçü gelince; o zamana kadar kelepçe).
  - **Kamera 3** (en üstte): tabandan 20 çiftinin tepesindeki büyük makaraya çıkar, orta çiftin dibine iner, orada yarım daire çizip orta çift boyunca yukarı gider. B ipiyle aynı yolu izlediği için **boyu hiç değişmez**: kapalıyken sarkmaz, açılınca kendiliğinden uzar. Makara oluğu 27 mm yarıçaplı, dibi 13 mm (iki kablo yan yana); dönüş oluğu, yakalardaki geçişler ve taban kelepçesi de iki kabloya göre genişletildi.
  - **Kamera 2** (20 çiftinde): boyu 1,31 m değişir → **kablo zinciri** (enerji zinciri, ~15×20 mm iç, bükülme yarıçapı 28 mm, **~1,5 m**; satın alınır). Sağda, arkada, U biçiminde: hareketli ucu kamera 2'nin kolunun altında (`zincir_hareketli`), sabit ucu arkadaki 35'liğin sağ yüzünde, 1,60 m'de (`zincir_sabit`). Döngü direğin yarı hızıyla kalkar (kapalıyken ~0,88 m'de, açıkken ~1,54 m'de). Kablo zincirden çıkınca 35'lik boyunca tabana iner. Bütün yol 200 mm adımla tarandı, zincir hiçbir şeye değmiyor.

Profil boyu 1650 mm iken, çubukların üstünden: kapalı tepe ~1,72 m, açık ~4,34 m; 20 çiftinin yolu 1310 mm. Profil boyu değişirse yalnız yükseklik değişir.

## Denetim: nerede duracağını nasıl bilir

| Ne | Nasıl | Parça |
|---|---|---|
| Yükseklik | Tamburun sol ucunda 8 mıknatıs (6×3 mm, aynı kutup dışarı), tabanın sol duvarında Hall sensörü (A3144). Bir atım: 20 çifti ~8,3 mm, orta çift ~16,7 mm. Açılışta direk yavaşça iner, alt limitte sıfırlanır; sonra atımlar sayılır. | `tambur`, `taban` |
| En alt | Alt takozlar (mekanik) + alt limit anahtarı: 20 çiftinin ayağının sol köprüsü oturmadan 1,5 mm önce makaraya basar. Makara oturunca 1,5 mm basılı kalır; daha fazla basılmasın (oluklarla ayarlanır). | `durdurucu_alt` ×2, `taban` cebi |
| En üst | Yazılımda sınır (sayaçla, takozdan ~20 mm önce) + motor akımı (BTS7960'ın akım çıkışı; zorlanınca keser) + en sonda takozlar. Üstte ayrı anahtar yok: oraya kablo götürecek boş yol yok. | `durdurucu40`, `durdurucu20` |
| İp gevşedi | İki A ipinin dik kolunun yanında birer anahtar; makarası gergin ipe dayanır, ip gevşeyince anahtar bırakılır → motor durur. Kademe inerken takılırsa ya da dibe oturduğunda motor ip salmaya devam ederse yakalar. Oluklarla makara ipe ±4 mm ayarlanır. | `gevsek_ip_tutucu` + `_on` |
| Orta çiftin yeri | B ipleri tabanın içindeki **gergi kızağına** bağlı; üstten M4 gevşetilince kızak iner (ip gerilir), sıkılınca çıkar. Kapalıyken orta çift 20 çiftinin ayağına tam otursun. | `gergi_kizagi` ×2 |
| Acil durum | Acil durdurma motorun gücünü de kesmeli (yazılımdan bağımsız). Jetson'dan 0,5 sn komut gelmezse kart motoru durdurur. | — |

Makaralar iki yandan 0,5 mm'lik duvarlar arasında: gevşek ip yana kaçamaz, V oluk gerilince ipi yerine döndürür; ayrı ip koruyucu gerekmez.

### Bağlantı şeması (Pico ile; kart yazılımı henüz yazılmadı)

| Pico | Nereye |
|---|---|
| GP2 / GP3 | BTS7960 RPWM / LPWM (yukarı / aşağı) |
| GP4 | BTS7960 R_EN + L_EN (birlikte) |
| GP26 (ADC0) | BTS7960 R_IS + L_IS, 10k/10k bölücüyle (akım) |
| GP6 | Alt limit anahtarı (NO → GND, iç çekme) |
| GP7 | İki gevşek ip anahtarı seri (NO, ikisi de basılıyken kapalı → GND) |
| GP8 | Hall A3144 çıkışı (10k ile 3,3 V'a çekili) |
| 3V3 / GND | Hall sensörü; BTS7960'ın 5 V'u Pico'nun VBUS'undan |
| USB | Jetson |

Motor gücü (12/24 V) BTS7960'ın B+/B− girişine, acil durdurmanın kestiği hattan.

## Ölçüler

`direk_sigma.scad`'ın başında. 20'lik ölçüleri denendi; 35'liğinkiler (`P40`) 30 Kasım'da ölçüldü, baskıyla denenmedi:

| Değer | 20'lik | 35'lik | Not |
|---|---|---|---|
| Kenar | 20 | 35 | ölçüldü |
| Kanal ağzı | 6,2 | 10 | |
| Dudak kalınlığı | 1,8 | 2,5 | |
| Ağız kenarındaki çıkıntı | yok | 2–2,5 aşağı, 4 genişlik | dil başı bunun altında (5,3 mm derinde) |
| Kanal içi genişlik | 11,0 | 20 | alt yanı kavisli; nerede başladığı ölçülemedi |
| Kanal derinliği | 6,1 | 11 (ortada) | |
| Orta delik | 4,9 (4,8 pim oturdu) | 8 (pim 7,8; delikte çentik var) | |
| `L` profil boyu | 1650 | 1650 | metre |

Değiştirip `./build.sh` çalıştırın: STL'ler, önizlemeler ve Bambu tablaları yeniden üretilir. (OpenSCAD: `brew install --cask openscad@snapshot`)

## Basılacaklar

| Dosya | Adet | Ne |
|---|---|---|
| `deneme20`, `deneme40`, `baslik_deneme20`, `baslik_deneme40` | 1'er | Deneme tablası (20'lik denendi; 35'lik yeni ölçüyle çizildi, denenmedi) |
| `yaka40_on`, `yaka40_arka` | 1'er | 35'liklerin tepesi: 20'liğin kanalına dil, A makarası, sol uzantı (üst bağ ve kablo deliği) |
| `ust_bag` | 1 | 35'likleri tepeden soldan bağlar (baskı ya da alüminyum lama) |
| ~~`baglanti40`~~ | — | 35'likleri en altta sağdan bağlar: **demirden yapılıyor, basılmıyor** (araç tablasından 70–110 mm yukarıda; kameralar ve zincir oraya inmez) |
| `ayak20` | 1 | 20 çiftinin dibi: 35'liğe dil (yeni ölçü, önce deneme dili), A ip bağlantısı, sol köprü |
| `yaka20` | 1 | 20 çiftinin tepesi: orta çifte dil, B makaraları, kablo makarasının kulakları |
| `ayak_orta` | 1 | Orta çiftin dibi: 20 çiftine dil, B ip bağlantısı, kablonun döndüğü oluk |
| `yaka_orta` | 1 | Orta çiftin tepesi: iki 20'liği bağlar, kablo kelepçesi |
| `durdurucu40` | 2 | 35'liğin iç kanalına (yeni ölçü, önce deneme dili) |
| `durdurucu20` | 2 | 20 çiftinin iç kanalına, havşa M4 + çekiç somun |
| `taban` | 1 | 35'liklerin sol yüzüne: A yönlendirme makaraları, B ip uçları, kablo kelepçesi, tambur ve motor yatağı |
| `tambur` | 1 | Çift oluk (168 mm), D kesitli 8 mm mil yuvası; sol ucunda 8 mıknatıs yuvası (tur sayacı) |
| `makara` | 6 | 623ZZ preslenir (2 yaka40, 2 yaka20, 2 taban) |
| `kablo_makara_yarim` | 2 | Ø66 makaranın iki eş yarısı: her birine bir 625ZZ; sırt sırta M5 milde, üç M3 ile sıkılır |
| `kablo_kulagi` | 1 | Kablo makarasının iki kulağı; 20 çiftinin yakasına iki havşa M3 (somunlar yakanın altında) |
| `kutu_govde` | 3 | Kamera kutusu + altındaki semer (kolun iki yan kanalına, 4 × havşa M4 + çekiç somun); 4 köşede M3 burç yeri |
| `kutu_kapak` | 3 | Üst kapak: 30 mm fan yeri, 4 × havşa M3 |
| `kablo_klips` | ~12 | Kablo demetini 20'liğin kanalına tutar; başı kanala boyuna sokulup çeyrek tur çevrilir |
| `zincir_hareketli` | 1 | Kablo zincirinin kamera 2 kolunun altındaki ucu (2 × havşa M4 + çekiç somun; zincir 2 × M3) |
| `zincir_sabit` | 1 | Kablo zincirinin arkadaki 35'likteki ucu (2 × M6, **35 ölçüsü bekleniyor**) |
| `durdurucu_alt` | 2 | Alt takoz: 35'liğin iç kanalında, 20 çiftinin ayağı kapalıyken oturur (**35 ölçüsü bekleniyor**) |
| `gergi_kizagi` | 2 | B ipinin tabandaki ucu, M4 ile ayarlanır |
| `gevsek_ip_tutucu`, `gevsek_ip_tutucu_on` | 1'er | Gevşek ip anahtarlarını tabanın üstüne tutar (arka ve ön, birbirinin aynası) |

Kızaklar ve demir kollar kalktı.

## ABS ile baskı (Bambu Lab A1)

`tablalar/` içindekiler dilimlenmiş Bambu Studio projeleri: aç, filamenti seç, yazdır. Ayarlar gömülü (A1 0.4, `DepoGoz ABS direk @BBL A1`, `DepoGoz ABS @BBL A1`, dokulu PEI); `python3 bambu/tablalar.py` yeniden üretir.

**Sırayla bas.** Her dosya tek tabla, dilimlenmiş. SD karta `sd_kart/` içindeki `.gcode.3mf` dosyalarını at, A1'in ekranından seç (aynı dosyalar `tablalar/` içinde `.3mf` olarak Bambu Studio'da açılır).

| Sıra | Dosya (`sd_kart/`) | İçinde | Malzeme | Süre | Ağırlık |
|---|---|---|---|---|---|
| 1 | `1_direk_yakalar_makaralar.gcode.3mf` | 35'liğe bağlı olmayanlar: yaka20 + kablo kulağı, ayak_orta, yaka_orta, 2 durdurucu20, tambur, 6 makara, 2 kablo makarası yarısı, zincirin hareketli ucu, 12 klips | ABS 260/100 °C | ~9 sa 40 dk | 203 g |
| 2 | `2_direk_taban_ve_35_yakalari.gcode.3mf` | Taban, iki yaka40, üst bağ, zincirin sabit ucu, 2 gergi kızağı, 2 gevşek ip tutucusu (alt sağ bağ demirden) | ABS | ~7 sa 23 dk | 191 g |
| 3 | `3_direk_35_kanal_parcalari.gcode.3mf` | ayak20, 2 üst takoz, 2 alt takoz: 35'in kanalı 30 Kasım ölçüsüyle; önce deneme dilini dene | ABS | ~2 sa 3 dk | 35 g |
| 4 | `4_kamera_kutulari_PLA.gcode.3mf` | 3 kamera kutusu + 3 kapak (3 duvar, %10 gyroid, 5 mm kenar) | **PLA 220/65 °C** | ~6 sa 48 dk | 192 g |
| ek | `ek_deneme_dilleri.gcode.3mf` | Dil ve başlık denemeleri (gerekirse) | ABS | ~1 sa 39 dk | 25 g |

Toplam ~26 saat: ~430 g ABS + ~190 g PLA. Başlangıç kodu A1'in kendi kodu (yatak ölçme, nozul temizleme); `bambu/tablalar.py` makinenin "template" dosyalarını da okur (okumayınca genel şablon kalıyor ve nozul 205 °C'de kalıyordu).

Ayarlar: nozul 260 °C, tabla 100 °C, ilk 3 katman fan kapalı, fan en çok %15; 0,2 mm, 3 duvar, %25 dolgu, dış duvar 120 mm/s; 5 mm kenar; delikler +0,15 mm.

**A1 kapalı kasalı değil; Bambu ABS'yi A1 için önermiyor.** Üstüne karton kutu kapat, cereyanı kes, tablayı yıka, odayı havalandır (stiren), parçayı tabla soğumadan sökme. Uzun düz parçalar (`taban`, `ust_bag`, `baglanti40`) çarpılırsa PETG daha güvenli.

## Vida yerleri

Plastiğe doğrudan vida açtırılmıyor (ABS'de diş birkaç sökmede bozulur):
- **Isıyla gömülen M3 burç** (pirinç): havya ~220 °C, burcu deliğe koy, havyayla bastırarak göm. Kutu kapakları ve gevşek ip tutucuları için. Delik 4,0 mm.
- **Somun yuvası**: kablo kulağı, makara yarımları, B gergisi, Pi ara parçaları; somun yuvaya oturur, vida dışarıdan.
- **Sigma kanalına çekiç somun**: yakalar, ayaklar, takozlar, kollar, kutu semeri, zincir uçları; bütün yük profile biner, plastiğe değil.

## Hırdavat

| Malzeme | Adet |
|---|---|
| 20x20 sigma profil (35'liklerle aynı boyda) | 4 (orta çift + 20 çifti) |
| Dyneema 1,2 mm | ≥ 20 m |
| 623ZZ rulman / 625ZZ rulman | 6 / 2 |
| 608ZZ + M8 cıvata (tamburun sol mili) | 1 |
| Havşa başlı M4 + çekiç başlı T somun (6'lık kanal) | ~16 |
| 35'lik için vida ve somun (M6? kanal ölçülünce) | ~8 |
| M3 cıvata + somun (makara milleri, üst bağ) | ~10 |
| M5 cıvata (kablo makarası mili) | 1 |
| M2,5 (Pi), M2 (kamera), M3 (kutu kapağı) vidalar | kutu başına 4 + 4 + 4 |
| Motor 5840-31ZY + BTS7960 | 1 |
| KW11-3Z makaralı limit anahtarı (1 alt limit + 2 gevşek ip) + M2,5 × 14 vida ve somun | 3 |
| Neodim mıknatıs 6 × 3 mm (tamburun ucu) | 8 |
| Hall sensörü A3144 (TO-92) + 10k direnç | 1 |
| Raspberry Pi Pico (direk kartı; enkoder için alınan boştaki Pico olabilir) | 1 |
| M4 × 20 (B gergisi) + M4 somun | 2 |
| M3 × 10 (gevşek ip tutucuları, plastiğe) | 4 |
| M3 × 12 havşa + somun (kablo kulağı) / M3 × 20 + somun (makara yarımları) | 2 / 3 |
| Yassı Ethernet + güç kablosu (tepedeki kamera), kelepçeler | ~6 m |
| 20x20 sigma, kamera kolu: 2 × 240 mm + 1 × 232,5 mm | 3 |
| Metal 90° köşe bağlantısı: 20'lik (kamera 2, 3) / 35'liğe uyan (kamera 1, ölçü gelince) | 4 / 2 |
| Kablo zinciri (enerji zinciri), iç ~15×20 mm, bükülme yarıçapı ~28 mm | ~1,5 m |
| Havşa M4 × 10 + çekiç somun (kutu semeri 4 / kamera, zincir ucu 2) | 14 |
| Isıyla gömülen M3 burç (ör. M3 × 5,7, dış 4,6; delik 4,0): kutu kapakları 12, taban 4 | 16 |
| Havşa M3 × 8 (kutu kapakları) | 12 |
| M2 × 10 + somun (kameralar) | 6 |
| 30 mm 5 V fan (isteğe bağlı) | 3 |
| M2,5 × 5 mm dişi-dişi ara parça + 24 × M2,5 × 6 vida (Pi'yi yan duvara) | 12 |

## Bilinen eksikler / doğrulanmadı

- Hiçbir parça (deneme dışında) basılmadı ve denenmedi.
- 35'liğin kanalı ve orta deliği bilinmiyor.
- Motorun bağlantı delikleri bilinmiyor (tabanın sağ duvarında yalnız mil deliği).
- Kamera 1'in köşe bağlantısı ve 35'lik klipsi 35'liğin kanal ölçüsünü bekliyor.
- Anahtar yuvaları KW11-3Z'nin katalog ölçüsüne göre; başka anahtar gelirse yuvalar düzeltilir. Alt limitin vidalarına tabanın solundan (tambur ile taban arasındaki ~35 mm'lik boşluktan) kısa bir alyan anahtarıyla ulaşılır.
- Gevşek ip anahtarının yayının gevşek ipi itebileceği hesapla gösterildi (gergin ip makarayı ~0,4 mm geri iter); robotta denenmedi.
- Direk kartının yazılımı (Pico) ve sunucu tarafı (direk ayarı, tam turda direk durakları) henüz yazılmadı; motorun etiketi (devir, oran, enkoderli mi) bekleniyor.
- Kablo zincirinin uç parçalarının delik aralığı bilinmiyor; tutucularda 10–20 mm'ye uyan oluklar var.
- `kablo_klips`'in kanala oturması denenmedi (20'lik ölçüleriyle çizildi; çok sıkıysa baş 0,2 mm inceltilir).
- Kamera kutusu Pi 4 ve Arducam IMX519 katalog ölçülerine göre (Pi delikleri 58 × 49, kamera kartı 25 × 24); gerçek kartlarla denenmedi. Regülatör kapaktaki yarıklardan kelepçeyle tutturuluyor.
- Çakışma kontrolü: bütün yol 20 mm adımla, kameralar dahil tarandı; çakışma yok (29 Kasım: kollar, kutular ve zincir 200 mm adımla yeniden tarandı; yalnız tam açıktaki kama oturması ve kapalıdaki yüzey teması var, eskisi gibi). İpler ve kablo yalnız makara ve bağlantı uçlarında parçalara değiyor.
- Yük: 20 çifti + orta çift + kameralar ~7–8 kg; motor ipine ~70–100 N, Ø20 tamburda ~1 N·m. 5840'ın sınırına yakın olabilir; motor gelince denenmeli.
- Açıkken sallanma ve sürüş güvenliği ölçülmedi.
