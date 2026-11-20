import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { api } from "../api";
import { MISSION_KIND, MODE, ROBOT_STATE, fmtNum } from "../format";
import { EstopButton } from "../shell/Shell";
import { attempt, useStore } from "../store";
import { Teleop, type PadInfo } from "../teleop";
import type { CameraInfo, MissionKind, TeleopState } from "../types";
import { Badge, Button, Card, Field, NumberInput, Select, Switch, Tabs, useInterval } from "../ui";
import { Cockpit, IDLE_CLOSE_MS, type CamMount } from "./drive/Cockpit";
import { SurroundView } from "./drive/SurroundView";
import { SAFETY_DEFAULT, type SafetyCfg } from "./drive/surroundings";
import { useFrontFrame } from "./drive/useFrontFrame";

const AUTO_KEY = "depogoz.drive.autoCockpit";
const COARSE = typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches;

function readFlag(key: string, fallback: boolean): boolean {
  try {
    const v = localStorage.getItem(key);
    return v == null ? fallback : v === "1";
  } catch {
    return fallback;
  }
}

function writeFlag(key: string, value: boolean): void {
  try {
    localStorage.setItem(key, value ? "1" : "0");
  } catch {
    /* gizli pencere: tercih bu oturumla sınırlı kalır */
  }
}

