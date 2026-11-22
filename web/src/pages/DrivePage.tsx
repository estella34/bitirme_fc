import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { MISSION_KIND, MODE, ROBOT_STATE, fmtNum } from "../format";
import { attempt, useStore } from "../store";
import { Teleop } from "../teleop";
import type { CameraInfo, MissionKind, TeleopState } from "../types";
import { Badge, Button, Card, Field, NumberInput, Select, Switch, Tabs, useInterval } from "../ui";
import { KIP_AD, Kabin, KabinYol, ONCAM } from "./drive/Kabin";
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
    teleop.onSpeedStep = (step) => {
      const i = SPEED_MODES.findIndex((m) => Math.abs(m.scale - scaleRef.current) < 1e-6);
      const k = Math.max(0, Math.min(SPEED_MODES.length - 1, (i < 0 ? 1 : i) + step));
      changeScaleRef.current(SPEED_MODES[k].scale);
    };
    teleop.start();
    api
      .settings()
      .then((b) => {
        setSafety({ ...SAFETY_DEFAULT, ...(b.values.safety as Partial<SafetyCfg>) });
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
          <MantarAcilDur teleop={teleop} />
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
          <CameraStrip />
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

/**
 * Sürüş sayfasının acil dur düğmesi: eski endüstriyel paneldeki mantar. Üst çubuktaki acil dur bu
 * sayfada gizlenir (iki düğme olmasın). Acil duruştayken basılı görünür; operatör kaldırabilir.
 */
function MantarAcilDur({ teleop }: { teleop: Teleop }) {
  const robot = useStore((s) => s.robot);
  const can = useStore((s) => s.can);
  const [busy, setBusy] = useState(false);
  const active = !!robot?.estop;
  const available = !!robot?.online && robot.mode !== undefined;
  const stop = () => {
    teleop.estop();
    void attempt(() => api.estop("Sürüş sayfasından acil dur"));
  };
  const reset = async () => {
    setBusy(true);
    await attempt(() => api.estopReset());
    setBusy(false);
  };
  return (
    <div className="mantar">
      {active && (
        <div className="mantar-durum" role="alert">
          <b>ACİL DURUŞ</b>
          {robot?.estop_reason && <small>{robot.estop_reason}</small>}
          {can("operator") && (
            <button type="button" disabled={busy} onClick={reset}>
              Kaldır
            </button>
          )}
        </div>
      )}
      <button
        type="button"
        className={`mantar-dugme${active ? " is-basili" : ""}`}
        onClick={stop}
        disabled={!available && !active}
        aria-label="Acil dur"
        title={available ? "Robotu hemen durdurur ve kilitler (Boşluk)" : "Robot çalışma zamanı kapalı"}
      >
        <span>STOP</span>
      </button>
    </div>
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
  const { src, lost, fps } = useFrontFrame(view, hasDepth);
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
      <div className="viewport is-oncam" style={{ aspectRatio: `${ONCAM.w} / ${ONCAM.h}` }}>
        {goruntu ? (
          <>
            <img src={src} alt={view === "depth" ? "Robotun önü, derinlik görüntüsü" : "Robotun önü, renkli kamera"} />
            <KabinYol state={state} safety={safety} yon={yon} kol={{ x: 0, y: 0 }} durdu={estop} wdenBuk />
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
                <p title={c.error ?? undefined}>Bağlı değil</p>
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
