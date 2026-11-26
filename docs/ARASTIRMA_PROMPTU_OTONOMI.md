# Araştırma istemi: otonom gezinme ve yapay zekâ ile algılama

> 26 Kasım 2026'da hazırlandı. Bir derin araştırma aracına (ChatGPT Deep Research, Gemini Deep Research, Claude Research, Perplexity vb.) olduğu gibi yapıştırılmak içindir. Sonuçlar gelince özeti `docs/KARARLAR.md`'ye ve devir notuna işlenir.

---

Sen mobil robotik, otonom gezinme (SLAM, konumlama, yol planlama, engelden kaçınma), robot güvenliği ve gömülü yapay zekâ (NVIDIA Jetson üzerinde algılama) konusunda uzman bir araştırmacısın. Aşağıda kendi robotumuzu ayrıntılı anlatıyorum. Senden bu sisteme özel, kaynaklı, güncel (özellikle 2023–2026) ve uygulanabilir bir araştırma raporu istiyorum. Cevabı **Türkçe** yaz; teknik terimlerin İngilizcesini parantez içinde ver.

## 1. Biz kimiz, ne yapıyoruz

- Yıldız Teknik Üniversitesi Bilgisayar Mühendisliği lisans bitirme projesi. 2 kişilik öğrenci ekibi, sınırlı bütçe. Final raporu ve sunumu **15 Ocak 2027**; yani yaklaşık 7 haftamız var.
- Proje adı **DepoGöz**: depo raflarında ürün sayımı yapan otonom mobil robot. Robot raf koridorlarında gezer, raf gözlerini kamerayla çeker, koli etiketlerindeki QR / barkod kodlarını okur, depo yönetim sistemindeki (WMS) stok kaydıyla karşılaştırır, uyuşmayanları (yanlış yerde koli, eksik, fazla, okunamayan) kanıt görüntüsüyle raporlar.
- Benzer ticari sistemler bildiğim kadarıyla: Dexory (yüksek direkli tarama robotu), Simbe Tally, Brain Corp, Badger, Bossa Nova, Pensa, Gather AI ve Corvus (dronlar). Bunları da araştır ve bizimle karşılaştır.

## 2. Donanım

- **Gövde:** yaklaşık 65 × 52 cm, 4 tekerlekli, kızaklı yönlendirme (skid-steer, her taraf birlikte döner). Teker çapı 18 cm. 4 Maxon DC motor, ~310:1 dişli; tam güçte ~0,3 m/s.
- **Motor sürüşü:** Arduino Uno + VNH5019 sürücüler. Firmware'de bekçi (watchdog), ölü adam anahtarı, acil stop var. Jetson ile USB seri, basit metin protokolüyle konuşuyor.
- **Ana bilgisayar:** NVIDIA Jetson Orin Nano, JetPack 6.2.1, Python 3.10, aarch64.
- **LiDAR:** Hokuyo UTM-30LX, 2B, 270° görüş, ~30 m menzil. Yerden ~57 cm yüksekte. Arkada 90°'lik kör dilim var, gövdedeki direk profilleri de bazı açıları kapatıyor.
- **Derinlik kamerası:** Intel RealSense D435 (IMU'suz), yerden ~40 cm, 14° aşağı eğik, öne bakıyor. LiDAR yüksekte durduğu için alçak engelleri yalnız bu görüyor.
- **Raf kameraları:** Raspberry Pi 4 + Arducam CamArray HAT + Sony IMX519 (16 MP, otomatik odak), en çok 4 kamera. Pi ağ üzerinden çekim yapıp Jetson'a gönderiyor.
- **Teleskopik direk (yapım aşamasında):** sigma alüminyum profillerden; kapalıyken ~2 m, açıkken **6 m**. Raf kameraları bunun üstünde yükselecek. Açıkken de sürmek istiyoruz.
- **Enkoder:** motorlarda var (1024 CPT), Raspberry Pi Pico ile sayan yazılım hazır. Ama **danışmanımız ilk aşamada enkoder istemedi**, takılı değil. **IMU yok.** Yani tekerlek odometrisi yok; konum yalnız LiDAR'dan (ve isteğe bağlı RealSense'ten) geliyor.
- **Batarya:** LiPo (6S / 4S), gerilim şu an ölçülemiyor.

