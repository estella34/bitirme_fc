/**
 * Dokunmatik sürüş, araç gibi: sol başparmak gaz pedalı (yukarı ileri, aşağı geri), sağ başparmak
 * direksiyon (sağa-sola çevrilir). İkisi aynı anda kullanılabilir. Parmak kalkınca ikisi de
 * ortaya döner ve robot durur: ölü adam anahtarı parmağın kendisidir.
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import type { Teleop } from "../../teleop";

const DEAD = 0.08;
const WHEEL_DEG = 110; // direksiyonun en çok döndüğü açı

const dead = (v: number) => (Math.abs(v) < DEAD ? 0 : (v - Math.sign(v) * DEAD) / (1 - DEAD));
const clamp = (v: number) => Math.max(-1, Math.min(1, v));

export function TouchDrive({ teleop, disabled }: { teleop: Teleop; disabled: boolean }) {
  const [throttle, setThrottle] = useState(0);
  const [steer, setSteer] = useState(0);
  const held = useRef({ pedal: false, wheel: false, v: 0, w: 0 });
  const startX = useRef(0);

  const push = () => {
    const h = held.current;
    teleop.stick = { v: h.v, w: h.w, active: h.pedal || h.wheel };
  };
  // Pedal ve direksiyon dururken sıfırlanır; sayfa kapanınca robot durur.
  useEffect(
    () => () => {
      teleop.stick = { v: 0, w: 0, active: false };
    },
    [teleop],
  );
  useEffect(() => {
    if (!disabled) return;
    held.current = { pedal: false, wheel: false, v: 0, w: 0 };
    setThrottle(0);
    setSteer(0);
    push();
  }, [disabled]); // eslint-disable-line react-hooks/exhaustive-deps

  const pedal = {
    down(e: ReactPointerEvent<HTMLDivElement>) {
      if (disabled) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      held.current.pedal = true;
      pedal.move(e);
    },
    move(e: ReactPointerEvent<HTMLDivElement>) {
      if (!held.current.pedal) return;
      const r = e.currentTarget.getBoundingClientRect();
      const t = clamp(-((e.clientY - (r.top + r.height / 2)) / (r.height / 2 - 28)));
      setThrottle(t);
      held.current.v = dead(t);
      push();
    },
    up() {
      held.current.pedal = false;
      held.current.v = 0;
      setThrottle(0);
      push();
    },
  };

  const wheel = {
    down(e: ReactPointerEvent<HTMLDivElement>) {
      if (disabled) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      startX.current = e.clientX;
      held.current.wheel = true;
      wheel.move(e);
    },
    move(e: ReactPointerEvent<HTMLDivElement>) {
      if (!held.current.wheel) return;
      const r = e.currentTarget.getBoundingClientRect();
      // Tutulan yerden sağa-sola kaydırma direksiyonu çevirir (genişliğin yarısı = tam kilit).
      const s = clamp((e.clientX - startX.current) / (r.width / 2));
      setSteer(s);
      held.current.w = -dead(s); // sağa çevirmek: saat yönü, w eksi
      push();
    },
    up() {
      held.current.wheel = false;
      held.current.w = 0;
      setSteer(0);
      push();
    },
  };

  return (
    <div className={`touch-drive${disabled ? " is-disabled" : ""}`}>
      <div
        className={`td-pedal${held.current.pedal ? " is-held" : ""}`}
        role="slider"
        aria-label="Gaz: yukarı ileri, aşağı geri"
        aria-valuemin={-100}
        aria-valuemax={100}
        aria-valuenow={Math.round(throttle * 100)}
        onPointerDown={pedal.down}
        onPointerMove={pedal.move}
        onPointerUp={pedal.up}
        onPointerCancel={pedal.up}
        onLostPointerCapture={pedal.up}
      >
        <span className="td-cap td-top">İLERİ</span>
        <span className="td-cap td-bottom">GERİ</span>
        <i
          className="td-fill"
          style={{ height: `${Math.abs(throttle) * 50}%`, [throttle >= 0 ? "bottom" : "top"]: "50%" }}
        />
        <b className="td-knob" style={{ top: `calc(50% - ${throttle} * (50% - 28px))` }} />
      </div>

      <div
        className={`td-wheel${held.current.wheel ? " is-held" : ""}`}
        role="slider"
        aria-label="Direksiyon: sağa ya da sola kaydırın"
        aria-valuemin={-100}
        aria-valuemax={100}
        aria-valuenow={Math.round(steer * 100)}
        onPointerDown={wheel.down}
        onPointerMove={wheel.move}
        onPointerUp={wheel.up}
        onPointerCancel={wheel.up}
        onLostPointerCapture={wheel.up}
      >
        <svg viewBox="-60 -60 120 120" style={{ transform: `rotate(${steer * WHEEL_DEG}deg)` }} aria-hidden="true">
          <circle r="52" fill="none" stroke="currentColor" strokeWidth="9" />
          <circle r="11" fill="currentColor" />
          <path d="M-48 4 L-11 4 M11 4 L48 4 M0 11 L0 48" stroke="currentColor" strokeWidth="8" strokeLinecap="round" />
          <circle cx="0" cy="-52" r="5" fill="#f2791c" />
        </svg>
        <span className="td-cap td-left">SOL</span>
        <span className="td-cap td-right">SAĞ</span>
      </div>
    </div>
  );
}
