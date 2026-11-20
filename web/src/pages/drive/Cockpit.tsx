/**
 * Tam ekran sürüş: endüstriyel uzaktan kumanda paneli (forklift/transpalet HMI'si gibi).
 *
 *   üst şerit   mantar acil stop, LINK (gecikme), DEADMAN, CAM (kare/sn), kip, hız kipi, ayarlar
 *   kamera      tüm ekran; ince yol çizgileri ve gerçek fren eşikleri (yavaşla / dur)
 *   sol üst     çevre (LiDAR, robot sabit, ileri yukarı): kamera ~6 kare/sn olduğu için anlık tepki buradan
 *   sağ üst     hız, dönüş, sol/sağ motor torku (güç kesme sınırı çizgisiyle)
 *   alt orta    yakınlık yayları: sol-ön, ön, sağ-ön
 *   alt köşeler dokunmatik yön ve dönüş kolları (telefon, tablet)
 *
 * Sürmeye başlayınca kendiliğinden açılır (DrivePage), 10 sn sürülmeyince ya da Esc ile kapanır.
 * Telefon dikey tutulursa panel 90° döndürülür: tarayıcılar ekranı kendisi yan çeviremez.
 *
 * Tarayıcının gerçek tam ekranı yalnız ayarlar menüsünden ya da F ile açılır; sürüş tuşlarıyla
 * açılmaz: geçiş anında tuş bırakma olayı kaybolursa robot yürümeye devam edebilirdi.
 */
import { useEffect, useRef, useState } from "react";
import { api } from "../../api";
import { MODE, fmtNum } from "../../format";
import { attempt, useStore } from "../../store";
import type { Teleop } from "../../teleop";
import type { TeleopState } from "../../types";
import { useInterval } from "../../ui";
import { SpeedSteps } from "./DriveDash";
import { PREF, readFlag, touchScreen, writeFlag } from "./prefs";
import { SurroundView } from "./SurroundView";
import type { SafetyCfg } from "./surroundings";
import { TouchDrive } from "./TouchDrive";
import { useFrontFrame } from "./useFrontFrame";

export interface CamMount {
  x: number;
  y: number;
  z: number;
  pitch: number; // + aşağı bakar (°)
}

export const IDLE_CLOSE_MS = 10_000;

/**
 * Motor gücünün bilinen üst sınırı: 19 Kasım'da tekerler havadayken %58'de güç kesildi
 * (regülatör akım sınırı şüphesi, docs/DEVIR_NOTU.md). Güç kaynağı düzelince güncellenmeli.
 */
export const DUTY_LIMIT = 0.58;

// RealSense D435 renkli görüş açısı (tüm 16:9 kiplerinde aynı) ve derinlik görüş açısı (°).
const FOV = { color: [69, 42], depth: [87, 58] } as const;
const IMG_W = 424;
const IMG_H = 240;
const AMBER = "#f59e0b";
const RED = "#dc2626";
const STEEL = "rgba(226, 232, 240, 0.85)";

function projector(cam: CamMount, view: "color" | "depth") {
  const [hf, vf] = FOV[view];
  const fx = IMG_W / 2 / Math.tan((hf * Math.PI) / 360);
  const fy = IMG_H / 2 / Math.tan((vf * Math.PI) / 360);
  const p = (cam.pitch * Math.PI) / 180;
  const cp = Math.cos(p);
  const sp = Math.sin(p);
  // Zemindeki (X ileri, Y sol) noktanın görüntüdeki yeri; kameranın arkasındaysa null.
  return (X: number, Y: number): [number, number] | null => {
    const dx = X - cam.x;
    const dy = Y - cam.y;
    const dz = -cam.z;
    const zc = dx * cp - dz * sp;
    const yc = -dz * cp - dx * sp;
    if (zc < 0.08) return null;
    return [IMG_W / 2 + (fx * -dy) / zc, IMG_H / 2 + (fy * yc) / zc];
  };
}

/**
 * Kamera üstündeki kılavuz: robot gövdesinin 2 m boyunca izleyeceği yol (ince çizgi) ve
 * engel korumasının gerçek eşikleri (sarı kesikli: yavaşla, kırmızı kesikli: dur).
 */
