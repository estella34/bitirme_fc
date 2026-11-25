# Enkoder sayacı: Raspberry Pi Pico WH

Sol ön ve sağ ön motorun enkoderini Pico sayar, USB'den Jetson'a yollar. Uno yalnız motor sürer (sebep: tekerin bir turunda ~1,27 milyon kenar, Uno yetişmiyor; K-016).

## Bağlantı

Enkoder soketi (10 pin, Maxon MR tip L): delikler size baksın, kırmızı kenar üstte, tırnak sağda. Sol sütun yukarıdan 2, 4, 6, 8, 10; sağ sütun 1, 3, 5, 7, 9.

| Enkoder deliği | Sol ön | Sağ ön | Direnç |
|---|---|---|---|
| 2 (Vcc) | VBUS (pin 40) | VBUS (pin 40) | yok |
| 3 (GND) | GND (pin 38) | GND (pin 23) | yok |
| 6 (A) | GP2 (pin 4) | GP4 (pin 6) | bölücü |
| 8 (B) | GP3 (pin 5) | GP5 (pin 7) | bölücü |

Bölücü (her sinyalde, çünkü enkoder 5 V verir ve RP2040 5 V'a dayanmaz): enkoder → **~0,9 kΩ** (iki 1,8 kΩ paralel) → Pico GP; GP → **~1,8 kΩ** → GND. GP'ye ~3,33 V gelir. 1,8 kΩ'ların GND uçları pin 3, 8, 13, 18'de. 1, 4, 5, 7, 9, 10 boş. **Sinyal telini dirençsiz bağlamayın.** VBUS ile enkoderin 2'sini ve 3'ünü karıştırmak enkoderi bozabilir.

## Yazılımı yüklemek

1. MicroPython (resmî Pico W sürümü, 1.29.0 ile denendi): BOOTSEL basılıyken takın, `.uf2` dosyasını `RPI-RP2` diskine kopyalayın.
2. `pico/main.py`'yi Pico'nun köküne `main.py` adıyla koyun (Thonny ya da `mpremote cp pico/main.py :main.py`). Pico yeniden takılınca kendiliğinden çalışır, LED saniyede bir yanıp söner.
3. DepoGöz: Ayarlar → Robot ve sürüş → Sensörler → **Enkoder sayımı 1269350**, sayan kart Raspberry Pi Pico. Cihazlar sayfasında "Enkoder sayacı (Pico)" görünmeli.

Kablo veri taşımalı (çoğu micro USB kablosu yalnız şarj eder). Program sırasında Ctrl-C komut istemine düşürür; sunucu hiç Ctrl-C yollamaz, susan Pico'yu bir kez Ctrl-D ile yeniden başlatır.

## Protokol (USB seri, sürüş kartıyla aynı XOR sağlaması)

- Pico → Jetson: `ID depogoz-enkoder 0.1.1 hz=50*HH`, `E <ms> <sol> <sağ>*HH` (50 Hz, 32 bit işaretli, taşınca başa sarar)
- Jetson → Pico: `I` (kimlik), `R` (sıfırla)

## Ölçümler

| Deney | Sonuç |
|---|---|
| Pico'nun kendi ürettiği dörtlü sinyal | 2 milyon kenar/s'ye kadar doğru, iki yönde (kendi kendine) |
| Sol ön, elle (25 Kasım) | +651.082 ileri, geri dönüş +597; en hızlı an 144 bin/s; bozuk satır 0 |
| Sağ ön, elle (25 Kasım) | −658.073 ileri, geri dönüş −11.124 (aynı yere tam getirilmedi); **ileri giderken azalır** → "Sağ enkoder ters" açık |
| İki enkoder | bir teker dönerken öteki sabit |
| Tur başına | 2× çözmede 636.513 / 632.837 → 4×'te ~1.269.350 (1024 CPT × ~310:1) |

**Denenmedi:** motor çalışırken gelen parazit, Jetson'a takılı uzun süreli çalışma, odometrinin gerçek mesafeyle karşılaştırılması (2 m ileri-geri, yerinde tam tur).
