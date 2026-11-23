// DepoGöz sürüş kartı — Arduino Uno firmware'i
//
// Görev: Jetson'dan gelen sol/sağ görev oranını motor sürücülerine PWM olarak vermek.
// Araç direksiyonsuzdur (skid-steer): sol ve sağ taraf ayrı sürülür; dönüş hız farkıyla olur.
// Hız/konum hesabı, engel koruması ve görevler Jetson'dadır; kart yalnız "kas"tır ama kendi
// güvenlik ağı vardır: Jetson susarsa (kablo çıktı, yazılım çöktü) motorları kendisi durdurur.
//
// Protokol (115200 baud, satır sonu \n, isteğe bağlı sağlama "*HH" = baytların XOR'u):
//   Jetson → kart
//     I                kimlik sorgusu
//     E <0|1>          sürücüleri devreden çıkar / devreye al (açılışta devre dışı)
//     M <sol> <sağ>    hedef görev oranı, binde: -1000..1000. timeout içinde yinelenmeli.
//     S                hemen dur (rampasız)
//     C <ad> <değer>   minpwm (0..200) | ramp (binde/sn) | timeout (ms)
//     R                enkoder sayaçlarını sıfırla
//     P                yoklama → PONG
//   kart → Jetson
//     ID depogoz-surus <sürüm> style=<n> enc=<0|1> motors=<n>
//     T <ms> <sol> <sağ> <encL> <encR> <mV> <bayrak> [<mA sol> <mA sağ> <tepe sol> <tepe sağ>]
//                      20 Hz. Akım alanları yalnız VNH5019'da: ortalama ve son telemetriden
//                      beri görülen en yüksek değer (mA). Eski sunucu ilk 8 alanı okur.
//     OK <komut> | ERR <kod> <açıklama> | PONG
//   Bayraklar: 1 etkin · 2 bekçi tetiklendi · 4 acil stop girişi · 8 arıza
//
// Seri Monitör'den elle deneme (115200, "Yeni satır"):  E 1  sonra  M 200 200  (tekerler
// havadayken!). 0,4 sn içinde komut yinelenmezse motorlar durur; bu beklenen davranıştır.
//
// Ayrıntılı belge: firmware/README.md

#include <Arduino.h>
#include "config.h"

#define FW_NAME "depogoz-surus"
#define FW_VERSION "1.3.1"

#if MOTOR_CHANNELS != 2 && MOTOR_CHANNELS != 4
#error "MOTOR_CHANNELS 2 ya da 4 olmali"
#endif
#if DRIVER_STYLE == STYLE_VNH5019 && MOTOR_CHANNELS != 2
#error "VNH5019 karti 2 kanallidir; MOTOR_CHANNELS 2 kullanin"
#endif
// L298N ve VNH5019 aynı mantıkla sürülür: iki yön girişi + bir PWM (enable) girişi.
#define IN_IN_PWM (DRIVER_STYLE == STYLE_L298N || DRIVER_STYLE == STYLE_VNH5019)
#if DRIVER_STYLE == STYLE_BTS7960 && MOTOR_CHANNELS == 4
#error "BTS7960 ile 4 kanal Uno'da olmaz (8 PWM pini gerekir); MOTOR_CHANNELS 2 kullanin"
#endif

static const uint8_t FLAG_ENABLED = 1;
static const uint8_t FLAG_WATCHDOG = 2;
static const uint8_t FLAG_ESTOP = 4;
static const uint8_t FLAG_FAULT = 8;

static const uint16_t TICK_MS = 10;        // rampa ve bekçi adımı (100 Hz)
static const uint16_t TELEMETRY_MS = 50;   // telemetri aralığı (20 Hz)

// --- durum ---------------------------------------------------------------------------

static int16_t target[2] = {0, 0};    // [sol, sağ] hedef (binde)
static int16_t applied[2] = {0, 0};   // rampadan geçmiş, motora verilen
static bool enabled = false;
static bool watchdogTripped = false;
static bool fault = false;
static uint8_t minPwm = DEFAULT_MIN_PWM;
static uint16_t rampPerS = DEFAULT_RAMP_PER_S;
static uint16_t timeoutMs = DEFAULT_TIMEOUT_MS;
static uint32_t lastCmdMs = 0;
static uint32_t lastTickMs = 0;
static uint32_t lastTelemetryMs = 0;