export function Guides({
  state,
  safety,
  cam,
  view,
}: {
  state: TeleopState | null;
  safety: SafetyCfg;
  cam: CamMount;
  view: "color" | "depth";
}) {
  const v = state?.v ?? 0;
  const w = state?.w ?? 0;
  if (v < -0.02) return null; // geri gidiyor: kamera arkayı görmüyor
  const proj = projector(cam, view);
  const half = safety.robot_width_m / 2;
  const front = safety.robot_length_m / 2;
  const k = Math.abs(v) > 0.02 ? w / v : 0;
  const at = (s: number, side: number) => {
    const th = k * s;
    const cx = Math.abs(k) < 1e-3 ? s : Math.sin(th) / k;
    const cy = Math.abs(k) < 1e-3 ? 0 : (1 - Math.cos(th)) / k;
    return proj(
      cx + front * Math.cos(th) - side * half * Math.sin(th),
      cy + front * Math.sin(th) + side * half * Math.cos(th),
    );
  };
  const line = (side: number) => {
    const out: string[] = [];
    for (let s = 0; s <= 2.0001; s += 0.05) {
      const q = at(s, side);
      if (q) out.push(`${q[0].toFixed(1)},${q[1].toFixed(1)}`);
    }
    return out.join(" ");
  };
  const marks: { d: number; color: string; dash: string; label: string }[] = [
    { d: safety.stop_distance_m, color: RED, dash: "4 3", label: "DUR" },
    { d: safety.slow_distance_m, color: AMBER, dash: "4 3", label: "YAVAŞ" },
    { d: 2, color: STEEL, dash: "1 4", label: "" },
  ];
  return (
    <svg className="ck-guides" viewBox={`0 0 ${IMG_W} ${IMG_H}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <defs>
        <clipPath id="ck-frame">
          <rect width={IMG_W} height={IMG_H} />
        </clipPath>
      </defs>
      <g clipPath="url(#ck-frame)">
        {[-1, 1].map((side) => (
          <polyline
            key={side}
            points={line(side)}
            fill="none"
            stroke={STEEL}
            strokeWidth={1.2}
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {marks.map(({ d, color, dash, label }) => {
          const a = at(d, 1);
          const b = at(d, -1);
          if (!a || !b) return null;
          return (
            <g key={d}>
              <line
                x1={a[0]}
                y1={a[1]}
                x2={b[0]}
                y2={b[1]}
                stroke={color}
                strokeWidth={1.5}
                strokeDasharray={dash}
                vectorEffect="non-scaling-stroke"
              />
              <text x={b[0] + 4} y={b[1] + 2.5} className="ck-guide-label" fill={color}>
                {fmtNum(d, 2)} m{label ? ` ${label}` : ""}
              </text>
            </g>
          );
        })}
      </g>
    </svg>
  );
}

interface Proximity {
  left: number | null;
  front: number | null;
  right: number | null;
}

/** LiDAR noktalarından üç bölgede en yakın engel: sol-ön, ön (gövde koridoru), sağ-ön (m). */
export function proximity(scan: number[], safety: SafetyCfg): Proximity {
  const half = safety.robot_width_m / 2 + safety.side_margin_m;
  const front = safety.robot_length_m / 2;
  const out: Proximity = { left: null, front: null, right: null };
  const keep = (key: keyof Proximity, d: number) => {
    if (d <= 3 && (out[key] == null || d < (out[key] as number))) out[key] = d;
  };
  for (let i = 0; i + 1 < scan.length; i += 2) {
    const x = scan[i];
    const y = scan[i + 1];
    if (x < front - 0.05) continue; // gövdenin yanı ve arkası bu göstergede yok
    const ax = Math.max(0, x - front);
    if (Math.abs(y) <= half) keep("front", ax);
    else if (y > half) keep("left", Math.hypot(ax, y - half));
    else keep("right", Math.hypot(ax, -y - half));
  }
  return out;
}

function ProximityHud({
  scan,
  state,
  safety,
}: {
  scan: { current: number[] };
  state: TeleopState | null;
  safety: SafetyCfg;
}) {
  const [p, setP] = useState<Proximity>({ left: null, front: null, right: null });
  useInterval(() => setP(proximity(scan.current, safety)), 120);
  // Ön bölgede sunucunun engel koruması (LiDAR + derinlik) esastır.
  const serverFront = state?.safety?.front_m ?? null;
  const front = serverFront != null && (p.front == null || serverFront < p.front) ? serverFront : p.front;
  const tone = (d: number | null) =>
    d == null || d > safety.slow_distance_m ? "is-clear" : d > safety.stop_distance_m ? "is-slow" : "is-stop";
  const arc = (a0: number, a1: number, r: number) => {
    const pt = (a: number) => [100 + r * Math.cos((a * Math.PI) / 180), 92 - r * Math.sin((a * Math.PI) / 180)];
    const [x0, y0] = pt(a0);
    const [x1, y1] = pt(a1);
    return `M${x0.toFixed(1)} ${y0.toFixed(1)} A${r} ${r} 0 0 0 ${x1.toFixed(1)} ${y1.toFixed(1)}`;
  };
  const zones: { key: string; d: number | null; a: [number, number]; lx: number; ly: number }[] = [
    { key: "right", d: p.right, a: [18, 62], lx: 172, ly: 40 },
    { key: "front", d: front, a: [70, 110], lx: 100, ly: 14 },
    { key: "left", d: p.left, a: [118, 162], lx: 28, ly: 40 },
  ];
  const off = state?.safety?.level === "off";
  return (
    <div className="ck-prox" role="status" aria-label="Yakınlık: sol ön, ön, sağ ön">
      <svg viewBox="0 0 200 112" aria-hidden="true">
        {zones.map((z) => (
          <g key={z.key} className={tone(z.d)}>
            <path d={arc(z.a[0], z.a[1], 62)} className="ck-prox-arc" />
            <path d={arc(z.a[0], z.a[1], 50)} className="ck-prox-arc is-inner" />
            {z.d != null && z.d <= safety.slow_distance_m && (
              <text x={z.lx} y={z.ly} textAnchor="middle" className="ck-prox-label">
                {fmtNum(z.d, 2)}
              </text>
            )}
          </g>
        ))}
        <rect x="88" y="72" width="24" height="32" rx="2" className="ck-prox-body" />
        <path d="M94 80 L100 74 L106 80" className="ck-prox-nose" />
      </svg>
      {off && <span className="ck-prox-off">Engel koruması kapalı</span>}
    </div>
  );
}

/** Çift yönlü dikey tork barı: yukarı ileri, aşağı geri; güç kesme sınırı kırmızı çizgi. */
function TorqueBar({ label, value, amps }: { label: string; value: number; amps?: number | null }) {
  const v = Math.max(-1, Math.min(1, value));
  const over = Math.abs(v) >= DUTY_LIMIT - 0.03;
  return (
    <div className="ck-torque">
      <div className="ck-torque-track">
        <i className="ck-torque-limit" style={{ bottom: `${50 + DUTY_LIMIT * 50}%` }} />
        <i className="ck-torque-limit" style={{ bottom: `${50 - DUTY_LIMIT * 50}%` }} />
        <i className="ck-torque-zero" />
        <b
          className={over ? "is-over" : undefined}
          style={v >= 0 ? { bottom: "50%", height: `${v * 50}%` } : { top: "50%", height: `${-v * 50}%` }}
        />
      </div>
      <span>{label}</span>
      <small>
        {v < -0.005 ? "−" : ""}%{Math.round(Math.abs(v) * 100)}
      </small>
      {amps != null && <small className="ck-amps">{fmtNum(amps, 1)} A</small>}
    </div>
  );
}

function Led({
  on,
  tone,
  label,
  value,
}: {
  on: boolean;
  tone: "ok" | "warn" | "bad" | "off";
  label: string;
  value?: string;
}) {
  return (
    <span className={`ck-led is-${on ? tone : "off"}`}>
      <i aria-hidden="true" />
      {label}
      {value && <b>{value}</b>}
    </span>
  );
}

/** Mantar acil stop: sürüş kanalından ve ayrıca HTTP'den yollanır (biri kopuksa öbürü yetişsin). */
function MushroomEstop({ teleop }: { teleop: Teleop }) {
  return (
    <button
      type="button"
      className="ck-estop"
      onClick={() => {
        teleop.estop();
        void attempt(() => api.estop("Tam ekran sürüşten acil dur"));
      }}
      aria-label="Acil dur"
      title="Acil dur (Boşluk)"
    >
      <span>STOP</span>
    </button>
  );
}

export function Cockpit({
  state,
  link,
  scan,
  safety,
  lidar,
  cam,
  idleMs,
  teleop,
  canDrive,
  scale,
  onScale,
  onClose,
}: {
  state: TeleopState | null;
  link: { ok: boolean; error?: string };
  scan: { current: number[] };
  safety: SafetyCfg;
  lidar: { x: number; y: number };
  cam: CamMount;
  idleMs: number;
  teleop: Teleop;
  canDrive: boolean;
  scale: number;
  onScale: (v: number) => void;
  onClose: () => void;
}) {
  const can = useStore((s) => s.can);
  const [view, setView] = useState<"color" | "depth">("color");
  const hasDepth = !!state?.depth;
  const { src, lost, fps } = useFrontFrame(view, hasDepth, 1280);
  const root = useRef<HTMLDivElement>(null);
  const [fs, setFs] = useState(false);
  const [menu, setMenu] = useState(false);
  const [touch, setTouch] = useState(() => readFlag(PREF.touch, touchScreen()));
  const [portrait, setPortrait] = useState(() => !!window.matchMedia?.("(orientation: portrait)").matches);
  const [, tick] = useState(0);
  useInterval(() => tick((n) => n + 1), 250); // LED'ler (gecikme, ölü adam) için
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  const showTouch = canDrive && touch;
  const rotated = showTouch && portrait && touchScreen();

  // Bizim düğmemizle tam ekrandan çıkılınca kip açık kalır; tarayıcının Esc'iyle çıkılınca kapanır.
  const selfExit = useRef(false);
  const toggleFsRef = useRef(() => {});
  toggleFsRef.current = () => {
    if (document.fullscreenElement) {
      selfExit.current = true;
      void document.exitFullscreen().catch(() => {});
    } else void root.current?.requestFullscreen?.().catch(() => {});
  };

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (t && ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName)) return;
      if (e.key === "Escape") closeRef.current();
      else if (e.code === "KeyF" && !e.metaKey && !e.ctrlKey && !e.altKey) toggleFsRef.current();
    };
    // Tarayıcı tam ekranındayken Esc'i tarayıcı yutar: tam ekrandan çıkılınca kipi de kapat.
    let wasFs = false;
    const onFs = () => {
      const now = !!document.fullscreenElement;
      setFs(now);
      if (wasFs && !now && !selfExit.current) closeRef.current();
      selfExit.current = false;
      wasFs = now;
    };
    const mq = window.matchMedia?.("(orientation: portrait)");
    const onOrient = () => setPortrait(!!mq?.matches);
    window.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", onFs);
    mq?.addEventListener?.("change", onOrient);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("fullscreenchange", onFs);
      mq?.removeEventListener?.("change", onOrient);
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
    };
  }, []);

  const mode = state?.mode ?? "offline";
  const duty = state?.duty ?? [0, 0];
  const left = Math.ceil((IDLE_CLOSE_MS - idleMs) / 1000);
  const source = state?.source === "kol" ? "ROBOTTAKİ KOL" : state?.source === "web" ? "ARAYÜZ" : "—";
  const blocked = !link.ok || mode === "estop" || mode === "offline";
  const lat = teleop.latencyMs;
  const deadman = teleop.deadman || state?.source === "kol";

  return (
    <div
      ref={root}
      className={`cockpit${showTouch ? " has-touch" : ""}${rotated ? " is-rotated" : ""}`}
      role="dialog"
      aria-modal="true"
      aria-label="Tam ekran sürüş"
    >
      <div className="ck-stage">
        {hasDepth && src && !lost ? (
          <>
            <img src={src} alt={view === "color" ? "Robotun önü, renkli kamera" : "Robotun önü, derinlik görüntüsü"} />
            <Guides state={state} safety={safety} cam={cam} view={view} />
          </>
        ) : (
          <p className="ck-msg">
            {!hasDepth ? "ÖN KAMERA BAĞLI DEĞİL" : src ? "GÖRÜNTÜ KESİLDİ · YENİDEN BAĞLANIYOR" : "GÖRÜNTÜ BEKLENİYOR"}
          </p>
        )}
      </div>

      <header className="ck-top">
        <MushroomEstop teleop={teleop} />
        <div className="ck-leds">
          <Led
            on
            tone={link.ok ? (lat != null && lat > 250 ? "warn" : "ok") : "bad"}
            label="LINK"
            value={link.ok ? (lat != null ? `${lat} ms` : "—") : "YOK"}
          />
          <Led on={deadman} tone={state?.source === "kol" ? "ok" : "warn"} label="DEADMAN" />
          <Led
            on={hasDepth && !lost}
            tone={fps >= 4 ? "ok" : "warn"}
            label="CAM"
            value={hasDepth && !lost ? (fps ? `${fps} FPS` : "…") : "YOK"}
          />
        </div>
        <span className="ck-tag">{MODE[mode].toLocaleUpperCase("tr")}</span>
        <span className="ck-tag is-dim">KUMANDA: {source}</span>
        <span className="ck-grow" />
        {canDrive && <SpeedSteps value={scale} onChange={onScale} maxSpeed={state?.limits?.speed ?? 0.3} dark />}
        <button
          type="button"
          className="ck-btn ck-view"
          onClick={() => setView(view === "color" ? "depth" : "color")}
          title="Renkli / derinlik"
        >
          {view === "color" ? "RGB" : "D"}
        </button>
        <div className="ck-menu-wrap">
          <button
            type="button"
            className="ck-btn"
            aria-expanded={menu}
            aria-label="Ayarlar"
            onClick={() => setMenu(!menu)}
          >
            ⚙
          </button>
          {menu && (
            <div className="ck-menu" role="menu">
              {canDrive && (
                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={touch}
                  onClick={() => {
                    setTouch(!touch);
                    writeFlag(PREF.touch, !touch);
                  }}
                >
                  Dokunmatik kollar <b>{touch ? "AÇIK" : "KAPALI"}</b>
                </button>
              )}
              <button type="button" role="menuitem" className="ck-fs" onClick={() => toggleFsRef.current()}>
                {fs ? "Pencereye dön" : "Tarayıcıyı tam ekran yap"} <kbd>F</kbd>
              </button>
            </div>
          )}
        </div>
        <button
          type="button"
          className="ck-btn"
          onClick={onClose}
          aria-label="Tam ekrandan çık (Esc)"
          title="Çık (Esc)"
        >
          ✕
        </button>
      </header>

      {mode === "estop" && (
        <div className="ck-estop-banner" role="alert">
          <b>ACİL DURUŞ</b>
          <span>{state?.estop_reason ?? ""}</span>
          {can("operator") && (
            <button type="button" onClick={() => void attempt(() => api.estopReset())}>
              Kaldır
            </button>
          )}
          <small>Robottaki kolda: L1 ve çubukları bırakıp OPTIONS</small>
        </div>
      )}

      {idleMs > 4000 && left > 0 && <p className="ck-idle">Sürülmüyor · {left} sn sonra normal ekrana dönülecek</p>}

      <div className="ck-radar">
        <SurroundView scan={scan} state={state} safety={safety} lidar={lidar} range={3} originY={0.7} compact />
        <span>ÇEVRE · LiDAR</span>
      </div>

      <div className="ck-tele">
        <div className="ck-tele-v">
          <b>{fmtNum(Math.abs(state?.v ?? 0), 2)}</b>
          <small>m/s{(state?.v ?? 0) < -0.01 ? " GERİ" : ""}</small>
        </div>
        <div className="ck-tele-w">
          {(state?.w ?? 0) >= 0 ? "+" : "−"}
          {fmtNum(Math.abs(((state?.w ?? 0) * 180) / Math.PI), 0)} °/s
        </div>
        <div className="ck-torques" aria-label="Motor torku sol ve sağ">
          <TorqueBar label="L" value={duty[0]} amps={state?.current?.[0]} />
          <TorqueBar label="R" value={duty[1]} amps={state?.current?.[1]} />
        </div>
        <small className="ck-tele-note">kırmızı çizgi: %{Math.round(DUTY_LIMIT * 100)} güç sınırı</small>
      </div>

      <ProximityHud scan={scan} state={state} safety={safety} />

      {showTouch && <TouchDrive teleop={teleop} disabled={blocked} rotated={rotated} />}
    </div>
  );
}
