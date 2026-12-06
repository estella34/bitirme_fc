# Robotu devreye alma: sahada sıralı deneme listesi

> **Durum (6 Aralık 2026):** Bu listenin adımlarının çoğu 19–30 Kasım'da robotta yapıldı: firmware yüklü (VNH5019), sürüş, LiDAR (UTM-30LX), RealSense, PS4 kolu, tek kamera (Pi 4 + HAT), koridor taraması ve haritayla tam tur çalıştı. Bilinenler en alttaki tabloya işlendi. Liste, Jetson yeniden kurulursa ya da yeni parça takılınca her parçayı güvenli sırayla doğrulamak için duruyor. Bugünkü durum ve açık sorunlar: [../DURUM_VE_PLAN.md](../DURUM_VE_PLAN.md).
> Her adımın sonucunu en alttaki tabloya, çıkan sorunları [proje günlüğüne](../index.html) (`docs/veri.js`) yazın.

Sıra önemlidir: önce durdurmayı, sonra hareketi, sonra otomatik davranışı deneyin. Bir adım geçmeden sonrakine geçmeyin.

Ayar değiştirmek **yönetici** hesabı ister; sürmek ve görev başlatmak için operatör yeter.

| # | Adım | Gerekli donanım |
|---|---|---|
| 1 | Jetson'ı güncelle, ilk yöneticiyi oluştur | Jetson |
| 2 | Gerçek donanım kipine geç | Jetson |
| 3 | Sürüş kartı: yön, en küçük PWM, bekçi | Arduino, sürücüler, motorlar (tekerler havada) |
| 4 | Acil duruş: yazılım ve röle | + acil stop |
| 5 | LiDAR | + LiDAR |
| 6 | Engel koruması | + boş alan, karton kutu |
| 7 | RealSense | + RealSense |
| 8 | Hız ve dönüş ayarı | + 3 m düz zemin, metre, kronometre |
| 9 | PS4 kolu | + kol |
| 10 | Raf kameraları | + Pi'ler |
| 11 | Depo düzeni, adres etiketleri, stok | + yazıcı |
| 12 | İlk taramalar | hepsi |

## 0. Güvenlik kuralları

- 3. ve 4. adımlar **tekerler havadayken** yapılır (aracı takoza alın).
- Donanımsal acil durdurma (röle kumandası) her zaman bir kişinin elinde olsun. **Yazılım bu röleyi göremez ve kontrol edemez**; yazılımdaki engel koruması ve acil duruş onun yerini tutmaz.
- İlk yer denemelerinde hız sınırını düşük tutun (Sürüş ekranında **Hız sınırı** %30).
- Direk ve kameralar aracı yüksek ve devrilmeye yatkın yapar: ani duruş ve dönüşlerden kaçının, ivme ayarlarını yükseltmeyin.
- LiDAR öndedir ve **arkayı görmez**. Geri gidişte engel koruması yoktur; yazılım geri hızı düşük bir değerle sınırlar ve "Arka görülmüyor" uyarısı verir, ama arkaya bakmak operatörün işidir.
- Otonom tarama sırasında bir kişi aracın yanında yürüsün.

## 1. Jetson'ı güncelle

GitHub deposu gizli olduğu için Jetson `git pull` yapamaz; kod Mac'ten SSH ile itilir (Mac'te, depo klasöründe):

```bash
git push ssh://depogoz_fc@depogoz.local/home/depogoz_fc/bitirme main:refs/remotes/mac/main
```

Jetson'da:

```bash
cd ~/bitirme && git merge --ff-only mac/main
```

```bash
cd ~/bitirme/backend && .venv/bin/pip install -e ".[realsense]"
```

```bash
cd ~/bitirme/backend && .venv/bin/python -m pytest -q
```

```bash
export PATH=$HOME/.local/node/bin:$PATH && cd ~/bitirme/web && npm ci && npm run build
```

```bash
sudo cp ~/bitirme/jetson/depogoz.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl restart depogoz
```

Servis dosyası değişti: sunucu artık seri portlara (`dialout`), oyun koluna (`input`) ve kameralara (`video`) erişebiliyor. Bu adım atlanırsa sürüş kartı ve kol "bağlı değil" görünür.

Tarayıcıda `http://JETSON_ADRESI:8000` açın. Hiç kullanıcı yoksa **ilk kurulum** ekranı gelir: yönetici hesabını oluşturun. Parolayı bir yere yazmayın, ekip içinde ayrıca paylaşın. Tarayıcı yoksa:

