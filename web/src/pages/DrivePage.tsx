import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { CanliKamera } from "../components/CanliKamera";
import { MISSION_KIND, MODE, READ_STAGE, ROBOT_STATE, fmtNum } from "../format";
import { attempt, useStore } from "../store";
import { DEFAULT_PAD_CONFIG, Teleop, type PadConfig } from "../teleop";
import type { CameraInfo, MissionKind, MissionLive, TeleopState } from "../types";
import { Badge, Button, Card, Field, NumberInput, Select, Switch, Tabs, useInterval } from "../ui";
import { KIP_AD, Kabin, KabinYol, SAYFA_CAM } from "./drive/Kabin";
import { SPEED_MODES, readScale, writeScale } from "./drive/prefs";
import { SurroundView } from "./drive/SurroundView";
import { SAFETY_DEFAULT, type SafetyCfg } from "./drive/surroundings";
import { useFrontFrame } from "./drive/useFrontFrame";

/** Sürüş ve görev: robotu elle sürmek, çevresini görmek ve tarama görevlerini yönetmek. */
export function DrivePage() {
  const can = useStore((s) => s.can);
  const toast = useStore((s) => s.toast);
  const teleop = useMemo(() => new Teleop(), []);
  const [state, setState] = useState<TeleopState | null>(null);
  const [link, setLink] = useState<{ ok: boolean; error?: string }>({ ok: false });
  const [scale, setScale] = useState(readScale);
  const [safety, setSafety] = useState<SafetyCfg>(SAFETY_DEFAULT);
  const [lidar, setLidar] = useState({ x: 0.25, y: 0 });
  const scan = useRef<number[]>([]);
  // Tam ekran sürüş kabini. Yalnız düğmeyle açılır; sürmeye başlamak (gaz) tam ekrana geçirmez.
  const [fullView, setFullView] = useState(false);

  useEffect(() => {
    teleop.onState = (s) => {
      if (s.scan) scan.current = s.scan;
      setState(s);
    };
    teleop.onStatus = (ok, error) => setLink({ ok, error });
    teleop.onEstopReset = () => void attempt(() => api.estopReset());
    teleop.onEstopOffline = () => void attempt(() => api.estop("Sürüş ekranından acil dur"));
    teleop.onSpeedStep = (step) => {
      const i = SPEED_MODES.findIndex((m) => Math.abs(m.scale - scaleRef.current) < 1e-6);
      const k = Math.max(0, Math.min(SPEED_MODES.length - 1, (i < 0 ? 1 : i) + step));
      changeScaleRef.current(SPEED_MODES[k].scale);
    };
    teleop.start();
    api
      .settings()
      .then((b) => {
        const d = b.values.depth as { x_m?: number; y_m?: number; z_m?: number; pitch_deg?: number } | undefined;
        const rb = b.values.robot as { manual_arc_radius_m?: number } | undefined;
        setSafety({
          ...SAFETY_DEFAULT,
          ...(b.values.safety as Partial<SafetyCfg>),
          cam: d ? { x: d.x_m ?? 0.2, y: d.y_m ?? 0, z: d.z_m ?? 0.3, pitch: d.pitch_deg ?? 0 } : undefined,
          arc_radius_m: rb?.manual_arc_radius_m,
        });
        const g = b.values.gamepad as Partial<PadConfig> | undefined;
        if (g) teleop.padConfig = { ...DEFAULT_PAD_CONFIG, ...g, bindings: { ...DEFAULT_PAD_CONFIG.bindings, ...g.bindings } };
        const l = b.values.lidar as { x_m?: number; y_m?: number } | undefined;
        if (l) setLidar({ x: l.x_m ?? 0.25, y: l.y_m ?? 0 });
      })
      .catch(() => {});
    return () => teleop.stop();
  }, [teleop, toast]);

  useEffect(() => {
    teleop.scale = scale;
    teleop.setPadScale(scale); // robottaki kol da aynı hız kipiyle sürer
  }, [teleop, scale]);
  // Robottaki kol (△/✕) hız kademesini değiştirince ekran da ona geçer. Yalnız sunucudaki
  // değer *değişince*: bağlanır bağlanmaz sunucunun eski değeri tarayıcının seçimini ezmesin.
  const serverScale = useRef<number | null>(null);
  useEffect(() => {
    const ps = state?.pad_scale;
    if (ps == null) return;
    const prev = serverScale.current;
    serverScale.current = ps;
    if (prev == null || Math.abs(prev - ps) < 1e-6 || Math.abs(ps - scale) < 1e-6) return;
    if (SPEED_MODES.some((m) => Math.abs(m.scale - ps) < 1e-6)) {
      setScale(ps);
      writeScale(ps);
    }
  }, [state?.pad_scale]); // eslint-disable-line react-hooks/exhaustive-deps

  const canDrive = can("operator");
  const mode = state?.mode ?? "offline";
  const busyElsewhere = !!state?.holder && !state.control;
  const stateLabel = ROBOT_STATE[state?.state ?? ""] ?? state?.state;

  const openCockpit = () => setFullView(true);
  const changeScale = (v: number) => {
    setScale(v);
    writeScale(v);
  };
  const scaleRef = useRef(scale);
  scaleRef.current = scale;
  const changeScaleRef = useRef(changeScale);
  changeScaleRef.current = changeScale;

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
                {/* Durum, kiple aynıysa yinelenmesin (önce "Hazır Hazır" yazıyordu) */}
                {stateLabel && stateLabel !== MODE[mode] && <span>{stateLabel}</span>}
                {state?.source && <span>· kaynak: {state.source === "kol" ? "robottaki kol" : (state.holder ?? "arayüz")}</span>}
                {busyElsewhere && <span className="warn">· denetim şu an {state?.holder} kullanıcısında</span>}
              </>
            )}
          </p>
        </div>
        <div className="drive-actions">
          {canDrive && (
            <Button variant="primary" className="drive-start" onClick={openCockpit}>
              Sürüşe başla
            </Button>
          )}
        </div>
      </header>

      {fullView && (
        <Kabin
          state={state}
          link={link}
          safety={safety}
          teleop={teleop}
          canDrive={canDrive}
          scale={scale}
          onScale={changeScale}
          onClose={() => setFullView(false)}
          scan={scan}
          lidar={lidar}
        />
      )}

      <div className="drive-layout">
        <div className="drive-main">
          <FrontView
            hasDepth={!!state?.depth && !fullView}
            state={state}
            safety={safety}
            teleop={teleop}
            link={link}
            scale={scale}
            canDrive={canDrive}
          />
          <CameraStrip canli={!fullView} />
        </div>
        <div className="drive-side">
          <Card className="lidar-card" title="Çevre" aside={<SafetyBadge state={state} />}>
            <SurroundView className="lidar" scan={scan} state={state} safety={safety} lidar={lidar} range={4} originY={0.66} />
            <p className="lidar-legend">
              <span className="lg-floor" /> boş zemin
              <span className="lg-wall" /> duvar, raf, engel
              <span className="lg-unknown" /> görülmeyen
            </p>
          </Card>
          <MissionPanel state={state} />
        </div>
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

