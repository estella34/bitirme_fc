# Sürüş kartı firmware'i (Arduino Uno)

> **Durum (16 Kasım 2026):** Firmware'in **aynı kaynak dosyası** bilgisayarda derlenip Jetson tarafındaki gerçek sürücüyle konuşturuldu (el sıkışma, rampa, bekçi, üç sürücü türünün pin mantığı; `backend/tests/test_firmware.py`, 10 test). **AVR için derlenmedi ve gerçek karta hiç yüklenmedi**: geliştirme bilgisayarında AVR derleyicisi çalıştırılamadı. İlk yüklemede derleme uyarısı ya da hatası çıkarsa buraya not düşün.
> İlgili kararlar: [K-010 ve K-014](../docs/KARARLAR.md). Sahada sıralı deneme: [docs/robot/DEVREYE_ALMA.md](../docs/robot/DEVREYE_ALMA.md).

Araç direksiyonsuzdur (skid-steer): dört motor, iki motor sürücü. Bir sürücü **sol** iki motoru, diğeri **sağ** iki motoru sürer; dönüş iki tarafın hız farkıyla yapılır. Arduino Uno, Jetson'dan USB üzerinden gelen sol/sağ görev oranını sürücülere PWM olarak verir.

Hız ve konum hesabı, engel koruması ve görevler Jetson'dadır. Kart yalnız "kas"tır, ama kendi güvenlik ağı vardır: Jetson susarsa (kablo çıktı, yazılım çöktü) motorları kendisi durdurur.

| Dosya | İçerik |
|---|---|
| [surus/surus.ino](surus/surus.ino) | Firmware. Düzenlemeniz gerekmez |
| [surus/config.h](surus/config.h) | **Donanıma göre ayarlanan tek dosya:** sürücü türü, pinler, isteğe bağlı donanım |
| [host_test/](host_test/) | Firmware'i bilgisayarda derleyen küçük Arduino benzetimi (kartsız test için) |

## 1. Güvenlik

- İlk denemeleri **tekerler havadayken** yapın (aracı takoza alın).
- Donanımsal acil durdurma (röle) elinizin altında olsun. Yazılımdaki durdurmalar onun yerini tutmaz.
- Motor gücünü (batarya) en son bağlayın; önce yalnız USB ile kartın yanıt verdiğini görün.
- Sürücünün gerilim sınırını bataryayla karşılaştırın. Ara rapora göre batarya 6S LiPo'dur: tam doluyken **25,2 V**. Örnek: IBT-2 (BTS7960) kartlarının üstünde çoğunlukla 6–27 V yazar; L298N kartlarında 12 V'un üstünde 5 V regülatör köprüsü çıkarılmalıdır. Kendi kartınızın değerini doğrulayın.

## 2. `config.h`: sürücü türünü ve pinleri seçin

Sürücü kartının modeli henüz belli değil (donanım envanterinde `?`). Kartın üstündeki yazıya ve giriş pinlerinin adlarına bakın:

| Kartta gördüğünüz girişler | `DRIVER_STYLE` | Örnek kartlar |
|---|---|---|
| `RPWM`, `LPWM`, `R_EN`, `L_EN` | `STYLE_BTS7960` (varsayılan) | BTS7960 / IBT-2 |
| `IN1`, `IN2`, `ENA` (+ `IN3`, `IN4`, `ENB`) | `STYLE_L298N` | L298N, L293D, TB6612 |
| `PWM`, `DIR` | `STYLE_PWM_DIR` | Cytron MD10C / MDD10A, DRV8871 kartları |

`MOTOR_CHANNELS` 2 kalır (her sürücü bir tarafın iki motorunu birlikte sürer). 4 yalnız her motorun ayrı kanalı varsa kullanılır.

