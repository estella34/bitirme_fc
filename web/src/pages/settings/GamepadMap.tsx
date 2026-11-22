/**
 * Oyun kolu tuş ataması: PS4 kolunun çizimi. Koldaki bir tuşa basınca çizimde yanar ve seçilir
 * (tıklayarak da seçilir); sağdaki listeden o tuşun ne yapacağı seçilir. Robottaki kol ve
 * bilgisayardaki kol aynı atamaları kullanır.
 *
 * Çubukların hareketi (sürüş) ile çubuğa basmak (L3/R3) ayrıdır: hangi çubuğun süreceği ayrı
 * seçilir, basma tuş gibi atanır. Ok tuşları sürüş içindir, atanmaz.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../api";
import { useStore } from "../../store";
import { DEFAULT_PAD_CONFIG, type PadAction, type PadConfig } from "../../teleop";
import type { SettingsBundle } from "../../types";
import { Button, Card, Select, Switch, Tabs, useInterval } from "../../ui";

const ACTIONS: { id: PadAction; label: string; short: string; hint?: string; required?: boolean }[] = [
  { id: "deadman", label: "Hareket izni (basılı tut)", short: "Hareket", hint: "Bırakınca robot durur.", required: true },
  { id: "estop", label: "Acil dur", short: "Acil dur", hint: "Tetikteyse sonuna yakın basılmalı.", required: true },
  { id: "estop_reset", label: "Acil duruşu kaldır", short: "Kaldır" },
  { id: "reset_modifier", label: "Basılıyken acil dur tuşu kaldırır", short: "Kaldır +", hint: "Varsayılan R1 + R2." },
  { id: "gear_up", label: "Yön: ileriye (GERİ → N → İLERİ)", short: "Yön ▲" },
  { id: "gear_down", label: "Yön: geriye", short: "Yön ▼" },
  { id: "speed_up", label: "Hız kademesi yukarı", short: "Hız +" },
  { id: "speed_down", label: "Hız kademesi aşağı", short: "Hız −" },
  { id: "view_toggle", label: "Ön görüntü: renkli ↔ derinlik", short: "Görüntü" },
];

const BUTTON_NAME: Record<string, string> = {
  cross: "✕",
  circle: "○",
  square: "□",
  triangle: "△",
  l1: "L1",
  r1: "R1",
  l2: "L2",
  r2: "R2",
  share: "SHARE",
  options: "OPTIONS",
  ps: "PS",
  l3: "L3 (sol çubuğa bas)",
  r3: "R3 (sağ çubuğa bas)",
};

type Bindings = Partial<Record<PadAction, string>>;

function problem(b: Bindings): string | null {
  for (const a of ACTIONS) if (a.required && !b[a.id]) return `"${a.label}" bir tuşa atanmalı.`;
  return null;
}

export function GamepadMap({
  bundle,
  onChanged,
  readOnly,
}: {
  bundle: SettingsBundle;
  onChanged: () => void;
  readOnly: boolean;
}) {
  const toast = useStore((s) => s.toast);
  const saved = useMemo<PadConfig>(() => {
    const g = (bundle.values.gamepad ?? {}) as Partial<PadConfig>;
    return { ...DEFAULT_PAD_CONFIG, ...g, bindings: { ...DEFAULT_PAD_CONFIG.bindings, ...g.bindings } };
  }, [bundle]);
  const [draft, setDraft] = useState<PadConfig>(saved);
  const [selected, setSelected] = useState<string | null>(null);
  const [held, setHeld] = useState<string[]>([]);
  const [axes, setAxes] = useState<Record<string, number>>({});
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const prevHeld = useRef<string[]>([]);
  useEffect(() => setDraft(saved), [saved]);

  // Robottaki kolun canlı durumu (Cihazlar → Kol testi ile aynı kaynak).
  useInterval(() => {
    api
      .devices()
      .then((d) => {
        const pad = d.devices.find((x) => x.id === "gamepad");
        const info = (pad?.info ?? {}) as { buttons?: string[]; axes?: Record<string, number>; connected?: boolean };
        const now = info.buttons ?? [];
        setConnected(!!pad && pad.state !== "offline" && pad.state !== "disabled");
        setHeld(now);
        setAxes(info.axes ?? {});
        // Yeni basılan atanabilir tuş seçilsin: "koldan bas, ne yapacağını seç".
        const fresh = now.find((b) => !prevHeld.current.includes(b) && b in BUTTON_NAME);
        if (fresh) setSelected(fresh);
        prevHeld.current = now;
      })
      .catch(() => setConnected(false));
  }, 150);

  const actionOf = (button: string) => ACTIONS.find((a) => draft.bindings[a.id] === button);
  const assign = (button: string, action: PadAction | "") => {
    setDraft((d) => {
      const b: Bindings = { ...d.bindings };
      for (const a of ACTIONS) if (b[a.id] === button) b[a.id] = ""; // tuşun eski işi boşalır
      if (action) b[action] = button; // işin eski tuşu boşalır
      return { ...d, bindings: b };
    });
  };
  const dirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const err = problem(draft.bindings);

  const save = async () => {
    setBusy(true);
    try {
      await api.saveSettings("gamepad", {
        bindings: draft.bindings,
        drive_stick: draft.drive_stick,
        dpad_drive: draft.dpad_drive,
      });
      toast("ok", "Kol atamaları kaydedildi");
      onChanged();
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const btn = (id: string) => ({
    className: `pm-btn${held.includes(id) ? " is-held" : ""}${selected === id ? " is-selected" : ""}${actionOf(id) ? " is-bound" : ""}`,
    role: "button",
    tabIndex: 0,
    "aria-label": `${BUTTON_NAME[id]}: ${actionOf(id)?.label ?? "atanmamış"}`,
    onClick: () => setSelected(id),
    onKeyDown: (e: React.KeyboardEvent) => (e.key === "Enter" || e.key === " ") && setSelected(id),
  });
  const tag = (id: string, x: number, y: number, anchor: "start" | "middle" | "end" = "middle") => {
    const a = actionOf(id);
    return a ? (
      <text x={x} y={y} textAnchor={anchor} className="pm-tag">
        {a.short}
      </text>
    ) : null;
  };
  const stickDot = (cx: number, cy: number, side: "l" | "r") => {
    const x = axes[`${side}x`] ?? 0;
    const y = axes[`${side}y`] ?? 0;
    return <circle cx={cx + x * 14} cy={cy + y * 14} r={11} className="pm-stick-cap" />;
  };
  const drives = (side: "left" | "right") => draft.drive_stick === side;

  return (
    <Card title="Tuş ataması" className="pad-map-card">
      <p className="muted pad-map-lead">
        Koldaki bir tuşa basın ya da çizimde tıklayın; sağdan o tuşun ne yapacağını seçin. Robottaki ve bilgisayardaki
        kol aynı atamaları kullanır. {connected ? <b className="ok">Robottaki kol bağlı.</b> : "Robottaki kol bağlı değil."}
      </p>
      <div className="pad-map">
        <svg viewBox="0 0 640 400" className="pad-svg" aria-label="PS4 kolu">
          {/* arka tetikler ve omuz tuşları */}
          <g {...btn("l2")}>
            <rect x="118" y="44" width="96" height="26" rx="12" />
            <text x="166" y="62" className="pm-name">L2</text>
          </g>
          {tag("l2", 166, 36)}
          <g {...btn("r2")}>
            <rect x="426" y="44" width="96" height="26" rx="12" />
            <text x="474" y="62" className="pm-name">R2</text>
          </g>
          {tag("r2", 474, 36)}
          <g {...btn("l1")}>
            <rect x="108" y="76" width="116" height="18" rx="9" />
            <text x="166" y="89" className="pm-name sm">L1</text>
          </g>
          {tag("l1", 92, 89, "end")}
          <g {...btn("r1")}>
            <rect x="416" y="76" width="116" height="18" rx="9" />
            <text x="474" y="89" className="pm-name sm">R1</text>
          </g>
          {tag("r1", 548, 89, "start")}
          {/* gövde */}
          <path
            className="pm-body"
            d="M120 104 C 160 86, 480 86, 520 104 C 562 126, 612 252, 602 318 C 594 370, 538 376, 510 342 C 488 314, 470 292, 430 292 L 210 292 C 170 292, 152 314, 130 342 C 102 376, 46 370, 38 318 C 28 252, 78 126, 120 104 Z"
          />
          <rect x="246" y="100" width="148" height="84" rx="14" className="pm-touch" />
          <text x="320" y="147" className="pm-faint">dokunmatik yüzey</text>
          {/* ok tuşları: sürüş */}
          <g className={`pm-dpad${draft.dpad_drive ? " is-drive" : ""}`}>
            <rect x="158" y="128" width="24" height="30" rx="4" />
            <rect x="158" y="182" width="24" height="30" rx="4" />
            <rect x="128" y="158" width="30" height="24" rx="4" />
            <rect x="182" y="158" width="30" height="24" rx="4" />
          </g>
          <text x="170" y="232" className="pm-tag">{draft.dpad_drive ? "Sürüş (W/A/S/D gibi)" : "Kapalı"}</text>
          {/* yüz tuşları */}
          <g {...btn("triangle")}>
            <circle cx="470" cy="132" r="18" />
            <text x="470" y="138" className="pm-sym">△</text>
          </g>
          {tag("triangle", 470, 106)}
          <g {...btn("circle")}>
            <circle cx="508" cy="170" r="18" />
            <text x="508" y="176" className="pm-sym">○</text>
          </g>
          {tag("circle", 532, 174, "start")}
          <g {...btn("cross")}>
            <circle cx="470" cy="208" r="18" />
            <text x="470" y="214" className="pm-sym">✕</text>
          </g>
          {tag("cross", 470, 244)}
          <g {...btn("square")}>
            <circle cx="432" cy="170" r="18" />
            <text x="432" y="176" className="pm-sym">□</text>
          </g>
          {tag("square", 408, 174, "end")}
          {/* SHARE, OPTIONS, PS */}
          <g {...btn("share")}>
            <rect x="214" y="106" width="22" height="34" rx="11" />
          </g>
          <text x="225" y="98" className="pm-name sm">SHARE</text>
          {tag("share", 225, 156)}
          <g {...btn("options")}>
            <rect x="404" y="106" width="22" height="34" rx="11" />
          </g>
          <text x="415" y="98" className="pm-name sm">OPTIONS</text>
          {tag("options", 415, 156)}
          <g {...btn("ps")}>
            <circle cx="320" cy="232" r="14" />
            <text x="320" y="237" className="pm-name sm">PS</text>
          </g>
          {tag("ps", 320, 264)}
          {/* çubuklar: hareket sürüş, basma L3/R3 */}
          <circle cx="245" cy="246" r="36" className={`pm-stick-well${drives("left") ? " is-drive" : ""}`} />
          <g {...btn("l3")}>
            <circle cx="245" cy="246" r="24" className="pm-stick" />
          </g>
          {stickDot(245, 246, "l")}
          <text x="245" y="300" className="pm-tag">
            {drives("left") ? "Sürüş" : ""}
            {drives("left") && actionOf("l3") ? " · " : ""}
            {actionOf("l3") ? `L3: ${actionOf("l3")?.short}` : ""}
          </text>
          <circle cx="395" cy="246" r="36" className={`pm-stick-well${drives("right") ? " is-drive" : ""}`} />
          <g {...btn("r3")}>
            <circle cx="395" cy="246" r="24" className="pm-stick" />
          </g>
          {stickDot(395, 246, "r")}
          <text x="395" y="300" className="pm-tag">
            {drives("right") ? "Sürüş" : ""}
            {drives("right") && actionOf("r3") ? " · " : ""}
            {actionOf("r3") ? `R3: ${actionOf("r3")?.short}` : ""}
          </text>
        </svg>

        <div className="pad-side">
          <div className="pad-pick">
            {selected ? (
              <>
                <h3>{BUTTON_NAME[selected]}</h3>
                <Select
                  aria-label={`${BUTTON_NAME[selected]} tuşunun işi`}
                  value={actionOf(selected)?.id ?? ""}
                  disabled={readOnly}
                  onChange={(e) => assign(selected, e.target.value as PadAction | "")}
                >
                  <option value="">Atanmamış</option>
                  {ACTIONS.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.label}
                    </option>
                  ))}
                </Select>
                {actionOf(selected)?.hint && <small className="muted">{actionOf(selected)?.hint}</small>}
              </>
            ) : (
              <p className="muted">Bir tuş seçin.</p>
            )}
          </div>

          <div className="pad-opts">
            <span className="dash-label">Sürüş çubuğu</span>
            <Tabs
              label="Sürüş çubuğu"
              value={draft.drive_stick}
              onChange={(v) => !readOnly && setDraft((d) => ({ ...d, drive_stick: v }))}
              items={[
                { id: "left", label: "Sol çubuk" },
                { id: "right", label: "Sağ çubuk" },
              ]}
            />
            <Switch
              checked={draft.dpad_drive}
              disabled={readOnly}
              onChange={(v) => setDraft((d) => ({ ...d, dpad_drive: v }))}
              label="Ok tuşları sürsün"
              hint="Klavyedeki W/A/S/D gibi; ileri ile sağ birlikte yay çizer."
            />
          </div>

          <table className="pad-table">
            <tbody>
              {ACTIONS.map((a) => (
                <tr key={a.id} className={draft.bindings[a.id] && draft.bindings[a.id] === selected ? "is-selected" : undefined}>
                  <td>{a.label}</td>
                  <td>
                    {draft.bindings[a.id] ? (
                      <button type="button" className="link" onClick={() => setSelected(draft.bindings[a.id] ?? null)}>
                        {BUTTON_NAME[draft.bindings[a.id] ?? ""]}
                      </button>
                    ) : (
                      <span className={a.required ? "bad" : "muted"}>—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {err && <p className="error">{err}</p>}
          {!readOnly && (
            <div className="pad-actions">
              <Button variant="ghost" onClick={() => setDraft({ ...DEFAULT_PAD_CONFIG, bindings: { ...DEFAULT_PAD_CONFIG.bindings } })}>
                Varsayılan atamalar
              </Button>
              <Button variant="primary" busy={busy} disabled={!dirty || !!err} onClick={save}>
                Kaydet
              </Button>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}