## 3. Yazılım: şu an ne var, nasıl çalışıyor

- **Sunucu:** FastAPI (Python). **Arayüz:** React + TypeScript + three.js; operatör "sürüş kabini" görünümü (oyun kolu, kamera, radar, harita), 3B dijital ikiz ve simülasyon kipi var.
- **ROS kullanmıyoruz (şimdilik).** Başta ROS 2 Humble + Nav2 kararı almıştık. Sonra robot denetim katmanını kendi Python sunucumuzun içine yazdık. Haritaları ROS map_server biçiminde (pgm + yaml) kaydediyoruz, Nav2'ye geçiş kapısı açık. Bu kararın doğru olup olmadığını da değerlendir.
- **Haritalama (SLAM), kendi yazdığımız, yalnız numpy:** tarama eşleştirme (kaba korelasyon araması + Hector SLAM benzeri Gauss-Newton ince ayar), doluluk ızgarası (log-odds, 5 cm), anahtar kareler, bitince döngü kapatma + poz grafiği optimizasyonu. Odometri yoksa sabit hız tahmini kullanılıyor. Robotta laboratuvarda (~9 × 12 m) çalıştı: 22 m turda başa dönüş hatası ~2–4 cm. Simülasyonda bilinen zayıflık: özelliksiz düz koridorda enkodersiz konum metrelerce kayıyor.
- **Kayıtlı haritada konumlama:** tarama-harita eşleştirme. Başlangıçta bütün haritada global arama yapılıyor; benzer yerler ayırt edilemezse operatörden ipucu isteniyor. AMCL yok.
- **Otonom gidiş (yol planlama ve izleme):** 10 cm ızgarada A* (duvara yaklaşmak pahalı, bilinmeyen yere girilmez), saniyede bir yeniden planlama. 2 sn aynı yerde duran yeni engel maliyet haritasına ekleniyor ve robot çevresinden dolanıyor; yürüyen insanda yavaşlayıp bekliyor. Yol izleyici pure pursuit benzeri. Büyük açıda yerinde dönüyor; dönmeden önce gövde dikdörtgeninin süpüreceği alanı kontrol ediyor, dönemezse 10–20 cm ileri / geri kıpırdıyor. Geri yalnız LiDAR arkayı görüyorsa gidiyor, yani gerçek robotta neredeyse hiç. Varış toleransı 12 cm; başlangıca dönüşte 2–3 cm sapma gözlendi; hassas yanaşma üzerinde çalışılıyor.
- **Güvenlik katmanı (gezinmeden bağımsız):** gidilen yöndeki koridorda LiDAR + derinlikten en yakın engel; 0,90 m'de yavaşlama, 0,35 m'de durma. Sensör verisi kesilirse otonom durur; RealSense kesilirse otonom gidiş durur. Acil stop, bekçi, ölü adam anahtarı var.
- **Etiket okuma:** QR / barkod çözme, bozuk etiket dayanıklılık testleri, raf gözüne eşleme. Raflar ile harita arasında hizalama henüz yok.

## 4. Senden istediklerim (her başlıkta güncel durum + bize öneri)

### A. Sistemin sınıflandırılması
1. Bizimki literatürde ve sektörde tam olarak ne tür bir sistem? (AMR, envanter / raf tarama robotu, mobil manipülasyonsuz algılama platformu vb.)
2. Benzer ticari ve akademik sistemler hangi sensörleri, hangi otonomi yığınını kullanıyor? Yüksek direkli tarayıcılar (ör. Dexory) direk sallanması, devrilme ve hız sınırını nasıl çözüyor?

