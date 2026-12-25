# Video çekimi

Tek düğme iki kayıt yapar: **arayüz** (tarayıcı sekmesi, mp4) ve **robotun ham görüntüsü** (ön kamera, derinlik, raf kameraları, sürüş verisi; Jetson'da). İkisi aynı anda başlar, kurguda eşlenir.

## 0. Robotun ağında, internetsiz

Yeni kodu robota yükler (gerekirse sunucuyu yeniden başlatır):

```bash
araclar/jetsona_yukle.command
```

Arayüzü kayıt yapılabilen adreste Chrome'da açar; pencere açık kaldıkça bağlantı kopsa da yeniden kurulur:

```bash
araclar/cekim_ac.command
```

İkisi de Finder'da çift tıklanarak da çalışır.

## 1. Hazırlık

Tarayıcı ekran kaydına yalnız `localhost` ya da https adresinde izin verir. Mac'te bir terminalde açık bırakın:

```bash
ssh -N -L 8000:localhost:8000 depogoz_fc@depogoz.local
```

Sonra **Chrome**'da `http://localhost:8000` adresini açın (oturum burada ayrıca açılır).

En iyi kalite için, çekimden önce:

| Ne | Nerede | Değer |
|---|---|---|
| Ön kameranın çözünürlüğü | Ayarlar → Derinlik kamerası | 1280×720 |
| Raf kamerasının canlı boyu | Pi'de `/etc/default/depogoz-cam` → `DEPOGOZ_PREVIEW` | 1920x1440 (varsayılan 1152x864); sonra `sudo systemctl restart depogoz-cam` |
| Tarayıcı | Kabinde **F** | Tam ekran; kayıt ekranın gerçek pikselini alır |

İki kamera ayarı robotta denenmedi: sürüş gecikirse eski değere dönün. Raf kamerası yavaşlarsa kayıt kendiliğinden 1280'e iner.

## 2. Kayıt

- **Shift + R** her sayfada başlatır ve bitirir. Kabinde sağ üstte "Kaydet" düğmesi de var; kayıtta gizlenir, üstüne gelince görünür.
- Chrome "bu sekmeyi paylaş" diye sorar; onaylayın. mp4 bitince İndirilenler'e iner.
- Kayıt sürerken sayfa değiştirebilirsiniz (harita, dijital ikiz, kabin). **Sayfayı yenilemeyin**, arayüz kaydı kaybolur (robotun kaydı sürer; "Kaydı bitir" ile kapatın).
- Kayıt sırasında tam ekrana geçerseniz ya da pencere boyutu değişirse video `-1`, `-2` diye ayrı dosyalara bölünür. Tek dosya için önce **F**, sonra Shift + R.
- 26 Aralık 02:30'dan önce çekilen ve ilk karede donan videolar: `python3 araclar/video_onar.py <dosya>` (kayıpsız, aslına dokunmaz).
- Seçenekler ve robottaki çekimler: **Sistem → Video çekimi**.

Kabindeki QR ekranı okunan kodu çerçeveler, **OKUNDU** yazar ve sayar. Yalnız gösterir; stoğa yazmaz.

## 3. Mac'e alma

```bash
python3 araclar/cekim_indir.py
```

Son çekimi indirir, her kaynağı ayrı mp4 yapar (`var.nosync/video/`). Robotun ölçüleri, ayarları ve haritaları:

```bash
python3 araclar/cekim_indir.py --bilgi
```

## 4. Haritayı ve dijital ikizi sonradan çekme

Robotu **bir kez** sürün; kayıt arayüzün gördüğü her şeyi saklar. Sonra aynı sürüşü istediğiniz sayfada yeniden oynatın:

```bash
backend/.venv/bin/depogoz oynat var.nosync/video/<çekim>
```

Chrome'da `http://localhost:8030` açılır; robot gerekmez.

- Sayfayı yenileyince sürüş başa döner. **Shift + R** başa alır ve o sayfanın mp4'ünü çeker; bitirmek için yine Shift + R.
- Haritalama, Dijital ikiz (Perspektif, Üstten, Robotu izle), Genel bakış ve Kameralar çalışır. Kabin çalışmaz; onu çekim sırasında kaydedin.
- Haritanın çizilişini çekmek için kayıttan **önce** Haritalama → Başlat deyin. Hazır haritada gezinmeyi çekecekseniz önce haritayı açın.

Kendi 3B canlandırmanız için dosyalar (çekim klasöründe):

| Dosya | İçinde |
|---|---|
| `veri.jsonl` | Konum, yön, hız, direk (15 Hz) ve her LiDAR turunun bütün noktaları (robot ekseni, m) |
| `derinlik_ham.png16` + `.csv` | Derinlik görüntüsü, 16 bit, mm; iç parametreler `bilgi.json`'da |
| `olaylar.jsonl` | Okunan kod, anı, kamerası, karedeki köşeleri |
| `sayfalar/` | Raflar, gözler, koliler (`twin`), LiDAR haritası (`map`), kayıtlı haritalar |
| `bilgi.json` | Robotun ölçüleri, sensör ve kamera yerleri |

## 5. Doğru anlatım

Kabinden sürülen çekim **elle sürüştür**; ekranda da "ELLE SÜRÜŞ · KUMANDA: ARAYÜZ" yazar ve `veri.jsonl` bunu kaydeder. Filmde "otonom" denecek sahne için gerçek otonom gidişi çekin (Harita → OTONOM); o zaman ekranda "OTONOM" yazar ve şerit mavi yanar.