static char line[64];
static uint8_t lineLen = 0;
static bool lineOverflow = false;

#if ENCODERS
static volatile int32_t encCount[2] = {0, 0};
static volatile uint8_t encPrev = 0;
#endif

// --- yardımcılar ---------------------------------------------------------------------

static uint8_t xorOf(const char *s) {
  uint8_t cs = 0;
  while (*s) cs ^= (uint8_t)*s++;
  return cs;
}

// Yükün sonuna "*HH\n" ekleyip yollar.
static void sendLine(const char *payload) {
  static const char HEX_DIGITS[] = "0123456789ABCDEF";
  uint8_t cs = xorOf(payload);
  Serial.print(payload);
  Serial.write('*');
  Serial.write(HEX_DIGITS[cs >> 4]);
  Serial.write(HEX_DIGITS[cs & 0x0F]);
  Serial.write('\n');
}

static void sendIdent() {
  char buf[64];
  snprintf(buf, sizeof(buf), "ID %s %s style=%d enc=%d motors=%d", FW_NAME, FW_VERSION,
           (int)DRIVER_STYLE, (int)ENCODERS, (int)MOTOR_CHANNELS);
  sendLine(buf);
}

static int8_t hexValue(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

// Satırdaki "*HH" sağlamasını doğrular ve yükü '*'da keser. Sağlama yoksa
// REQUIRE_CHECKSUM'a göre kabul eder.
static bool verifyChecksum(char *s) {
  char *star = strrchr(s, '*');
  if (star == NULL) return !REQUIRE_CHECKSUM;
  int8_t hi = hexValue(star[1]);
  int8_t lo = (hi < 0) ? -1 : hexValue(star[2]);
  if (hi < 0 || lo < 0 || star[3] != '\0') return false;
  *star = '\0';
  return xorOf(s) == (uint8_t)((hi << 4) | lo);
}

static bool estopActive() {
#if ESTOP_PIN != NO_PIN
  return digitalRead(ESTOP_PIN) == ESTOP_ACTIVE_LEVEL;
#else
  return false;
#endif
}

// Sürücü kartının arıza ucu (yalnız VNH5019): LOW = arıza.
static bool driverFault() {
#if DRIVER_STYLE == STYLE_VNH5019
  return digitalRead(VNH_DIAG_LEFT) == LOW || digitalRead(VNH_DIAG_RIGHT) == LOW;
#else
  return false;
#endif
}

static uint16_t batteryMilliVolts() {
#if BATTERY_PIN != NO_PIN
  // 10 bit ADC, 5 V referans. Gürültüyü azaltmak için dört örneğin ortalaması.
  uint32_t sum = 0;
  for (uint8_t i = 0; i < 4; i++) sum += analogRead(BATTERY_PIN);
  return (uint16_t)((sum / 4.0) * (5000.0 / 1023.0) * BATTERY_DIVIDER);
#else
  return 0;
#endif
}

// --- motor çıkışı --------------------------------------------------------------------

// 20 kHz yalnız gerçek kartta (AVR yazmaçları); bilgisayardaki testte analogWrite kullanılır.
#if PWM_20K && defined(__AVR__)
#define USE_PWM_20K 1
#else
#define USE_PWM_20K 0
#endif

// 0..255 PWM değeri → 20 kHz zamanlayıcının karşılaştırma değeri (0..400).
// DİKKAT: AVR'de int 16 bittir; değer×400 çarpımı 16 bitte yapılırsa 163'ün üstünde sarar:
// görev oranı ~%57'yi geçince motora neredeyse sıfır güç gider. 19–20 Kasım'da "%58'de güç
// kesiliyor" diye görülen arıza buydu (regülatör değil). Çarpım 32 bitte yapılmalı.
static uint16_t pwm20kTicks(uint8_t value) {
  return (uint16_t)(((uint32_t)value * 400UL) / 255UL);
}

// PWM yaz (0..255). 20 kHz açıkken 9 ve 10'a analogWrite ÇAĞRILMAZ: analogWrite(…, 0)
// pini zamanlayıcıdan koparır ve sonraki yazmalar etkisiz kalır.
static void pwmWrite(uint8_t pin, uint8_t value) {
#if USE_PWM_20K
  if (pin == 9) { OCR1A = pwm20kTicks(value); return; }
  if (pin == 10) { OCR1B = pwm20kTicks(value); return; }
#endif
  analogWrite(pin, value);
}

// Görev oranını (binde, işaretli) kanalın pinlerine yazar. 0 → fren (sürücü etkinken
// motor uçları kısa devre edilir; robot olduğu yerde durur).
static void writeChannel(const Channel &c, int16_t permille) {
  if (c.invert) permille = -permille;
  uint16_t mag = permille < 0 ? -permille : permille;
  // En küçük PWM telafisi: küçük komutlar da motoru gerçekten döndürsün.
  uint8_t pwm = (mag == 0) ? 0 : (uint8_t)(minPwm + ((uint32_t)(255 - minPwm) * mag) / 1000);
  bool forward = permille > 0;

#if DRIVER_STYLE == STYLE_BTS7960
  analogWrite(c.a, forward ? pwm : 0);
  analogWrite(c.b, forward ? 0 : pwm);
#elif IN_IN_PWM
  digitalWrite(c.a, (pwm && forward) ? HIGH : LOW);
  digitalWrite(c.b, (pwm && !forward) ? HIGH : LOW);
  pwmWrite(c.en, pwm ? pwm : 255);      // 0'da EN açık + iki giriş LOW = fren
#else
  digitalWrite(c.b, forward ? HIGH : LOW);
  analogWrite(c.a, pwm);
#endif
}

static void coastChannel(const Channel &c) {
#if DRIVER_STYLE == STYLE_BTS7960
  analogWrite(c.a, 0);
  analogWrite(c.b, 0);
#elif IN_IN_PWM
  digitalWrite(c.a, LOW);
  digitalWrite(c.b, LOW);
  pwmWrite(c.en, 0);
#else
  analogWrite(c.a, 0);
#endif
}

static void setEnablePins(bool on) {
#if !IN_IN_PWM
  for (uint8_t i = 0; i < MOTOR_CHANNELS; i++) {
    if (CHANNELS[i].en != NO_PIN) digitalWrite(CHANNELS[i].en, on ? HIGH : LOW);
  }
#else
  (void)on;   // L298N / VNH5019'da EN pini PWM'dir; writeChannel / coastChannel yönetir
#endif
}

static void writeOutputs() {
  for (uint8_t i = 0; i < MOTOR_CHANNELS; i++) {
    const Channel &c = CHANNELS[i];
    if (enabled) {
      writeChannel(c, applied[c.right ? 1 : 0]);
    } else {
      coastChannel(c);
    }
  }
}

static void stopNow() {
  target[0] = target[1] = 0;
  applied[0] = applied[1] = 0;
  writeOutputs();
}

// --- enkoderler ----------------------------------------------------------------------

#if ENCODERS
// A2..A5 (PORTC bit 2..5): sol A, sol B, sağ A, sağ B. Her kenarda 4× çözme.
static const int8_t QUAD[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};

ISR(PCINT1_vect) {
  uint8_t now = (PINC >> 2) & 0x0F;
  uint8_t l = ((encPrev & 0x03) << 2) | (now & 0x03);
  uint8_t r = (((encPrev >> 2) & 0x03) << 2) | ((now >> 2) & 0x03);
  encCount[0] += QUAD[l];
  encCount[1] += QUAD[r];
  encPrev = now;
}
#endif

static void readEncoders(int32_t *left, int32_t *right) {
#if ENCODERS
  noInterrupts();
  *left = encCount[0];
  *right = encCount[1];
  interrupts();
#else
  *left = 0;
  *right = 0;
#endif
}

static void resetEncoders() {
#if ENCODERS
  noInterrupts();
  encCount[0] = encCount[1] = 0;
  interrupts();
#endif
}

// --- komutlar --------------------------------------------------------------------------

static void handleLine(char *s) {
  if (!verifyChecksum(s)) {
    sendLine("ERR 2 saglama");
    return;
  }
  char *args = s + 1;
  switch (s[0]) {
    case 'M': {
      char *end;
      long l = strtol(args, &end, 10);
      if (end == args) { sendLine("ERR 3 M sol sag"); return; }
      char *second = end;
      long r = strtol(second, &end, 10);
      if (end == second) { sendLine("ERR 3 M sol sag"); return; }
      target[0] = (int16_t)constrain(l, -1000L, 1000L);
      target[1] = (int16_t)constrain(r, -1000L, 1000L);
      lastCmdMs = millis();
      watchdogTripped = false;
      break;   // M'ye yanıt yok: hat dolmasın, durum telemetriden görülür
    }
    case 'S':
      stopNow();
      lastCmdMs = millis();
      sendLine("OK S");
      break;
    case 'E':
      enabled = strtol(args, NULL, 10) != 0;
      if (!enabled) { target[0] = target[1] = 0; applied[0] = applied[1] = 0; }
      watchdogTripped = false;
      lastCmdMs = millis();
      setEnablePins(enabled);
      writeOutputs();
      sendLine("OK E");
      break;
    case 'C': {
      while (*args == ' ') args++;
      char *space = strchr(args, ' ');
      if (space == NULL) { sendLine("ERR 4 C ad deger"); return; }
      *space = '\0';
      long v = strtol(space + 1, NULL, 10);
      if (strcmp(args, "minpwm") == 0) {
        minPwm = (uint8_t)constrain(v, 0L, 200L);
      } else if (strcmp(args, "ramp") == 0) {
        rampPerS = (uint16_t)constrain(v, 100L, 20000L);
      } else if (strcmp(args, "timeout") == 0) {
        timeoutMs = (uint16_t)constrain(v, 100L, 5000L);
      } else {
        sendLine("ERR 4 bilinmeyen ayar");
        return;
      }
      sendLine("OK C");
      break;
    }
    case 'R':
      resetEncoders();
      sendLine("OK R");
      break;
    case 'I':
      sendIdent();
      break;
    case 'P':
      sendLine("PONG");
      break;
    default:
      sendLine("ERR 1 bilinmeyen komut");
  }
}

static void readSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0 && !lineOverflow) {
        line[lineLen] = '\0';
        handleLine(line);
      }
      lineLen = 0;
      lineOverflow = false;
    } else if (lineLen < sizeof(line) - 1) {
      line[lineLen++] = c;
    } else {
      lineOverflow = true;   // çok uzun satır: sonuna kadar at
    }
  }
}