Varsayılan pinler (`config.h`'daki tablolar; kablolamanız farklıysa tabloyu değiştirin):

**BTS7960, 2 kanal (varsayılan)**

| Sürücü girişi | SOL sürücü | SAĞ sürücü |
|---|---|---|
| `RPWM` | D9 | D3 |
| `LPWM` | D10 | D11 |
| `R_EN` + `L_EN` (birbirine bağlı) | D7 | D8 |
| `VCC` | Arduino 5V | Arduino 5V |
| `GND` | Arduino GND | Arduino GND |
| `R_IS`, `L_IS` | boş | boş |

**L298N türü, 2 kanal**

| Sürücü girişi | SOL | SAĞ |
|---|---|---|
| `IN1` / `IN3` | D7 | D12 |
| `IN2` / `IN4` | D8 | D4 |
| `ENA` / `ENB` (köprüleri çıkarın) | D9 | D10 |

**PWM + DIR, 2 kanal**

| Sürücü girişi | SOL | SAĞ |
|---|---|---|
| `PWM` | D9 | D10 |
| `DIR` | D7 | D8 |

Kurallar:

- Uno'da PWM verebilen pinler 3, 5, 6, 9, 10 ve 11'dir. **0 ve 1** (USB seri hattı) ile **13** (açılışta önyükleyicinin yakıp söndürdüğü LED) kullanılmaz.
- Arduino GND'si ile sürücülerin GND'si **ortak** olmalıdır.
- Kart sıfırlanırken pinleri boşta kalır. Sürücünün enable girişi ile GND arasına 10 kΩ direnç takmak, açılışta motorun kıpırdamasını önler.
- Bir taraf ters dönüyorsa kabloyu sökmeniz gerekmez: tablodaki son değeri (`invert`) `true` yapın ya da DepoGöz'de **Ayarlar → Robot ve sürüş → Sol / Sağ yönü ters çevir** kutusunu işaretleyin.

İsteğe bağlı donanım (`config.h` §4):

| Ayar | Ne zaman | Bağlantı |
|---|---|---|
| `ENCODERS 1` | Enkoderler motorlara takılınca | sol A → A1, sol B → A2, sağ A → A3, sağ B → A4; besleme 5 V. DepoGöz'de **Enkoder sayımı**nı da girin |
| `BATTERY_PIN A0` | Batarya gerilimi izlenecekse | Gerilim bölücünün orta ucu (ör. 47 kΩ + 10 kΩ, `BATTERY_DIVIDER 5.7`). Pine 5 V'tan fazlası gelmemeli |
| `ESTOP_PIN A5` | Acil stop rölesinin boş bir yardımcı kontağı varsa | Kontak pin ile GND arasına. Açılınca kart durur ve Jetson'a bildirir |

> **Önerilen iyileştirme:** Şu an acil stop rölesi yalnız motor gücünü kesiyor ve yazılım bunu göremiyor. Yardımcı kontak `ESTOP_PIN`'e bağlanırsa arayüz "acil duruş basıldı" bilgisini gösterir, görev duraklar ve konum tahmini bozulmaz.

## 3. Yükleme

Yüklemeden önce DepoGöz servisini durdurun; seri portu o tutar.

```bash
sudo systemctl stop depogoz
```

**Arduino IDE ile:** `firmware/surus/surus.ino` dosyasını açın (`config.h` ikinci sekmede görünür). Araçlar → Kart: *Arduino Uno*, Araçlar → Port: kartın portu, sonra **Yükle**.

**Komut satırından (`arduino-cli`), Jetson'da ya da bilgisayarda:**

```bash
arduino-cli core install arduino:avr
```

```bash
arduino-cli compile --fqbn arduino:avr:uno firmware/surus
```

```bash
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:avr:uno firmware/surus
```

Portu bulmak için `arduino-cli board list` ya da `depogoz ports`. CH340 çipli klon kartlar `/dev/ttyUSB0` olarak görünür. Bitince servisi yeniden başlatın:

```bash
sudo systemctl start depogoz
```

## 4. Kartı tek başına denemek

Arduino IDE'nin Seri Monitör'ünü açın: **115200 baud**, satır sonu **"Yeni satır"**. Kart açılınca kimliğini yazar, sonra saniyede 20 telemetri satırı (`T …`) akar.

| Yazın | Beklenen |
|---|---|
| `I` | `ID depogoz-surus 1.0.0 style=1 enc=0 motors=2*…` |
| `E 1` | `OK E` (sürücüler devrede) |
| `M 200 200` | İki taraf ileri, yavaşça döner; **0,4 saniye sonra kendiliğinden durur** (bekçi). Bu beklenen davranıştır |
| `M 200 -200` | Sol ileri, sağ geri |
| `S` | `OK S`, hemen durur |
| `E 0` | Sürücüler devre dışı |

Satır sonundaki `*HH` sağlamadır. Elle denemede yazmanız gerekmez (`REQUIRE_CHECKSUM 0`); Jetson her satırı sağlamalı yollar.

## 5. Jetson ile

1. `depogoz ports` kartı listeler (ör. `2341:0043 arduino`). Port adı takılma sırasına göre değişir; DepoGöz kartı USB kimliğinden ve el sıkışmadan bulur.
2. **Cihazlar** sayfasında "Sürüş kartı" firmware sürümüyle görünür.
3. **Ayarlar → Robot ve sürüş → Sürüş kartı (Arduino):** yön çevirme, sol/sağ değiştirme, en küçük PWM, komut zaman aşımı. Jetson bağlanınca `minpwm` ve `timeout` değerlerini karta kendisi yollar; `config.h`'daki değerler yalnız açılış değeridir.

Sıradaki adımlar (yön denetimi, en küçük PWM ayarı, bekçi testi): [docs/robot/DEVREYE_ALMA.md](../docs/robot/DEVREYE_ALMA.md) §3.

## 6. Protokol

115200 baud, satır tabanlı ASCII, her satır `\n` ile biter. İsteğe bağlı sağlama: `<yük>*HH` (HH = yükteki baytların XOR'u, onaltılık).

| Jetson → kart | Anlamı |
|---|---|
| `I` | Kimlik sorgusu |
| `E <0\|1>` | Sürücüleri devreden çıkar / devreye al (açılışta devre dışı) |
| `M <sol> <sağ>` | Hedef görev oranı, binde: −1000…1000. En geç `timeout` ms'de bir yinelenmeli |
| `S` | Hemen dur (rampasız) |
| `C <ad> <değer>` | Ayar: `minpwm` (0–200), `ramp` (binde/sn), `timeout` (ms) |
| `R` | Enkoder sayaçlarını sıfırla |
| `P` | Yoklama → `PONG` |

| Kart → Jetson | Anlamı |
|---|---|
| `ID depogoz-surus <sürüm> style=<n> enc=<0\|1> motors=<n>` | Açılışta ve `I`'ya yanıt |
| `T <ms> <sol> <sağ> <encL> <encR> <mV> <bayrak> [<mA sol> <mA sağ> <tepe sol> <tepe sağ>]` | 20 Hz telemetri: uygulanan görev oranı, enkoder sayaçları, batarya, bayraklar. Son dört alan yalnız VNH5019'da (sürüm ≥ 1.1.0): kalkanın akım çıkışları A0/A1'den motor akımı (mA, ortalama ve aralıktaki tepe; ±%10–20) |
| `OK <komut>` / `ERR <kod> <açıklama>` / `PONG` | Yanıtlar |

Bayraklar (bit): 1 etkin · 2 bekçi tetiklendi · 4 acil stop girişi · 8 sürücü arızası.

Durdurma güvencesi üç katmanlıdır; herhangi biri tek başına motorları durdurur: (1) Jetson'daki denetim döngüsü taze komut gelmeyince hedefi sıfırlar, (2) seri sürücü karta sıfır yollar, (3) kart `timeout` içinde `M` gelmezse kendi bekçisiyle durur.

Protokolün Jetson tarafı: [backend/envanter/robot/protocol.py](../backend/envanter/robot/protocol.py) ve [drive.py](../backend/envanter/robot/drive.py).

### Direk kartı (`firmware/direk`)

Direğin vinç motoru **ayrı bir Uno**'dadır (BTS7960: D7 `R_EN`, D8 `L_EN`, D9 `RPWM`, D10 `LPWM`). Aynı seri biçimi kullanır: `M <-255..255>` (+ yukarı; 0,6 sn'de bir yinelenmezse durur), `S`, `I`; yanıtlar `ID depogoz-direk <sürüm>` ve `D <ms> <güç> <bekçi>`. **Limit anahtarı yok; motor uçta kendiliğinden durmaz.**

Yükleme **Jetson'dan**, 12 V kapalıyken. Betik kartların kimliğine bakar ve yalnız direk kartına yükler; sürüş kartına yazmaz. İnternet gerekmez (`arduino-cli` Jetson'da kurulu). Kartları yalnız listelemek için sona `--bak` ekleyin.

