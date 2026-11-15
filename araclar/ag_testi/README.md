# 4 Raspberry Pi + Orin Nano ağ testi

Soru: TP-Link router'ın 4 LAN portu ve 1 internet (WAN) portu var. Beşinci cihazı WAN portuna takıp hepsini haberleştirebilir miyiz?

**Kısa cevap: çoğu modelde evet ama varsayılan ayarla değil, ve modele bağlı.** Bu test, sizin router'ınızda hangisinin geçerli olduğunu ölçer.

| Router durumu | WAN'daki cihaz | Test kararı |
|---|---|---|
| Access Point modu, WAN köprülü | Diğerleriyle aynı ağda, her yön açık. En iyi sonuç | `TEK_AG` |
| Access Point modu, WAN devre dışı | Kimseye ulaşamaz | `YALITILMIS` |
| Normal router modu | Orin ona bağlanabilir, o Orin'e bağlanamaz (NAT) | `NAT_CEKME` |

TP-Link'in kendi belgeleri bu konuda her model için aynı şeyi söylemiyor. Operation Mode menüsü olan modellerde şansınız var. Yalnızca DHCP kapatarak "AP gibi" kullanılan modellerde (ör. TL-WR840N) WAN portu kullanım dışı kalır.

> **Portu kontrol edin:** "Internet" girişi küçük telefon soketiyse (RJ11, ADSL/VDSL modem) Ethernet kablosu takılamaz. Bu test yalnız RJ45 WAN portu için geçerlidir.

## Önce kameraları kontrol edin

Elinizdeki kameralar **B0388 Quad-Camera Kit**'in kameralarıysa Pi'ye doğrudan bağlanmaları büyük olasılıkla çalışmaz. Arducam bu kitteki kameraların özel sürüm olduğunu, saat sinyalini CamArray HAT'ten aldığını ve HAT olmadan kullanılamadığını belirtiyor. Bu düzen için tek tek satılan IMX519 modülleri gerekebilir. Ağ testi kameradan bağımsızdır; `--sahte-kamera` ile kamerasız da çalışır.

Bir Pi'de tek kamerayla şunu deneyin:

```bash
rpicam-hello --list-cameras
```

## Düzenek

```text
      Telefon hotspot (yalnız SSH ve yönetim, Wi-Fi)
        |        |        |        |        |
      pi1      pi2      pi3      pi4      orin
        |        |        |        |        |
      LAN1     LAN2     LAN3     WAN      LAN4
      -------- TP-Link router -------------
```

- Test ağı Ethernet'tir, yönetim Wi-Fi üzerinden sürer. Ethernet ayarı bozulsa bile cihazlara SSH ile ulaşırsınız.
- Bilgisayarınız için port kalmadığından router'a yalnız ayar yaparken bağlanın.
- Cihazları **router'ın Wi-Fi'ına bağlamayın**; ölçüm Ethernet yerine Wi-Fi'dan geçebilir.

| Cihaz | Port | `tek_ag` IP | `nat` IP |
|---|---|---|---|
| Router | | 192.168.50.1 | LAN 192.168.50.1, WAN 192.168.60.1 |
| orin | LAN4 | 192.168.50.10 | 192.168.50.10 |
| pi1, pi2, pi3 | LAN1-3 | 192.168.50.11-13 | 192.168.50.11-13 |
| pi4 | WAN | 192.168.50.14 | 192.168.60.14 |

## Malzeme

- 5 adet Cat5e veya Cat6 kablo, Pi 3 başına en az 5 V 2.5 A güç
- Her Pi ve Orin'de SSH ve `python3`
- Router'ın alt etiketindeki model ve donanım sürümü

## Kurulum

**1. Dosyaları kopyalayın.** Bu klasörü her cihaza gönderin. Kullanıcı adı ve IP'yi kendinize göre değiştirin:

```bash
scp -r araclar/ag_testi depogoz_fc@10.92.90.64:~/
```

```bash
scp -r araclar/ag_testi pi@PI1_WIFI_IP:~/
```

**2. Router'ı ayarlayın (`tek_ag`).** Bilgisayarı router'a bağlayıp yönetim sayfasını açın.

1. Router LAN IP'sini `192.168.50.1` yapın.
2. Operation Mode bölümünden **Access Point** modunu seçin. Menü yoksa modeliniz büyük olasılıkla bu testten `YALITILMIS` sonucu alır; doğrudan 5. adımdaki `nat` profiline geçin.
3. DHCP kapanırsa bilgisayarınıza elle `192.168.50.100/24` verin, yoksa yönetim sayfasına giremezsiniz.

**3. IP'leri atayın.** Her cihazda kendi adıyla bir kez çalıştırın:

```bash
cd ~/ag_testi && sudo bash ag_kur.sh pi1 tek_ag
```

Betik ayrı bir bağlantı profili ekler; varsayılan ağ geçidini değiştirmez. Yapılacakları görmek için `--kuru`, geri almak için `sudo bash ag_kur.sh geri` kullanın.