/** Sürüş ve görev: robotu elle sürmek, çevresini görmek ve tarama görevlerini yönetmek. */
export function DrivePage() {
  const can = useStore((s) => s.can);
  const toast = useStore((s) => s.toast);
  const teleop = useMemo(() => new Teleop(), []);
  const [state, setState] = useState<TeleopState | null>(null);
  const [link, setLink] = useState<{ ok: boolean; error?: string }>({ ok: false });
  const [pad, setPad] = useState<PadInfo>({ available: true, connected: false, name: null });
  const [scale, setScale] = useState(0.6);
  const [safety, setSafety] = useState<SafetyCfg>(SAFETY_DEFAULT);
  const [lidar, setLidar] = useState({ x: 0.25, y: 0 });
  const [cam, setCam] = useState<CamMount>({ x: 0.3, y: 0, z: 0.2, pitch: 0 });
  const scan = useRef<number[]>([]);
  const [cockpit, setCockpit] = useState(false);
  const [autoCockpit, setAutoCockpit] = useState(() => readFlag(AUTO_KEY, true));
  const [idleMs, setIdleMs] = useState(0);
  const lastDrive = useRef(0);
  const wasDriving = useRef(false);

  useEffect(() => {
    teleop.onState = (s) => {
      if (s.scan) scan.current = s.scan;
      setState(s);
    };
    teleop.onStatus = (ok, error) => setLink({ ok, error });
    teleop.onCapture = () =>
      attempt(async () => {
        if (useStore.getState().robot?.mission?.kind === "manual") await api.missionAction("capture");
        else toast("info", "Çekim için önce elle tarama başlatın");
      });
    teleop.start();
    api
      .settings()
      .then((b) => {
        setSafety({ ...SAFETY_DEFAULT, ...(b.values.safety as Partial<SafetyCfg>) });
        const l = b.values.lidar as { x_m?: number; y_m?: number } | undefined;
        if (l) setLidar({ x: l.x_m ?? 0.25, y: l.y_m ?? 0 });
        const d = b.values.depth as { x_m?: number; y_m?: number; z_m?: number; pitch_deg?: number } | undefined;
        if (d) setCam({ x: d.x_m ?? 0.3, y: d.y_m ?? 0, z: d.z_m ?? 0.2, pitch: d.pitch_deg ?? 0 });
      })
      .catch(() => {});
    return () => teleop.stop();
  }, [teleop, toast]);

  useEffect(() => {
    teleop.scale = scale;
  }, [teleop, scale]);
  useInterval(() => setPad(teleop.pad()), 1000);

  const canDrive = can("operator");
  const mode = state?.mode ?? "offline";
  const busyElsewhere = !!state?.holder && !state.control;

  // Sürmeye başlayınca tam ekran sürüşe geç; 10 sn sürülmeyince normal ekrana dön.
  // Yalnız "başlama anı"nda açılır: Esc ile kapatıp sürmeye devam eden kişiyi geri sokmaz.
  const latest = useRef(state);
  latest.current = state;
  useInterval(() => {
    const s = latest.current;
    const padDriving = s?.source === "kol" && (Math.abs(s.v ?? 0) > 0.01 || Math.abs(s.w ?? 0) > 0.03);
    const driving = canDrive && (teleop.driving || padDriving);
    const now = performance.now();
    if (driving) {
      lastDrive.current = now;
      if (!wasDriving.current && autoCockpit) setCockpit(true);
    }
    wasDriving.current = driving;
    const idle = driving ? 0 : now - lastDrive.current;
    setIdleMs(idle);
    if (cockpit && autoCockpit && idle >= IDLE_CLOSE_MS) setCockpit(false);
  }, 150);
  const openCockpit = () => {
    lastDrive.current = performance.now();
    setCockpit(true);
  };

  return (
    <main className="page page-wide drive">
      <header className="drive-head">
        <div>
          <h1>Sürüş ve görev</h1>
          <p className="drive-sub">
            {!link.ok ? (
              <span className="bad">{link.error ?? "Robot bağlantısı kuruluyor…"}</span>
            ) : (
              <>
                <Badge tone={mode === "estop" ? "bad" : mode === "offline" ? "warn" : mode === "idle" ? "neutral" : "ok"}>
                  {MODE[mode]}
                </Badge>
                <span>{ROBOT_STATE[state?.state ?? ""] ?? state?.state}</span>
                {state?.source && <span>· kaynak: {state.source === "kol" ? "robottaki kol" : (state.holder ?? "arayüz")}</span>}
                {busyElsewhere && <span className="warn">· denetim şu an {state?.holder} kullanıcısında</span>}
              </>
            )}
          </p>
        </div>
        <div className="drive-actions">
          <Button onClick={openCockpit}>Tam ekran sür</Button>
          <Switch
            checked={autoCockpit}
            onChange={(v) => {
              setAutoCockpit(v);
              writeFlag(AUTO_KEY, v);
            }}
            label="Sürünce tam ekrana geç"
          />
          <EstopButton large />
        </div>
      </header>

      {cockpit && (
        <Cockpit
          state={state}
          link={link}
          scan={scan}
          safety={safety}
          lidar={lidar}
          cam={cam}
          idleMs={autoCockpit ? idleMs : 0}
          joystick={
            canDrive && COARSE ? (
              <Joystick teleop={teleop} disabled={!link.ok || mode === "estop" || mode === "offline"} />
            ) : null
          }
          onClose={() => setCockpit(false)}
        />
      )}

      <div className="drive-grid">
        <FrontView hasDepth={!!state?.depth && !cockpit} />
        <Card className="lidar-card" title="LiDAR" aside={<SafetyBadge state={state} />}>
          <SurroundView className="lidar" scan={scan} state={state} safety={safety} lidar={lidar} range={5} originY={0.74} />
          <p className="lidar-legend">
            <span className="lg-floor" /> LiDAR'ın gördüğü boş zemin
            <span className="lg-wall" /> duvar, raf, engel
            <span className="lg-unknown" /> görülmeyen yer
          </p>
        </Card>
        <CameraStrip />
        <Card className="control-card" title="Kumanda">
          {!canDrive ? (
            <p className="muted">İzleyici rolündesiniz: robotu süremezsiniz ama acil duruşa basabilirsiniz.</p>
          ) : (
            <div className="control">
              <dl className="readouts">
                <div>
                  <dt>Hız</dt>
                  <dd>{fmtNum(state?.v ?? 0, 2)} m/s</dd>
                </div>
                <div>
                  <dt>Dönüş</dt>
                  <dd>{fmtNum(((state?.w ?? 0) * 180) / Math.PI, 0)} °/s</dd>
                </div>
                <div>
                  <dt>Güç sol · sağ</dt>
                  <dd>
                    %{Math.round((state?.duty?.[0] ?? 0) * 100)} · %{Math.round((state?.duty?.[1] ?? 0) * 100)}
                  </dd>
                </div>
              </dl>
              <Joystick teleop={teleop} disabled={!link.ok || mode === "estop" || mode === "offline"} />
              <div className="control-side">
                <label className="range">
                  <span>
                    Hız sınırı <b>%{Math.round(scale * 100)}</b>
                    <small>
                      en çok {fmtNum((state?.limits?.speed ?? 0.35) * scale, 2)} m/s
                    </small>
                  </span>
                  <input type="range" min={0.1} max={1} step={0.05} value={scale} onChange={(e) => setScale(Number(e.target.value))} />
                </label>
                <ul className="keys">
                  <li>
                    <kbd>W</kbd>
                    <kbd>A</kbd>
                    <kbd>S</kbd>
                    <kbd>D</kbd> ya da ok tuşları: sür (basılı tut)
                  </li>
                  <li>
                    <kbd>Shift</kbd> hassas kip · <kbd>Boşluk</kbd> acil dur
                  </li>
                  <li className={pad.connected ? "ok" : undefined}>
                    {pad.connected
                      ? `Kol bağlı: L1 basılı tut, sol çubuk ileri-geri, sol ya da sağ çubuk dönüş`
                      : pad.available
                        ? "Bilgisayara PS4 kolu bağlarsanız bir tuşuna basın; L1 basılıyken sürer"
                        : "Tarayıcı bu adreste kola izin vermiyor (HTTPS ya da localhost gerekir); kolu Jetson'a bağlayın"}
                  </li>
                  {state?.pad && <li className="ok">Robota bağlı kol etkin (önceliği vardır)</li>}
                </ul>
              </div>
            </div>
          )}
        </Card>
        <MissionPanel state={state} />
      </div>
    </main>
  );
}

