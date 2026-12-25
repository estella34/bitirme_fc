# Video çekimi

Tek düğme iki kayıt yapar: **arayüz** (tarayıcı sekmesi, mp4) ve **robotun ham görüntüsü** (ön kamera, derinlik, raf kameraları, sürüş verisi; Jetson'da). İkisi aynı anda başlar, kurguda eşlenir.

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
- Kayıt sürerken sayfa değiştirebilirsiniz (harita, dijital ikiz, kabin). **Sayfayı yenilemeyin**, arayüz kaydı kaybolur.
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

## 4. Doğru anlatım

Kabinden sürülen çekim **elle sürüştür**; ekranda da "ELLE SÜRÜŞ · KUMANDA: ARAYÜZ" yazar ve `veri.jsonl` bunu kaydeder. Filmde "otonom" denecek sahne için gerçek otonom gidişi çekin (Harita → OTONOM); o zaman ekranda "OTONOM" yazar ve şerit mavi yanar.
