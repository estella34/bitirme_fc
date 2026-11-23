/**
 * Robotun ölçülerden üretilen nokta bulutu modeli (Robot sayfası): LiDAR'la taranmış gibi
 * görünür. Parçalar ölçüler değiştikçe yeniden çizilir; seçili parça parlak boyanır.
 *
 * Eksenler robotunki gibidir: x ileri, y sol, z yukarı; başlangıç noktası dönme merkezinin
 * yerdeki izdüşümüdür. three.js'e (y yukarı) çevirirken: X = x, Y = z, Z = −y.
 */
import { Grid, Html, Line, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import { BufferAttribute, BufferGeometry, CanvasTexture, Color, SRGBColorSpace } from "three";

export type RobotPart = "govde" | "teker" | "lidar" | "kamera" | "profil" | "direk" | "rafkam" | "batarya" | "tampon" | "merkez";

/** Gövdedeki dik profil: konum (dönme merkezinden ileri/sol), üst plakadan yükseklik, kesit. */
export interface Post {
  x: number;
  y: number;
  h: number;
  size: number;
}

/** Batarya: ortasının yeri (ileri/sol), altının üst plakadan yüksekliği, boy × en × yükseklik. */
export interface Battery {
  name: string;
  x: number;
  y: number;
  z: number;
  l: number;
  w: number;
  h: number;
  across: boolean; // boyu araca enine
  cells: number; // seri hücre sayısı
}

/** Ön koruma: gövdeden öne iki çubuk, uçlarında lastikten lastiğe çubuk, önünde plaka. */
export interface FrontBumper {
  rodOffset: number;
  rodLength: number;
  height: number;
  size: number;
  barLength: number; // 0: lastikten lastiğe
  plate: string;
  plateW: number;
  plateH: number;
}

/** Profil LiDAR'ın tarama düzlemini kesiyor ve görüş açısında mı? (O yönde LiDAR kördür.) */
export function postInLidarView(p: Post, d: Pick<RobotDims, "deck" | "lidar" | "lidarFov">): boolean {
  const { x, y, z, yaw } = d.lidar;
  if (z < d.deck - 0.005 || z > d.deck + p.h + 0.005) return false;
  const a = Math.atan2(p.y - y, p.x - x) - (yaw * Math.PI) / 180;
  const rel = Math.atan2(Math.sin(a), Math.cos(a));
  return Math.abs(rel) <= ((d.lidarFov / 2) * Math.PI) / 180 && Math.hypot(p.x - x, p.y - y) > 0.03;
}

/** Batarya LiDAR'ın tarama düzlemine denk geliyor ve görüş açısında mı? */
export function batteryInLidarView(b: Battery, d: Pick<RobotDims, "deck" | "lidar" | "lidarFov">): boolean {
  return postInLidarView({ x: b.x, y: b.y, h: b.h, size: b.w }, { ...d, deck: d.deck + b.z });
}

export interface RobotDims {
  length: number; // gövde boyu (m)
  width: number; // en dış genişlik, tekerler dahil (m)
  deck: number; // üst plakanın yerden yüksekliği
  wheelD: number;
  wheelW: number;
  track: number; // sol-sağ teker merkezleri arası
  base: number; // ön-arka teker merkezleri arası
  lidar: { x: number; y: number; z: number; yaw: number };
  lidarFov: number;
  posts: Post[];
  batteries: Battery[];
  bumper: FrontBumper | null;
  cam: { x: number; y: number; z: number; pitch: number };
  mastX: number;
  mastGap: number; // arkadaki kule profilinin öndekinden uzaklığı
  mastSize: number;
  rackCams: { name: string; h: number; side: "left" | "right" | "front" }[];
}

type V = [number, number, number];
const STEP = 0.008;

const COLORS: Record<RobotPart | "plaka" | "lastik" | "jant" | "turuncu" | "tarama" | "lens", string> = {
  govde: "#9aa6b2",
  plaka: "#e5e7eb",
  teker: "#4b5563",
  lastik: "#6b7280",
  jant: "#cbd5e1",
  lidar: "#1f2937",
  turuncu: "#f59e0b",
  tarama: "#f59e0b",
  kamera: "#d1d5db",
  lens: "#111827",
  direk: "#94a3b8",
  profil: "#b6c2ce",
  rafkam: "#38bdf8",
  batarya: "#facc15",
  tampon: "#aab6c3",
  merkez: "#f2791c",
};

/** Nokta biriktirici: her noktanın konumu, rengi ve hangi parçaya ait olduğu. */
class Cloud {
  p: number[] = [];
  c: string[] = [];
  part: RobotPart[] = [];
  fade: number[] = [];
  add(v: V, color: string, part: RobotPart, fade = 0) {
    this.p.push(v[0], v[2], -v[1]); // robot (x, y, z) → three (x, z, −y)
    this.c.push(color);
    this.part.push(part);
    this.fade.push(fade);
  }
  line(a: V, b: V, color: string, part: RobotPart, step = STEP, fade?: (t: number) => number) {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    const n = Math.max(1, Math.round(d / step));
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      this.add([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t], color, part, fade ? fade(t) : 0);
    }
  }
  box(c: V, s: V, color: string, part: RobotPart, step = STEP) {
    const [x0, x1, y0, y1, z0, z1] = [c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, c[2] - s[2] / 2, c[2] + s[2] / 2];
    for (const y of [y0, y1])
      for (const z of [z0, z1]) this.line([x0, y, z], [x1, y, z], color, part, step);
    for (const x of [x0, x1])
      for (const z of [z0, z1]) this.line([x, y0, z], [x, y1, z], color, part, step);
    for (const x of [x0, x1])
      for (const y of [y0, y1]) this.line([x, y, z0], [x, y, z1], color, part, step);
  }
  plane(x0: number, x1: number, y0: number, y1: number, z: number, color: string, part: RobotPart, step: number) {
    for (let x = x0; x <= x1 + 1e-9; x += step) for (let y = y0; y <= y1 + 1e-9; y += step) this.add([x, y, z], color, part);
  }
}

