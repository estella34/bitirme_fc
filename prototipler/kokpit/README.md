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

## Robota bağlarken

- Sürüş durumu `D` nesnesinde: `yon` (-1/0/1), `kip`, `jx`/`jy` (-1..1), `stop`. Gerçek robotta hız komutu bunlardan üretilip mevcut sürüş API'sine gönderilir; bekçi ve ölü adam anahtarı kuralları sunucuda kalır.
- Ön cam şu an fotoğrafı yakınlaştırarak hareket taklidi yapıyor; gerçekte `front.jpg` kareleri `oncam-tuval`'e çizilir.
- Raf ekranları `.goruntu` arka planına Pi kamera karelerini alır; "tara" sunucudaki kod okuma ucuna bağlanır.