/** Hız kademesinin adı (kabin ekranındakiyle aynı). */
function kipAdi(scale: number): string {
  const i = SPEED_MODES.findIndex((m) => Math.abs(m.scale - scale) < 1e-6);
  return KIP_AD[i < 0 ? 1 : i];
}

const ENGEL: Record<string, string> = {
  off: "KORUMA KAPALI",
  stop: "ENGEL · DUR",
  slow: "ENGEL · YAVAŞ",
  blind: "ARKA GÖRÜLMÜYOR",
};

/**
 * Ön görüş: kabinin ön camındaki görünümün aynısı (renkli yol çizgileri, mesafe metreleri,
 * ekran yazıları). Görüntü türü kabinle ve robottaki kolun L2'siyle ortaktır; izleyici
 * rolü sunucudakini değiştiremediği için yalnız kendi ekranında değiştirir.
 */
function FrontView({
  hasDepth,
  state,
  safety,
  teleop,
  link,
  scale,
  canDrive,
}: {
  hasDepth: boolean;
  state: TeleopState | null;
  safety: SafetyCfg;
  teleop: Teleop;
  link: { ok: boolean; error?: string };
  scale: number;
  canDrive: boolean;
}) {
  const [yerel, setYerel] = useState<"color" | "depth">("color");
  const view = canDrive ? (state?.front_view === "depth" ? "depth" : "color") : yerel;
  const setView = (v: "color" | "depth") => (canDrive ? teleop.setView(v) : setYerel(v));
  const { src, lost, fps, intr } = useFrontFrame(view, hasDepth);
  const goruntu = hasDepth && !!src && !lost;
  const mode = state?.mode ?? "offline";
  const estop = mode === "estop";
  const yon = state?.gear ?? 1;
  const v = state?.v ?? 0;
  const w = state?.w ?? 0;
  const level = state?.safety?.level;
  const lat = teleop.latencyMs;
  const kaynak = state?.source === "kol" ? "ROBOTTAKİ KOL" : state?.source === "web" ? "ARAYÜZ" : "—";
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
      <div className="viewport is-oncam" style={{ aspectRatio: `${SAYFA_CAM.w} / ${SAYFA_CAM.h}` }}>
        {goruntu ? (
          <>
            <img src={src} alt={view === "depth" ? "Robotun önü, derinlik görüntüsü" : "Robotun önü, renkli kamera"} />
            <KabinYol state={state} safety={safety} yon={yon} kol={{ x: 0, y: 0 }} durdu={estop} wdenBuk cam={SAYFA_CAM} intr={intr} derinlik={view === "depth"} />
          </>
        ) : (
          <p className="viewport-msg">
            {!hasDepth ? "Derinlik kamerasından görüntü yok." : src ? "Görüntü kesildi, yeniden bağlanıyor…" : "Görüntü bekleniyor…"}
            {!hasDepth && <small>RealSense takılı mı? Cihazlar sayfasına bakın.</small>}
          </p>
        )}
        <div className="fv-osd fv-osd-ust">
          <span>
            <i className={goruntu ? "fv-rec" : "fv-rec is-off"} />
            {view === "depth" ? "DERİNLİK" : "ÖN KAMERA"} · {goruntu ? `${fps || "…"} FPS` : "YOK"}
          </span>
          <span className={estop ? "is-bad" : undefined}>{MODE[mode].toLocaleUpperCase("tr")}</span>
          <span className="is-dim">KUMANDA: {kaynak}</span>
          <span className={!link.ok ? "is-bad" : lat != null && lat > 250 ? "is-warn" : undefined}>
            LINK {link.ok ? (lat != null ? `${lat} ms` : "—") : "YOK"}
          </span>
        </div>
        {state?.drive_fault && !estop && <div className="fv-uyari">SÜRÜCÜ ARIZASI · MOTORLAR DURDURULDU</div>}
        {state?.motor_power_cut && !state?.drive_fault && !estop && (
          <div className="fv-uyari">MOTOR GÜCÜ KESİK · RÖLEYİ KONTROL EDİN</div>
        )}
        {estop && (
          <div className="fv-uyari" role="alert">
            ACİL DURUŞ{state?.estop_reason ? ` · ${state.estop_reason}` : ""}
          </div>
        )}
        <div className="fv-osd fv-osd-alt">
          <div className="fv-gosterge">
            <small>HIZ</small>
            <b>
              {fmtNum(Math.abs(v), 2)} <small>m/s{v < -0.01 ? " GERİ" : ""}</small>
            </b>
            <small>KİP: {kipAdi(scale)}</small>
          </div>
          <div className="fv-vites" aria-label={`Yön: ${yon < 0 ? "geri" : yon > 0 ? "ileri" : "boş"}`}>
            {[-1, 0, 1].map((g) => (
              <span key={g} className={g === yon ? "is-aktif" : undefined}>
                {g < 0 ? "G" : g > 0 ? "İ" : "N"}
              </span>
            ))}
          </div>
          <div className="fv-gosterge is-sag">
            <small>DÖNÜŞ</small>
            <b>
              {w >= 0 ? "+" : "−"}
              {fmtNum(Math.abs((w * 180) / Math.PI), 0)} <small>°/s</small>
            </b>
            <small className={level === "stop" ? "is-bad" : level === "slow" || level === "blind" ? "is-warn" : undefined}>
              {!state?.lidar ? "LiDAR VERİSİ YOK" : ENGEL[level ?? "off"] ?? "YOL AÇIK"}
            </small>
          </div>
        </div>
      </div>
    </Card>
  );
}

