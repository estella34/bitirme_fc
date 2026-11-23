/**
 * Robotun çevresi, yukarıdan: LiDAR turunu nokta bulutu yerine kat planı gibi çizer.
 *
 *   açık zemin   LiDAR ışınlarının engele çarpmadan geçtiği alan (gerçekten boş görülen yer)
 *   kalın çizgi  ardışık noktalar birbirine yakınsa birleştirilir: duvar, raf, koli kenarı
 *   koyu alan    LiDAR'ın görmediği yer (arkası, engelin gölgesi, menzil dışı)
 *
 * Nokta sırası LiDAR'ın kendi açısına göre kurulur; montaj konumu (Ayarlar → LiDAR) bilinmezse
 * robot merkezi kullanılır, bu da yalnız yakın engellerde küçük bir bozulma yapar.
 */
import type { TeleopState } from "../../types";

export interface SafetyCfg {
  stop_distance_m: number;
  slow_distance_m: number;
  robot_width_m: number;
  robot_length_m: number;
  side_margin_m: number;
  /** Ön kameranın yeri (dönme merkezinden; m) ve aşağı eğimi (°): yol çizgilerinin izdüşümü. */
  cam?: { x: number; y: number; z: number; pitch: number };
  /** Elle sürüşte tam ileri + tam yanla çizilen yayın yarıçapı (m). */
  arc_radius_m?: number;
}

export const SAFETY_DEFAULT: SafetyCfg = {
  stop_distance_m: 0.35,
  slow_distance_m: 0.9,
  robot_width_m: 0.5,
  robot_length_m: 0.65,
  side_margin_m: 0.08,
};

export interface Palette {
  unknown: string;
  floor: string;
  grid: string;
  text: string;
  wall: string;
  body: string;
  beam: string;
  bad: string;
  warn: string;
}

export function readPalette(): Palette {
  const css = getComputedStyle(document.documentElement);
  const col = (name: string) => css.getPropertyValue(name).trim();
  // Görülen zemin ile görülmeyen yer net ayrılsın: aydınlık temada zemin beyaz, bilinmeyen gri.
  const light = document.documentElement.dataset.theme === "light";
  return {
    unknown: light ? col("--line-2") : col("--bg"),
    floor: light ? col("--panel") : col("--panel-3"),
    grid: col("--line-2"),
    text: col("--faint"),
    wall: col("--st-observed"),
    body: col("--rack"),
    beam: col("--beam"),
    bad: col("--st-conflict"),
    warn: col("--st-unreadable"),
  };
}

export interface SurroundOpts {
  scan: number[];
  state: TeleopState | null;
  safety: SafetyCfg;
  /** LiDAR'ın robottaki yeri (m, x ileri, y sol). */
  lidar: { x: number; y: number };
  /** Robotun önünde gösterilecek mesafe (m). */
  range: number;
  /** Robotun ekrandaki dikey yeri (0 üst, 1 alt). */
  originY: number;
  colors: Palette;
  compact?: boolean;
}

const GAP_RAD = (2.5 * Math.PI) / 180; // bundan büyük açı boşluğu: arada ölçüm yok

interface Pt {
  x: number;
  y: number;
  a: number;
  r: number;
}

/** Noktaları LiDAR'ın açısına göre sıralar. */
export function orderScan(scan: number[], lidar: { x: number; y: number }): Pt[] {
  const pts: Pt[] = [];
  for (let i = 0; i + 1 < scan.length; i += 2) {
    const x = scan[i];
    const y = scan[i + 1];
    const dx = x - lidar.x;
    const dy = y - lidar.y;
    pts.push({ x, y, a: Math.atan2(dy, dx), r: Math.hypot(dx, dy) });
  }
  pts.sort((p, q) => p.a - q.a);
  return pts;
}

/** İki komşu nokta aynı yüzeyin parçası mı (duvar çizgisi olarak birleşsin mi)? */
export function joined(p: Pt, q: Pt): boolean {
  if (q.a - p.a > GAP_RAD) return false;
  const limit = Math.max(0.12, Math.min(p.r, q.r) * 0.06);
  return Math.hypot(p.x - q.x, p.y - q.y) <= limit;
}