#if DRIVER_STYLE == STYLE_VNH5019
// Motor akımı (mA): her adımda okunur, yumuşatılır; telemetri aralığındaki tepe de tutulur.
static uint32_t curAvg[2] = {0, 0};
static uint32_t curPeak[2] = {0, 0};

static void sampleCurrents() {
  const uint8_t pins[2] = {VNH_CS_LEFT, VNH_CS_RIGHT};
  for (uint8_t i = 0; i < 2; i++) {
    uint32_t ma = ((uint32_t)analogRead(pins[i]) * VNH_CS_UA_PER_COUNT) / 1000UL;
    curAvg[i] = (curAvg[i] * 3 + ma) / 4;  // ~40 ms'lik yumuşatma (PWM dalgalanması)
    if (ma > curPeak[i]) curPeak[i] = ma;
  }
}
#endif

static void sendTelemetry(uint32_t now) {
  int32_t el, er;
  readEncoders(&el, &er);
  uint8_t flags = 0;
  if (enabled) flags |= FLAG_ENABLED;
  if (watchdogTripped) flags |= FLAG_WATCHDOG;
  if (estopActive()) flags |= FLAG_ESTOP;
  if (fault) flags |= FLAG_FAULT;
  char buf[120];
#if DRIVER_STYLE == STYLE_VNH5019
  snprintf(buf, sizeof(buf), "T %lu %d %d %ld %ld %u %u %lu %lu %lu %lu", (unsigned long)now,
           (int)applied[0], (int)applied[1], (long)el, (long)er,
           (unsigned int)batteryMilliVolts(), (unsigned int)flags, (unsigned long)curAvg[0],
           (unsigned long)curAvg[1], (unsigned long)curPeak[0], (unsigned long)curPeak[1]);
  curPeak[0] = curAvg[0];
  curPeak[1] = curAvg[1];
#else
  snprintf(buf, sizeof(buf), "T %lu %d %d %ld %ld %u %u", (unsigned long)now, (int)applied[0],
           (int)applied[1], (long)el, (long)er, (unsigned int)batteryMilliVolts(),
           (unsigned int)flags);
#endif
  sendLine(buf);
}

