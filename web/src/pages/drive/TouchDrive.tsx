/**
 * Dokunmatik sürüş, iş makinesi kolları gibi (robot sol/sağ çift sürüşlü, araba değil):
 *   sol kol   dikey yön kolu: yukarı ileri, aşağı geri, ortada N (nötr) çentiği
 *   sağ kol   yatay dönüş kolu: sola çekince sol tekerler geri, sağlar ileri (yerinde de döner)
 * İkisi aynı anda kullanılabilir. Kol tutulan yerden itibaren hareket eder (dokunulan yere
 * sıçramaz); parmak kalkınca yaylı gibi N'ye döner ve robot durur. Ölü adam anahtarı parmaktır.
 *
 * Ekran dikeyken tam ekran 90° döndürülür (Cockpit); o zaman parmak hareketi de döndürülür.
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import type { Teleop } from "../../teleop";

const DEAD = 0.08;
const KNOB = 30; // kolun topuzunun yarı boyu (px): yol bu kadar kısalır

const dead = (v: number) => (Math.abs(v) < DEAD ? 0 : (v - Math.sign(v) * DEAD) / (1 - DEAD));
const clamp = (v: number) => Math.max(-1, Math.min(1, v));

/** Parmağın kolun kendi eksenindeki yeri: ekran döndürülmüşse koordinatları da döndürür. */
function local(e: ReactPointerEvent<HTMLElement>, rotated: boolean) {
  const r = e.currentTarget.getBoundingClientRect();
  if (!rotated) return { x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height };
  // 90° saat yönünde döndürülmüş öğe: yerel x ekranda aşağı, yerel y ekranda sola gider.
  return { x: e.clientY - r.top, y: r.right - e.clientX, w: r.height, h: r.width };
}

export function TouchDrive({ teleop, disabled, rotated }: { teleop: Teleop; disabled: boolean; rotated: boolean }) {
  const [throttle, setThrottle] = useState(0);
  const [yaw, setYaw] = useState(0);
  const held = useRef({ lever: false, yaw: false, v: 0, w: 0 });
  const start = useRef({ ly: 0, yx: 0 });

  const push = () => {
    const h = held.current;
    teleop.stick = { v: h.v, w: h.w, active: h.lever || h.yaw };
  };
  useEffect(
    () => () => {
      teleop.stick = { v: 0, w: 0, active: false };
    },
    [teleop],
  );
  useEffect(() => {
    if (!disabled) return;
    held.current = { lever: false, yaw: false, v: 0, w: 0 };
    setThrottle(0);
    setYaw(0);
    push();
  }, [disabled]); // eslint-disable-line react-hooks/exhaustive-deps

  const lever = {
    down(e: ReactPointerEvent<HTMLDivElement>) {
      if (disabled) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      start.current.ly = local(e, rotated).y;
      held.current.lever = true;
      push();
    },
    move(e: ReactPointerEvent<HTMLDivElement>) {
      if (!held.current.lever) return;
      const p = local(e, rotated);
      const t = clamp((start.current.ly - p.y) / (p.h / 2 - KNOB));
      setThrottle(t);
      held.current.v = dead(t);
      push();
    },
    up() {
      held.current.lever = false;
      held.current.v = 0;
      setThrottle(0);
      push();
    },
  };

  const turn = {
    down(e: ReactPointerEvent<HTMLDivElement>) {
      if (disabled) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      start.current.yx = local(e, rotated).x;
      held.current.yaw = true;
      push();
    },
    move(e: ReactPointerEvent<HTMLDivElement>) {
      if (!held.current.yaw) return;
      const p = local(e, rotated);
      const s = clamp((p.x - start.current.yx) / (p.w / 2 - KNOB));
      setYaw(s);
      held.current.w = -dead(s); // sağa çekmek: saat yönünde dönüş (w eksi)
      push();
    },
    up() {
      held.current.yaw = false;
      held.current.w = 0;
      setYaw(0);
      push();
    },
  };

  const handlers = (h: typeof lever) => ({
    onPointerDown: h.down,
    onPointerMove: h.move,
    onPointerUp: h.up,
    onPointerCancel: h.up,
    onLostPointerCapture: h.up,
  });

  return (
    <div className={`touch-drive${disabled ? " is-disabled" : ""}`}>
      <div
        className={`lever lever-v${held.current.lever ? " is-held" : ""}`}
        role="slider"
        aria-label="Yön kolu: yukarı ileri, aşağı geri"
        aria-valuemin={-100}
        aria-valuemax={100}
        aria-valuenow={Math.round(throttle * 100)}
        {...handlers(lever)}
      >
        <span className="lever-mark lever-top">▲ İLERİ</span>
        <span className="lever-n">N</span>
        <span className="lever-mark lever-bottom">GERİ ▼</span>
        <b className="lever-knob" style={{ top: `calc(50% - ${throttle} * (50% - ${KNOB}px))` }} />
      </div>

      <div
        className={`lever lever-h${held.current.yaw ? " is-held" : ""}`}
        role="slider"
        aria-label="Dönüş kolu: sola ya da sağa çekin"
        aria-valuemin={-100}
        aria-valuemax={100}
        aria-valuenow={Math.round(yaw * 100)}
        {...handlers(turn)}
      >
        <span className="lever-mark lever-left">◄ SOL</span>
        <span className="lever-n">N</span>
        <span className="lever-mark lever-right">SAĞ ►</span>
        <b className="lever-knob" style={{ left: `calc(50% + ${yaw} * (50% - ${KNOB}px))` }} />
      </div>
    </div>
  );
}
