# Rapora yazılacak düzeltmeler (26 Aralık 2026)

Video ve poster değişmiyor. Aşağıdakiler raporu onlarla ve gerçek robotla uyumlu yapar. Raporun son sürümü bu Mac'te olmadığı için satırlar orada denetlenmedi.

## 1. Simülasyon (tek kamerayla yeniden koşuldu)
Eski deney dört sanal kamerayla yapılmıştı. 26 Aralık akşamı robottaki gibi tek kamerayla yeniden koşuldu (`araclar/tek_kamera_deneyi.py`, sonuçlar `var.nosync/tek_kamera/sonuc/`). Dört kamera ve 0–1,5 m raf anlatan cümle bununla değişir:

> The tours were simulated with a single label camera, as on the robot. The virtual shelves were placed between 1.75 and 3.25 m, and each of the 20 scenarios was scanned in three passes, with the camera at 2.0, 2.5 and 3.0 m. The camera height was set between the passes, and the time needed to move the mast is not included.

| Tablo satırı | Yeni değer | Eski |
|---|---|---|
| Tours completed without collision | 20 of 20 (60 passes) | 20 of 20 |
| Changed bins sent to review | 140 of 140 | aynı |
| Wrong bins stored as verified | 0 | aynı |
| Correct bins sent to review | 80 of 1,300 (6.2%), all of them empty bins | aynı |
| Position error during the tour | 0.9 cm on average, 4.3 cm at most | 0.8 / 3.7 |
| Duration and path | 15.3 minutes and 114.5 m for the three passes | 9.3 dk / 38,4 m |

F3 satırındaki "at most 3.7 cm" de 4.3 cm olur. %98,9'luk sayım deneyi yeniden koşulmadı; "two virtual cameras" ifadesi orada kalmalı.

## 2. Direk yüksekliği
Metreyle ölçülmedi. Telefon videosundan, ekibin boylarıyla (185 ve 186 cm) denetlenerek tahmin edildi; belirsizlik yaklaşık ±0,1 m.

- En üst: about 3.1 m. En alt: about 2.0 m (hesap; en altta görüntü yok). Yol: about 1.1 m. 1,86 m eski direkten kalma.
- 0,9 m'den görülen aralık: about 1.6–3.5 m.

> The camera heights were estimated from video, not measured with a tape.

## 3. Eklenecek cümleler
- Kişi önünde durma: "In this test the robot was driven manually, and the protective field stopped it."
- İlk tur: "In the first tour the robot read a QR code shown on a phone screen; the return to the start was not completed."
- Video: `\noindent Demonstration video: \url{https://youtu.be/Nlo7P7mAObs}`
- GitHub deposu özel. Hocaya erişim verilmeyecekse bağlantı kaldırılmalı.
- F2 ve N2 ara raporlardaki hâliyle yazılıp "Partly met" denmeli.
