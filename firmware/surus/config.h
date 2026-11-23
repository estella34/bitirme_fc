// DepoGöz sürüş kartı ayarları.
//
// Kendi donanımınıza göre YALNIZ BU DOSYAYI düzenleyin; surus.ino'ya dokunmanız gerekmez.
// Değiştirdikten sonra kartı yeniden yükleyin (firmware/README.md).

#pragma once

// --- 1) Motor sürücü kartının türü ---------------------------------------------------
//
//   STYLE_BTS7960   BTS7960 / IBT-2 (43 A). Her kartta RPWM, LPWM ve R_EN + L_EN vardır.
//                   Yön, hangi PWM girişinin sürüldüğüyle belirlenir.
//   STYLE_L298N     L298N / L293D / TB6612 türü. Kanal başına IN1, IN2 (yön) ve EN (PWM).
//   STYLE_PWM_DIR   Tek PWM + tek yön pini (Cytron MD10C / MDD10A, DRV8871 kartları vb.).
//   STYLE_VNH5019   Pololu Dual VNH5019 Motor Driver Shield (Arduino'nun üstüne oturan kart;
//                   uçları M1A M1B GND VIN GND M2A M2B). Pinler kartta sabittir; aşağıdaki
//                   tabloyu değiştirmeyin. DepoGöz robotundaki kart budur (19 Kasım 2026).
//
// Sürücünün modelini bilmiyorsanız kartın üstündeki yazıya ve giriş pinlerinin adlarına bakın.

#define STYLE_BTS7960 1
#define STYLE_L298N   2
#define STYLE_PWM_DIR 3
#define STYLE_VNH5019 4

#ifndef DRIVER_STYLE
#define DRIVER_STYLE STYLE_VNH5019
#endif

// --- 2) Kanal sayısı -----------------------------------------------------------------
//
//   2: bir sürücü SOL iki motoru, diğeri SAĞ iki motoru sürer (motorlar paralel bağlı).
//   4: her motor ayrı kanalda (yalnız STYLE_L298N ve STYLE_PWM_DIR; Uno'da 6 PWM pini var).

#ifndef MOTOR_CHANNELS
#define MOTOR_CHANNELS 2
#endif

// --- 3) Pinler -----------------------------------------------------------------------
//
// Uno'da PWM verebilen pinler: 3, 5, 6, 9, 10, 11.  Kullanmayın: 0 ve 1 (USB seri hattı) ve
// 13 (kart açılırken önyükleyici bu pindeki LED'i yakıp söndürür; motor girişi oynar).
// Bir tarafta motor ters dönüyorsa o satırdaki son değeri (ters) true yapın; ya da
// DepoGöz arayüzünde Ayarlar → Robot → "Sol/Sağ yönü ters çevir" kutusunu işaretleyin.

#define NO_PIN 255

struct Channel {
  uint8_t a;      // BTS7960: RPWM (PWM)   · L298N: IN1        · PWM_DIR: PWM (PWM)
  uint8_t b;      // BTS7960: LPWM (PWM)   · L298N: IN2        · PWM_DIR: DIR
  uint8_t en;     // BTS7960: R_EN + L_EN  · L298N: EN (PWM)   · PWM_DIR: enable ya da NO_PIN
  bool right;     // false: sol taraf, true: sağ taraf
  bool invert;    // true: bu kanalın yönünü ters çevir
};