/** Raf kameraları: küçük kareler; birine dokununca üstünde canlı ve büyük açılır, yeniden
 * dokununca küçülür. `canli`: kabin açıkken akış kapatılır. */
function CameraStrip({ canli }: { canli: boolean }) {
  const go = useStore((s) => s.go);
  const [buyuk, setBuyuk] = useState<string | null>(null);
  const sahne = useRef<HTMLElement>(null);
  useEffect(() => {
    if (buyuk) sahne.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [buyuk]);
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
  const acik = cams.find((c) => c.id === buyuk);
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
        <>
        {acik && (
          <figure className="strip-buyuk" ref={sahne}>
            {acik.online && canli ? <CanliKamera key={acik.id} id={acik.id} ad={acik.name} /> : <p>{acik.error ?? "Bağlı değil"}</p>}
            <figcaption>
              {acik.name}
              <small>{acik.looking_at ? acik.looking_at : `${Math.round(acik.height_mm / 10)} cm`}</small>
            </figcaption>
            <Button size="sm" className="strip-kucult" onClick={() => setBuyuk(null)}>
              Küçült
            </Button>
          </figure>
        )}
        <div className="strip">
          {cams.map((c) => (
            <figure key={c.id} className={`${c.online ? "" : "is-off"}${c.id === buyuk ? " is-secili" : ""}`}>
              {c.online ? (
                <img src={api.cameraSnapshotUrl(c.id, tick)} alt={`${c.name} görüntüsü`} />
              ) : (
                <p title={c.error ?? undefined}>Bağlı değil</p>
              )}
              <figcaption>
                {c.name}
                <small>{c.looking_at ? c.looking_at : `${Math.round(c.height_mm / 10)} cm`}</small>
              </figcaption>
              <button
                type="button"
                aria-pressed={c.id === buyuk}
                aria-label={`${c.name}: ${c.id === buyuk ? "küçült" : "büyüt"}`}
                title={c.id === buyuk ? "Küçült" : "Büyüt"}
                onClick={() => setBuyuk(c.id === buyuk ? null : c.id)}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d={c.id === buyuk ? "M20 4l-6 6M14 5v5h5M4 20l6-6M10 19v-5H5" : "M14 10l6-6M15 4h5v5M10 14l-6 6M9 20H4v-5"} />
                </svg>
              </button>
            </figure>
          ))}
        </div>
        </>
      )}
    </Card>
  );
}

