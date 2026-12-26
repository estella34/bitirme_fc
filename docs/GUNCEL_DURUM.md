# DepoGöz: güncel durum (26 Aralık 2026)

> Kısa özet. Tarih sırasıyla her şey: [proje günlüğü](index.html) (içerik `docs/veri.js`). Kararlar: [KARARLAR.md](KARARLAR.md). İşi devralan için ayrıntı: [DEVIR_NOTU.md](DEVIR_NOTU.md). Riskler ve yapılacakların tamamı: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md).
> İlk sürümü 7 Ekim'de Emre yazdı; 16 Kasım'da yeniden yazıldı; 6 Aralık'ta robotun gerçek durumuna göre baştan güncellendi.

Proje: rafları kamerayla tarayıp koli etiketlerini (barkod / QR) okuyan, eksik ya da yanlış yerdeki koliyi 3B "dijital ikiz" üzerinde gösteren depo envanter robotu. Beyin Jetson Orin Nano; kamera robotun üstündeki direkte.

## Kısaca nerede kaldık

| Parça | Durum |
|---|---|
| Jetson Orin Nano | ✅ JetPack 6.2.1, sistem NVMe'de (K-003). Robotta çalışıyor; kod Mac'ten SSH ile gönderiliyor (Jetson GitHub'a erişemiyor), arayüz Mac'te derlenip kopyalanıyor (Jetson'da Node yok) |
| Jetson'daki yazılım sürümü | 🟡 Devir notuna göre robota en son **30 Kasım**'da gönderildi. 4–6 Aralık işleri (motor gücü kesilince duraklama, okuma süresi ölçümü, canlı okuma, tur bitişi, PDF rapor, `depogoz doctor`, KL koli kodu biçimi) **robotta yok**; gönderilince bu satır düzeltilmeli |
| Elle sürüş (klavye, ekran, kabin görünümü, PS4 kolu) | ✅ Robotta çalışıyor (19–22 Kasım). Firmware Arduino'ya yüklü, motor sürücü Pololu VNH5019 |
| Engel koruması (LiDAR + RealSense) | ✅ Robotta kullanılıyor; yerinde dönüşte süpürülen alana bakıyor, alçak engelleri 60 sn hatırlıyor (30 Kasım). Arka taraf kör, geri hız sınırlı |
| Haritalama ve haritada konum | ✅ Robotta çalıştı (25 Kasım'dan beri): enkodersiz, yalnız LiDAR ile 2B harita; kayıtlı haritada konum bulma ve izleme (K-019). Uzun, özelliksiz koridorda konum kayabiliyor |
| Otonom hedefe gidiş | ✅ Robotta çalıştı: haritada dokunulan yere A* ile gidiş, başlangıca dönüş (2–3 cm fark, göz ölçüsü). Harita değişiklik katmanı (K-023) robotta denenmedi |
| Koridor taraması (bir raf boyunca) | ✅ Robotta bir kez denendi (22 Kasım, 19,8 m, 33 çekim) |
| **Tam tur (bütün raflar, otonom)** | 🟡 **Robotta ilk kez 30 Kasım'da başarılı:** rafa gitti, göze 2,4–6 cm ile vardı, kodu okudu. Raflar haritaya iki köşeyle yerleştiriliyor (K-018), tur rafın önünden akarak gidiyor (K-020). Dönüşte röle düştüğü için başlangıca dönemedi (S-012) |
| Kamera | 🟡 **Şu an tek kamera:** kit kamerası (IMX519) CamArray HAT ile Raspberry Pi 4'te (Kamera 1, sağ yan, **RX3 kanalı**; 7 Aralık'ta RX2'nin kamerası/kablosu bozuk çıktı, RX1'in kablosu değiştirildi). Kit kameraları HAT'siz çalışmıyor (S-006, kesinleşti). Kamera 2–4 bağlı değil. Pi ajanı 1.2.1 robotta; 1.3.0 (süre ölçümü) kurulmadı |
| Kod okuma | 🟡 Robotta telefon ekranındaki QR %100 okundu. Kolilerde **Code 128** etiket kullanılacak (K-022), yalnız `KL-` + rakam koli sayılır (K-025), KL numarası ürünü gösterir, adet raf yüzündeki yerden sayılır (K-026, robotta denenmedi). Gerçek basılı etiketle okuma oranı ölçülmedi. Bir gözün okunması 24–30 sn sürüyor |
| Envanter, mutabakat, raporlar | ✅ Yazılımda tamam: stok içe aktarma, göz eşleme (raf etiketi / görev / stok listesi), eksik-fazla-yanlış yer, inceleme kuyruğu, CSV ve PDF tarama raporu, deney ölçümleri |
| Enkoder | ⏸ Pico ile sayım yazıldı ve masada doğrulandı (K-016) ama **danışman ilk aşamada istemedi, takılmadı**. Robot enkodersiz çalışıyor |
| ROS 2 + Nav2 (K-008 / K-013) | ⏸ Köprü ve paket depoda (`ros2/`), yalnız WSL'de sanal robotla denendi. **Robotta çalışan yol ROS'suz** (sunucunun kendi haritalama, konum ve gezinmesi). Bkz. K-013 "Fiilî durum" |
| Direk | 🟡 25 Aralık: en üstteki kısa kat çıkarıldı, Pi yeni en üst kata taşındı; kamera en üstte yaklaşık 3,1 m (videodan tahmin). Vinç motoru için Cihazlar sayfasına Yukarı / Aşağı / Dur eklendi (`ozellik/direk-dugmeleri`), gerçek motorda 26 Aralık'ta denendi; limit anahtarı yok. Ayrıntı: [DEVIR_NOTU.md](DEVIR_NOTU.md). Tasarım `ozellik/direk-sigma` dalında |
| Testler | ✅ 422 test; her push'ta GitHub Actions (Ubuntu, Python 3.10) testleri, ruff'u ve arayüz derlemesini çalıştırıyor |
| Raporlar | ✅ Ara Rapor 1 ve Ara Rapor 2 teslim edildi. Final: Turnitin son teslim 28 Aralık 2026 15:10 (duyuru; eski tarih 15 Ocak 2027 idi) |

## En önemli açık sorunlar

1. **Motor rölesi yerinde dönüşte düşüyordu (S-012); ekip 26 Aralık'ta çözüldüğünü bildirdi, tam turla yeniden denenmedi.** Eski kayıt: Akım 5,6 A'ya fırlıyor, röle kapanıyor, aynı anda sürüş kartı ve LiDAR'ın USB'si kopuyor. Donanım işi: röle ve USB hub'ı ayrı, kararlı bir hattan beslemek ya da 1000–2200 µF kondansatör, topraklama. Yazılım artık bunu görüp görevi duraklatıyor (4 Aralık; robotta yok).
2. **Okuma yavaş (göz başına 24–30 sn).** Süreyi parçalara ayıran ölçüm yazıldı (5 Aralık); robotta ölçülüp darboğaz bulunmalı (çekim, Wi-Fi aktarımı, çözme).
3. **Acil stop rölesi yazılımdan görülmüyor (S-011).** Rölenin yardımcı kontağı Arduino'ya bağlanmalı (`ESTOP_PIN`, yazılım hazır).
4. **R1 rafı kameranın altında.** Kamera ya da direk alçaltılmalı.
5. **Tek kamera bağlı.** Diğer üç kamera için Pi + HAT düzeni ve besleme (5,1 V) kurulmalı.

## Donanım şu an

Ayrıntı ve ölçüler: [donanim/DONANIM_ENVANTERI.md](donanim/DONANIM_ENVANTERI.md).

- **Jetson Orin Nano**, kabin arkasında; robot ağında `depogoz.local`.
- **Kamera:** Arducam IMX519 (16 MP, otomatik odak) kit kamerası → CamArray HAT → Raspberry Pi 4 (2 GB), modeme Ethernet; ajan `/opt/depogoz-cam`. Odak rafa uzaklıktan hesaplanıyor (K-021). Kamera 1 ~1,86 m yükseklikte, sağ yanda.
- **LiDAR:** Hokuyo UTM-30LX (270°, 30 m), önde, 57 cm yükseklikte; 12 V ile besleniyor.
- **Intel RealSense D435:** önde, 40 cm, 14,4° aşağı; engel koruması, alçak engeller ve ön görüş.
- **Sürüş:** 4 motor, skid-steer; Arduino Uno + Pololu Dual VNH5019. Motor hattında 12 V regülatör: tam güçte hız ~0,29–0,37 m/s. Otonom en çok 0,30 m/s (K-021).
- **Enkoder:** motorlarda var (Maxon, 1024 CPT), Pico ile sayılacak; takılmadı. **IMU yok.**
- **Acil durdurma:** uzaktan kumandalı röle + anahtar; yazılım göremiyor (S-011).
- **PS4 kolu:** Bluetooth ile Jetson'a eşli; L1 ölü adam anahtarı.
- **Batarya:** 6S LiPo; gerilim yazılımdan ölçülemiyor.

## Arayüzü açmak

Jetson ile aynı ağdaki bir bilgisayardan tarayıcıda `http://depogoz.local:8000` (port 80 yönlendirmesi kuruluysa yalnız `http://depogoz.local`). Adresi bulmak: [CALISMA_REHBERI.md](CALISMA_REHBERI.md) §2.

- **Giriş gerekir.** Hiç kullanıcı yokken ilk kurulum ekranı yönetici hesabını oluşturur. Parolalar depoda yazılı değildir; unutulursa Jetson'da `depogoz reset-password`.
- Roller: **izleyici** (görür, acil duruşa basabilir), **operatör** (sürer, görev başlatır, okur, incelemeyi sonuçlandırır), **yönetici** (ayarlar, depo düzeni, stok, kullanıcılar, API anahtarları, denetim kaydı).

Başlıca sayfalar: **Genel bakış**, **Dijital ikiz**, **Sürüş ve görev** (kabin görünümü, görevler, canlı okuma), **Haritalama** (harita çıkarma, konumlanma, hedefe gitme, rafları haritaya yerleştirme, harita değişiklikleri), **Taramalar** (ayrıntı, CSV, PDF rapor, yok sayılan kodlar, deney ölçümleri), **İnceleme**, **Envanter**, **Kameralar**, **Cihazlar**, **Robot** (gövde, bataryalar, sensör yerleri), **Okuma testi**, **Ayarlar**. Üst çubuktaki **ACİL DUR** her sayfadadır.

**3B sahneye bilgisayardan bakın:** Jetson'daki tarayıcı ekran kartını kullanamıyor, 3B sahne orada kasıyor.

### Araç yanınızda değilken (simülasyon)

```bash
cd backend && .venv/bin/depogoz serve --sim
```

Sanal robot, LiDAR ve kameralar gerçek sürücülerle aynı koddan geçer. **Genel bakış → Simülasyon turunu başlat** ile bütün depo taranır; senaryodaki kayıp, hasarlı ve yanlış yere konmuş koliler yakalanır. Simülasyon iyimserdir: raflar dolu gövde, motor düzgün.

### Jetson'da sağlık denetimi

```bash
depogoz doctor
```

Servis, API, disk, veritabanı, kameralar, sürüş kartı, LiDAR, RealSense ve her Pi tek komutta denetlenir; sorunlu satırın altında ne yapılacağı yazar. (4 Aralık sonrası sürümle gelir; Jetson'a gönderilince kullanılabilir.)

## Jetson'da dikkat edilecekler

- **Kodu göndermek** (Mac robot ağındayken, depo kökünden):
  ```bash
  git push ssh://depogoz_fc@depogoz.local/home/depogoz_fc/bitirme main:refs/remotes/mac/main
  ssh depogoz_fc@depogoz.local 'cd ~/bitirme && git merge --ff-only mac/main && git log --oneline -1'
  cd web && npm run build && rsync -a --delete dist/ depogoz_fc@depogoz.local:bitirme/web/dist/
  ```
  Sonra Jetson'da `sudo systemctl restart depogoz`. Servis dosyası değiştiyse yeniden kopyalanır ([robot/DEVREYE_ALMA.md](robot/DEVREYE_ALMA.md) §1).
- **Ubuntu'nun güncelleme penceresine güvenmeyin;** kamera sürücüsü NVIDIA çekirdeğinin yerine kurulu. Sistem dili İngilizce kalmalı (Türkçe "İ/ı" kurulumu bozmuştu).
- **Pi'nin gücünü çalışırken çekmeyin:** önce `sudo poweroff` ya da Jetson'ı güç tuşuyla kapatın (Pi'leri o kapatır). Bir SD kart böyle bozuldu.
- **Kalıcı günlük yok:** yeniden başlatınca eski kayıtlar gider (`/var/log/journal` açılabilir).
- **Kullanıcı:** `depogoz_fc`. Parola depoda yazılı değil.

## Donanım kararları (özet)

- **Kamera bağlantısı:** her kamera bir Pi'de, kare Jetson'a Ethernet/Wi-Fi ile; kod çözme Jetson'da (K-009, K-011). Kit kameraları HAT ister.
- **Kod okuma:** zxing-cpp; okunacak türler ayardan (Code 128), koli kodu biçimi `KL-\d+`, raf adres etiketleri göz adını taşır (K-015, K-022, K-025, K-026).
- **Gezinme:** sunucunun içinde LiDAR haritası + konum izleme + A* (K-018, K-019, K-020, K-023). ROS 2 + Nav2 köprüsü yedek olarak depoda.
- **Direk:** hedef 4 kademeli teleskopik alüminyum direk, motor JGY-370 12 V 6 RPM (12 Aralık alındı; ilk seçim 5840-31ZY stokta yoktu) + BTS7960, Dyneema ip (K-006); kontrolcüsü açık (K-010). Şimdilik sabit.
- **Kamera görüşü:** rafa 0,8–1,1 m (yazılımda varsayılan 0,90 m); Code 128 X ≈ 1,0 mm ile 0,9 m'den okunması hesaplandı, basılı etiketle doğrulanmadı.

## Kronoloji (özet)

| Tarih | Ne oldu |
|---|---|
| 12–13 Ekim | Jetson NVMe'ye taşındı (K-003); CamArray Jetson'da algılanmamaya başladı (S-004) |
| 2–5 Kasım | Ara Rapor 1 (ROS 2 + Nav2, K-008) |
| 15–16 Kasım | Donanım Pi düzeninde bağlandı (K-009); yazılım yeniden kuruldu: giriş, ayarlar, robot katmanı, simülasyon, firmware, Pi ajanı |
| 16–19 Kasım | Konumlama ve ROS 2 köprüsü (WSL'de sanal robotla); LiDAR Hokuyo UTM-30LX çıktı |
| 19 Kasım | İlk donanım denemesi: firmware yüklendi, dört teker döndü, LiDAR ve kol bağlandı |
| 21–23 Kasım | Kabin görünümü, kol tuşları, kit kamerası Pi 4 + HAT ile çalıştı, ilk koridor taraması (19,8 m) |
| 25 Kasım | Robotta ilk haritalar ve haritada otonom gidiş; enkoder Pico ile masada doğrulandı (K-016) |
| 26 Kasım | Danışman: ilk aşamada enkoder yok. Yazılım doğrudan `main`'de ilerliyor |
| 27–30 Kasım | Raflar haritaya (K-018), konum aramasında dal-ve-sınır (K-019), akarak tur (K-020), odak ve hız sınırları (K-021), Code 128 (K-022), harita değişiklik katmanı (K-023), stoktan göz bulma (K-024) |
| 30 Kasım | **Robotta ilk başarılı tam tur**; röle düşmesi (S-012) bulundu |
| 4–6 Aralık | Motor gücü kesilince duraklama, okuma süresi ölçümü, deney kaydı, canlı okuma, tur bitişi, PDF rapor, `depogoz doctor`, GitHub Actions, KL koli kodu biçimi (K-025), ürün adedi izdüşümle (K-026). Robotta denenmedi |

## Sıradaki işler

Sırası ve ayrıntısı: [DURUM_VE_PLAN.md](DURUM_VE_PLAN.md) §5.

1. Röle sorununu (S-012) donanımda çözmek.
2. Jetson'ı güncel `main`'e geçirmek, Pi ajanını 1.3.0'a yükseltmek, `depogoz doctor` ile denetlemek.
3. KL- Code 128 etiketlerini basıp tam turda okuma oranını ve göz başına süreyi ölçmek; darboğaza göre okumayı hızlandırmak.
4. Acil stop yardımcı kontağı, R1 için kamera yüksekliği, diğer kameralar.
5. Robotta izdüşümü denemek: kamera ölçülerini girip aynı KL'li kolilerin adedini kontrol (K-026). Kod: "bu göze git", direk hız zarfı.
6. Final raporu (15 Ocak 2027) için deney ölçümlerini toplamak (Taramalar → Deney ölçümleri).

## Kod ve belgeler

Bütün proje tek git deposunda (Jetson'da `~/bitirme`):
- `backend/`: sunucu (Python, FastAPI): kimlik, envanter, kod okuma, mutabakat, robot denetimi, haritalama ve gezinme, simülasyon
- `web/`: arayüz (React + three.js)
- `pi/`: Raspberry Pi kamera ajanı ve kurulum betiği
- `pico/`: enkoder sayacı (MicroPython)
- `firmware/`: Arduino Uno sürüş kartı firmware'i
- `ros2/`: ROS 2 köprüsü ve Nav2 ayarları (yedek yol)
- `jetson/`: servis dosyaları ve betikler
- `araclar/`: ağ testi, commit listesi üreticisi
- `mekanik/`, `prototipler/`: direk tasarımları, kabin görseli üretimi
- `docs/`: kararlar, durum, rehberler, proje günlüğü