#if DRIVER_STYLE == STYLE_VNH5019
// Pololu Dual VNH5019 kartının sabit pinleri: M1INA 2, M1INB 4, M1PWM 9 · M2INA 7, M2INB 8,
// M2PWM 10. EN/DIAG uçları (M1: 6, M2: 12) kartta yukarı çekilidir; firmware bunları yalnız
// okur: sürücü arıza görürse ucu LOW'a çeker (aşırı ısı, kısa devre, düşük gerilim) ve
// telemetride "arıza" bayrağı yanar. Akım ölçüm uçları A0 (M1) ve A1 (M2)'dir.
// Hangi motor çiftinin M1, hangisinin M2'ye bağlı olduğu bilinmiyor: M1'i SOL kabul ettik.
// İleri komutunda araç dönüyorsa DepoGöz'de Ayarlar → Robot → "Sol ve sağı değiştir".
// Kart yalnız 2 kanallıdır. Motor beslemesi (VIN) 5,5–24 V; dolu 6S batarya 25,2 V'tur.
#define VNH_DIAG_LEFT  6
#define VNH_DIAG_RIGHT 12
// Akım ölçümü: VNH5019 kalkanı her motorun akımını A0 (M1, sol) ve A1 (M2, sağ) pinine
// ~140 mV/A gerilim olarak verir. 10 bit ADC, 5 V: bir adım 5000/1023/0,14 ≈ 34,9 mA.
// Okuma ±%10–20 sapabilir; akımın fırlayıp kesildiği anı görmek için yeterlidir.
#define VNH_CS_LEFT A0
#define VNH_CS_RIGHT A1
#define VNH_CS_UA_PER_COUNT 34914UL
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  2,  4,  9, false, false },   // SOL = M1:  INA, INB, PWM
  {  7,  8, 10, true,  false },   // SAĞ = M2:  INA, INB, PWM
};

#elif DRIVER_STYLE == STYLE_BTS7960
// R_EN ve L_EN'i birbirine bağlayıp tek pine getirin. Kartta 5 V'a sabitlenmişse NO_PIN yazın.
// Sol sürücünün iki PWM'i aynı zamanlayıcıda (9, 10 → Timer1), sağınki de (3, 11 → Timer2):
// iki taraf aynı PWM frekansında çalışır.
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  9, 10, 7, false, false },   // SOL sürücü
  {  3, 11, 8, true,  false },   // SAĞ sürücü
};

#elif DRIVER_STYLE == STYLE_L298N
#if MOTOR_CHANNELS == 2
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  7,  8,  9, false, false },   // SOL:  IN1, IN2, ENA
  { 12,  4, 10, true,  false },   // SAĞ:  IN3, IN4, ENB
};
#else
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  2,  4,  5, false, false },   // sol ön
  {  7,  8,  6, false, false },   // sol arka
  { 12, A2,  9, true,  false },   // sağ ön
  { A0, A1, 10, true,  false },   // sağ arka
};
#endif

#else  // STYLE_PWM_DIR
#if MOTOR_CHANNELS == 2
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  9, 7, NO_PIN, false, false },   // SOL:  PWM, DIR
  { 10, 8, NO_PIN, true,  false },   // SAĞ:  PWM, DIR
};
#else
const Channel CHANNELS[MOTOR_CHANNELS] = {
  {  5,  2, NO_PIN, false, false },  // sol ön
  {  6,  4, NO_PIN, false, false },  // sol arka
  {  9,  7, NO_PIN, true,  false },  // sağ ön
  { 10,  8, NO_PIN, true,  false },  // sağ arka
};
#endif
#endif

// --- 4) İsteğe bağlı donanım -----------------------------------------------------------

