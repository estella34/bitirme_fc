/**
 * Tam ekran sürüş: robotun gözünden kamera, üstünde yol çizgileri ve park sensörü gibi engel
 * bandı; köşelerde çevre haritası ve hız. Sürmeye başlayınca kendiliğinden açılır
 * (DrivePage), 10 sn sürülmeyince ya da Esc ile kapanır.
 *
 * Sayfa içi bir katmandır: robottaki kol tarayıcıya tuş basması göndermediği için tarayıcının
 * gerçek tam ekranı yalnız F tuşu ya da düğmeyle açılır (tarayıcı bunu kullanıcı hareketi ister).
 * Sürüş tuşlarıyla gerçek tam ekrana geçilmez: geçiş anında tuş bırakma olayı kaybolursa robot
 * yürümeye devam edebilirdi.
 */
import { useEffect, useRef, useState } from "react";
import { MODE, fmtNum } from "../../format";
import { EstopButton } from "../../shell/Shell";
import type { Teleop } from "../../teleop";
import type { TeleopState } from "../../types";
import { Tabs } from "../../ui";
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

// RealSense D435 görüş açıları (yatay, dikey; °). Görüntü 424 × 240.
const FOV = { color: [69, 42], depth: [87, 58] } as const;
const IMG_W = 424;
const IMG_H = 240;
const OK = "#35d49a";
const WARN = "#f5c625";
const BAD = "#ff4757";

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

/** Robotun gövde kenarlarının önümüzdeki 2 m'de izleyeceği yol, kamera görüntüsünün üstünde. */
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
  const level = state?.safety?.level;
  const color = level === "stop" ? BAD : level === "slow" ? WARN : OK;
  const moving = Math.abs(v) > 0.02 || Math.abs(w) > 0.05;
  return (
    <svg
      className="ck-guides"
      viewBox={`0 0 ${IMG_W} ${IMG_H}`}
      preserveAspectRatio="xMidYMid meet"
      aria-hidden="true"
      style={{ opacity: moving ? 1 : 0.55 }}
    >
      <defs>
        <clipPath id="ck-frame">
          <rect width={IMG_W} height={IMG_H} />
        </clipPath>
      </defs>
      <g clipPath="url(#ck-frame)">
        {[-1, 1].map((side) => (
          <polyline key={side} points={line(side)} fill="none" stroke={color} strokeWidth={1.6} strokeLinecap="round" />
        ))}
        {[0.5, 1, 1.5].map((d) => {
          const a = at(d, 1);
          const b = at(d, -1);
          if (!a || !b) return null;
          return (
            <g key={d}>
              <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={color} strokeWidth={0.8} strokeDasharray="3 3" />
              <text x={b[0] + 4} y={b[1] + 2} fontSize={7} fill="#e4ecf5">
                {fmtNum(d, 1)} m
              </text>
            </g>
          );
        })}
      </g>
    </svg>
  );
}

