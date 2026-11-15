// Arduino API'sinin bilgisayarda çalışan küçük bir taklidi.
//
// Amaç: surus.ino'yu, karta yüklenecek kaynağın AYNISINI, normal bir C++ derleyicisiyle
// derleyip bilgisayarda çalıştırmak. Böylece protokol, rampa, bekçi ve pin mantığı kart
// olmadan test edilir (backend/tests/test_firmware.py). Seri hat = stdin/stdout.
//
// Kapsamadığı: gerçek zamanlayıcı/PWM donanımı, kesmeler (ENCODERS), AVR yazmaçları.

#pragma once

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2

#define A0 14
#define A1 15
#define A2 16
#define A3 17
#define A4 18
#define A5 19

#define HOST_PINS 20

#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#define F(x) (x)

extern int host_mode[HOST_PINS];     // pinMode
extern int host_digital[HOST_PINS];  // digitalWrite ile yazılan / digitalRead ile okunan
extern int host_pwm[HOST_PINS];      // analogWrite ile yazılan (0..255); -1: hiç yazılmadı
extern int host_adc[HOST_PINS];      // analogRead'in döndüreceği değer

unsigned long millis();
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t value);
int digitalRead(uint8_t pin);
void analogWrite(uint8_t pin, int value);
int analogRead(uint8_t pin);
inline void noInterrupts() {}
inline void interrupts() {}

class HostSerial {
 public:
  void begin(unsigned long) {}
  int available();
  int read();
  size_t write(uint8_t c);
  size_t write(char c) { return write((uint8_t)c); }
  size_t print(const char *s);
};

extern HostSerial Serial;

void setup();
void loop();