```bash
cd ~/bitirme/backend && .venv/bin/depogoz create-admin KULLANICI_ADI --name "Ad Soyad"
```

**Beklenen:** Giriş ekranı, ardından Genel bakış. Eski veriler (depo düzeni, taramalar) yerinde durur.

## 2. Gerçek donanım kipine geç

Jetson'da varsayılan kip zaten gerçek donanımdır. Üst çubukta **Simülasyon** etiketi görünüyorsa **Ayarlar → Robot ve sürüş → Simülasyon**'u kapatın.

**Cihazlar** sayfasını açın. Dört satır vardır: Sürüş kartı (Arduino), LiDAR, Derinlik kamerası (RealSense), Oyun kolu (PS4). Takılı olmayanlar "Çevrimdışı" görünür; bu normaldir. Bir kabloyu taktıktan sonra beklemek yerine **Yeniden bağlan** düğmesine basabilirsiniz.

## 3. Sürüş kartı (tekerler havada)

Önce firmware'i yükleyin ve kartı tek başına deneyin: [firmware/README.md](../../firmware/README.md) §2–§4.

1. Arduino'yu Jetson'a USB ile takın. **Cihazlar → Sürüş kartı** yeşil olmalı, yanında `depogoz-surus 1.0.0` yazmalı.
   Olmuyorsa Jetson'da `cd ~/bitirme/backend && .venv/bin/depogoz ports`.
2. **Sürüş ve görev** sayfasını açın, hız sınırını %30 yapın.
3. Klavyede **W**'ye basılı tutun. **İki taraftaki tekerler de ileri** dönmeli.
   - Bir taraf geri dönüyorsa: **Ayarlar → Robot ve sürüş → Sol / Sağ yönü ters çevir**.
   - **A**'ya basınca (sola dönüş) sol tekerler geri, sağ tekerler ileri dönmeli. Tersiyse: **Sol ve sağı değiştir**.
4. **En küçük PWM:** Hız sınırını %10'a indirip W'ye basın. Motor vızıldıyor ama dönmüyorsa **En küçük PWM**'i 10'ar artırın; sıçrayarak kalkıyorsa azaltın. Teker yerdeyken daha yüksek değer gerekebilir; 8. adımda yeniden bakın.
5. **Bekçi testleri** (her birinde tekerler yarım saniye içinde durmalı):
   - W basılıyken tuşu bırakın.
   - W basılıyken tarayıcı sekmesini kapatın.
   - W basılıyken Arduino'nun USB kablosunu çekin (kart kendi bekçisiyle durur).
   - W basılıyken `sudo systemctl kill -s KILL depogoz` (sunucu çökmesi; servis birkaç saniyede kendiliğinden yeniden başlar).

**Beklenen:** Dört bekçi testinin dördünde de motorlar durur. Biri bile durmuyorsa devam etmeyin.

## 4. Acil duruş

1. **Yazılım:** Tekerler dönerken üst çubuktaki **ACİL DUR** düğmesine (ya da klavyede Boşluk) basın. Motorlar hemen durur, ekranda kırmızı **ACİL DURUŞ** şeridi çıkar ve komutlar yok sayılır. Kaldırmak için sürüş girdisini bırakıp şeritteki düğmeye basın (operatör yetkisi ister).
2. **Donanım (röle):** Tekerler dönerken uzaktan kumandaya basın. Motor gücü kesilmeli.
   Yazılım bunu **göremez**: ekranda robot hâlâ "sürüyor" görünebilir ve konum tahmini kayar. Röleyi bıraktıktan sonra **Dijital ikiz → Konumu ayarla** ile konumu düzeltin.
3. Üstteki anahtar için aynı denemeyi yapın.

> **Önerilen iyileştirme:** Rölenin boş bir yardımcı kontağı varsa Arduino'ya bağlayın (`config.h` → `ESTOP_PIN`). O zaman arayüz "Donanım acil stop girişi" bilgisini gösterir ve görev duraklar.

## 5. LiDAR

Modeli henüz bilinmiyor. Jetson'da takılıyken bakın:

```bash
lsusb
```