const READ_STEPS = ["capturing", "decoding", "saving"] as const;

/** Turda okuma: süren çekimin aşaması (sayaç 0'da kalınca robot takıldı sanılmasın) ve son
 * okunan kodlar. */
function ReadLive({ mission }: { mission: MissionLive }) {
  const r = mission.reading;
  const last = mission.last_read;
  if (!r && !last) return null;
  const at = r ? (r.stage === "refocusing" ? 1 : READ_STEPS.indexOf(r.stage as (typeof READ_STEPS)[number])) : -1;
  return (
    <div className="read-live" aria-live="polite">
      {r && (
        <p className="read-steps">
          {READ_STEPS.map((s, i) => (
            <span key={s} className={i < at ? "done" : i === at ? "now" : undefined}>
              {i === at && r.stage === "refocusing" ? READ_STAGE.refocusing : READ_STAGE[s]}
              {i === at && <em> {fmtNum(r.elapsed_s)} sn</em>}
            </span>
          ))}
        </p>
      )}
      {last && (
        <p className="read-last">
          <span>Son okuma</span>
          {!last.ok ? (
            <b className="bad">Çekim başarısız{last.error ? `: ${last.error}` : ""}</b>
          ) : last.codes.length === 0 ? (
            <b className="muted">kod bulunamadı</b>
          ) : (
            <b>
              {last.codes.map((c) => (c.location ? `${c.text} (${c.location})` : c.text)).join(", ")}
              {last.more ? ` +${last.more}` : ""}
            </b>
          )}
          {last.ok && last.ignored ? <small>{last.ignored} kod yok sayıldı</small> : null}
          {last.total_ms != null && <small>{fmtNum(last.total_ms / 1000)} sn</small>}
          {last.failed && last.failed.length > 0 && <small className="bad">yanıt vermeyen: {last.failed.join(", ")}</small>}
        </p>
      )}
    </div>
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
  const [aisleMode, setAisleMode] = useState<"targeted" | "step">("targeted");
  const [reset, setReset] = useState(true);
  // Tam turda gezilecek raflar (boş: hepsi)
  const rafKodlari = (useStore((s) => s.twin)?.racks ?? []).map((r) => r.code);
  const [turRaflar, setTurRaflar] = useState<string[]>([]);
  const seciliRaflar = turRaflar.filter((k) => rafKodlari.includes(k));
  const [spacing, setSpacing] = useState(1);
  const [saveSpeed, setSaveSpeed] = useState(true);
  const operator = can("operator");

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
        <ReadLive mission={mission} />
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
        ? { mode: aisleMode, ...(side === "auto" ? {} : { side }) }
        : kind === "speed"
          ? { spacing_m: spacing, save: saveSpeed }
          : { reset, ...(kind === "tour" && seciliRaflar.length ? { racks: seciliRaflar } : {}) };
  const sideName = state?.scan_side === "right" ? "sağ" : "sol";
  const speedResult = lastMission?.kind === "speed" ? lastMission.result : null;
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
          <Field
            label="Nerede çeksin?"
            hint={
              aisleMode === "targeted"
                ? "Yavaşça ilerler, kamerada yeni bir kod görünce durup okur; kodsuz yerde durmaz."
                : "Ayarlar → Tarama'daki adım boyunca bir durup çeker."
            }
          >
            {(id) => (
              <Select id={id} value={aisleMode} onChange={(e) => setAisleMode(e.target.value as typeof aisleMode)}>
                <option value="targeted">Kod görünce (önerilen)</option>
                <option value="step">Sabit aralıkla</option>
              </Select>
            )}
          </Field>
        </div>
      )}
      {kind === "tour" && (
        <div className="form form-tight">
          <Switch checked={reset} onChange={setReset} label="Temiz başla" hint="Harita ve önceki göz sonuçları silinir." />
          {rafKodlari.length > 1 && (
            <Field label="Gezilecek raflar" hint={seciliRaflar.length ? `Yalnız işaretli ${seciliRaflar.length} raf gezilir.` : "Hiçbiri işaretli değilse bütün raflar gezilir."}>
              {() => (
                <div className="tur-raflar">
                  {rafKodlari.map((k) => (
                    <label key={k}>
                      <input
                        type="checkbox"
                        checked={seciliRaflar.includes(k)}
                        onChange={(e) => setTurRaflar((v) => (e.target.checked ? [...v.filter((x) => x !== k), k] : v.filter((x) => x !== k)))}
                      />
                      {k}
                    </label>
                  ))}
                </div>
              )}
            </Field>
          )}
        </div>
      )}
      {tourBlocked && (
        <p className="note warn">
          Tam tur robotun depodaki yerini güvenilir bilmesini ister: Haritalama sayfasında robotu kayıtlı haritada konumlayın
          ve rafları o haritaya yerleştirin.{" "}
          <button type="button" className="link" onClick={() => go("haritalama")}>
            Haritalamaya git
          </button>
        </p>
      )}
      {kind === "tour" && state?.map_tour && (
        <p className="note">
          Tam tur kayıtlı haritayla yürüyecek: her rafın başına gider, rafın önünden düz akarak her gözde çeker (Ayarlar → Tarama'daki okuma hızı 0 ise
          gözlerde kısa durur), sonra başlangıca hassas döner.
        </p>
      )}
      {kind === "speed" && (
        <div className="form form-tight">
          <Field label="Etiketler arası" hint="Aynı etiketten her hız için bir tane (otonom hıza kadar en çok 7), bu aralıkla yapıştırın. İlki robotun tam önünde olsun.">
            {(id) => <NumberInput id={id} value={spacing} onChange={setSpacing} unit="m" />}
          </Field>
          <Switch checked={saveSpeed} onChange={setSaveSpeed} label="Sonucu ayara yaz" hint="Ayarlar → Tarama → okuma hızı. Tam tur bu hızda durmadan tarar." />
        </div>
      )}
      {kind === "speed" && speedResult?.rows && (
        <div className="speed-result">
          <p className="note">
            Son ölçüm: {speedResult.best_mps ? `${fmtNum(speedResult.best_mps, 2)} m/s'ye kadar hepsi okundu` : "hareket hâlinde okunamadı"}
            {speedResult.best_qr_mps != null && ` · QR ${fmtNum(speedResult.best_qr_mps, 2)} m/s`}
            {speedResult.best_other_mps != null && ` · barkod ${fmtNum(speedResult.best_other_mps, 2)} m/s`}
            {speedResult.saved ? " (ayara yazıldı)" : ""}
          </p>
          <table className="table">
            <thead>
              <tr>
                <th>Hız</th>
                <th>Okunan</th>
                <th>Kaçan</th>
              </tr>
            </thead>
            <tbody>
              {speedResult.rows.map((r) => (
                <tr key={r.speed_mps}>
                  <td>{fmtNum(r.speed_mps, 2)} m/s</td>
                  <td className={r.read === r.expected ? undefined : "bad"}>
                    {r.read}/{r.expected}
                  </td>
                  <td>{r.missing.join(", ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {kind !== "manual" && !(kind === "aisle" && side !== "auto") && state && (
        <p className={`note${state.side_warning ? " warn" : ""}`}>
          {state.side_warning ?? `Robot rafa ${sideName} yanını döner (kameraların baktığı yan).`}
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