export function drawSurroundings(ctx: CanvasRenderingContext2D, w: number, h: number, o: SurroundOpts): void {
  const C = o.colors;
  const cfg = o.safety;
  const st = o.state;
  ctx.fillStyle = C.unknown;
  ctx.fillRect(0, 0, w, h);

  const ppm = Math.min(w / (o.range * 1.7), (h * o.originY * 0.95) / o.range);
  const cx = w / 2;
  const cy = h * o.originY;
  const px = (x: number, y: number): [number, number] => [cx - y * ppm, cy - x * ppm];
  const pts = orderScan(o.scan, o.lidar);
  const [lx, ly] = px(o.lidar.x, o.lidar.y);

  // 1) Görülen boş zemin: LiDAR'dan her noktaya uzanan ışınların kapladığı alan.
  if (pts.length > 2) {
    ctx.fillStyle = C.floor;
    ctx.beginPath();
    ctx.moveTo(lx, ly);
    for (let i = 0; i < pts.length; i++) {
      if (i > 0 && pts[i].a - pts[i - 1].a > GAP_RAD) ctx.lineTo(lx, ly);
      const [sx, sy] = px(pts[i].x, pts[i].y);
      ctx.lineTo(sx, sy);
    }
    ctx.closePath();
    ctx.fill();
  }

  // 2) Mesafe halkaları (metre)
  ctx.lineWidth = 1;
  ctx.strokeStyle = C.grid;
  ctx.fillStyle = C.text;
  ctx.font = `${o.compact ? 10 : 11}px 'IBM Plex Mono', monospace`;
  ctx.setLineDash([2, 4]);
  const maxR = Math.ceil(Math.hypot(w, h) / ppm);
  for (let r = 1; r <= maxR; r++) {
    ctx.beginPath();
    ctx.arc(cx, cy, r * ppm, 0, Math.PI * 2);
    ctx.stroke();
    if (cy - r * ppm > 8) ctx.fillText(`${r} m`, cx + 4, cy - r * ppm - 3);
  }
  ctx.setLineDash([]);

  // 3) Koruma koridoru: turuncu = yavaşlama, kırmızı = durma bölgesi
  const half = cfg.robot_width_m / 2 + cfg.side_margin_m;
  const front = cfg.robot_length_m / 2;
  const level = st?.safety?.level;
  const zone = (from: number, to: number, color: string, alpha: number) => {
    const [x0, y0] = px(front + to, half);
    const [x1, y1] = px(front + from, -half);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    ctx.globalAlpha = 1;
  };
  if (level !== "off") {
    zone(cfg.stop_distance_m, cfg.slow_distance_m, C.warn, level === "slow" ? 0.28 : 0.1);
    zone(0, cfg.stop_distance_m, C.bad, level === "stop" ? 0.45 : 0.14);
  }

  // 4) Duvarlar ve engeller: yakın komşular kalın çizgiyle birleşir
  ctx.strokeStyle = C.wall;
  ctx.fillStyle = C.wall;
  ctx.lineWidth = o.compact ? 2 : 2.5;
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  ctx.beginPath();
  for (let i = 0; i < pts.length; i++) {
    const [sx, sy] = px(pts[i].x, pts[i].y);
    if (i > 0 && joined(pts[i - 1], pts[i])) ctx.lineTo(sx, sy);
    else ctx.moveTo(sx, sy);
  }
  ctx.stroke();
  for (let i = 0; i < pts.length; i++) {
    const lone = (i === 0 || !joined(pts[i - 1], pts[i])) && (i === pts.length - 1 || !joined(pts[i], pts[i + 1]));
    if (!lone) continue;
    const [sx, sy] = px(pts[i].x, pts[i].y);
    ctx.fillRect(sx - 1.5, sy - 1.5, 3, 3);
  }
  // Koridora giren noktalar: durma ya da yavaşlama rengiyle
  for (const p of pts) {
    if (Math.abs(p.y) > half || p.x <= front || p.x - front > cfg.slow_distance_m) continue;
    ctx.fillStyle = p.x - front <= cfg.stop_distance_m ? C.bad : C.warn;
    const [sx, sy] = px(p.x, p.y);
    ctx.fillRect(sx - 2.5, sy - 2.5, 5, 5);
  }

  // 5) En yakın engel: koridoru kesen çizgi ve mesafe
  const near = st?.safety?.front_m;
  if (near != null && (level === "stop" || level === "slow")) {
    const color = level === "stop" ? C.bad : C.warn;
    const [ax, ay] = px(front + near, half + 0.05);
    const [bx] = px(front + near, -half - 0.05);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, ay);
    ctx.stroke();
    ctx.fillStyle = color;
    ctx.font = `${o.compact ? 11 : 12}px 'IBM Plex Mono', monospace`;
    ctx.fillText(`${near.toFixed(2).replace(".", ",")} m`, bx + 6, ay + 4);
  }

  // 6) Gövde ve yön oku
  const [bx, by] = px(front, cfg.robot_width_m / 2);
  ctx.fillStyle = C.body;
  ctx.globalAlpha = 0.9;
  ctx.fillRect(bx, by, cfg.robot_width_m * ppm, cfg.robot_length_m * ppm);
  ctx.globalAlpha = 1;
  ctx.fillStyle = C.beam;
  ctx.beginPath();
  const tip = Math.max(7, Math.min(12, ppm * 0.12));
  const [tx, ty] = px(front + 0.1, 0);
  ctx.moveTo(tx, ty - tip * 0.4);
  ctx.lineTo(tx - tip * 0.6, ty + tip);
  ctx.lineTo(tx + tip * 0.6, ty + tip);
  ctx.fill();

  // 7) Önümüzdeki 2 saniyede gidilecek yol
  const v = st?.v ?? 0;
  const wv = st?.w ?? 0;
  if (Math.abs(v) > 0.01 || Math.abs(wv) > 0.02) {
    ctx.strokeStyle = C.beam;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    let x = 0;
    let y = 0;
    let yaw = 0;
    for (let i = 0; i < 20; i++) {
      yaw += wv * 0.1;
      x += v * 0.1 * Math.cos(yaw);
      y += v * 0.1 * Math.sin(yaw);
      const [qx, qy] = px(x, y);
      ctx.lineTo(qx, qy);
    }
    ctx.stroke();
  }
}