```bash
sudo systemctl stop depogoz
sudo -u depogoz_fc -g dialout -H ~/bitirme/backend/.venv/bin/python ~/bitirme/jetson/scripts/direk_yukle.py
sudo systemctl start depogoz
```

Düğmeler: **Cihazlar → Direk motoru denemesi** ve sürüş kabinindeki YUKARI (Ğ) / AŞAĞI (Ü) anahtarları. Kart yalnız bunlardan biri açıkken aranır. Klon Uno'nun CH340 sürücüsü Jetson'a elle kuruldu (`~/surucu-ch341/kur.sh`); çekirdek güncellenirse yeniden derlenmeli. Yön tersse **Ayarlar → Robot ve sürüş → Direk yönünü ters çevir**. `firmware/direk_test` yalnız Seri Monitör'den elle deneme içindir, Jetson onu tanımaz.

## 7. Kartsız test

Firmware, küçük bir Arduino benzetimiyle bilgisayarda derlenir ve testler ona gerçek seri sürücüyle bağlanır:

```bash
cd backend && .venv/bin/python -m pytest -q tests/test_firmware.py
```

Testler `firmware/host_test/build.sh` ile `surus.ino`'yu derler; C++ derleyicisi (`c++`) gerekir, yoksa testler atlanır. Kapsam: açılış ve yanıtlar, açılışta devre dışı olma, rampa ve en küçük PWM, bekçi, anında durma, ayar sınırları, uzun satır, üç sürücü türünün pin mantığı ve Jetson sürücüsüyle uçtan uca konuşma.

