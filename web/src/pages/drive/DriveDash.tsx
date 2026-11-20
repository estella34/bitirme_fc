/** Kamera altındaki gösterge paneli: hız, motor gücü, hız kademesi ve hangi kumandanın etkin olduğu. */
import { fmtNum } from "../../format";
import type { PadInfo } from "../../teleop";
import type { TeleopState } from "../../types";
import { Button } from "../../ui";
import { SPEED_MODES } from "./prefs";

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
    <div className={`speed-steps${dark ? " is-dark" : ""}`} role="radiogroup" aria-label="Hız kipi">
      {SPEED_MODES.map((m) => (
        <button
          key={m.label}
          type="button"
          role="radio"
          aria-checked={Math.abs(value - m.scale) < 1e-6}
          title={`${m.label}: ${m.hint}`}
          onClick={() => onChange(m.scale)}
        >
          <b>{m.label}</b>
          <small>{fmtNum(maxSpeed * m.scale, 2)} m/s</small>
        </button>
      ))}
    </div>
  );
}

function Gauge({ label, value, amps }: { label: string; value: number; amps?: number | null }) {
  const pct = Math.min(100, Math.abs(value) * 100);
  return (
    <div className="dash-duty">
      <span>{label}</span>
      <i>
        <i style={{ width: `${pct}%` }} className={pct >= 90 ? "is-high" : undefined} />
      </i>
      <b>
        %{Math.round(pct)}
        {amps != null && <small> · {fmtNum(amps, 1)} A</small>}
      </b>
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
        <Gauge label="Sol" value={duty[0]} amps={state?.current?.[0]} />
        <Gauge label="Sağ" value={duty[1]} amps={state?.current?.[1]} />
      </div>
      {canDrive ? (
        <>
          <div className="dash-steps">
            <span className="dash-label">Hız kipi · robottaki kol da uyar</span>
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