| `lsusb` çıktısında | Olası model | Ayar (**Ayarlar → LiDAR → Sürücü**) |
|---|---|---|
| `15d1:…` | Hokuyo URG / UBG / UTM | Otomatik ya da Hokuyo |
| `10c4:ea60` (CP210x) | Slamtec RPLIDAR A1 / A2 / A3 | Otomatik ya da RPLIDAR |
| USB'de yok, Ethernet kablosu var | Hokuyo UST | Hokuyo; **Bağlantı**: `tcp://192.168.0.10:10940` |
| Hiçbiri | Başka üretici | Sürücüsü yok; modeli proje günlüğüne yazın |

1. **Cihazlar → LiDAR** yeşil olmalı; model, port ve tur hızı (Hz) görünür.
2. **Sürüş ve görev** sayfasındaki LiDAR görünümünde noktalar akmalı. Robotun **önüne** elinizi tutun: noktalar görünümde **yukarıda (önde)** belirmeli. Sola tuttuğunuzda solda belirmeli.
   - Önde tuttuğunuz el arkada görünüyorsa **Yön**'ü 180 yapın.
   - Sol ve sağ yer değiştiriyorsa **Ters (baş aşağı) takılı**'yı işaretleyin.
3. **Montaj** değerlerini ölçüp girin: sensörün robotun dönme merkezine göre ileri konumu (x), yan konumu (y) ve yerden yüksekliği.
4. Robotun kendi gövdesi ya da direği taramada sabit noktalar olarak görünüyorsa **Kullanılan açı**'yı daraltın ya da **En yakın**'ı büyütün.

**Beklenen:** Duvarlar düz çizgi, köşeler dik görünür; görüntü titremez.

## 6. Engel koruması

Açık alanda, yerde. Hız sınırı %30.

1. Robotun 3 m önüne büyük bir karton kutu koyun. W ile kutuya doğru sürün.
2. Robot **yavaşlama mesafesinde** (varsayılan 0,90 m) yavaşlamalı, **durma mesafesinde** (0,35 m, tampondan ölçülür) durmalı. Sürüş ekranındaki rozet "Engel … m · durdu" yazar.
3. Dururken W'ye basmaya devam edin: ilerlememeli. **A / D** ile yerinde dönebilmeli, **S** ile geri çıkabilmeli.
4. Geri giderken rozet **"Arka görülmüyor · yavaş"** yazmalı ve hız düşük kalmalı (varsayılan 0,15 m/s).
5. Ayarı doğrulayın: **Ayarlar → Engel koruması → Robotun ölçüleri** gerçek genişlik ve boya eşit olmalı. Dar koridorda gereksiz yere duruyorsa **Yan pay**'ı küçültün.
6. Alçak engel denemesi (RealSense takılıysa, 7. adımdan sonra): yere LiDAR'ın altında kalan bir koli koyun; robot yine durmalı ve rozette "(derinlik)" yazmalı.

**Beklenen:** Robot kutuya dokunmadan durur. Durmuyorsa 5. adıma dönün (LiDAR yönü ve montaj değerleri).

## 7. RealSense