/** Tırtıklı, havasız lastikli teker: dingil y ekseninde. */
function wheel(cloud: Cloud, cx: number, cy: number, d: number, w: number) {
  const r = d / 2;
  const around = Math.max(24, Math.round((2 * Math.PI * r) / 0.006));
  const across = Math.max(3, Math.round(w / 0.006));
  for (let i = 0; i < around; i++) {
    const a = (i / around) * Math.PI * 2;
    for (let j = 0; j <= across; j++) {
      const y = cy - w / 2 + (w * j) / across;
      const knob = i % 3 === 0 && j % 2 === 0; // küçük küçük tutunma çıkıntıları
      const rr = r + (knob ? 0.004 : 0);
      cloud.add([cx + rr * Math.cos(a), y, r + rr * Math.sin(a)], knob ? COLORS.lastik : COLORS.teker, "teker");
    }
  }
  for (const side of [-1, 1]) {
    const y = cy + (side * w) / 2;
    for (let k = 0; k < 6; k++) {
      const rr = r * (0.5 + 0.1 * k);
      const n = Math.round((2 * Math.PI * rr) / 0.01);
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        cloud.add([cx + rr * Math.cos(a), y, r + rr * Math.sin(a)], k < 2 ? COLORS.jant : COLORS.teker, "teker");
      }
    }
  }
}