function SafetyBadge({ state }: { state: TeleopState | null }) {
  const s = state?.safety;
  if (!state?.lidar) return <Badge tone="warn">Veri yok</Badge>;
  if (!s || s.level === "off") return <Badge>Koruma kapalı</Badge>;
  // Engeli LiDAR'ın göremediği yerde derinlik kamerası yakaladıysa bunu da söyle.
  const where = `${s.front_m != null ? `${fmtNum(s.front_m, 2)} m` : ""}${s.source === "derinlik" ? " (derinlik)" : ""}`;
  if (s.level === "stop") return <Badge tone="bad">Engel {where} · durdu</Badge>;
  if (s.level === "slow") return <Badge tone="warn">Engel {where} · yavaş</Badge>;
  if (s.level === "blind") return <Badge tone="warn">Arka görülmüyor · yavaş</Badge>;
  return <Badge tone="ok">Yol açık</Badge>;
}

function FrontView({ hasDepth }: { hasDepth: boolean }) {
  const [view, setView] = useState<"color" | "depth">("color");
  const { src, lost } = useFrontFrame(view, hasDepth);
  return (
    <Card
      className="front-card"
      title="Ön görüş"
      aside={
        <Tabs
          label="Görüntü türü"
          value={view}
          onChange={setView}
          items={[
            { id: "color", label: "Renkli" },
            { id: "depth", label: "Derinlik" },
          ]}
        />
      }
    >
      <div className="viewport">
        {hasDepth && src && !lost ? (
          <img src={src} alt="Robotun önündeki derinlik kamerasının görüntüsü" />
        ) : hasDepth ? (
          <p className="viewport-msg">
            {src ? "Görüntü kesildi, yeniden bağlanıyor…" : "Görüntü bekleniyor…"}
          </p>
        ) : (
          <p className="viewport-msg">
            Derinlik kamerasından görüntü yok.
            <small>RealSense takılı mı? Cihazlar sayfasına bakın.</small>
          </p>
        )}
      </div>
    </Card>
  );
}

