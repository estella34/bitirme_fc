// Direk motoru testi: Arduino Uno + BTS7960B + JGY-370 (12 V 6 RPM)
//
// Seri Monitör: 115200 baud. Harfi yazıp Enter'a basın:
//   i = ileri   g = geri   d = dur   + / - = hızı artır / azalt
// Motor her komutta en çok 3 saniye döner, sonra kendiliğinden durur.
// DİKKAT: Limit anahtarı yok. İp tambura takılı değilken deneyin.

const uint8_t R_EN = 7;
const uint8_t L_EN = 8;
const uint8_t RPWM = 9;
const uint8_t LPWM = 10;

const unsigned long SURE_MS = 3000;  // bir komutta en uzun dönüş
const int HIZ_ADIM = 25;

int hiz = 100;                       // 0-255
int yon = 0;                         // 1 ileri, -1 geri, 0 duruyor
unsigned long baslangic = 0;

void dur() {
  analogWrite(RPWM, 0);
  analogWrite(LPWM, 0);
  yon = 0;
}

void surmeyeBasla(int yeniYon) {
  if (yon == yeniYon) { baslangic = millis(); return; }  // ayni yon: sureyi yenile
  dur();
  delay(300);                        // yön değişmeden önce motor dursun
  analogWrite(yeniYon > 0 ? RPWM : LPWM, hiz);
  yon = yeniYon;
  baslangic = millis();
}

void hiziDegistir(int fark) {
  hiz = constrain(hiz + fark, 0, 255);
  if (yon != 0) analogWrite(yon > 0 ? RPWM : LPWM, hiz);
  Serial.print(F("Hiz: "));
  Serial.println(hiz);
}

void setup() {
  pinMode(RPWM, OUTPUT);
  pinMode(LPWM, OUTPUT);
  pinMode(R_EN, OUTPUT);
  pinMode(L_EN, OUTPUT);
  dur();
  digitalWrite(R_EN, HIGH);          // ikisi de HIGH olmalı
  digitalWrite(L_EN, HIGH);

  Serial.begin(115200);
  Serial.println(F("Hazir. i=ileri g=geri d=dur +/-=hiz"));
}

void loop() {
  if (Serial.available()) {
    switch (Serial.read()) {
      case 'i': surmeyeBasla(1);  Serial.println(F("Ileri")); break;
      case 'g': surmeyeBasla(-1); Serial.println(F("Geri"));  break;
      case 'd': dur();            Serial.println(F("Dur"));   break;
      case '+': hiziDegistir(HIZ_ADIM);  break;
      case '-': hiziDegistir(-HIZ_ADIM); break;
    }
  }

  if (yon != 0 && millis() - baslangic >= SURE_MS) {
    dur();
    Serial.println(F("Sure doldu, durdu"));
  }
}