export function buildCloud(d: RobotDims, highlight: RobotPart | null, bg: string) {
  const cloud = new Cloud();
  const L = d.length;
  const bodyW = Math.max(0.1, d.track - d.wheelW - 0.02);
  const r = d.wheelD / 2;
  const bottom = Math.max(0.02, r - 0.03);

  // Gövde: alüminyum profil çerçeve + üst plaka
  cloud.box([0, 0, (bottom + d.deck) / 2], [L, bodyW, d.deck - bottom], COLORS.govde, "govde");
  for (const z of [bottom + 0.02, d.deck - 0.02]) {
    for (const y of [-bodyW / 2, bodyW / 2]) cloud.line([-L / 2, y, z], [L / 2, y, z], COLORS.govde, "govde");
  }
  cloud.plane(-L / 2 + 0.01, L / 2 - 0.01, -bodyW / 2 + 0.01, bodyW / 2 - 0.01, d.deck, COLORS.plaka, "govde", 0.014);
  // Gövde üstündeki dik profiller (20 mm sigma) ve üstlerindeki platform. LiDAR'ın tarama
  // düzlemini kesenler turuncu; arkalarında LiDAR'ın göremediği dilim kırmızımsı çizilir.
  const postTop = d.posts.length ? d.deck + Math.max(...d.posts.map((p) => p.h)) : d.deck;
  for (const p of d.posts) {
    const seen = postInLidarView(p, d);
    cloud.box([p.x, p.y, d.deck + p.h / 2], [p.size, p.size, p.h], seen ? COLORS.turuncu : COLORS.profil, "profil", 0.006);
    if (seen) {
      const { x: lx, y: ly, z: lz } = d.lidar;
      const dist = Math.hypot(p.x - lx, p.y - ly);
      const a0 = Math.atan2(p.y - ly, p.x - lx);
      const da = Math.atan2(p.size / 2 + 0.01, dist);
      for (let a = a0 - da; a <= a0 + da + 1e-9; a += da / 2)
        cloud.line([lx + dist * Math.cos(a), ly + dist * Math.sin(a), lz], [lx + 0.55 * Math.cos(a), ly + 0.55 * Math.sin(a), lz], "#ef4444", "profil", 0.02, () => 0.5);
    }
  }
  if (d.posts.length >= 2) {
    const xs = d.posts.map((p) => p.x);
    const ys = d.posts.map((p) => p.y);
    const [x0, x1, y0, y1] = [Math.min(...xs) - 0.02, Math.max(...xs) + 0.02, Math.min(...ys) - 0.02, Math.max(...ys) + 0.02];
    cloud.box([(x0 + x1) / 2, (y0 + y1) / 2, postTop + 0.005], [x1 - x0, y1 - y0, 0.01], COLORS.profil, "profil", 0.008);
    cloud.plane(x0, x1, y0, y1, postTop + 0.01, COLORS.plaka, "profil", 0.02);
  }
  // Arka tampon (tutma çubuğu)
  const bx = -L / 2 - 0.07;
  cloud.line([bx, -bodyW / 2 - 0.05, d.deck - 0.06], [bx, bodyW / 2 + 0.05, d.deck - 0.06], COLORS.govde, "govde", 0.006);
  for (const y of [-bodyW / 2 + 0.06, bodyW / 2 - 0.06]) cloud.line([bx, y, d.deck - 0.06], [-L / 2, y, d.deck - 0.06], COLORS.govde, "govde", 0.006);

  // Ön koruma: öne iki kısa çubuk, uçlarında lastikten lastiğe uzun çubuk
  if (d.bumper) {
    const b = d.bumper;
    const tip = L / 2 + b.rodLength;
    for (const y of [-b.rodOffset, b.rodOffset])
      cloud.box([L / 2 + b.rodLength / 2, y, b.height], [b.rodLength, b.size, b.size], COLORS.tampon, "tampon", 0.004);
    const len = b.barLength || d.track + d.wheelW;
    for (let y = -len / 2; y <= len / 2 + 1e-9; y += 0.006)
      for (const [dx, dz] of [[0, -1], [0, 1], [-1, -1], [-1, 0], [-1, 1], [1, -1], [1, 0], [1, 1]])
        cloud.add([tip + b.size / 2 + (dx * b.size) / 2, y, b.height + (dz * b.size) / 2], COLORS.tampon, "tampon");
  }
  // Bataryaların kenarları (gövdeleri ve yazıları aşağıda dolu çizilir)
  for (const b of d.batteries)
    cloud.box([b.x, b.y, d.deck + b.z + b.h / 2], b.across ? [b.w, b.l, b.h] : [b.l, b.w, b.h], COLORS.batarya, "batarya", 0.006);

  // Dört teker
  for (const x of [-d.base / 2, d.base / 2]) for (const y of [-d.track / 2, d.track / 2]) wheel(cloud, x, y, d.wheelD, d.wheelW);

  // LiDAR (Hokuyo UTM-30LX): kare taban, silindir kafa, turuncu tarama penceresi
  const { x: lx, y: ly, z: lz } = d.lidar;
  cloud.box([lx, ly, lz - 0.045], [0.06, 0.06, 0.04], COLORS.lidar, "lidar", 0.005);
  for (let h = lz - 0.025; h <= lz + 0.03; h += 0.006) {
    const window = Math.abs(h - lz) < 0.008;
    const n = 26;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      cloud.add([lx + 0.025 * Math.cos(a), ly + 0.025 * Math.sin(a), h], window ? COLORS.turuncu : COLORS.lidar, "lidar");
    }
  }
  // Tarama düzlemi: 270°, 0,35 m yarıçap (seyrek)
  const yaw = (d.lidar.yaw * Math.PI) / 180;
  for (let i = 0; i <= 90; i++) {
    const a = yaw - (135 * Math.PI) / 180 + (i / 90) * ((270 * Math.PI) / 180);
    cloud.add([lx + 0.35 * Math.cos(a), ly + 0.35 * Math.sin(a), lz], COLORS.tarama, "lidar", 0.55);
  }

  // Ön kamera (RealSense D435) ve görüş konisi
  const { x: cx, y: cy, z: cz } = d.cam;
  cloud.box([cx, cy, cz], [0.025, 0.09, 0.025], COLORS.kamera, "kamera", 0.004);
  for (const dy of [-0.03, 0, 0.03]) cloud.add([cx + 0.013, cy + dy, cz], COLORS.lens, "kamera");
  const pitch = (d.cam.pitch * Math.PI) / 180;
  const hf = (69 / 2) * (Math.PI / 180);
  const vf = (42 / 2) * (Math.PI / 180);
  for (const sh of [-1, 1])
    for (const sv of [-1, 1]) {
      const dir: V = [1, sh * Math.tan(hf), -Math.tan(pitch) + sv * Math.tan(vf)];
      const len = 0.35;
      cloud.line([cx, cy, cz], [cx + dir[0] * len, cy + dir[1] * len, cz + dir[2] * len], COLORS.kamera, "kamera", 0.012, () => 0.6);
    }

  // Kule: LiDAR'ın arkasında iki dik profil; yukarı doğru çıkar ve kaybolur
  const base = postTop + 0.01;
  const top = base + 1.3;
  const ms = d.mastSize / 2;
  for (const mx of d.mastGap > 0 ? [d.mastX, d.mastX - d.mastGap] : [d.mastX]) {
    for (const dy of [-ms, ms])
      for (const dx of [-ms, ms]) cloud.line([mx + dx, dy, base], [mx + dx, dy, top], COLORS.direk, "direk", 0.006, (t) => t ** 1.4);
    // sigma profilin yüzlerindeki kanal: ortadan bir çizgi
    for (const [dx, dy] of [[ms, 0], [-ms, 0], [0, ms], [0, -ms]])
      cloud.line([mx + dx, dy, base], [mx + dx, dy, top], COLORS.direk, "direk", 0.012, (t) => Math.min(1, 0.35 + t ** 1.4));
  }
  // Raf kameraları direkte, baktıkları yana
  for (const rc of d.rackCams) {
    const z = Math.min(rc.h, top - 0.02);
    const t = (z - base) / (top - base);
    const s = rc.side === "left" ? 1 : rc.side === "right" ? -1 : 0;
    const at: V = [d.mastX + (s === 0 ? 0.04 : 0), s * 0.045, z];
    cloud.box(at, [0.03, 0.03, 0.03], COLORS.rafkam, "rafkam", 0.004);
    const tip: V = s === 0 ? [at[0] + 0.12, at[1], z] : [at[0], at[1] + s * 0.12, z];
    cloud.line(at, tip, COLORS.rafkam, "rafkam", 0.01, () => Math.min(0.8, t * 0.6));
  }

  // Dönme merkezi
  cloud.line([-0.06, 0, 0.002], [0.06, 0, 0.002], COLORS.merkez, "merkez", 0.004);
  cloud.line([0, -0.06, 0.002], [0, 0.06, 0.002], COLORS.merkez, "merkez", 0.004);

  const n = cloud.c.length;
  const positions = new Float32Array(cloud.p);
  const colors = new Float32Array(n * 3);
  const back = new Color(bg);
  const tmp = new Color();
  for (let i = 0; i < n; i++) {
    tmp.set(cloud.c[i]);
    if (highlight && cloud.part[i] !== highlight) tmp.lerp(back, 0.65); // seçili parça öne çıksın
    if (highlight && cloud.part[i] === highlight) tmp.lerp(new Color("#ffffff"), 0.15);
    if (cloud.fade[i]) tmp.lerp(back, cloud.fade[i]);
    colors[i * 3] = tmp.r;
    colors[i * 3 + 1] = tmp.g;
    colors[i * 3 + 2] = tmp.b;
  }
  return { positions, colors, count: n };
}

