# Araştırma istemi: değişen ortamda harita güncelleme ve ulaşılamayan hedef

> 30 Kasım 2026'da hazırlandı. Derin araştırma aracına (Gemini / ChatGPT Deep Research vb.) `---` altından itibaren olduğu gibi yapıştırılır. Sonuç gelince özeti `docs/KARARLAR.md`'ye ve devir notuna işlenir.

---

Sen mobil robotlarda haritalama, yaşam boyu (lifelong) haritalama, değişiklik algılama ve yol planlama konusunda uzman bir araştırmacısın. Aşağıdaki robot için kaynaklı, güncel (2020–2026, özellikle 2024–2026) ve doğrudan uygulanabilir bir rapor istiyorum. Cevabı **Türkçe** yaz, teknik terimlerin İngilizcesini parantez içinde ver. Uydurma kaynak verme; bulamadığını "bulamadım" diye yaz. Üretici beyanlarını ve hakemli bulguları ayırt et.

## Sistem

- **Proje:** DepoGöz. Depo raflarındaki koli etiketlerini okuyan otonom envanter robotu, lisans bitirme projesi. 2 öğrenci, final 15 Ocak 2027.
- **Donanım:**
  - Jetson Orin Nano 8 GB (JetPack 6.2.1, Python 3.10, aarch64).
  - Hokuyo UTM-30LX 2B LiDAR: 270°, yerden 57 cm, arkada 90° kör dilim.
  - Intel RealSense D435: 40 cm yükseklikte, 14° aşağı eğik, öne bakıyor.
  - Kızaklı yönlendirmeli (skid-steer) 65×52 cm gövde, en çok ~0,3 m/s.
  - Tekerlek enkoderi ve IMU yok; konum yalnız LiDAR tarama eşleştirmesinden geliyor.
- **Yazılım (ROS yok; Python, NumPy, FastAPI):**
  - **Haritalama:** kendi 2B LiDAR SLAM'imiz: korelasyon araması, Gauss-Newton, döngü kapatma, poz grafiği. Çıktısı 5 cm'lik doluluk ızgarası (`harita.pgm`/`yaml`, ROS map_server biçimi).
  - **Konumlama:** kayıtlı haritada tarama-harita eşleştirme. Bütün haritada arama dal-ve-sınır (Cartographer yöntemi); kabul ışın ışın (oturan / kısa kalan / duvardan geçen ışın oranları); izlemede Cauchy ağırlıklı Gauss-Newton.
  - **Gezinme:** 10 cm ızgarada A*. Saniyede bir yeniden plan. 2 sn aynı yerde duran yeni engel maliyet haritasına geçici ekleniyor (LiDAR 2,5 sn, derinlik 8 sn sönümleme). Bilinmeyen alana girilmiyor. Hedefte 2 cm'lik hassas yaklaşma.
  - **Güvenlik:** gezinmeden bağımsız; hıza bağlı durma mesafesi, LiDAR + RealSense.
  - **Raflar:** depo düzeninden haritaya yerleştiriliyor; raf gövdeleri yasak alan.

## Sorunlar

1. **Harita donuk.** Haritalama sırasında orada duran sandalye, kutu ve masalar kayıtlı haritada sonsuza kadar duvar gibi kalıyor. Sonra kaldırılsalar da robot oradan geçmiyor, o noktaya hedef seçilemiyor. Bunun tersi de var: sonradan konan yeni eşya haritada yok (şu an yalnız birkaç saniyelik geçici engel olarak görülüyor).
2. **Hedef ulaşılamaz görünüyorsa robot hiç yola çıkmıyor.** Haritada dolu ya da bilinmeyen bir yer seçilince "yol yok" deyip duruyor. İstenen davranış: ulaşabildiği **en yakın noktaya** gitsin, giderken LiDAR ve RealSense ile bakıp yol açıldıysa asıl hedefe devam etsin, açılmadıysa açıklayıcı bir mesajla dursun.
3. **İstenen:** robot her dolaştığında "bu sabit bir şey değilmiş" ya da "burası artık dolu" bilgisini biriktirsin. Ama konumlama bozulmasın, harita kendi kendini zehirlemesin (konum kaydığında çift duvar oluşması vb.).

## Araştırılacaklar