/** Park sensörü gibi: önündeki en yakın engel, renk ve büyük yazıyla. */
function ObstacleBand({ state, safety }: { state: TeleopState | null; safety: SafetyCfg }) {
  const s = state?.safety;
  const level = s?.level ?? "unknown";
  const near = s?.front_m ?? null;
  let lit = 0;
  let color = OK;
  let text = "Yol açık";
  if (!state?.lidar) {
    text = "LiDAR verisi yok";
    color = WARN;
  } else if (level === "off") {
    text = "Engel koruması kapalı";
    color = WARN;
  } else if (level === "stop") {
    lit = 7;
    color = BAD;
    text = near != null ? `Durdu · ${fmtNum(near, 2)} m` : "Durdu";
  } else if (level === "slow" && near != null) {
    const span = Math.max(0.05, safety.slow_distance_m - safety.stop_distance_m);
    lit = Math.max(1, Math.min(6, Math.round((1 - (near - safety.stop_distance_m) / span) * 6)));
    color = WARN;
    text = `Önde ${fmtNum(near, 2)} m`;
  } else if (level === "blind") {
    text = "Arka görülmüyor · yavaş";
    color = WARN;
  }
  const from = Math.floor((7 - lit) / 2);
  return (
    <div className="ck-band" role="status" aria-live="polite">
      <div className="ck-band-bars" aria-hidden="true">
        {Array.from({ length: 7 }, (_, i) => (
          <i
            key={i}
            style={{
              background: i >= from && i < from + lit ? color : undefined,
            }}
          />
        ))}
      </div>
      <b style={{ color: level === "stop" ? "#ff8a93" : undefined }}>{text}</b>
    </div>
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
  const [view, setView] = useState<"color" | "depth">("color");
  const hasDepth = !!state?.depth;
  const { src, lost } = useFrontFrame(view, hasDepth, 1280);
  const root = useRef<HTMLDivElement>(null);
  const [fs, setFs] = useState(false);
  const [touch, setTouch] = useState(() => readFlag(PREF.touch, touchScreen()));
  const showTouch = canDrive && touch;
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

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
    window.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", onFs);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("fullscreenchange", onFs);
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
    };
  }, []);

  const mode = state?.mode ?? "offline";
  const duty = state?.duty ?? [0, 0];
  const left = Math.ceil((IDLE_CLOSE_MS - idleMs) / 1000);
  const source = state?.source === "kol" ? "Robottaki kol" : state?.source === "web" ? "Arayüz" : null;
  const blocked = !link.ok || mode === "estop" || mode === "offline";

  return (
    <div
      ref={root}
      className={`cockpit${showTouch ? " has-touch" : ""}`}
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
            {!hasDepth ? "Ön kamera bağlı değil" : src ? "Görüntü kesildi, yeniden bağlanıyor…" : "Görüntü bekleniyor…"}
          </p>
        )}
      </div>

      <div className="ck-top">
        <button type="button" className="ck-btn" onClick={onClose}>
          ← Çık <kbd>Esc</kbd>
        </button>
        <span className={`ck-pill ${link.ok ? "is-ok" : "is-bad"}`}>
          {link.ok ? "Canlı" : (link.error ?? "Bağlantı yok")}
        </span>
        <span className="ck-pill">{MODE[mode]}</span>
        {source && <span className="ck-pill">{source}</span>}
        <span className={`ck-pill ${state?.pose_reliable ? "is-ok" : ""}`}>
          {state?.pose_reliable ? "Konum güvenilir" : "Konum: teker tahmini"}
        </span>
        {state?.battery_v != null && (
          <span className={`ck-pill ${state.battery_low ? "is-bad" : ""}`}>Batarya {fmtNum(state.battery_v, 1)} V</span>
        )}
        <span className="ck-grow" />
        {canDrive && <SpeedSteps value={scale} onChange={onScale} maxSpeed={state?.limits?.speed ?? 0.35} dark />}
        {canDrive && (
          <button
            type="button"
            className={`ck-btn${touch ? " is-on" : ""}`}
            aria-pressed={touch}
            onClick={() => {
              setTouch(!touch);
              writeFlag(PREF.touch, !touch);
            }}
          >
            Dokunmatik
          </button>
        )}
        <Tabs
          label="Görüntü türü"
          value={view}
          onChange={setView}
          items={[
            { id: "color", label: "Renkli" },
            { id: "depth", label: "Derinlik" },
          ]}
        />
        <button type="button" className="ck-btn ck-fs" onClick={() => toggleFsRef.current()}>
          {fs ? "Pencereye dön" : "Tarayıcıyı tam ekran yap"} <kbd>F</kbd>
        </button>
        <EstopButton />
      </div>

      {idleMs > 4000 && left > 0 && <p className="ck-idle">Sürülmüyor · {left} sn sonra normal ekrana dönülecek</p>}

      <ObstacleBand state={state} safety={safety} />

      <div className="ck-radar">
        <SurroundView scan={scan} state={state} safety={safety} lidar={lidar} range={3} originY={0.7} compact />
        <span>Çevre · ileri yukarı</span>
      </div>

      <div className="ck-speed">
        <div className="ck-speed-v">
          <b>{fmtNum(Math.abs(state?.v ?? 0), 2)}</b>
          <small>m/s{(state?.v ?? 0) < -0.01 ? " geri" : ""}</small>
        </div>
        <div className="ck-speed-w">Dönüş {fmtNum(((state?.w ?? 0) * 180) / Math.PI, 0)} °/s</div>
        <div className="ck-duty" aria-label="Motor gücü sol ve sağ">
          {duty.map((d, i) => (
            <div key={i}>
              <span>{i === 0 ? "Sol" : "Sağ"}</span>
              <i>
                <i
                  style={{
                    width: `${Math.min(100, Math.abs(d) * 100)}%`,
                  }}
                />
              </i>
              <span>%{Math.round(Math.abs(d) * 100)}</span>
            </div>
          ))}
        </div>
      </div>

      {showTouch && <TouchDrive teleop={teleop} disabled={blocked} />}
    </div>
  );
}