const t3 = (v: V): V => [v[0], v[2], -v[1]];

function Dim({ a, b, label, part, onPick }: { a: V; b: V; label: string; part: RobotPart; onPick: (p: RobotPart) => void }) {
  const mid: V = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
  return (
    <>
      <Line points={[t3(a), t3(b)]} color="#f2791c" lineWidth={1.5} dashed dashSize={0.015} gapSize={0.01} />
      <Html position={t3(mid)} center zIndexRange={[10, 0]}>
        <button type="button" className="rm-dim" onClick={() => onPick(part)}>
          {label}
        </button>
      </Html>
    </>
  );
}

/** Tuvale çizilen dokuyu üretir; bileşen kapanınca bırakır. */
function useCanvasTexture(w: number, h: number, draw: (c: CanvasRenderingContext2D, w: number, h: number) => void, key: string) {
  const texture = useMemo(() => {
    const el = document.createElement("canvas");
    el.width = w;
    el.height = h;
    const c = el.getContext("2d");
    if (c) draw(c, w, h);
    const t = new CanvasTexture(el);
    t.colorSpace = SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => texture.dispose(), [texture]);
  return texture;
}

/** Metni verilen genişlik ve yüksekliğe sığdırıp ortalar. */
function fitText(c: CanvasRenderingContext2D, text: string, cx: number, cy: number, maxW: number, maxH: number, weight = 800) {
  let size = maxH;
  do c.font = `${weight} ${size}px Arial, "Helvetica Neue", sans-serif`;
  while (c.measureText(text).width > maxW && (size -= 2) > 8);
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.fillText(text, cx, cy);
}

const DIM = "#5b6470"; // başka parça seçiliyken dolu yüzeylerin sönük çarpanı

/** LiPo batarya: koyu kılıf, sarı bantta gerilim ve hücre sayısı, kırmızı/siyah güç ucu, beyaz denge soketi. */
function BatteryMesh({ b, deck, dim, onPick }: { b: Battery; deck: number; dim: boolean; onPick: () => void }) {
  const face = (c: CanvasRenderingContext2D, w: number, h: number) => {
    c.fillStyle = "#16264a";
    c.fillRect(0, 0, w, h);
    c.fillStyle = "#facc15";
    c.fillRect(0, 0, w * 0.07, h);
    c.fillRect(w * 0.93, 0, w * 0.07, h);
  };
  const top = useCanvasTexture(
    512,
    Math.max(64, Math.round((512 * b.w) / b.l)),
    (c, w, h) => {
      face(c, w, h);
      c.fillStyle = "#facc15";
      c.beginPath(); // şimşek
      for (const [x, y] of [[0.16, 0.16], [0.11, 0.56], [0.155, 0.56], [0.13, 0.86], [0.215, 0.42], [0.165, 0.42], [0.2, 0.16]]) c.lineTo(x * w, y * h);
      c.fill();
      c.fillStyle = "#ffffff";
      fitText(c, b.name, w * 0.56, h * 0.3, w * 0.62, h * 0.36);
      c.fillStyle = "#facc15";
      fitText(c, `${b.cells}S LiPo  ${(b.cells * 3.7).toFixed(1).replace(".", ",")} V`, w * 0.56, h * 0.68, w * 0.62, h * 0.3);
    },
    `t${b.name}|${b.cells}|${b.l}|${b.w}`,
  );
  const side = useCanvasTexture(
    512,
    Math.max(48, Math.round((512 * b.h) / b.l)),
    (c, w, h) => {
      face(c, w, h);
      c.fillStyle = "#ffffff";
      fitText(c, `${b.name} · ${b.cells}S`, w * 0.5, h * 0.52, w * 0.72, h * 0.5);
    },
    `s${b.name}|${b.cells}|${b.l}|${b.h}`,
  );
  const tint = dim ? DIM : "#ffffff";
  const plain = dim ? "#1b2436" : "#22345f";
  const ex = b.l / 2; // güç uçlarının çıktığı uç
  return (
    <group
      position={[b.x, deck + b.z + b.h / 2, -b.y]}
      rotation={[0, b.across ? Math.PI / 2 : 0, 0]}
      onClick={(e) => {
        e.stopPropagation();
        onPick();
      }}
    >
      <mesh>
        <boxGeometry args={[b.l - 0.001, b.h - 0.001, b.w - 0.001]} />
        <meshBasicMaterial attach="material-0" color={plain} />
        <meshBasicMaterial attach="material-1" color={plain} />
        <meshBasicMaterial attach="material-2" map={top} color={tint} toneMapped={false} />
        <meshBasicMaterial attach="material-3" color={plain} />
        <meshBasicMaterial attach="material-4" map={side} color={dim ? DIM : "#d4d8e0"} toneMapped={false} />
        <meshBasicMaterial attach="material-5" map={side} color={dim ? DIM : "#d4d8e0"} toneMapped={false} />
      </mesh>
      {(
        [
          ["#ef4444", -0.005],
          ["#0b0f16", 0.005],
        ] as const
      ).map(([color, z]) => (
        <mesh key={color} position={[ex + 0.013, 0, z]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.0028, 0.0028, 0.026, 10]} />
          <meshBasicMaterial color={color} />
        </mesh>
      ))}
      <mesh position={[ex + 0.033, 0, 0]}>
        <boxGeometry args={[0.016, 0.009, 0.018]} />
        <meshBasicMaterial color={dim ? "#6b5a12" : "#facc15"} />
      </mesh>
      <mesh position={[ex + 0.006, b.h * 0.28, b.w * 0.3]}>
        <boxGeometry args={[0.012, 0.006, 0.016]} />
        <meshBasicMaterial color={dim ? "#6b7280" : "#f8fafc"} />
      </mesh>
    </group>
  );
}