/** Ekran kumandası: basılı tutup sürükle; bırakınca robot durur. */
function Joystick({ teleop, disabled }: { teleop: Teleop; disabled: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [knob, setKnob] = useState<[number, number]>([0, 0]);
  const [active, setActive] = useState(false);

  const update = (e: ReactPointerEvent) => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const radius = r.width / 2;
    let dx = (e.clientX - (r.left + radius)) / radius;
    let dy = (e.clientY - (r.top + radius)) / radius;
    const mag = Math.hypot(dx, dy);
    if (mag > 1) {
      dx /= mag;
      dy /= mag;
    }
    setKnob([dx, dy]);
    const dead = (v: number) => (Math.abs(v) < 0.1 ? 0 : v);
    teleop.stick = { v: dead(-dy), w: dead(-dx), active: true };
  };
  const release = () => {
    setActive(false);
    setKnob([0, 0]);
    teleop.stick = { v: 0, w: 0, active: false };
  };
  useEffect(() => release, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div
      ref={ref}
      className={`joystick${active ? " is-active" : ""}${disabled ? " is-disabled" : ""}`}
      role="application"
      aria-label="Ekran kumandası: basılı tutup sürükleyin"
      onPointerDown={(e) => {
        if (disabled) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        setActive(true);
        update(e);
      }}
      onPointerMove={(e) => active && update(e)}
      onPointerUp={release}
      onPointerCancel={release}
      onLostPointerCapture={release}
    >
      <span className="joy-n">İleri</span>
      <span className="joy-s">Geri</span>
      <span className="joy-w">Sol</span>
      <span className="joy-e">Sağ</span>
      <i style={{ transform: `translate(${knob[0] * 50}%, ${knob[1] * 50}%)` }} />
    </div>
  );
}

function CameraStrip() {
  const go = useStore((s) => s.go);
  const [cams, setCams] = useState<CameraInfo[]>([]);
  const [tick, setTick] = useState(0);
  const load = () =>
    api
      .cameras()
      .then((d) => setCams(d.cameras))
      .catch(() => setCams([]));
  useEffect(() => void load(), []);
  // Tarayıcı aynı sunucuya 6 bağlantıdan fazlasını açmaz; kamera başına sürekli akış yerine
  // saniyede bir yenilenen kareler kullanılır (ön görüş akışına ve API isteklerine yer kalsın).
  useInterval(() => {
    setTick((t) => t + 1);
    if (tick % 4 === 3) load();
  }, 1200);
  return (
    <Card
      className="strip-card"
      title="Raf kameraları"
      aside={
        <button type="button" className="link" onClick={() => go("kameralar")}>
          Kameralar
        </button>
      }
    >
      {cams.length === 0 ? (
        <p className="muted">Etkin kamera yok (Ayarlar → Kameralar).</p>
      ) : (
        <div className="strip">
          {cams.map((c) => (
            <figure key={c.id} className={c.online ? undefined : "is-off"}>
              {c.online ? (
                <img src={api.cameraSnapshotUrl(c.id, tick)} alt={`${c.name} görüntüsü`} />
              ) : (
                <p>{c.error ?? "Bağlı değil"}</p>
              )}
              <figcaption>
                {c.name}
                <small>{c.looking_at ? c.looking_at : `${Math.round(c.height_mm / 10)} cm`}</small>
              </figcaption>
            </figure>
          ))}
        </div>
      )}
    </Card>
  );
}

