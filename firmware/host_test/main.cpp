// surus.ino'yu bilgisayarda çalıştıran koşum takımı. Bkz. Arduino.h.
//
// stdin'den gelen satırlar firmware'in seri girişine verilir. '#' ile başlayan satırlar
// firmware'e gitmez; koşum takımına komuttur:
//   #pins              pin durumlarını yaz:  #PINS {"mode":[...],"dig":[...],"pwm":[...]}
//   #set <pin> <0|1>   digitalRead'in döndüreceği değeri ayarla (acil stop girişi testi)
//   #adc <pin> <değer> analogRead'in döndüreceği değeri ayarla (batarya testi)
//   #skip <ms>         saati ileri al (bekçi zaman aşımını beklemeden sınamak için)
//   #ticks <0..255>    20 kHz PWM karşılaştırma değeri (#TICKS n)
//   #reboot            kartın kendiliğinden yeniden başlaması: saat sıfırlanır, setup() yeniden

#include <fcntl.h>
#include <unistd.h>

#include <chrono>
#include <deque>
#include <string>

#include "Arduino.h"

int host_mode[HOST_PINS];
int host_digital[HOST_PINS];
int host_pwm[HOST_PINS];
int host_adc[HOST_PINS];
HostSerial Serial;

static std::deque<char> rx;        // firmware'in okuyacağı baytlar
static std::string pending;        // stdin'den gelen, henüz satır olmamış baytlar
static unsigned long skipped_ms = 0;
static unsigned long reboot_ms = 0;   // #reboot anındaki saat: millis() yeniden sıfırdan sayar
static bool input_closed = false;
static const auto started = std::chrono::steady_clock::now();

unsigned long millis() {
  auto dt = std::chrono::steady_clock::now() - started;
  return (unsigned long)std::chrono::duration_cast<std::chrono::milliseconds>(dt).count() +
         skipped_ms - reboot_ms;
}

void pinMode(uint8_t pin, uint8_t mode) {
  if (pin < HOST_PINS) host_mode[pin] = mode;
}
void digitalWrite(uint8_t pin, uint8_t value) {
  if (pin < HOST_PINS) { host_digital[pin] = value ? 1 : 0; host_pwm[pin] = -1; }
}
int digitalRead(uint8_t pin) { return pin < HOST_PINS ? host_digital[pin] : 0; }
void analogWrite(uint8_t pin, int value) {
  if (pin < HOST_PINS) { host_pwm[pin] = value; host_digital[pin] = value >= 128 ? 1 : 0; }
}
int analogRead(uint8_t pin) { return pin < HOST_PINS ? host_adc[pin] : 0; }

static void print_pins() {
  std::string out = "#PINS {";
  const char *names[3] = {"mode", "dig", "pwm"};
  int *arrays[3] = {host_mode, host_digital, host_pwm};
  for (int k = 0; k < 3; k++) {
    out += std::string(k ? "," : "") + "\"" + names[k] + "\":[";
    for (int i = 0; i < HOST_PINS; i++) out += (i ? "," : "") + std::to_string(arrays[k][i]);
    out += "]";
  }
  out += "}\n";
  fputs(out.c_str(), stdout);
}

static uint16_t pwm20kTicks(uint8_t value);  // firmware'de tanımlı (aşağıda eklenir)

static void host_command(const std::string &cmd) {
  int a = 0, b = 0;
  if (cmd == "#pins") {
    print_pins();
  } else if (sscanf(cmd.c_str(), "#set %d %d", &a, &b) == 2 && a >= 0 && a < HOST_PINS) {
    host_digital[a] = b;
  } else if (sscanf(cmd.c_str(), "#adc %d %d", &a, &b) == 2 && a >= 0 && a < HOST_PINS) {
    host_adc[a] = b;
  } else if (cmd == "#reboot") {   // kartın kendiliğinden yeniden başlaması (sayaç sıfırlanır)
    reboot_ms += millis();
    setup();
  } else if (sscanf(cmd.c_str(), "#ticks %d", &a) == 1) {  // 20 kHz karşılaştırma değeri
    printf("#TICKS %u\n", (unsigned)pwm20kTicks((uint8_t)a));
    fflush(stdout);
  } else if (sscanf(cmd.c_str(), "#skip %d", &a) == 1 && a > 0) {
    skipped_ms += (unsigned long)a;
  }
}

static void pump_stdin() {
  char buf[512];
  ssize_t n = read(STDIN_FILENO, buf, sizeof(buf));
  if (n == 0) { input_closed = true; return; }
  if (n < 0) return;
  for (ssize_t i = 0; i < n; i++) {
    pending.push_back(buf[i]);
    if (buf[i] != '\n') continue;
    if (!pending.empty() && pending[0] == '#') {
      while (!pending.empty() && (pending.back() == '\n' || pending.back() == '\r')) pending.pop_back();
      host_command(pending);
    } else {
      rx.insert(rx.end(), pending.begin(), pending.end());
    }
    pending.clear();
  }
}

int HostSerial::available() {
  pump_stdin();
  return (int)rx.size();
}
int HostSerial::read() {
  if (rx.empty()) return -1;
  char c = rx.front();
  rx.pop_front();
  return (unsigned char)c;
}
size_t HostSerial::write(uint8_t c) {
  fputc(c, stdout);
  return 1;
}
size_t HostSerial::print(const char *s) {
  fputs(s, stdout);
  return strlen(s);
}

#include FIRMWARE_SKETCH

int main() {
  for (int i = 0; i < HOST_PINS; i++) { host_pwm[i] = -1; host_adc[i] = 0; }
  setvbuf(stdout, NULL, _IONBF, 0);
  fcntl(STDIN_FILENO, F_SETFL, fcntl(STDIN_FILENO, F_GETFL) | O_NONBLOCK);
  setup();
  while (!input_closed) {
    loop();
    usleep(300);
  }
  return 0;
}
