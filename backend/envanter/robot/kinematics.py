"""Skid-steer (direksiyonsuz, iki yandan sürülen) şasi kinematiği.

Araçta tekerler sağa sola dönmez; dönüş, sol ve sağ tarafın hız farkıyla yapılır. Tekerler
dönüşte yana doğru kaydığı için gerçek dönüş hızı ideal diferansiyel sürüşten düşüktür; bu
`turn_efficiency` (0–1) ile modellenir ve sahada ölçülerek ayarlanır.

Eksenler: x ileri, y sol, yaw saat yönünün tersine (radyan). Hızlar m/s ve rad/s.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Chassis:
    track_width_m: float
    max_speed_mps: float  # görev oranı 1.0 iken tekerin çizgisel hızı
    turn_efficiency: float = 1.0
    max_duty: float = 1.0  # motorlara verilen gücün üst sınırı (güç kaynağı yetmiyorsa < 1)
    # Yerinde dönüşte her tarafa verilen en az güç: kızaklı teker düşük güçte zemini yenemez,
    # robot yerinde kalır (30 Kasım robotta otonom dönüş %16–37 güçte hiç dönmedi).
    spin_min_duty: float = 0.0

    @property
    def effective_track(self) -> float:
        """Kayma dahil eşdeğer iz genişliği: aynı dönüş için gereken hız farkını verir."""
        return self.track_width_m / max(self.turn_efficiency, 1e-3)

    @property
    def max_turn_rps(self) -> float:
        """Yerinde dönüşte ulaşılabilecek en yüksek açısal hız."""
        return 2 * self.max_speed_mps / self.effective_track


def wrap_angle(a: float) -> float:
    """Açıyı (−π, π] aralığına indirger."""
    return (a + math.pi) % (2 * math.pi) - math.pi


def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def slew(current: float, target: float, max_delta: float) -> float:
    """`current` değerini `target`a en çok `max_delta` kadar yaklaştırır (ivme sınırı)."""
    if target > current:
        return min(target, current + max_delta)
    return max(target, current - max_delta)


def mix(v: float, w: float, chassis: Chassis) -> tuple[float, float]:
    """Gövde hızı (v, ω) → (sol, sağ) görev oranı, her biri [−1, 1].

    İstek tekerin yapabileceğinden (ya da güç sınırından) büyükse iki taraf aynı oranda
    küçültülür; böylece hız düşer ama istenen eğrilik (dönüş yarıçapı) korunur.
    """
    half = chassis.effective_track / 2
    left = (v - w * half) / chassis.max_speed_mps
    right = (v + w * half) / chassis.max_speed_mps
    cap = min(1.0, max(chassis.max_duty, 1e-3))
    least = min(chassis.spin_min_duty, cap)
    # Neredeyse yerinde dönüş (iki taraf ters yönde) ve küçük olmayan bir dönüş istemi:
    # zayıf taraf en az `spin_min_duty`'ye çıkarılır, oran (dönüş yayı) korunur.
    if least > 0 and left * right < 0 and abs(w) >= 0.1:
        weak = min(abs(left), abs(right))
        if 0 < weak < least:
            left, right = left * least / weak, right * least / weak
    peak = max(1.0, abs(left) / cap, abs(right) / cap)
    return left / peak, right / peak


def body_velocity(left_mps: float, right_mps: float, chassis: Chassis) -> tuple[float, float]:
    """Teker hızları → gövde hızı (v, ω)."""
    return (left_mps + right_mps) / 2, (right_mps - left_mps) / chassis.effective_track


def integrate(
    x: float, y: float, yaw: float, v: float, w: float, dt: float
) -> tuple[float, float, float]:
    """Sabit (v, ω) ile dt süre ilerlemiş konum. Yay üzerinde kesin çözüm; ω≈0'da düz çizgi."""
    if abs(w) < 1e-6:
        return x + v * dt * math.cos(yaw), y + v * dt * math.sin(yaw), yaw
    r = v / w
    new_yaw = yaw + w * dt
    return (
        x + r * (math.sin(new_yaw) - math.sin(yaw)),
        y - r * (math.cos(new_yaw) - math.cos(yaw)),
        wrap_angle(new_yaw),
    )


def shape_axis(value: float, deadzone: float, expo: float) -> float:
    """Kol ekseni: ölü bölge + üstel eğri. expo=0 doğrusal, 1 tamamen kübik.

    Kübik bileşen çubuğun ortasında hassasiyeti artırır: küçük, ölçülü hareketler kolaylaşır.
    """
    mag = abs(value)
    if mag <= deadzone:
        return 0.0
    t = min(1.0, (mag - deadzone) / (1 - deadzone))
    shaped = (1 - expo) * t + expo * t**3
    return math.copysign(shaped, value)