function MissionPanel({ state }: { state: TeleopState | null }) {
  const can = useStore((s) => s.can);
  const go = useStore((s) => s.go);
  const lastMission = useStore((s) => s.lastMission);
  const mission = state?.mission ?? null;
  const [kind, setKind] = useState<MissionKind>("manual");
  const [busy, setBusy] = useState(false);
  const [continuous, setContinuous] = useState(true);
  const [interval, setIntervalS] = useState(2);
  const [side, setSide] = useState<"auto" | "left" | "right">("auto");
  const [seed, setSeed] = useState(7);
  const [reset, setReset] = useState(true);
  const operator = can("operator");
  const sim = !!state?.sim;

  const run = async (fn: () => Promise<unknown>, ok?: string) => {
    setBusy(true);
    await attempt(fn, ok);
    setBusy(false);
  };

  if (mission) {
    return (
      <Card
        className="mission-card"
        title={MISSION_KIND[mission.kind].label}
        aside={<Badge tone={mission.status === "paused" ? "warn" : "ok"}>{mission.status === "paused" ? "Duraklatıldı" : "Sürüyor"}</Badge>}
      >
        <p className="mission-msg">{mission.status === "paused" ? mission.pause_reason : mission.message}</p>
        <div className="bar">
          <i style={{ width: `${Math.max(3, mission.progress * 100)}%` }} />
        </div>
        <dl className="readouts">
          <div>
            <dt>Çekim</dt>
            <dd>{mission.captures}</dd>
          </div>
          <div>
            <dt>Okunan kod</dt>
            <dd>{mission.codes}</dd>
          </div>
          <div>
            <dt>Hata</dt>
            <dd className={mission.errors ? "bad" : undefined}>{mission.errors}</dd>
          </div>
        </dl>
        {operator && (
          <div className="actions">
            {mission.kind === "manual" && (
              <Button variant="primary" icon="camera" busy={busy} onClick={() => run(() => api.missionAction("capture"))}>
                Şimdi çek
              </Button>
            )}
            {mission.status === "paused" ? (
              <Button variant="primary" icon="play" busy={busy} onClick={() => run(() => api.missionAction("resume"))}>
                Sürdür
              </Button>
            ) : (
              mission.kind !== "manual" && (
                <Button icon="pause" busy={busy} onClick={() => run(() => api.missionAction("pause"))}>
                  Duraklat
                </Button>
              )
            )}
            <Button variant="danger" icon="stop" busy={busy} onClick={() => run(() => api.missionAction("stop"), "Görev durduruldu")}>
              Görevi bitir
            </Button>
            <Button variant="ghost" onClick={() => go("taramalar", mission.scan_id)}>
              Sonuçlar
            </Button>
          </div>
        )}
      </Card>
    );
  }

  const params: Record<string, unknown> =
    kind === "manual"
      ? { continuous, interval_s: interval }
      : kind === "aisle"
        ? side === "auto"
          ? {}
          : { side }
        : { reset, ...(sim ? { scenario_seed: seed } : {}) };
  const tourBlocked = kind === "tour" && !state?.pose_reliable;

  return (
    <Card className="mission-card" title="Yeni görev">
      <Tabs
        label="Görev türü"
        value={kind}
        onChange={setKind}
        items={(Object.keys(MISSION_KIND) as MissionKind[]).map((k) => ({ id: k, label: MISSION_KIND[k].label }))}
      />
      <p className="mission-msg">{MISSION_KIND[kind].hint}</p>
      {kind === "manual" && (
        <div className="form form-tight">
          <Switch checked={continuous} onChange={setContinuous} label="Sürekli çek" hint="Kapalıysa yalnız “Şimdi çek” ile okunur." />
          {continuous && (
            <Field label="Çekim aralığı">{(id) => <NumberInput id={id} value={interval} onChange={setIntervalS} unit="sn" />}</Field>
          )}
        </div>
      )}
      {kind === "aisle" && (
        <div className="form form-tight">
          <Field label="Raf robotun hangi yanında?">
            {(id) => (
              <Select id={id} value={side} onChange={(e) => setSide(e.target.value as typeof side)}>
                <option value="auto">Kameraların baktığı yan</option>
                <option value="left">Solda</option>
                <option value="right">Sağda</option>
              </Select>
            )}
          </Field>
        </div>
      )}
      {kind === "tour" && (
        <div className="form form-tight">
          <Switch checked={reset} onChange={setReset} label="Temiz başla" hint="Harita ve önceki göz sonuçları silinir." />
          {sim && (
            <Field label="Senaryo numarası" hint="Aynı numara aynı sorunları üretir.">
              {(id) => <NumberInput id={id} value={seed} onChange={(v) => setSeed(Math.max(0, Math.round(v)))} />}
            </Field>
          )}
        </div>
      )}
      {tourBlocked && (
        <p className="note warn">
          Tam tur robotun depodaki konumunu güvenilir bilmesini ister. Gerçek robotta henüz yok; koridor taramasını ya
          da elle taramayı kullanın.
        </p>
      )}
      {operator ? (
        <div className="actions">
          <Button
            variant="primary"
            icon="play"
            busy={busy}
            disabled={!state || state.mode === "estop" || tourBlocked}
            onClick={() => run(() => api.startMission(kind, params), `${MISSION_KIND[kind].label} başladı`)}
          >
            Görevi başlat
          </Button>
          {lastMission?.scan_id && (
            <Button variant="ghost" onClick={() => go("taramalar", lastMission.scan_id)}>
              Son sonuçlar
            </Button>
          )}
        </div>
      ) : (
        <p className="muted">Görev başlatmak için operatör yetkisi gerekir.</p>
      )}
    </Card>
  );
}
