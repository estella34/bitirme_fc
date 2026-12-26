# Teslim devir notu: video, poster, rapor (26 Aralık 2026, akşam)

Bu not, işi buradan sürdürecek yapay zekâ ya da kişi içindir. Yalnız teslim işlerini anlatır; robotun ve yazılımın durumu [DEVIR_NOTU.md](DEVIR_NOTU.md)'dedir.

**Tek cümleyle:** Tanıtım filmi Emre'nin isteğiyle baştan kuruldu (v2), izleyip onaylaması bekleniyor; postere hiç başlanmadı; rapor eski donanımı anlatıyor ve düzeltilmedi.

**Dal:** `ozellik/direk-dugmeleri` (GitHub'da). `main`'e alınmadı; buradaki dosyalar `main`'de görünmez.

## 1. Teslim kuralları

| Konu | Kural |
|---|---|
| Son an | **28 Aralık 2026 15:10**. Google Form 15:20'de kapanıyor, slaytta 15:10 yazıyor; 15:10'a göre çalışın |
| Ne teslim edilecek | Rapor, poster ve video; üçü de İngilizce. Biri eksikse sınava girilemiyor |
| Turnitin | Yalnız rapor yüklenir, poster yüklenmez. Alıntı en çok %14,99, yapay zekâ en çok %39,99. 24 saatte en çok 2 yükleme. "Single File Upload", başlık `FC_Bitirme_<öğrenci no 1>_<öğrenci no 2>` |
| Video | En çok 3 dakika, 16:9, 1080p, ürün tanıtımı gibi. Kişisel veri, parola ve anahtar görünmeyecek |
| Video nereye yüklenir | Sunumda YouTube zorunlu yazmıyor; örnekler hem YouTube hem Drive'da. Yükleme adımları Classroom'da ve formda; formun bağlantı mı dosya mı istediği görülmedi |
| Poster | QR kod şart ve videoya gitmeli. 5 Ocak 2027 15:00'teki sunuma basılı getirilecek, katılım zorunlu |
| Sınava giriş | Furkan Hoca'nın onayı gerekiyor. Alınıp alınmadığını Emre'ye sorun |

Turnitin'e yüklemeyi ve formu doldurmayı Emre yapar.

## 2. Durum

| İş | Durum | Kimden ne bekleniyor |
|---|---|---|
| Video | Bitti ve yayında: https://youtu.be/Nlo7P7mAObs (herkese açık, 2:31, 1080p) | — |
| Poster | Bitti: `poster/cikti/DepoGoz_Poster_A1.pdf` (git dışında), A1, İngilizce, QR videoya gidiyor (PDF, PNG ve PPTX'ten geri okundu). `poster_tr.html` yalnız Emre'nin okuması için | Emre: telefonla okutmak, bastırmak |
| Rapor | Düzeltilmedi | Paket arkadaşına gönderilsin diye hazırlandı (`rapor_paketi.zip`); üzerinde çalışılıp çalışılmadığını Emre'ye sorun |

Sırayı Emre belirledi: önce video, sonra poster, sonra rapor.

## 3. Video

> **26 Aralık akşamı film baştan kuruldu: `tanitim_videosu/cikti/DepoGoz_Promo_EN_v2.mp4` (2:31).** Emre'nin yeni istekleri, sahneler ve yeniden üretme adımları [PLAN.md](../tanitim_videosu/PLAN.md)'nin başında; kaynağı `tanitim_videosu/kurgu2/`. YouTube'a ve posterdeki QR'a **v2** gidecek. Bu bölümün devamı ilk sürümü anlatır; istekler ve dürüstlük sınırı v2 için de geçerli, "1.7 and 4.2 cm" cümlesi ise v2'de yok.

### Ne yapıldı
2 dakika 29 saniyelik İngilizce film: 1920×1080, 30 kare/sn, H.264, 121 MB, tek kadın sesi (ElevenLabs), gömülü altyazı. Sahne sahne içerik ve neyin sanal olduğu [tanitim_videosu/PLAN.md](../tanitim_videosu/PLAN.md)'de.

- **3B:** robotun ve deponun Blender modeli, robotun gerçek lazer verisi ve 27 Kasım haritası.
- **Gerçek çekim:** telefon videosu ve robotun kendi kamera kaydı. Arkalarına sanal raf yerleştirildi; "STOP" ve "GO" duvara sonradan yazıldı.
- **Etiketler:** sağlam, buruşuk ve yırtık etiket. Kareler projenin kendi okuyucusuyla (zxing-cpp) denendi: yırtık KL-4 13 karenin 13'ünde okundu, buruşturulan KL-2 açılınca okundu.
- **Ses:** okuma, müzik, efekt ve robotun gerçek yürüyüş sesi. Toplam −14,3 LUFS, tepe −1,3 dBFS.
- **Araştırma PDF'inden alınanlar:** etiketten robota geri çekilen açılış, durma sahnesinin gerçek hızda kalması, hızlandırılan yerlerde "Speed ×N", logodan önce müziğin susması, altyazı kuralları. 25 kare/sn ve yeni çekim isteyen öneriler uygulanmadı.

### Emre'nin istekleri (yeni sürümde de korunmalı)
- Uzun sürüşte ekranda "ELLE SÜRÜŞ" yazmasın.
- Kahverengi üstlü kişinin (kendisi) önüne geçince robotun durduğu sahne kullanılsın.
- Robotun parçaları artırılmış gerçeklikle anlatılsın: kör nokta, kameralar, yükselme düzeneği, plaka; sonra gerçek hâline dönsün.
- Çekimler amatör durmasın. Altyazı kurallı ama ilgi çekici olsun. Ses profesyonel kadın sesi olsun.
- Direğin yükselmesi için görüntü ters oynatılabilir.

### Dürüstlük sınırı
- Sürüş çekimleri **elle** yapıldı. "ELLE SÜRÜŞ" yazısı silindi, ama o görüntülerin üstüne "autonomous" yazılmadı. Emre bölümün otonom gibi gösterilmesini istemişti; bu kadarı yapılmadı ve kendisine söylendi. Otonomluğu 30 Kasım'daki gerçek tur anlatıyor.
- Robotun insan görünce durması gerçek; elle sürülürken engel koruması durdurdu.
- 30 Kasım turu bir kez yapıldı, başlangıca dönüş tamamlanmadı. O gün okunan kod telefon ekranındaki "Kutu-1"di; animasyonda bu yüzden "Label read" yazıyor.
- "20/20" ve "140/140" simülasyon sonucu; ekranda "Simulation" yazıyor.
- **"1.7 and 4.2 cm" neyi ölçüyor:** 25 Kasım'da laboratuvarda çıkarılan iki haritada başlangıca dönüş farkı, robotun kendi hesabıyla. Harita sahnesindeki 27 Kasım haritasına ait değil. Raporda da F3 satırında aynı sayılar var. 30 Kasım turunda göze varış farkı 2,4–6 cm idi; ses ise "within five centimetres" diyor. Hoca sorarsa böyle açıklanmalı, istenirse cümle yumuşatılabilir.

### Emre'nin onayını bekleyenler
1. Ses ve müzik. Yapay zekâ dinleyemedi; yalnız ses yüksekliği ölçüldü ve karışım yazıya geri dökülüp bütün kelimelerin anlaşıldığı görüldü.
2. Plaka: filmde 34 = Istanbul, FÇ = our advisor, 1911 = YTU founded yazıyor. FÇ'nin Furkan Çakmak olduğu yapay zekânın yorumu.
3. ElevenLabs'taki iki anahtar sohbete yazıldı; Emre panelden silip yenisini oluşturmalı. Mac'te `~/.config/elevenlabs/` altında dururlar, depoya ve sohbete yazılmaz.

### Dosyalar
| Yer | İçerik |
|---|---|
| `tanitim_videosu/cikti/` | `DepoGoz_Promo_EN.mp4` (git'e girmez), `.srt` altyazı, `DepoGoz_Cover.jpg` kapak |
| `tanitim_videosu/ses/`, `blender/`, `kurgu/` | Filmin betikleri; açıklaması PLAN.md'de |
| `tanitim_videosu/yardimci/` | Kamera hizalama, maske ve denetim betiklerinin **yedeği**. Çalışan kopya `var.nosync/tanitim/calisma/`; betikler oradan okur |
| `var.nosync/tanitim/` | 8 GB ara dosya: çizilmiş kareler, ses, veri. **Silmeyin**, yeniden çizmek uzun sürer |
| `IMG_1528.MOV` (4,6 GB) | Ana telefon çekimi. 334. saniyede Emre robotun önüne geçiyor |
| `depogoz-arayuz-20261226-021326-duzeltildi.mp4` | Aynı sürüşün kabin ekranı |
| `var.nosync/video/20261226-013340/` | Robotun ham kaydı; buruşuk etiket sahnesi buradan |

Bunlar git'te değil, yalnız Emre'nin Mac'inde. Uzun sürüşün (021326) ham kaydı ise Jetson'da `~/depogoz-veri/cekimler/` altında, Mac'e alınmadı.

### Küçük bir değişiklik nasıl yapılır
Python: `~/Desktop/şöbiyet/sobiyetech/.venv-demo/bin/python` (OpenCV, SciPy, NumPy kurulu). Kare almak için Playwright `~/Desktop/şöbiyet/iskur_system/node_modules` altından kullanılır; betikler yolu kendisi verir.

1. **Ekrandaki yazı:** `kurgu/sahne.js` içinde ilgili `s1`…`s10` işlevi. Deneme: `bash var.nosync/tanitim/calisma/bak.sh 92.5,93.0 dene.jpg` → `var.nosync/tanitim/kare/dene.jpg`.
2. **Seslendirme cümlesi:** `ses/metin.json`'u düzeltin, `python3 ses/okuma.py <yeni no> 27 .50` ile okutun (ElevenLabs hakkı harcar), `python3 ses/kes.py 2 s4e=5 <satır>=<yeni no>` ile kesin. Şu anki film 2 numaralı okuma, yalnız `s4e` satırı 5 numaradan. Süre değişirse `kurgu/zaman.py` içindeki `ILK`'i ayarlayın.
3. **Yeniden üretmek:** sırayla `kurgu/zaman.py`, `kurgu/veri_hazirla.py`, `ses/karistir.py`, `kurgu/altyazi.py cikti/DepoGoz_Promo_EN.srt`, `kurgu/render.sh son`, `kurgu/paketle.sh son <tam yol>/cikti/DepoGoz_Promo_EN.mp4`. Bu Mac'te 3–4 dakika sürüyor.
4. **Denetim:** `bash var.nosync/tanitim/calisma/son_denetim.sh <mp4>`.

Sahnelerin başladığı saniyeler: 0 · 17 · 23,6 · 35,4 · 71,6 · 89,5 · 97,9 · 105,4 · 117,8 · 133,6 · son 149.

## 4. Poster (bitti)

- **İçinde olması gerekenler:** proje adı, bölüm adı, ekip (Emre Erçin, Ömerhan Sancak), danışman (Asst. Prof. Dr. Furkan Çakmak), problem, çözüm fikri, beklenen etkiler, akış diyagramı, görsel anlatım, QR.
- **Biçim serbest:** okulun örnek şablonu zorunlu değil. Slaytta "sade ve vurucu" isteniyor. Kâğıt boyu bizde yazılı değil; baskıdan önce Emre'ye sorun.
- **Tasarım:** filmle aynı dil olsun: zemin `#0b0d10`, kırık beyaz `#f5f2ec`, tek vurgu turuncu `#f58220`; Archivo ve Barlow Condensed (`tanitim_videosu/kurgu/yazi/`).
- **Emre'nin sevmedikleri:** sahte duran 3B, çok yazı, kalın kutu ve çerçeve, kenarı renkli şeritli kutular, emoji, mor renk geçişi, parlama, her şeyin kart olması.
- **Eldeki görseller:** `IMG_1523`–`IMG_1526.JPG` (gerçek robot, 3840×2160), `DepoGoz_Cover.jpg`, `rapor_paketi/gorseller/` (15 resim), `var.nosync/tanitim/render/` (3B çizimler).
- **QR:** `backend/.venv` içindeki `zxingcpp` QR üretebilir. Bağlantı gelmeden gerçek gibi görünen bir QR koymayın.
- **Mekanizma:** tek etiket kamerası, tek hareketli kat; motor ipi tambura sarar, ip sabit katın tepesindeki makaradan döner, üst kat yükselir. Kamera yaklaşık 3 m'ye çıkıyor (telefon görüntüsünden ölçüldü, metreyle değil).

## 5. Rapor

**Yazılacak düzeltmeler ve hazır cümleler: [RAPOR_DUZELTMELERI_2026-12-26.md](RAPOR_DUZELTMELERI_2026-12-26.md).** 20 tur deneyi tek kamerayla yeniden koşuldu: 20/20, 140/140; video ve poster değişmedi.

- Kaynak: `final_rapor_overleaf/RDTemplate.tex`. Düzeltme listesi, resimlerin yeri ve sorulacaklar: `rapor_paketi/YAPAY_ZEKA_ISTEMI.md`. **İki klasör de git'te değil**, yalnız Mac'te.
- **En büyük sorun:** rapor üç kamera, üç Raspberry Pi ve iki hareketli kat anlatıyor. Robotta bir kamera, bir Pi ve bir hareketli kat var. Özetler de böyle.
- 11 yerde `% GÜNCELLENECEK` satırı var (250, 264, 526, 583, 625, 639, 846, 894, 960, 1090, 1114). 1114 video bağlantısı içindi, artık hazır: `\noindent Demonstration video: \url{https://youtu.be/Nlo7P7mAObs}` (rapora henüz yazılmadı).
- Raporda robotun gerçek fotoğrafı yok.
- Ölçümlü kapsamlı test yapılmadı; kapalı duran tablo açılmasın, sınırlama olarak yazılsın.
- Raporda GitHub bağlantısı var ama depo **özel**; hoca açamaz. Erişim verilip verilmeyeceğine ekip karar vermeli.

**Emre'ye sorulacaklar:** direğin kapalı ve açık boyu, kameranın en alt ve en üst yüksekliği, rölenin nasıl çözüldüğü (raporda "çözüldü" yazıyor, nedeni bizde yok), tek kamerayla maliyet tablosu, WP9'un durumu, haritadaki yol (raporda 55 m'lik koridor haritası, filmde 27 Kasım'ın 77 m'lik haritası).

## 6. Çalışma kuralları

- Emre ile **her zaman Türkçe** ve kısa konuşun; yalnız rapor, poster ve videonun içi İngilizce.
- Yapılmamış testi yapılmış gibi yazmayın; simülasyon ile gerçek robotu ayırın.
- Kendi kurallarımız: [AGENTS.md](../AGENTS.md). Commit biçimi `alan: ne yapıldı`; ardından `python3 araclar/commitleri_guncelle.py` ve `docs/commitler.js` için ayrı commit.
- Çalışma klasöründe Emre'nin commit'lenmemiş dosyaları var (`.claude/launch.json`, `docs/ARASTIRMA_PROMPTU_GEZINTI_VE_KONUM.md`, `mekanik/direk_sigma/`, fotoğraflar, rapor klasörleri). Sormadan commit'lemeyin, silmeyin.

## 7. İlk yapılacaklar

1. Emre'ye videoyu onaylayıp onaylamadığını ve plakanın anlamını sorun; düzeltme varsa yapın.
2. Video bağlantısını isteyin; beklerken posteri tasarlayın.
3. Posteri QR ile bitirip telefonla okutarak deneyin, baskı dosyasını (PDF) verin.
4. Raporun kimde olduğunu öğrenin, §5'teki düzeltmeleri yapın, video bağlantısını ekleyin.
5. Emre raporu Turnitin'e yüklesin. Günde 2 hak olduğu için ilk yüklemeyi 27 Aralık'a yetiştirin.