1. Kamerayı Jetson'ın **USB-A (USB 3)** girişine, USB 3 kablosuyla takın. USB-C girişi yavaştır ve bağlantı kopar.
2. Sunucunun kameraya erişebilmesi için udev kuralını bir kez kurun (Intel'in librealsense deposundaki kural dosyası):

   ```bash
   sudo wget -O /etc/udev/rules.d/99-realsense-libusb.rules https://raw.githubusercontent.com/IntelRealSense/librealsense/master/config/99-realsense-libusb.rules
   ```

   ```bash
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

3. **Cihazlar → Derinlik kamerası** yeşil olmalı. **Sürüş ve görev** sayfasında ön görüş (renkli ve derinlik) görünür.
4. **Ayarlar → Derinlik kamerası → Montaj** değerlerini (konum, yükseklik, eğim) girin.

**Beklenen:** Ön görüş akıcı; 6. adımdaki alçak engel denemesi geçer. "pyrealsense2 kurulu değil" uyarısı varsa 1. adımdaki `pip install -e ".[realsense]"` komutunu yineleyin.

## 8. Hız ve dönüş ayarı

Enkoder takılı olmadığı için robot konumunu **verdiği komuttan tahmin eder**. Aynı değerler sürüşte motora verilecek gücü de belirler: "Tam güçte hız" gerçekte olduğundan büyük girilirse motorlara hep az güç gider ve robot (özellikle dönüşte) zayıf kalır. Ölçümleri yerde, düz zeminde yapın. Bütün değerler metre cinsindendir.

**İz genişliği ve teker çapı** (Ayarlar → Robot ve sürüş → Şasi)

- **İz genişliği:** robota önden bakın; sol tekerin yere basan yüzeyinin ortasından sağ tekerin ortasına kadar (46 cm → `0,46`). Dönüş için iki taraf arasındaki hız farkı bundan hesaplanır.
- **Teker çapı:** tekerin ortasından geçen boy (12 cm → `0,12`). Enkoderler takılınca önem kazanır.

**Tam güçte hız**

1. Yere 2 m'lik bir çizgi işaretleyin. **Elle sürüş hızı**'nı geçici olarak **Tam güçte hız** ile aynı yapın ve sürüş ekranında **Hızlı** kipi seçin (düz giderken motorlar %100 güce çıkar).
2. W'ye basılı tutup 2 m'yi kaç saniyede geçtiğini ölçün (hızlanma payı için çizgiden 0,5 m önce başlayın). Gerçek hız = 2 / süre.
3. Aynı anda Sürüş ekranındaki **hız** göstergesini okuyun.
4. **Ayarlar → Robot ve sürüş → Tam güçte hız** için yeni değer:

   `yeni = eski × gerçek hız / ekrandaki hız`

5. Bir kez daha ölçün; ekrandaki hız gerçek hıza %10 içinde yaklaşana kadar yineleyin.

**Dönüş verimi**

1. Robotun altına, önünü gösteren bir bant yapıştırın. **Dijital ikiz**'de robotun yönünü not edin.
2. A'ya basılı tutup robotu yerinde **tam bir tur** (360°) döndürün.
3. Ekrandaki robotun kaç derece döndüğüne bakın.
4. **Dönüş verimi** için yeni değer:

   `yeni = eski × gerçek açı / ekrandaki açı`  (örnek: robot 360° döndü, ekran 450° gösterdi → 0,65 × 360 / 450 = 0,52)

**Hız sınırları:** Ölçülen değerlere göre **Elle sürüş hızı** (≤ tam güçte hız; Hızlı kipin hızı, Normal 2/3'ü, Hassas 1/3'ü) ve **Otonom hız**'ı belirleyin. Otonom hız için 0,15–0,25 m/s ile başlayın. Dönüş yerde zayıfsa **Elle dönüş hızı**'nı 1,0'dan 1,5–2,0'a çıkarın (1 rad/s ≈ 57°/s; hız kipi dönüşe de uygulanır).

**Dokunulmaması gerekenler:** İvme 0,6 m/s² (kalkış sert ve direk sallanıyorsa 0,4), dönüş ivmesi 2,5 rad/s², en yüksek motor gücü 1, en küçük PWM 45 (Hassas kipte robot kıpırdamıyorsa 55), komut zaman aşımı 400 ms (güvenlik), yön ters çevirme ayarları (şu an doğru).

> Açık çevrim tahmin zamanla kayar; bu ayar kaymayı azaltır, yok etmez. Kalıcı çözüm enkoderleri takmaktır (`firmware/surus/config.h` → `ENCODERS 1`, **Ayarlar → Robot ve sürüş → Enkoder sayımı**). Koridor taraması konuma dayanmadığı için bu kaymadan etkilenmez.

## 9. PS4 kolu

**Bağlantı.** En kolayı USB kablosu. Bluetooth için Jetson'da:

```bash
bluetoothctl
```

`scan on` yazın, kolda **SHARE + PS** tuşlarına ışık hızlı yanıp sönene kadar basın, listede "Wireless Controller" çıkınca `pair ADRES`, `trust ADRES`, `connect ADRES`.

1. **Cihazlar → Oyun kolu** yeşil olmalı. Aynı sayfadaki **Kol testi**'nde çubukları ve tuşları tek tek deneyin; ekranda doğru olanlar yanmalı.
   Yanlış tuşlar yanıyorsa **Ayarlar → Oyun kolu → Tuş düzeni**'ni değiştirin.
2. Tuşlar: **L1 basılı** tutulurken yalnız sol çubukla sürülür; robot kabin gibi **yön seçiciye** uyar (çubuk yukarı seçili yöne, aşağı tersine; N'de yürümez). **○ / □** yön ileri / geri (GERİ · N · İLERİ), **△ / ✕** hız kademesi (Hassas · Normal · Hızlı), **L2** ön görüntü renkli ↔ derinlik, **R2** acil dur, **R1 + R2** (R2'den en az 1 sn sonra, L1 ve çubuk bırakılmışken) ya da **OPTIONS** acil duruşu kaldırır. Ok tuşları klavyedeki WASD gibi. Yön, hız ve görüntü kabin ekranıyla ortaktır.
3. Tekerler havada: L1'i bırakınca robot durmalı. Kolu kapatınca (PS tuşuna 10 sn) robot 1 saniye içinde durmalı.
4. Robota bağlı kol, arayüzden süren kişiden **önceliklidir**.

**Kol bilgisayara bağlıysa** (tarayıcı üzerinden): tarayıcılar oyun kolunu yalnız güvenli bağlantıda (`https` ya da `localhost`) açar. Jetson'a `http://…:8000` ile bağlanınca kol görünmez. Çözüm sunucuyu HTTPS ile başlatmaktır:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -days 825 -keyout ~/depogoz-veri/depogoz.key -out ~/depogoz-veri/depogoz.crt -subj "/CN=depogoz" -addext "subjectAltName=IP:JETSON_ADRESI"
```

Sonra `/etc/systemd/system/depogoz.service` içindeki `ExecStart` satırının sonuna `--ssl-certfile /home/depogoz_fc/depogoz-veri/depogoz.crt --ssl-keyfile /home/depogoz_fc/depogoz-veri/depogoz.key` ekleyip servisi yeniden başlatın ve `https://JETSON_ADRESI:8000` adresini açın. Tarayıcı kendi imzaladığınız sertifika için bir kez uyarır.

## 10. Raf kameraları

Pi'lerin kurulumu: [docs/pi/KAMERA_DUGUMU.md](../pi/KAMERA_DUGUMU.md).

1. **Cihazlar → Ağda bulunan kamera düğümleri**'nde dört Pi görünmeli.
2. **Ayarlar → Kameralar:** her kameranın yerden **yüksekliğini** (mm) ve **baktığı yönü** (sol / sağ) girin. Dijital ikizdeki robot modeli ve koridor taraması bu değerleri kullanır.
3. **Kameralar** sayfası: dört canlı görüntü. **Otomatik odakla**, sonra bir QR'ı 1 m'den gösterip **Çek ve oku**.

**Beklenen:** Kod görüntüde çerçevelenir. Okunmuyorsa önce odak, sonra çözünürlük (KAMERA_DUGUMU §8), sonra ışık.

## 11. Depo düzeni, adres etiketleri ve stok

1. **Ayarlar → Depo düzeni:** test deposunun ölçülerini ve raflarını girin (konum, yön, seviye × göz, göz ölçüleri). **Ayarlar → Genel → Robotun bulunduğu depo**'yu seçin. İlk açılışta gelen demo deposunu silebilirsiniz.
2. **Adres etiketlerini yazdır:** her göz için QR'lı bir etiket basılır (A4 PDF). Etiketi gözün **alt kirişine**, kolinin altına gelecek şekilde yapıştırın. Tarama, kolileri aynı karedeki adres etiketine göre göze bağlar; robotun konumunu bilmesi gerekmez.
3. **Envanter → Stok içe aktar:** WMS'ten alınan CSV (`location_code;code;quantity;description`).

Etiket basılamıyorsa **Ayarlar → Tarama → Kod hangi göze ait?** seçeneğini "Yalnız stok listesi" yapın: kod, stokta kayıtlı olduğu göze işlenir (yanlış göze konmuş koli bu yolla yakalanamaz).

## 12. İlk taramalar

Sırayla, kolaydan zora. Görevler **Sürüş ve görev** sayfasından başlatılır.

1. **Elle tarama, robot duruyor.** Robotu rafın önüne, ~0,9 m'ye koyun. Elle taramayı "Sürekli çek" kapalı başlatın, **Şimdi çek**'e basın. **Taramalar** sayfasında gözler ve kanıt görüntüleri görünmeli.
2. **Elle tarama, sürerek.** "Sürekli çek" açık; robotu raf boyunca yavaşça sürün ya da adım adım ilerletin.
3. **Koridor taraması.** Robotu rafa **paralel**, ön yüzüne ~0,9 m uzakta ve rafın başına koyun. **Kameraların baktığı yan**'ı seçip başlatın. Robot LiDAR ile rafa sabit mesafede ilerler, adım adım durup çeker, raf bitince durur.
   - Rafı göremezse görev birkaç saniye içinde hatayla biter ("… raf görünmüyor" ya da "Raf … m uzakta"): robotu rafa yaklaştırıp paralel koyun ve yeniden başlatın. Hedef mesafe **Ayarlar → Tarama → Rafa mesafe**'dedir.
   - Gerçek raflar açık çerçevedir; LiDAR yalnız dikmeleri ve kolileri görür. Raf yüzü bulunamıyorsa bunu proje günlüğüne yazın: raf takibi boş raflarda ayrıca ele alınmalı.
4. **Tam tur** kayıtlı haritayla çalışır (K-018, K-020): önce **Haritalama** sayfasında haritayı çıkarıp kaydedin, rafları haritaya iki köşeyle yerleştirin (ya da "Haritada raf çiz"), robotu o haritada konumlandırın, sonra turu başlatın. Haritasız gerçek robotta tur kapalıdır (`localization.allow_real_tour`). 30 Kasım'da robotta bu yolla çalıştı.

Her taramadan sonra **Taramalar → tarama → CSV indir** ile sonucu alın ve elle sayımla karşılaştırın.

## Sorun giderme

| Belirti | Bakılacak yer |
|---|---|
| Hiçbir cihaz bağlanmıyor | Servis dosyası güncellendi mi (1. adım)? `journalctl -u depogoz -n 80` |
| Robot komuta gecikmeli yanıt veriyor | Wi-Fi. Arayüzü Jetson'a kabloyla ya da aynı erişim noktasından bağlayın; kol doğrudan Jetson'a bağlıysa ağdan etkilenmez |
| Dijital ikizde robot gerçek yerinde değil | Beklenen (açık çevrim). **Konumu ayarla**; harita bulanıklaştıysa **Haritayı sıfırla** ve **Ayarlar → LiDAR → Noktaları haritaya ekle**'yi kapatın |
| Görev "LiDAR verisi kesildi" diye duraklıyor | LiDAR kablosu / gücü; **Cihazlar** |
| Görev "Sürüş kartı bağlantısı koptu" diye duraklıyor | USB kablosu; motorların çektiği akım kartı sıfırlıyor olabilir (ayrı besleme, ortak GND) |
| Arayüz açılmıyor | `systemctl status depogoz`; port 8000; **Ayarlar → Sistem → Günlük** |

Ayrıntılı günlük: **Ayarlar → Sistem → Günlük** ya da Jetson'da `journalctl -u depogoz -f`.

## Deneme kaydı

Denemeyi yapan kişi doldurur; dosyayı commit'leyin.

| # | Adım | Tarih | Sonuç (geçti / kaldı) | Ölçülen değer, not |
|---|---|---|---|---|
| 1 | Güncelleme ve ilk yönetici | 19.11 | geçti | Kod Mac'ten SSH ile gönderiliyor (Jetson GitHub'a erişemiyor) |
| 3 | Yönler doğru | 19.11 | geçti | Dört teker dönüyor; VNH5019 için 20 kHz PWM gerekti |
| 3 | En küçük PWM | | | |
| 3 | Dört bekçi testi | | | |
| 4 | Yazılım acil duruşu | | | |
| 4 | Röle ve anahtar | | | |
| 5 | LiDAR modeli ve yönü | 16–19.11 | geçti | model: Hokuyo UTM-30LX (12 V) |
| 6 | Engel koruması | | | durduğu mesafe: |
| 7 | RealSense | 20–23.11 | geçti | Önde, 40 cm, 14,4° aşağı; kare hızı 30 olmalı |
| 8 | Tam güçte hız | 25.11 | sürüş kaydından | ~0,29–0,37 m/s (12 V regülatör); metreyle ölçülmedi |
| 8 | Dönüş verimi | | | |
| 9 | PS4 kolu | 19–22.11 | geçti | Bluetooth, genel HID sürücüsü; tek çubuk, L1 ölü adam |
| 10 | Dört kamera, odak, okuma | 22–30.11 | kısmen | Yalnız Kamera 1 (kit IMX519 + HAT + Pi 4); telefon QR %100, odak 0,74 m |
| 11 | Depo düzeni ve etiketler | | | |
| 12 | Elle tarama | | | okunan / beklenen: |
| 12 | Koridor taraması | 22.11 | geçti | 19,8 m, 33 çekim, "raf bitti" |
| 12 | Tam tur (haritayla) | 30.11 | kısmen | Rafa gitti, göze 2,4–6 cm, kod okundu; dönüşte röle düştü (S-012) |
