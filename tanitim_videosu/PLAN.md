# DepoGöz tanıtım videosu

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