/** Türk plakası: solda mavi TR şeridi. Üst kenarı uzun çubuğun üst kenarıyla hizalıdır. */
function Plate({ b, front, dim, onPick }: { b: FrontBumper; front: number; dim: boolean; onPick: () => void }) {
  const map = useCanvasTexture(
    1040,
    Math.max(64, Math.round((1040 * b.plateH) / b.plateW)),
    (c, w, h) => {
      c.fillStyle = "#ffffff";
      c.fillRect(0, 0, w, h);
      const strip = Math.min(w * 0.1, h * 0.55);
      c.fillStyle = "#0b4ea2";
      c.fillRect(0, 0, strip, h);
      c.fillStyle = "#ffffff";
      fitText(c, "TR", strip / 2 + 2, h * 0.76, strip * 0.72, h * 0.26, 700);
      c.fillStyle = "#0b0f16";
      fitText(c, b.plate, strip + (w - strip) / 2, h * 0.54, (w - strip) * 0.9, h * 0.8);
      c.strokeStyle = "#0b0f16";
      c.lineWidth = Math.max(6, h * 0.035);
      c.strokeRect(c.lineWidth / 2, c.lineWidth / 2, w - c.lineWidth, h - c.lineWidth);
    },
    `${b.plate}${b.plateW}${b.plateH}`,
  );
  const thick = 0.003;
  const top = b.height + b.size / 2;
  return (
    <mesh
      position={[front + thick / 2, top - b.plateH / 2, 0]}
      onClick={(e) => {
        e.stopPropagation();
        onPick();
      }}
    >
      <boxGeometry args={[thick, b.plateH, b.plateW]} />
      {[0, 1, 2, 3, 4, 5].map((i) =>
        i === 0 ? (
          <meshBasicMaterial key={i} attach="material-0" map={map} color={dim ? DIM : "#ffffff"} toneMapped={false} />
        ) : (
          <meshBasicMaterial key={i} attach={`material-${i}`} color={dim ? "#3a4350" : "#9ca3af"} />
        ),
      )}
    </mesh>
  );
}

