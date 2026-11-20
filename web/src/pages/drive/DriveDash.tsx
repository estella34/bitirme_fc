/** Kamera altındaki gösterge paneli: hız, motor gücü, hız kademesi ve hangi kumandanın etkin olduğu. */
import { fmtNum } from "../../format";
import type { PadInfo } from "../../teleop";
import type { TeleopState } from "../../types";
import { Button } from "../../ui";
import { SPEED_STEPS } from "./prefs";

export function SpeedSteps({
  value,
  onChange,
  maxSpeed,
  dark,
}: {
  value: number;
  onChange: (v: number) => void;
  maxSpeed: number;
  dark?: boolean;
}) {
  return (
    <div className={`speed-steps${dark ? " is-dark" : ""}`} role="radiogroup" aria-label="Hız sınırı">
      {SPEED_STEPS.map((s, i) => (
        <button
          key={s}
          type="button"
          role="radio"
          aria-checked={value === s}
          title={`En çok ${fmtNum(maxSpeed * s, 2)} m/s`}
          onClick={() => onChange(s)}
        >
          <b>{i + 1}</b>
          <small>%{Math.round(s * 100)}</small>
        </button>
      ))}
    </div>
  );
}

function Gauge({ label, value }: { label: string; value: number }) {
  const pct = Math.min(100, Math.abs(value) * 100);
  return (
    <div className="dash-duty">
      <span>{label}</span>
      <i>
        <i style={{ width: `${pct}%` }} className={pct >= 55 ? "is-high" : undefined} />
      </i>
      <b>%{Math.round(pct)}</b>
    </div>
  );
}

export function DriveDash({
  state,
  scale,
  onScale,
  pad,
  canDrive,
  onOpen,
}: {
  state: TeleopState | null;
  scale: number;
  onScale: (v: number) => void;
  pad: PadInfo;
  canDrive: boolean;
  onOpen: () => void;
}) {
  const v = state?.v ?? 0;
  const duty = state?.duty ?? [0, 0];
  const maxSpeed = state?.limits?.speed ?? 0.35;
  const source = state?.source;
  const inputs: { id: string; label: string; on: boolean; ready: boolean }[] = [
    { id: "web", label: "Arayüz", on: source === "web", ready: true },
    { id: "kol", label: "Robottaki kol", on: source === "kol", ready: !!state?.pad },
    { id: "pc-kol", label: "Bilgisayardaki kol", on: false, ready: pad.connected },
  ];

  return (
    <section className="dash" aria-label="Kumanda">
      <div className="dash-speed">
        <b>{fmtNum(Math.abs(v), 2)}</b>
        <small>m/s{v < -0.01 ? " · geri" : ""}</small>
        <span>Dönüş {fmtNum(((state?.w ?? 0) * 180) / Math.PI, 0)} °/s</span>
      </div>
      <div className="dash-power">
        <Gauge label="Sol" value={duty[0]} />
        <Gauge label="Sağ" value={duty[1]} />
      </div>
      {canDrive ? (
        <>
          <div className="dash-steps">
            <span className="dash-label">Hız sınırı</span>
            <SpeedSteps value={scale} onChange={onScale} maxSpeed={maxSpeed} />
          </div>
          <Button variant="primary" className="dash-go" onClick={onOpen}>
            Sürüş ekranı
          </Button>
          <div className="dash-inputs">
            <span className="dash-label">Kumanda</span>
            <ul>
              {inputs.map((i) => (
                <li key={i.id} className={i.on ? "is-on" : i.ready ? "is-ready" : undefined}>
                  {i.label}
                </li>
              ))}
            </ul>
            <small>
              <kbd>W</kbd>
              <kbd>A</kbd>
              <kbd>S</kbd>
              <kbd>D</kbd> sür · <kbd>Shift</kbd> yavaş · <kbd>Boşluk</kbd> acil dur
            </small>
          </div>
        </>
      ) : (
        <p className="muted">İzleyici rolündesiniz: süremezsiniz, acil duruşa basabilirsiniz.</p>
      )}
    </section>
  );
}