// --- kurulum ve döngü ------------------------------------------------------------------

void setup() {
  for (uint8_t i = 0; i < MOTOR_CHANNELS; i++) {
    const Channel &c = CHANNELS[i];
    pinMode(c.a, OUTPUT);
    pinMode(c.b, OUTPUT);
    if (c.en != NO_PIN) pinMode(c.en, OUTPUT);
    digitalWrite(c.a, LOW);
    digitalWrite(c.b, LOW);
    if (c.en != NO_PIN) digitalWrite(c.en, LOW);
  }
#if ESTOP_PIN != NO_PIN
  pinMode(ESTOP_PIN, INPUT_PULLUP);
#endif
#if DRIVER_STYLE == STYLE_VNH5019
  pinMode(VNH_DIAG_LEFT, INPUT);    // kartta yukarı çekili; yalnız okunur
  pinMode(VNH_DIAG_RIGHT, INPUT);
#endif
#if USE_PWM_20K
  // Timer1: faz ve frekans doğru PWM, TOP = ICR1 = 400, ön bölücü 1 → 16 MHz / 800 = 20 kHz.
  TCCR1A = 0b10100000;               // COM1A1, COM1B1: 9 ve 10 PWM çıkışı
  TCCR1B = 0b00010001;               // WGM13, CS10
  ICR1 = 400;
  OCR1A = 0;
  OCR1B = 0;
#elif PWM_3K9
  TCCR1B = (TCCR1B & 0xF8) | 0x02;   // Timer1 (9, 10): ön bölücü 8 → ~3,9 kHz
  TCCR2B = (TCCR2B & 0xF8) | 0x02;   // Timer2 (3, 11): ön bölücü 8 → ~3,9 kHz
#endif
#if ENCODERS
  for (uint8_t p = A2; p <= A5; p++) pinMode(p, INPUT_PULLUP);
  encPrev = (PINC >> 2) & 0x0F;
  PCMSK1 |= 0x3C;                    // PCINT10..13 (A2..A5)
  PCICR |= (1 << PCIE1);
#endif
  Serial.begin(115200);
  sendIdent();
  lastCmdMs = lastTickMs = lastTelemetryMs = millis();
}