const cm = (m: number) => `${Math.round(m * 1000) / 10} cm`;

export function RobotModel({
  dims,
  highlight,
  onPick,
  bg,
}: {
  dims: RobotDims;
  highlight: RobotPart | null;
  onPick: (p: RobotPart) => void;
  bg: string;
}) {
  const geometry = useMemo(() => {
    const { positions, colors } = buildCloud(dims, highlight, bg);
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(positions, 3));
    g.setAttribute("color", new BufferAttribute(colors, 3));
    return g;
  }, [dims, highlight, bg]);

  const r = dims.wheelD / 2;
  const fy = dims.track / 2 + dims.wheelW / 2 + 0.06;
  return (
    <Canvas camera={{ position: [0.95, 0.75, 1.05], fov: 40 }} dpr={[1, 2]}>
      <color attach="background" args={[bg]} />
      <points geometry={geometry}>
        <pointsMaterial size={0.0065} vertexColors sizeAttenuation />
      </points>
      {dims.batteries.map((b, i) => (
        <BatteryMesh key={i} b={b} deck={dims.deck} dim={!!highlight && highlight !== "batarya"} onPick={() => onPick("batarya")} />
      ))}
      {dims.bumper?.plate && (
        <Plate
          b={dims.bumper}
          front={dims.length / 2 + dims.bumper.rodLength + dims.bumper.size + 0.001}
          dim={!!highlight && highlight !== "tampon"}
          onPick={() => onPick("tampon")}
        />
      )}
      <Grid
        args={[4, 4]}
        cellSize={0.1}
        sectionSize={0.5}
        cellColor="#334155"
        sectionColor="#475569"
        fadeDistance={4}
        infiniteGrid
      />
      <Dim a={[dims.base / 2, fy, 0]} b={[dims.base / 2, fy, dims.wheelD]} label={`Teker çapı ${cm(dims.wheelD)}`} part="teker" onPick={onPick} />
      <Dim
        a={[-dims.base / 2 - r - 0.05, -dims.track / 2, r]}
        b={[-dims.base / 2 - r - 0.05, dims.track / 2, r]}
        label={`İz genişliği ${cm(dims.track)}`}
        part="teker"
        onPick={onPick}
      />
      <Dim a={[-dims.base / 2, fy, r]} b={[dims.base / 2, fy, r]} label={`Dingil arası ${cm(dims.base)}`} part="teker" onPick={onPick} />
      <Dim
        a={[-dims.length / 2, -fy, dims.deck]}
        b={[dims.length / 2, -fy, dims.deck]}
        label={`Gövde boyu ${cm(dims.length)}`}
        part="govde"
        onPick={onPick}
      />
      <Dim
        a={[dims.lidar.x + 0.1, dims.lidar.y, 0]}
        b={[dims.lidar.x + 0.1, dims.lidar.y, dims.lidar.z]}
        label={`LiDAR ${cm(dims.lidar.z)}`}
        part="lidar"
        onPick={onPick}
      />
      <Dim
        a={[dims.cam.x + 0.06, dims.cam.y - 0.12, 0]}
        b={[dims.cam.x + 0.06, dims.cam.y - 0.12, dims.cam.z]}
        label={`Ön kamera ${cm(dims.cam.z)}`}
        part="kamera"
        onPick={onPick}
      />
      <Html position={t3([0, 0, 0])} center zIndexRange={[10, 0]}>
        <button type="button" className="rm-dim is-center" onClick={() => onPick("merkez")}>
          dönme merkezi
        </button>
      </Html>
      <Html position={t3([dims.length / 2 + 0.25, 0, 0.01])} center zIndexRange={[10, 0]}>
        <span className="rm-dim is-faint">ileri →</span>
      </Html>
      <OrbitControls makeDefault target={[0, 0.25, 0]} minDistance={0.4} maxDistance={4} maxPolarAngle={Math.PI / 2.02} />
    </Canvas>
  );
}