**4. Testi çalıştırın.** Her Pi'de ve Orin'de ajanı başlatın. Kamerasız ilk deneme için `--sahte-kamera` ekleyin:

```bash
python3 depogoz_ag.py ajan --ad pi1 --profil tek_ag --sahte-kamera
```

Ardından Orin'de ikinci bir SSH oturumundan:

```bash
python3 depogoz_ag.py test --profil tek_ag
```

Sonuç `ciktilar/<profil>_<zaman>/` altına yazılır: `rapor.md`, `sonuc.json` ve ilk turun kareleri.

**5. `TEK_AG` çıkmadıysa `nat` profilini deneyin.**

1. Router'ı normal router moduna alın, LAN IP `192.168.50.1` kalsın.
2. WAN'ı statik yapın: IP `192.168.60.1`, maske `255.255.255.0`, ağ geçidi `192.168.60.14`. DNS isterse `192.168.60.14` yazın.
3. Her cihazda IP'yi yeniden atayın ve ajanları `--profil nat` ile başlatın:

```bash
sudo bash ag_kur.sh pi4 nat
```

```bash
python3 depogoz_ag.py test --profil nat
```

WAN ağı bilerek farklıdır: LAN ile aynı alt ağı görürse router kendi LAN adresini değiştirebilir.

**6. Gerçek kamerayla çalıştırın.** Her Pi'de `/boot/firmware/config.txt` (eski sürümde `/boot/config.txt`) içinde `camera_auto_detect=0` yapın, `[all]` altına `dtoverlay=imx519` ekleyip yeniden başlatın. Otomatik odak için [Arducam'ın libcamera kurulumu](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/) gerekir. Ajanları `--sahte-kamera` olmadan başlatıp testi yineleyin.

Pi 3'ün belleği 1 GB olduğundan tam çözünürlük hata verebilir. Önce düşük çözünürlükle ayırın:

```bash
python3 depogoz_ag.py test --profil tek_ag --adim cek --cozunurluk 2328x1748
```

Kamera komutu `ag_ayar.json` içindeki `kamera.komut` alanındadır.

## Sonuçları okuma

| Çıktı | Anlamı | Yapılacak |
|---|---|---|
| `TEK_AG` | 5 cihaz tek ağda | Hız adımına bakın, düzen uygun |
| `NAT_CEKME` | Yalnız Orin'den Pi'ye bağlantı açılır | Orin kareleri çekerse çalışır; ROS 2 keşfi WAN'daki Pi'de beklenmemeli |
| `YALITILMIS` | WAN kullanılamıyor | Önce `pi4` ajan çıktısı ve port ışığına bakın, sonra `nat` |
| `LAN_SORUNU` | LAN'da bile erişim yok | Kablo, IP, ajan |
| Orin bağlantısı 100 Mbps | Router portu ya da kablo yetersiz | 4 Pi bu hızı paylaşır; gigabit port gerekir |
| TOPLAM yaklaşık 11 MiB/s | 100 Mbps darboğazı | Router veya switch değiştirin |
| Komut başlama farkı | Çekim komutlarının başlama farkı | **Pozlama eşzamanlılığını ölçmez**; odak süresi Pi'den Pi'ye değişir |

Referans değerler (kesin ölçüm değil): Pi 3B yaklaşık 11 MiB/s, Pi 3B+ yaklaşık 35 MiB/s verebilir. Orin'in portu gigabit değilse dört Pi'nin toplamı 11 MiB/s civarında kalır; 5 MB'lık dört kare yaklaşık 2 saniye sürer.

## WAN olmazsa

1. **5 portlu gigabit switch** (önerilen): ucuz, ayarsız ve her yön açık. Router'ı da aynı switch'e takabilirsiniz.
2. **Pi'lerden birini router Wi-Fi'ına almak:** ek donanım istemez, ama o kameranın aktarımı yavaş ve dengesiz olur.

## Bu test neyi sınamaz

- Hareket halindeki direkte kablo ve konnektör dayanımını
- Kameralar arası gerçek pozlama eşzamanlılığını
- Pi'lerin ortak güç kaynağından beslenmesini
- ROS 2 / DDS keşfini (`tek_ag` çıkarsa çalışması beklenir, `nat` için beklenmez)

## Öz sınama

Donanım olmadan 12 testi çalıştırır (ajanlar 127.0.0.x üzerinde gerçek TCP ile konuşur):

```bash
python3 test_depogoz_ag.py
```

Router, Pi ve kamera davranışı öz sınamada yoktur; bunları yalnız gerçek düzenek gösterir.

## Kaynaklar

- [TP-Link: Access Point ve Router modu farkı](https://www.tp-link.com/support/faq/2420/)
- [TP-Link forum: WAN portunu LAN olarak kullanma (BE550)](https://community.tp-link.com/en/home/forum/topic/851936)
- [Arducam: 16MP IMX519 kurulumu](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/)
- [Arducam forum: Quad-HAT kamerası HAT olmadan kullanılamaz](https://forum.arducam.com/t/imx519-quad-hat-mode-switching-and-faq/2399/5)