void loop() {
  readSerial();
  uint32_t now = millis();

  uint32_t dt = now - lastTickMs;
  if (dt >= TICK_MS) {
    lastTickMs = now;
    // Bekçi: Jetson susarsa hedefi sıfırla.
    if ((target[0] != 0 || target[1] != 0) && (now - lastCmdMs) > timeoutMs) {
      target[0] = target[1] = 0;
      watchdogTripped = true;
    }
    fault = driverFault();
#if DRIVER_STYLE == STYLE_VNH5019
    sampleCurrents();
#endif
    // Sürücü arızası (aşırı akım / ısı / gerilim): arızalı taraf kendini zaten kapatır; öbür
    // taraf sürmeye devam ederse robot kendi etrafında döner. İki taraf birlikte durdurulur;
    // arıza sürdükçe gelen M komutları uygulanmaz. Sonra yeniden sürmek Jetson'ın işidir.
    if (estopActive() || fault) {
      stopNow();
    } else {
      // Rampa: uygulanan değer hedefe adım adım yaklaşır (ani kalkış/duruş olmasın).
      int32_t step = ((int32_t)rampPerS * (int32_t)dt) / 1000;
      if (step < 1) step = 1;
      for (uint8_t i = 0; i < 2; i++) {
        int32_t diff = (int32_t)target[i] - applied[i];
        // Sıfıra doğru (yavaşlarken, dururken) rampa DECEL_FACTOR kat hızlı: tuş bırakılınca
        // robot uzun süre gitmeye devam etmesin (20 Kasım: ~0,5 sn sürüyordu).
        bool slowing = (target[i] == 0) || ((target[i] > 0) == (applied[i] > 0) &&
                       abs(target[i]) < abs(applied[i]));
        int32_t lim = slowing ? step * DECEL_FACTOR : step;
        if (diff > lim) diff = lim;
        if (diff < -lim) diff = -lim;
        applied[i] = (int16_t)(applied[i] + diff);
      }
      writeOutputs();
    }
  }

  if (now - lastTelemetryMs >= TELEMETRY_MS) {
    lastTelemetryMs = now;
    sendTelemetry(now);
  }
}
