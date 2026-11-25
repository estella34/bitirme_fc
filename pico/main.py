# DepoGöz enkoder sayacı (Raspberry Pi Pico W/WH, MicroPython).
#
# Sol ve sağ tekerin A/B sinyallerini PIO ile 4x sayar (işlemciyi yormadan), USB'den yollar:
#   ID depogoz-enkoder 0.1.0 hz=50*HH        açılışta ve "I" istenince
#   E <ms> <sol> <sağ>*HH                     saniyede 50 kez (sayımlar 32 bit, işaretli)
# Gelen komutlar (satır): I = kimlik, R = sayaçları sıfırla.
# *HH: yükün bayt bayt XOR'u (sürüş kartıyla aynı sağlama).
#
# Bağlantı: sol A → GP2, sol B → GP3, sağ A → GP4, sağ B → GP5. Enkoder sinyali 5 V'tur,
# pinlere gerilim bölücüyle (~3,3 V) gelir. docs/pico/ENKODER.md
import select
import sys
import time

import rp2
from machine import Pin

SURUM = "0.1.1"
HZ = 50


# Pico-examples "quadrature_encoder" programı. 'mov pc, isr' yüzünden program 0. adreste
# olmalı; 32 komuta doldurulduğu için yükleyici onu başka yere koyamaz.
@rp2.asm_pio(
    in_shiftdir=rp2.PIO.SHIFT_LEFT,
    out_shiftdir=rp2.PIO.SHIFT_RIGHT,
    autopush=False,
    autopull=False,
)
def dortlu():
    jmp("update")  # 00 → 00
    jmp("dec")  #      00 → 01
    jmp("inc")  #      00 → 10
    jmp("update")  #   00 → 11 (geçersiz)
    jmp("inc")  #      01 → 00
    jmp("update")
    jmp("update")
    jmp("dec")  #      01 → 11
    jmp("dec")  #      10 → 00
    jmp("update")
    jmp("update")
    jmp("inc")  #      10 → 11
    jmp("update")  #   11 → 00 (geçersiz)
    jmp("inc")  #      11 → 01
    label("dec")
    jmp(y_dec, "update")  # 11 → 10
    wrap_target()
    label("update")
    mov(isr, y)
    push(noblock)
    out(isr, 2)
    in_(pins, 2)
    mov(osr, isr)
    mov(pc, isr)
    label("inc")
    mov(y, invert(y))
    jmp(y_dec, "inc2")
    label("inc2")
    mov(y, invert(y))
    wrap()
    nop()
    nop()
    nop()
    nop()
    nop()
    nop()
    nop()
    nop()


class Sayac:
    def __init__(self, sm, pin):
        for p in (pin, pin + 1):
            Pin(p, Pin.IN)  # dirençler pini GND'ye çeker; iç direnç gerekmez
        self.sm = rp2.StateMachine(sm, dortlu, freq=125_000_000, in_base=Pin(pin))
        self.sm.exec("set(y, 0)")
        self.sm.active(1)
        self.sifir = 0

    def oku(self):
        # FIFO eski değerle dolu olabilir: boşalt, sonra gelen değer tazedir.
        for _ in range(self.sm.rx_fifo()):
            self.sm.get()
        n = self.sm.get()
        n -= self.sifir
        n &= 0xFFFFFFFF
        return n - 0x100000000 if n & 0x80000000 else n

    def sifirla(self):
        for _ in range(self.sm.rx_fifo()):
            self.sm.get()
        self.sifir = self.sm.get()


def yolla(yuk):
    cs = 0
    for b in yuk.encode():
        cs ^= b
    sys.stdout.write("%s*%02X\n" % (yuk, cs))


def calis():
    sol, sag = Sayac(0, 2), Sayac(1, 4)
    led = Pin("LED", Pin.OUT)
    girdi = select.poll()
    girdi.register(sys.stdin, select.POLLIN)
    kimlik = "ID depogoz-enkoder %s hz=%d" % (SURUM, HZ)
    yolla(kimlik)
    sonraki = time.ticks_ms()
    k = 0
    satir = ""
    while True:
        while girdi.poll(0):
            c = sys.stdin.read(1)
            if c in "\r\n":
                if satir == "I":
                    yolla(kimlik)
                elif satir == "R":
                    sol.sifirla()
                    sag.sifirla()
                satir = ""
            elif " " < c <= "~" and len(satir) < 16:
                satir += c
        yolla("E %d %d %d" % (time.ticks_ms(), sol.oku(), sag.oku()))
        k += 1
        if k % HZ == 0:
            led.toggle()
        sonraki = time.ticks_add(sonraki, 1000 // HZ)
        bekle = time.ticks_diff(sonraki, time.ticks_ms())
        if bekle > 0:
            time.sleep_ms(bekle)
        else:
            sonraki = time.ticks_ms()


if __name__ == "__main__":
    try:
        calis()
    except KeyboardInterrupt:
        pass  # Ctrl-C: komut istemine düş (yazılım güncellemek için)
    except Exception:
        import machine

        machine.reset()