Benzetimin kapsamadıkları: gerçek PWM zamanlaması, enkoder kesmeleri (`ENCODERS 1`), ADC ve AVR'ye özgü derleme. Bunlar yalnız gerçek kartta görülür.

## 8. Sorun giderme

| Belirti | Bakılacak yer |
|---|---|
| Cihazlar'da "Sürüş kartı bulunamadı" | USB kablosu (yalnız şarj kablosu olmasın), `depogoz ports`, servis kullanıcısının `dialout` grubu (`jetson/depogoz.service`) |
| "Sürüş kartı yanıt vermedi" | Kartta bu firmware yüklü mü? Seri Monitör açık kalmış olabilir (portu tek program kullanır) |
| Motorlar hiç dönmüyor | `E 1` verildi mi (DepoGöz kendisi verir), sürücünün enable pini, motor gücü, ortak GND |
| Küçük komutlarda vızıldıyor ama dönmüyor | **En küçük PWM**'i artırın |
| Kalkışta sıçrıyor | En küçük PWM'i azaltın ya da `DEFAULT_RAMP_PER_S`'yi düşürün |
| Bir taraf ters dönüyor | Yön çevirme kutusu ya da `config.h`'da `invert` |
| İleri komutunda araç dönüyor | Sol ve sağ sürücüler çapraz bağlı: **Sol ve sağı değiştir** |
| Motorlardan tiz ses | `PWM_3K9 1` (PWM frekansını ~3,9 kHz yapar; yalnız 9, 10, 3, 11 pinlerinde) |