// Teker enkoderleri (motorlara takılınca 1 yapın). Her taraftan bir motorun enkoderi yeter
// (aynı taraftaki iki motor birlikte sürülür). Pinler A2..A5'tir (PCINT kesmeleri, port C):
//   sol A → A2, sol B → A3, sağ A → A4, sağ B → A5.  Enkoder beslemesi 5 V ve GND.
// A0-A1 VNH5019 kalkanının akım ölçümünde (23 Kasım'a kadar A1..A4'teydi, çakışıyordu).
// A4-A5 Uno'nun I2C hattıdır: Arduino'ya I2C aygıt (IMU vb.) takılmayacak; IMU Jetson'a.
// Açınca DepoGöz'de Ayarlar → Robot → "Enkoder sayımı"nı da girin.
// DİKKAT: robottaki enkoder 1024 CPT, dişli ~310:1 (23 Kasım'da ölçüldü): teker turunda ~1,27
// milyon kenar. Bu kesme (~12,6 µs) o hıza yetişmez; Uno komutları ve bekçiyi işleyemez.
// Bu hâliyle 1 yapıp SÜRMEYİN: yalnız motor gücü kapalıyken elle denemek için.
#ifndef ENCODERS
#define ENCODERS 0
#endif
#if ENCODERS && DRIVER_STYLE == STYLE_L298N && MOTOR_CHANNELS == 4
#error "L298N 4 kanal duzeni A0-A2 pinlerini kullanir; enkoder (A2-A5) ile birlikte olmaz"
#endif

// Batarya gerilimi ölçümü: gerilim bölücünün orta ucu bu analog pine. Yoksa NO_PIN.
// ÖRNEK: 47 kΩ (üst) + 10 kΩ (alt) → oran (47 + 10) / 10 = 5.7. Tam dolu 6S LiPo (25,2 V)
// pinde 4,4 V verir ve 5 V sınırının altında kalır; 12 V bataryada da kullanılabilir.
// DİKKAT: Arduino pinine 5 V'tan fazlası gelmemeli; bölücüyü ölçüp doğrulamadan bağlamayın.
#define BATTERY_PIN NO_PIN
#define BATTERY_DIVIDER 5.7

// Acil stop algılama girişi: butonun/rölenin yardımcı kontağı bu pin ile GND arasına.
// Kontak AÇILINCA (ESTOP_ACTIVE_LEVEL) kart motorları durdurur ve Jetson'a bildirir.
// Şu an röle yalnız motor gücünü kesiyor; yazılım bunu göremiyor. Bağlanırsa robot
// "acil duruş basıldı" bilgisini alır ve konum tahmini bozulmaz. Yoksa NO_PIN.
#define ESTOP_PIN NO_PIN
#define ESTOP_ACTIVE_LEVEL HIGH   // INPUT_PULLUP: kontak açıkken HIGH okunur

// --- 5) Davranış -------------------------------------------------------------------------

// Motorun dönmeye başladığı en küçük PWM (0–255). Jetson bağlanınca kendi ayarını yollar
// (Ayarlar → Robot → "En küçük PWM"); bu yalnız açılış değeridir.
#define DEFAULT_MIN_PWM 45

// Görev oranı rampası (binde/saniye). 2500: tam güce 0,4 saniyede çıkar.
#define DEFAULT_RAMP_PER_S 2500
// Yavaşlarken ve dururken rampa bu kat hızlı (2500 × 3: tam hızdan ~0,13 sn'de durur).
#define DECEL_FACTOR 3

// Bu kadar milisaniye M komutu gelmezse motorlar durur (bekçi).
#define DEFAULT_TIMEOUT_MS 400

// 1: PWM frekansı ~3,9 kHz (daha sessiz). 0: Arduino varsayılanı (~490 Hz; düşük hızda
// tork daha iyi). Yalnız 9, 10 (Timer1) ve 3, 11 (Timer2) pinlerini etkiler.
#define PWM_3K9 0

// 1: 9 ve 10 numaralı pinlerde 20 kHz PWM (Timer1). Pololu'nun VNH5019 kütüphanesi de böyle
// sürer; motor sessiz ve düzgün döner. Arduino varsayılanı (~490 Hz) bu kartla motorları
// tıklatıyor ve kalkışta zorluyordu (19 Kasım 2026, robotta). VNH5019'da varsayılan açık.
#ifndef PWM_20K
#define PWM_20K (DRIVER_STYLE == STYLE_VNH5019)
#endif

// 1: sağlaması (*HH) olmayan satırlar reddedilir. 0: Seri Monitör'den elle denemeye izin verir.
#define REQUIRE_CHECKSUM 0
