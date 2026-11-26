# Sigma profilli teleskopik direk (3 kademe, ortası çift)

Kare boru yerine eldeki sigma (T kanallı) profillerle yapılan direk. Profiller iç içe değil **yan yana** kayar; aracın ortasında ve simetrik (forklift direği gibi). Her kademenin kendi kamerası var.

**3B görüntüleyici:** [goruntuleyici/index.html](goruntuleyici/index.html) (yayımlanmış hâli: https://claude.ai/artifact/DEKniUvUidhYVMycQh3LRb). Araç üstünde direk, açıp kapatma, parçaya tıklayınca açıklama. Yerelde `python3 -m http.server -d goruntuleyici`; tasarım değişince `goruntuleyici/disa_aktar.sh`.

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
- **Durma:** tam açıklıkta ayaklar kanala vidalı **durdurucu takozlara** kama ile oturur. Takoz kanalda kaydırılarak ayarlanır; profil boyları birkaç mm farklı olsa da çalışır. Aradaki yüksekliklerde direği sonsuz vidalı motor tutar.
- **Sabitleme:** başlıklar profilin orta deliğine pimle oturur, **sol** kanala havşa başlı M4 + çekiç başlı somunla vidalanır. Profillere diş açmak gerekmez.
- **Sağ taraf (raf) boş.** Her kademenin kamerası kendi profilinin **sağ** kanalında **kızakla** kayar ve istenen yükseklikte sıkılır: kamera 1 35'liğin tepesinden ortasına, kamera 2 ve 3 kendi kademelerinin üst yarısında. Kameralar önden arkaya ayrı şeritlerde (kamera 1 önde, 3 ortada, 2 arkada); kademeler kayarken birbirine çarpmaz. Bu yüzden kademeleri bağlayan köprüler, ipler, makaralar, motor ve kablo **solda**. 35'likler sağdan yalnız en altta bağlı (kameralar oraya inmez), tepeden soldan bir çubukla bağlı.
- **Kablo (tepedeki kamera):** tabandan 20 çiftinin tepesindeki büyük makaraya çıkar, orta çiftin dibine iner, orada yarım daire çizip orta çift boyunca yukarı gider. B ipiyle aynı yolu izlediği için **boyu hiç değişmez**: kapalıyken sarkmaz, açılınca kendiliğinden uzar. Makara oluğu 27 mm yarıçaplı (Ethernet'in bükülme sınırı); yassı Ethernet kablosu daha rahat döner.
- Kamera 1'in kablosu 35'liğe kelepçelenir. **Kamera 2'nin kablosunun boyu açılınca değişir**: yaylı geri sarma makarası gerekir (çizilmedi).

Profil boyu 1650 mm iken, çubukların üstünden: kapalı tepe ~1,72 m, açık ~4,34 m; 20 çiftinin yolu 1310 mm. Profil boyu değişirse yalnız yükseklik değişir.

## Ölçüler

`direk_sigma.scad`'ın başında. 20'lik ölçüleri denendi; 35'liğinkiler (`P40`) tahmin:

| Değer | 20'lik | 35'lik | Not |
|---|---|---|---|
| Kenar | 20 | 35 | ölçüldü |
| Kanal ağzı | 6,2 | 8,2? | 35'lik ölçülmedi |
| Dudak kalınlığı | 1,8 | 2,2? | |
| Kanal içi genişlik | 11,0 | 14,0? | |
| Kanal derinliği | 6,1 | 11,0? | |
| Orta delik | 4,9 (4,8 pim oturdu) | 6,8? | |
| `L` profil boyu | 1650 | 1650 | metre |

Değiştirip `./build.sh` çalıştırın: STL'ler, önizlemeler ve Bambu tablaları yeniden üretilir. (OpenSCAD: `brew install --cask openscad@snapshot`)

## Basılacaklar

| Dosya | Adet | Ne |
|---|---|---|
| `deneme20`, `deneme40`, `baslik_deneme20`, `baslik_deneme40` | 1'er | Deneme tablası (20'lik denendi; 35'lik için yenisi çizilecek) |
| `yaka40_on`, `yaka40_arka` | 1'er | 35'liklerin tepesi: 20'liğin kanalına dil, A makarası, sol uzantı (üst bağ ve kablo deliği) |
| `ust_bag` | 1 | 35'likleri tepeden soldan bağlar (baskı ya da alüminyum lama) |
| `baglanti40` | 1 | 35'likleri en altta sağdan bağlar |
| `ayak20` | 1 | 20 çiftinin dibi: 35'liğe dil (**35 ölçüsü bekleniyor**), A ip bağlantısı, sol köprü |
| `yaka20` | 1 | 20 çiftinin tepesi: orta çifte dil, B makaraları, kablo makarasının kulakları |
| `ayak_orta` | 1 | Orta çiftin dibi: 20 çiftine dil, B ip bağlantısı, kablonun döndüğü oluk |
| `yaka_orta` | 1 | Orta çiftin tepesi: iki 20'liği bağlar, kablo kelepçesi |
| `durdurucu40` | 2 | 35'liğin iç kanalına (**35 ölçüsü bekleniyor**) |
| `durdurucu20` | 2 | 20 çiftinin iç kanalına, havşa M4 + çekiç somun |
| `taban` | 1 | 35'liklerin sol yüzüne: A yönlendirme makaraları, B ip uçları, kablo kelepçesi, tambur ve motor yatağı |
| `tambur` | 1 | Çift oluk (168 mm), D kesitli 8 mm mil yuvası |
| `makara` | 6 | 623ZZ preslenir (2 yaka40, 2 yaka20, 2 taban) |
| `kablo_makara` | 1 | Ø66, iki 625ZZ, M5 mil |
| `kizak20` | 2 | Kamera 2 ve 3'ün kolunu 20'liğin sağ kanalına bağlar (2 × M4 çekiç somuna, kol 2 × M5) |
| `kutu_govde`, `kutu_kapak` | 3'er | Kamera kutusu: Pi 4 dik, IMX519 önde (mercek rafa), regülatör üstte; alttan hava girişi ve kablo yuvası, üstte yarıklar ve 30 mm fan yeri. Kapak kola 2 × M5 ile bağlanır |

Kamera 1'in kızağı 35'liğin kanalına göre çizilecek (ölçü bekleniyor). Kolları kullanıcı demirden yapıyor (~6 cm).

## ABS ile baskı (Bambu Lab A1)

`tablalar/` içindekiler dilimlenmiş Bambu Studio projeleri: aç, filamenti seç, yazdır. Ayarlar gömülü (A1 0.4, `DepoGoz ABS direk @BBL A1`, `DepoGoz ABS @BBL A1`, dokulu PEI); `python3 bambu/tablalar.py` yeniden üretir.

| Dosya | İçinde | Süre (tahmin) | ABS |
|---|---|---|---|
| `tabla1_deneme.3mf` | Dil ve başlık denemeleri (hızlı ayar) | ~1 sa 30 dk | 25 g |
| `tabla_hepsi.3mf` | Direğin bütün parçaları, **2 tabla** | ~13 sa 15 dk + ~2 sa 35 dk | 331 + 66 g |
| `tabla_kamera.3mf` | 3 kamera kutusu, **2 tabla** | ~6 sa 20 dk + ~1 sa 30 dk | 176 + 45 g |

Ayarlar: nozul 260 °C, tabla 100 °C, ilk 3 katman fan kapalı, fan en çok %15; 0,2 mm, 3 duvar, %25 dolgu, dış duvar 120 mm/s; 5 mm kenar; delikler +0,15 mm.

**A1 kapalı kasalı değil; Bambu ABS'yi A1 için önermiyor.** Üstüne karton kutu kapat, cereyanı kes, tablayı yıka, odayı havalandır (stiren), parçayı tabla soğumadan sökme. Uzun düz parçalar (`taban`, `ust_bag`, `baglanti40`) çarpılırsa PETG daha güvenli.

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
| M5 cıvata (kablo makarası mili, kızak ↔ kol, kutu ↔ kol) | ~12 |
| M2,5 (Pi), M2 (kamera), M3 (kutu kapağı) vidalar | kutu başına 4 + 4 + 4 |
| Motor 5840-31ZY + BTS7960, 2 limit anahtarı | 1 / 2 |
| Yassı Ethernet + güç kablosu (tepedeki kamera), kelepçeler | ~6 m |
| Yaylı geri sarma makarası (kamera 2 kablosu) | 1 |

## Bilinen eksikler / doğrulanmadı

- Hiçbir parça (deneme dışında) basılmadı ve denenmedi.
- 35'liğin kanalı ve orta deliği bilinmiyor.
- Motorun bağlantı delikleri bilinmiyor (tabanın sağ duvarında yalnız mil deliği).
- Kamera 1'in kızağı, kamera 2'nin kablo makarası, limit anahtarı yuvaları çizilmedi.
- Kamera kutusu Pi 4 ve Arducam IMX519 katalog ölçülerine göre (Pi delikleri 58 × 49, kamera kartı 25 × 24); gerçek kartlarla denenmedi. Regülatör kelepçeyle tutturuluyor.
- Çakışma kontrolü: bütün yol 20 mm adımla, kameralar dahil tarandı; çakışma yok. İpler ve kablo yalnız makara ve bağlantı uçlarında parçalara değiyor.
- Yük: 20 çifti + orta çift + kameralar ~7–8 kg; motor ipine ~70–100 N, Ø20 tamburda ~1 N·m. 5840'ın sınırına yakın olabilir; motor gelince denenmeli.
- Açıkken sallanma ve sürüş güvenliği ölçülmedi.
