"""Engel koruması: gidiş yönündeki en yakın engele göre hızı sınırlar.

Robotun önünde (ve geri giderken arkasında) genişliği kadar bir koridora bakılır. LiDAR
noktaları tek bir yatay dilimdir; derinlik kamerasının noktaları o dilimin altında ve üstünde
kalan engelleri (palet çatalı, raf çıkıntısı) ekler. Dönüş yerinde serbesttir: operatör ya da
görev, sıkışan robotu çevirerek kurtarabilsin.

Kör yön: sensörler öndedir. LiDAR arkayı görmüyorsa (240° görüşlü Hokuyo gibi) geri gidişte
"yol açık" denmez; durum "blind" olur ve hız `blind_speed_mps` ile sınırlanır.

Bu yazılımsal korumadır; donanımsal acil durdurmanın (röle, güç anahtarı) yerini tutmaz.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from ..services.settings_store import SafetySettings

BODY_MIN_Z = 0.06  # bundan alçak noktalar zemindir
BODY_MAX_Z = 1.9  # bundan yüksek noktalar robotun üstünden geçer (direk hariç)
MIN_SCALE = 0.2  # yavaşlama bölgesinde inilen en düşük hız oranı
# LiDAR turunun kapsadığı açı bundan genişse arkayı da görüyor sayılır (360° dönen sensörler).
REAR_VISIBLE_SPAN_DEG = 300.0


def protective_distance(v: float, cfg: SafetySettings) -> float:
    """Hıza bağlı durma mesafesi (ISO 3691-4 koruma alanı): tepki süresinde gidilen yol + fren
    yolu + pay; ayardaki sabit durma mesafesinden küçük olmaz."""
    v = abs(v)
    s = v * cfg.response_time_s + v * v / (2 * cfg.brake_decel_mps2) + cfg.field_margin_m
    return max(cfg.stop_distance_m, s)


@dataclass
class SafetyState:
    # clear | slow | stop | blind (gidilen yön görülmüyor) | unknown (sensör verisi yok) | off
    level: str = "unknown"
    front_m: float | None = None  # ön tampondan en yakın engele mesafe
    rear_m: float | None = None
    scale: float = 1.0  # istenen çizgisel hıza uygulanan çarpan
    source: str | None = None  # en yakın engeli gören sensör
    stop_m: float | None = None  # bu hızdaki durma mesafesi (koruma alanı)

    def as_dict(self) -> dict:
        d = asdict(self)
        for k in ("front_m", "rear_m", "stop_m"):
            if d[k] is not None:
                d[k] = round(d[k], 2)
        d["scale"] = round(d["scale"], 2)
        return d


def _nearest(xs: np.ndarray) -> float | None:
    """Tek tük gürültü noktası robotu durdurmasın: en yakın üçüncü nokta alınır."""
    if xs.size == 0:
        return None
    if xs.size < 3:
        return float(xs.min())
    return float(np.partition(xs, 2)[2])


def corridor_distances(
    lidar_xy: np.ndarray | None,
    depth_xyz: np.ndarray | None,
    cfg: SafetySettings,
    rear_visible: bool = True,
) -> tuple[float | None, float | None, str | None]:
    """(ön, arka, kaynak): tamponlardan koridordaki en yakın engele mesafeler (m).
    Sensör o yönü görüyor ve koridor boşsa sonsuz; o yön için veri yoksa None döner.
    `rear_visible` False ise (LiDAR arkayı kapsamıyor) boş arka koridor "bilinmiyor" sayılır."""
    half_w = cfg.robot_width_m / 2 + cfg.side_margin_m
    half_l = cfg.robot_length_m / 2
    front: float | None = None
    rear: float | None = None
    source = None

    if lidar_xy is not None:
        front = np.inf
        rear = np.inf if rear_visible else None
        if len(lidar_xy):
            inside = np.abs(lidar_xy[:, 1]) <= half_w
            x = lidar_xy[inside, 0]
            f = _nearest(x[x > half_l] - half_l)
            r = _nearest(-x[x < -half_l] - half_l)
            if f is not None:
                front, source = f, "lidar"
            if r is not None:
                rear = r

    if depth_xyz is not None:
        if front is None:
            front = np.inf
        if len(depth_xyz):
            p = depth_xyz
            inside = (
                (np.abs(p[:, 1]) <= half_w)
                & (p[:, 2] > BODY_MIN_Z)
                & (p[:, 2] < BODY_MAX_Z)
                & (p[:, 0] > half_l)
            )
            f = _nearest(p[inside, 0] - half_l)
            if f is not None and f < front:
                front, source = f, "derinlik"

    return front, rear, source


def evaluate(
    v: float,
    lidar_xy: np.ndarray | None,
    depth_xyz: np.ndarray | None,
    cfg: SafetySettings,
    rear_visible: bool = True,
) -> SafetyState:
    """İstenen çizgisel hız `v` için koruma durumunu ve hız çarpanını hesaplar."""
    if not cfg.enabled:
        return SafetyState(level="off")
    front, rear, source = corridor_distances(lidar_xy, depth_xyz, cfg, rear_visible)
    stop = protective_distance(v, cfg)
    slow = max(cfg.slow_distance_m, stop + 0.1)
    state = SafetyState(front_m=front, rear_m=rear, source=source, stop_m=stop)
    ahead = front if v >= 0 else rear
    if ahead is None:
        # Sensörler çalışıyor ama gidilen yönü görmüyor (öndeki LiDAR ile geri gidiş): kör
        # hareket. Hiç sensör verisi yoksa "unknown".
        state.level = "blind" if front is not None else "unknown"
    elif ahead <= stop:
        state.level, state.scale = "stop", 0.0
    elif ahead < slow:
        ratio = (ahead - stop) / (slow - stop)
        state.level, state.scale = "slow", max(MIN_SCALE, ratio)
    else:
        state.level = "clear"
    if state.front_m == np.inf:
        state.front_m = None
    if state.rear_m == np.inf:
        state.rear_m = None
    return state
