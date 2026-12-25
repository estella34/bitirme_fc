// DepoGöz direk kartı — Arduino Uno + BTS7960 + JGY-370 (12 V 6 RPM)
//
// Sürüş kartından (firmware/surus) AYRI bir Uno'dur; yalnız direğin vinç motorunu sürer.
// Jetson susarsa (kablo çıktı, yazılım çöktü) motoru kendisi durdurur.
// DİKKAT: limit anahtarı yok; direk uca gelince motor kendiliğinden DURMAZ.
//
// Protokol (115200 baud, satır sonu \n, sağlama "*HH" = baytların XOR'u; sürüş kartıyla aynı):
//   Jetson → kart
//     I            kimlik sorgusu
//     M <güç>      -255..255 (+ yukarı, - aşağı). En geç TIMEOUT_MS'de bir yinelenmeli.
//     S            hemen dur
//   kart → Jetson
//     ID depogoz-direk <sürüm>
//     D <ms> <uygulanan güç> <bekçi 0|1>      5 Hz
//     OK S | ERR <kod> <açıklama>
//
// Sağlaması olmayan M satırı kabul EDİLMEZ (hat gürültüsü motoru oynatmasın).

#include <Arduino.h>

#define FW_NAME "depogoz-direk"
#define FW_VERSION "1.0.0"

static const uint8_t R_EN_PIN = 7;
static const uint8_t L_EN_PIN = 8;
static const uint8_t RPWM_PIN = 9;
static const uint8_t LPWM_PIN = 10;

static const uint16_t TICK_MS = 10;
static const uint16_t TIMEOUT_MS = 600;      // bu kadar M gelmezse dur
static const uint16_t REVERSE_WAIT_MS = 300; // yön değişmeden önce motor dursun
static const uint16_t TELEMETRY_MS = 200;
static const int16_t RAMP_STEP = 5;          // 10 ms'de; tam güce ~0,5 sn

static int16_t target = 0;
static int16_t applied = 0;
static bool watchdog = false;
static uint32_t lastCmdMs = 0, lastTickMs = 0, lastTelemetryMs = 0, stoppedAtMs = 0;
static int8_t lastDir = 0;

static char line[40];
static uint8_t lineLen = 0;
static bool lineOverflow = false;

static uint8_t xorOf(const char *s) {
  uint8_t cs = 0;
  while (*s) cs ^= (uint8_t)*s++;
  return cs;
}

static void sendLine(const char *payload) {
  char tail[5];
  snprintf(tail, sizeof(tail), "*%02X", (unsigned int)xorOf(payload));
  Serial.print(payload);
  Serial.print(tail);
  Serial.write('\n');
}

static void writeMotor(int16_t v) {
  analogWrite(RPWM_PIN, v > 0 ? v : 0);
  analogWrite(LPWM_PIN, v < 0 ? -v : 0);
}

static void stopNow() {
  if (applied != 0) stoppedAtMs = millis();
  target = applied = 0;
  writeMotor(0);
}

// 0: bozuk · 1: sağlamalı ve doğru · 2: sağlamasız
static uint8_t checkLine(char *s) {
  char *star = strrchr(s, '*');
  if (star == NULL) return 2;
  char *end;
  long cs = strtol(star + 1, &end, 16);
  if (end != star + 3 || *end != '\0') return 0;
  *star = '\0';
  return xorOf(s) == (uint8_t)cs ? 1 : 0;
}

static void handleLine(char *s) {
  uint8_t check = checkLine(s);
  if (check == 0) { sendLine("ERR 2 saglama"); return; }
  switch (s[0]) {
    case 'M': {
      if (check != 1) { sendLine("ERR 2 saglama"); return; }
      char *end;
      long v = strtol(s + 1, &end, 10);
      if (end == s + 1 || *end != '\0') { sendLine("ERR 3 M guc"); return; }
      target = (int16_t)constrain(v, -255L, 255L);
      lastCmdMs = millis();
      watchdog = false;
      break;
    }
    case 'S':
      stopNow();
      sendLine("OK S");
      break;
    case 'I':
      sendLine("ID " FW_NAME " " FW_VERSION);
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
      lineOverflow = true;
    }
  }
}

static void tick(uint32_t now) {
  if (target != 0 && now - lastCmdMs > TIMEOUT_MS) {
    stopNow();
    watchdog = true;
    return;
  }
  int8_t want = target > 0 ? 1 : (target < 0 ? -1 : 0);
  int8_t dir = applied > 0 ? 1 : (applied < 0 ? -1 : 0);
  // Durma ve yön değiştirme rampasız: direk hemen dursun.
  if (dir != 0 && want != dir) {
    applied = 0;
    writeMotor(0);
    stoppedAtMs = now;
    return;
  }
  if (want == 0) return;
  if (dir == 0 && lastDir != 0 && want != lastDir && now - stoppedAtMs < REVERSE_WAIT_MS) return;
  lastDir = want;
  int16_t diff = target - applied;
  if (diff > RAMP_STEP) diff = RAMP_STEP;
  if (diff < -RAMP_STEP) diff = -RAMP_STEP;
  applied += diff;
  writeMotor(applied);
}

void setup() {
  pinMode(RPWM_PIN, OUTPUT);
  pinMode(LPWM_PIN, OUTPUT);
  pinMode(R_EN_PIN, OUTPUT);
  pinMode(L_EN_PIN, OUTPUT);
  writeMotor(0);
  digitalWrite(R_EN_PIN, HIGH);   // ikisi de HIGH olmalı; yön PWM pinlerinden
  digitalWrite(L_EN_PIN, HIGH);
  Serial.begin(115200);
  sendLine("ID " FW_NAME " " FW_VERSION);
}

void loop() {
  readSerial();
  uint32_t now = millis();
  if (now - lastTickMs >= TICK_MS) {
    lastTickMs = now;
    tick(now);
  }
  if (now - lastTelemetryMs >= TELEMETRY_MS) {
    lastTelemetryMs = now;
    char buf[40];
    snprintf(buf, sizeof(buf), "D %lu %d %d", (unsigned long)now, (int)applied, watchdog ? 1 : 0);
    sendLine(buf);
  }
}