### A. Yaşam boyu haritalama ve değişiklik algılama (2B doluluk ızgarası)
1. Kalıcı / yarı-statik / dinamik ayrımı yapan güncel yöntemler. Örnek olarak bildiklerim: Dual-Timescale NDT-MCL, Tipaldi vd. hücre başına HMM (dinamik doluluk ızgarası), slam_toolbox yaşam boyu kipi, ERASOR / Removert, STRATA, MTD-Map, Khronos. Hangileri 2B LiDAR ve tek robot için uygun?
2. Hücre başına kanıt biriktirme yöntemleri: log-odds, unutma katsayısı (decay / forgetting), kayan pencere oylama, SPRT, histerezis. Hangisi sahte değişikliği (gürültü, yürüyen insan) en iyi eler? Önerilen eşikler (kaç gözlem, kaç farklı açı, ne kadar süre).
3. **Işın izleme ile boşaltma (ray-casting free-space carving):** eskiden dolu hücrenin içinden ışın geçtiğinde "kalktı" kararı nasıl ve hangi güvenceyle verilir? Cam, ayna, ince bacaklı sandalye (57 cm'de yalnız bacak ya da oturak görünür), açık raf altı gibi tuzaklar.
4. **Katmanlı harita mimarisi:** konumlamada kullanılan kilitli "çapa" katmanı (duvarlar, raf dikmeleri) ile yol planlamada kullanılan "değişiklik" katmanının ayrılması. Konumlama hangi katmanı ne ağırlıkla kullanmalı?
5. **Güvenlik kapıları:** yalnız konum güveni yüksekken yazmak (hangi ölçütler: eşleşme oranı, Hessian / tekillik, duvardan geçen ışın), harita zehirlenmesini (drift poisoning) önleme, değişikliği ana haritaya operatör onayıyla işleme. Ticari sistemler (MiR, OTTO, SICK LiDAR-LOC, Locus, BrainOS) bunu nasıl yapıyor?
6. RealSense derinlik verisinin (alçak engeller) bu katmana katılması: yükseklik bandı, zemin ayıklama, 2,5B ızgara.

### B. Ulaşılamayan hedefte en yakın noktaya gitme ve keşif
7. Hedef dolu ya da bilinmeyen hücredeyken "en yakın erişilebilir hedef" seçimi: BFS / Dijkstra ile erişilebilir bölge, hedefe en yakın sınır (frontier). Nav2'de karşılığı nedir (ör. `GoalChecker`, `RemovePassedGoals`, `IsPathValid`, `navigate_to_pose` davranış ağaçları)?
8. Bilinmeyen alanı iyimser (optimistic) ya da kötümser (pessimistic) kabul etme; D* Lite / LPA* gibi artımlı yeniden planlama; sınır tabanlı keşif (frontier-based exploration). Bu hedef için hangisi uygun ve güvenli?
9. "Yol açıldı mı?" kararı: kaç saniye ya da kaç tarama boş görülünce açık sayılmalı, açılmadıysa ne kadar beklemeli, operatöre ne bildirilmeli?

### C. Bizim için öneri
10. Yukarıdakileri bizim kısıtlarımıza göre süz: ROS yok, Python/NumPy, Orin Nano'nun CPU'su, 5 cm ızgara, 2B LiDAR + öne bakan D435, enkoder ve IMU yok, ~6 hafta.
11. Somut tasarım öner:
    - veri yapısı (hangi katmanlar, hücre başına ne tutulur, diskte nasıl saklanır),
    - güncelleme kuralları ve eşikler,
    - konumlama ile planlamanın bu katmanları nasıl kullanacağı,
    - en yakın erişilebilir hedef algoritması,
    - test senaryoları: sandalye koy-kaldır, yürüyen insan, cam, konumu bilerek bozma.
12. Bu işi yapan açık kaynak kodlar varsa bağlantısıyla ver, Python'a uyarlanabilir parçaları belirt.

## Rapor biçimi

1. Yönetici özeti (en önemli 5 bulgu ve 5 öneri).
2. Her başlık için güncel durum → seçenekler tablosu (yöntem, olgunluk, 2B LiDAR'a uygunluk, hesap yükü, risk, kaynak) → bize öneri.
3. Önerilen mimari (katmanlar ve veri akışı).
4. Uygulama adımları (gün tahminiyle) ve test planı.
5. Tuzaklar listesi.
6. Kaynakça (bağlantılarla).