### B. Otonom gezinme algoritmaları (klasik yığın)
3. **SLAM:** 2B LiDAR için bugün en çok kullanılan ve bakımı süren çözümler (slam_toolbox, Cartographer, Hector SLAM, KISS-ICP, GMapping'in durumu vb.). Bizim kendi yazdığımız numpy SLAM'e göre artıları ve eksileri ne? Odometrisiz kullanımda hangisi daha sağlam?
4. **Konumlama:** AMCL ve tarama-haritaya eşleştirme yaklaşımları; konumun kaybolup geri bulunması (global localization, kidnapped robot).
5. **Odometrisiz çalışma:** tekerlek odometrisi ve IMU yokken düz, özelliksiz depo koridorlarında kaymayı ne azaltır? LiDAR odometrisi, görsel odometri (D435 ile), ucuz bir IMU eklemek (BNO085, ICM-42688 vb.), sensör füzyonu (robot_localization EKF / UKF). Enkoder takmanın gerçek kazancını sayılarla anlat; danışmana sunabileceğimiz gerekçeler neler?
6. **Yol planlama:** A*, Theta*, Smac Hybrid-A*, Smac Lattice, NavFn; kızaklı yönlendirmeli (skid-steer) dikdörtgen gövde için hangisi uygun? Ayak izi (footprint) tabanlı çarpışma kontrolü nasıl yapılıyor?
7. **Yol izleme / yerel denetleyici:** Pure Pursuit, Regulated Pure Pursuit (RPP), DWB / DWA, TEB, MPPI, Rotation Shim. Dar raf koridorunda, insanların olduğu ortamda hangisi daha iyi? MPPI'yi Orin Nano kaldırır mı?
8. **Takılma ve kurtarma davranışları:** geri çekilme, yerinde dönme, bekleme, yeniden planlama; Nav2 davranış ağaçları (behavior tree) bu işi nasıl yapıyor? Arkası kör bir robot güvenli geri gitmeyi nasıl çözer (haritadan bilme, robotun az önce geçtiği iz, arka ultrasonik / ToF sensör, ikinci LiDAR)?
9. **Maliyet haritası ve dinamik engeller:** voxel katmanı, Spatio-Temporal Voxel Layer (STVL), derinlik kamerasıyla alçak engel ve zemin çıkarma, cam ve parlak yüzey sorunları, insan takibi ve tahmini.
10. **Hassas yanaşma:** raf önünde santim düzeyinde durma; AprilTag / ArUco, raf dikmelerini LiDAR'la algılayıp hizalanma, son metre için ayrı denetleyici. Bunların doğruluk rakamları.
11. **ROS 2 / Nav2'ye geçmeli miyiz?** Güncel sürümler (ROS 2 Humble / Jazzy / sonrası, Nav2'nin son sürümü), Jetson Orin Nano + JetPack 6'da kurulum durumu, Python 3.10 kısıtı. Kendi yığınımızda kalmanın ve geçmenin artıları / eksileri; 7 haftalık süre için gerçekçi öneri.

### C. Yapay zekâ ile algılama (en çok merak ettiğimiz kısım)
12. **Nesne algılama ve bölütleme:** YOLO'nun güncel sürümleri (v8, v11 ve sonrası), RT-DETR, SAM 2 vb. Depoda insan, forklift, palet, koli, raf dikmesi, yerdeki küçük engel algılama. Orin Nano'da TensorRT ile gerçek kare hızları (FPS) ve gecikmeler.
13. **Açık sözlüklü (open-vocabulary) algılama:** YOLO-World, Grounding DINO, OWLv2; "yerdeki kablo", "devrilmiş koli" gibi eğitmeden algılama. Gerçekte ne kadar güvenilir?
14. **Tek kameradan derinlik:** Depth Anything v2 vb. RealSense'i tamamlar mı?
15. **Anlamsal haritalama (semantic mapping):** haritaya "raf", "koridor", "insan bölgesi" etiketleri eklemek; raf yerleşimini haritaya otomatik oturtmak.
16. **NVIDIA ekosistemi:** Isaac ROS (cuVSLAM, nvblox, Isaac Perceptor), DeepStream, TensorRT; Orin Nano'da hangileri çalışıyor, ne kadar kaynak yiyor? ROS'suz kullanılabiliyorlar mı?
17. **Öğrenen gezinme ve temel modeller:** ViNT, NoMaD, GNM gibi gezinme temel modelleri; görsel dil modelleri (VLM) ve görsel-dil-eylem (VLA) modelleri; Jetson'da çalışan küçük VLM'ler (ör. Qwen2.5-VL, Llama 3.2 Vision, NanoVLM). Bunlar bugün endüstride **gerçekten** kullanılıyor mu, yoksa araştırma aşamasında mı? Güvenlik açısından kontrol döngüsüne konmalı mı, yoksa yalnız üst düzey görev ve açıklama için mi kullanılmalı?
18. **LLM ile görev ve rapor:** operatörün doğal dille görev vermesi ("3. koridoru tara"), tutarsızlık raporunu doğal dille özetleme; bunun güvenli ve profesyonel mimarisi (LLM yalnız plan üretir, doğrulayıcı katman ve güvenlik katmanı her zaman üstte).
19. **Etiket okuma için yapay zekâ:** uzaktan ve hareket halinde QR / barkod / metin (OCR) okuma; etiketin yerini YOLO ile bulup kırpıp çözme, süper çözünürlük, bulanıklık giderme, PaddleOCR vb. 6 m yükseklikte raf gözü için kamera ve odak seçimi.

