# Kokpit prototipi

Operatör kabini arayüzü için fotoğraf tabanlı, tek dosyalık prototip. **Robota bağlı değildir**; komut göndermez, raf kamerası görüntüleri ve "etiket okundu" sonuçları temsilidir.

Açmak için `kokpit.html` dosyasını tarayıcıda açın (internet gerekmez, görseller dosyanın içindedir).

## Nasıl çalışır

Kabin fotoğrafındaki hareketli parçalar fotoğraftan ayrı katmanlar olarak kesildi; altlarındaki boşluk çevredeki yüzeyle dolduruldu. Böylece parça oynayınca arkasında delik kalmaz.

| Parça | Davranış |
|---|---|
| Ön cam | Ön kamera ekranı: ileri gidince yakınlaşır, dönünce kayar; yol çizgileri dönüşe göre bükülür; ekran bilgileri (hız, yön, kip) |
| Joystick | Sürükle ya da W/A/S/D. Yukarı gaz, aşağı fren, yanlar dönüş. Bırakınca yaylanıp ortaya döner |
| Yön seçici | GERİ · N · İLERİ (Q/E ya da düğmenin sol/sağ yarısına dokun). Hareket hâlinde ters yöne geçilmez |
| Hız düğmesi | HASSAS · NORMAL · HIZLI (V ya da dokun) |
| Acil stop | Basınca çöker ve kilitlenir, ön cam kırmızıya döner; tekrar basınca çevrilip kalkar, yön N'e döner |
| Işık anahtarı | Çalışma lambası (L): ön camda zemine ışık düşer |
| Lambalar | Sol üst STOP, sağ üst KORNA (basılı tut ya da H), turuncu TEPE LAMBASI (B), koyu yeşil LiDAR, açık yeşil HAZIR, mavi MAVİ SPOT (M) |
| Raf ekranları | Perspektife oturtulmuş canlı görünüm; ilerledikçe raflar kayar. Dokun ya da 1–4: odaklan ve tara |

Kısa ekranlarda (yatay telefon) koltuk ve yan kenarlar kırpılır, kumandalar büyür. Adrese `?bolge=x,y,genişlik,yükseklik` eklenirse (fotoğraf pikseli) yalnız o bölge gösterilir; ör. `kokpit.html?bolge=1820,880,480,480` sağ kumanda paneli.

## Dosyalar

| Dosya | Ne |
|---|---|
| `kaynak-kabin.jpg` | Kaynak kabin görseli (2752×1536, üretilmiş görsel) |
| `katmanlar.py` | Fotoğraftan katmanları keser, boşlukları doldurur, `katman/` ve `katman/yerlesim.json`'u yazar |
| `sablon.html` | Arayüz (HTML, CSS, JS); koordinatlar fotoğraf pikseli |
| `paketle.py` | Şablon ile katmanları tek dosyalık `kokpit.html`'e gömer |

Yeniden üretmek için:

```bash
backend/.venv/bin/python prototipler/kokpit/katmanlar.py && backend/.venv/bin/python prototipler/kokpit/paketle.py
```

Yalnız `sablon.html` değiştiyse `paketle.py` yeterli.

## Canlı kabin (dördüncü görsel, 10 Aralık)

Sürüş sayfasındaki kabin altı görselden `katmanlar4.py` ile üretilir:

```bash
backend/.venv/bin/python prototipler/kokpit/katmanlar4.py
```

| Görsel | Ne için |
|---|---|
| `kaynak-kabin-5.jpg` | Ana görsel; düğmeler ortada, lambalar ve şerit sönük |
| `kaynak-kabin-5-parcasiz.jpg` | Joystick kolu ve mantar yok: parça oynayınca arkasında görünen yer |
| `kaynak-kabin-5-lamba.jpg` | Altı lamba yanık |
| `kaynak-kabin-5-led.jpg` | Işık şeridi beyaz yanık; ana görselden farkı maske olur, arayüz istediği renge boyar |
| `kaynak-kabin-5-sol.jpg`, `-sag.jpg` | Döner düğmeler solda / sağda |