### D. Güvenlik ve standartlar
20. Otonom mobil robotlar için standartlar: ISO 3691-4, ANSI/RIA R15.08, IEC 61508 / ISO 13849 (işlevsel güvenlik), güvenlik sertifikalı LiDAR'lar ve koruma alanları. Bir öğrenci projesinde bunlardan neyi uygulayabiliriz, sunumda neyi göstermeliyiz?
21. Yapay zekâ çıktısının güvenlik zincirindeki yeri: algılayıcı ağ yanılırsa ne olur? Klasik, belirlenimci (deterministic) güvenlik katmanı ile yapay zekâ katmanı nasıl ayrılmalı?
22. 6 m direkle sürüşte devrilme, ivme ve hız sınırı, direk açıkken güvenli hız hesabı.

### E. Test, simülasyon, ölçüm
23. Gezinme başarımı nasıl ölçülür: varış hassasiyeti, başarı oranı, çarpışma, takılma, süre, kapsama. Literatürdeki ölçütler ve deney düzenleri.
24. Simülasyon: Gazebo (yeni Gz), Isaac Sim, Webots; simülasyondan gerçeğe geçiş (sim-to-real) sorunları. Bizim kendi Python simülasyonumuz yeterli mi?

## 5. Dikkat etmeni istediğim kurallar

- **Güncel ol:** her araç, kütüphane ve model için son sürümü ve tarihini yaz. Bakımı bırakılmış olanları belirt (ör. ROS 1 paketleri).
- **Kaynak göster:** her önemli iddiaya kaynak ver (makale, resmî belge, GitHub deposu, ürün sayfası). Bulamadığın bir şeyi uydurma; "bulamadım" ya da "emin değilim" de.
- **Kanıt düzeyini ayır:** "endüstride yaygın", "akademide umut verici", "deneysel / gösteri düzeyi" diye etiketle.
- **Bizim kısıtlarımıza göre süz:** Jetson Orin Nano (8 GB), Python 3.10, 2B LiDAR + D435, enkodersiz ve IMU'suz başlangıç, 7 hafta, 2 öğrenci, düşük bütçe. Orin Nano'da çalışmayacak ya da 7 haftaya sığmayacak şeyleri açıkça söyle.
- **Somut ol:** "şunu kullanın" demekle kalma; neden, beklenen kazanç (mümkünse sayıyla), riski, kurulum zorluğu ve kabaca kaç günlük iş olduğunu yaz.

## 6. Rapor biçimi

1. **Yönetici özeti** (1 sayfa): bizim için en önemli 5 bulgu ve 5 öneri.
2. **Sistemimizin sınıflandırılması** ve benzer sistemlerle karşılaştırma tablosu.
3. **Her başlık için:** güncel durum → seçenekler tablosu (yöntem, olgunluk, Orin Nano'da çalışır mı, gereken sensör, zorluk, kaynak) → bize öneri.
4. **Öncelikli yol haritası:** "7 haftada yapılmalı", "final sonrasına kalabilir", "yapmayın" diye üç liste.
5. **Danışmana sunulacak gerekçeler:** enkoder / IMU, ROS 2'ye geçiş ve yapay zekâ kullanımı için kısa, kaynaklı argümanlar.
6. **Sık yapılan hatalar ve tuzaklar** listesi (ör. odometrisiz koridor kayması, kör arka, camlar, LiPo güvenliği, Jetson ısınması ve güç kesintisi).
7. **Kaynakça** (bağlantılarla).