- Altı görsel piksel piksel üst üste oturmalı (2720×1530 üretildi, çalışma boyutu 2752×1548). Yeni görsel gelirse önce kayma ölçülmeli.
- Betik `web/public/kabin/` içini kendi listesine göre yeniler, koordinatları `kabin-yerlesim.json`'a yazar.
- Ekran ve düğme yazıları görselde yoktur, arayüz çizer.
- DERİNLİK anahtarının basılı hâli için ayrı görsel yok: betik kapağı yuvasına 7 piksel indirir (`anahtar-basili.png`).

## Önceki kabin (üçüncü görsel, 10 Aralık, birkaç saat)

`kaynak-kabin-4.jpg` ve `kaynak-kabin-4-parcasiz.jpg`'den `katmanlar3.py` ile üretilir:

```bash
backend/.venv/bin/python prototipler/kokpit/katmanlar3.py
```

- İki görsel piksel piksel üst üste oturur; ikincisinde joystick kolu ve acil stop mantarı yoktur. Parça oynayınca arkasında görünen yer ondan gelir.
- Çalışma boyutu 2752×1548. Ön cam yeşilden bulunur; ekranlar, tuşlar ve lambalar elle ölçüldü (betikteki sayılar).
- Yeşilin çerçeveye ve yan camlara verdiği ton alınır; acil stop bölgesi dışarıda tutulur.
- Tuş yazıları, tuş ışıkları ve yanan lambalar görselde yoktur, arayüz çizer. Yazıyı değiştirmek için görsele dokunmak gerekmez.

## Önceki kabin (ikinci fotoğraf, 23 Kasım – 10 Aralık)

Önceki kabin `kaynak-kabin-3.jpg`'den (2000×1116) `katmanlar2.py` ile üretilir. Fotoğraf boyama alanlarıyla üretildi: ön cam düz yeşil, büyük ekran düz mavi, küçük ekran düz macenta, plakalarda yazı yok; bu alanların yeri renklerden otomatik bulunur, yalnız kumandalar elle ölçülür:

```bash
backend/.venv/bin/python prototipler/kokpit/katmanlar2.py
```

- Fotoğraf eski koordinat düzeni bozulmasın diye 2752×1536'ya büyütülür.
- Ön cam: maske (`oncam-maske.png`) geometriyle kurulur: yeşilin sınırına uydurulan dört doğru, ölçülen yarıçapla yuvarlatılmış köşeler, 4 kat büyük çizilip küçültülerek yumuşatılmış kenar. Pikselden alınınca üretilmiş görseldeki basamaklar yüzünden kenar tırtıklı görünüyordu.
- Büyük ekran radar (LiDAR çevre görünümü), küçük ekran QR kameraları (dokundukça sıradaki).
- Döner düğmelerin baskıları silinir; arayüz yazıları ve çentikleri `kabin-yerlesim.json`'daki açılardan basar.

Bu araç da `web/public/kabin/` ve `web/src/pages/drive/kabin-yerlesim.json`'u yazar. `katmanlar.py` artık yalnız prototipi besler. Bu kabine dönmek için aynı dosyalar `d32932b`'den geri alınır. Daha eski (4 ekranlı) kabine dönmek için git'te `3cbbd20`'deki `web/public/kabin/`, `kabin-yerlesim.json`, `Kabin.tsx` ve `kabin.css` geri alınır. Yeşil camlı ilk deneme (silecekli fotoğraf, `kaynak-kabin-2.jpg`) `1059e74`'te.

## Robota bağlarken

- Sürüş durumu `D` nesnesinde: `yon` (-1/0/1), `kip`, `jx`/`jy` (-1..1), `stop`. Gerçek robotta hız komutu bunlardan üretilip mevcut sürüş API'sine gönderilir; bekçi ve ölü adam anahtarı kuralları sunucuda kalır.
- Ön cam şu an fotoğrafı yakınlaştırarak hareket taklidi yapıyor; gerçekte `front.jpg` kareleri `oncam-tuval`'e çizilir.
- Raf ekranları `.goruntu` arka planına Pi kamera karelerini alır; "tara" sunucudaki kod okuma ucuna bağlanır.
