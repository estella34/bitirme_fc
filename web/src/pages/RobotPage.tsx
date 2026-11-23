/**
 * Robot: ölçüler ve sensörlerin yeri tek sayfada. Solda robotun nokta bulutu modeli (ölçüler
 * değiştikçe güncellenir), sağda değerler santimetre ve derece olarak. Değerler birkaç ayar
 * bölümünde durur (robot, engel koruması, LiDAR, derinlik kamerası); burada birlikte kaydedilir.
 */
import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useStore } from "../store";
import { batteryInLidarView, postInLidarView, type Battery, type FrontBumper, type Post, type RobotDims, type RobotPart } from "../three/RobotModel";
import { Button, Card, NumberInput, PageHead, useLoad } from "../ui";

const RobotModel = lazy(() => import("../three/RobotModel").then((m) => ({ default: m.RobotModel })));

type Unit = "cm" | "°";
interface FieldDef {
  section: string;
  key: string;
  label: string;
  unit: Unit;
  hint?: string;
}
const GROUPS: { part: RobotPart; title: string; lead?: string; fields: FieldDef[] }[] = [
  {
    part: "govde",
    title: "Gövde",
    lead: "Engel koruması gövdenin boyunu ve enini kullanır.",
    fields: [
      { section: "safety", key: "robot_length_m", label: "Gövde boyu (ön–arka)", unit: "cm", hint: "Tamponlar dahil." },
      { section: "safety", key: "robot_width_m", label: "En dış genişlik", unit: "cm", hint: "Tekerler dahil." },
      { section: "safety", key: "side_margin_m", label: "Yan güvenlik payı", unit: "cm" },
      { section: "robot", key: "deck_height_m", label: "Üst plakanın yüksekliği", unit: "cm" },
      { section: "robot", key: "mast_x_m", label: "Kulenin ön profili (merkezden ileri +)", unit: "cm", hint: "LiDAR'ın arkasındaki dik profilin ortası." },
      { section: "robot", key: "mast_gap_m", label: "Arka profil ne kadar geride", unit: "cm", hint: "İki dik profilin ortaları arası." },
      { section: "robot", key: "mast_size_m", label: "Kule profilinin kesiti", unit: "cm" },
    ],
  },
  {
    part: "teker",
    title: "Tekerler",
    lead: "İz genişliği dönüş hesabına girer; ölçün.",
    fields: [
      { section: "robot", key: "wheel_diameter_m", label: "Teker çapı", unit: "cm" },
      { section: "robot", key: "wheel_width_m", label: "Teker genişliği", unit: "cm" },
      { section: "robot", key: "track_width_m", label: "İz genişliği (sol–sağ teker ortası)", unit: "cm" },
      { section: "robot", key: "wheelbase_m", label: "Dingil arası (ön–arka teker ortası)", unit: "cm" },
    ],
  },
  {
    part: "lidar",
    title: "LiDAR",
    lead: "Dönme merkezinden: ileri +, sol +; yükseklik tarama düzleminin (turuncu pencere) yerden yüksekliği.",
    fields: [
      { section: "lidar", key: "x_m", label: "İleri", unit: "cm" },
      { section: "lidar", key: "y_m", label: "Sol", unit: "cm" },
      { section: "lidar", key: "z_m", label: "Yükseklik", unit: "cm" },
      { section: "lidar", key: "yaw_deg", label: "Dönüklük (sola +)", unit: "°" },
      { section: "lidar", key: "fov_deg", label: "Kullanılan açı", unit: "°" },
    ],
  },
  {
    part: "kamera",
    title: "Ön kamera (RealSense)",
    lead: "Merceğin dönme merkezine göre yeri. Sürüş ekranındaki yol çizgileri buna göre çizilir.",
    fields: [
      { section: "depth", key: "x_m", label: "İleri", unit: "cm" },
      { section: "depth", key: "y_m", label: "Sol", unit: "cm" },
      { section: "depth", key: "z_m", label: "Yükseklik", unit: "cm" },
      {
        section: "depth",
        key: "pitch_deg",
        label: "Eğim (aşağı +)",
        unit: "°",
        hint: "Telefonun eğim ölçerini kameranın üstüne koyup okuyun. Sürüş ekranındaki mesafe çizgileri buna göre çizilir.",
      },
    ],
  },
];

type Values = Record<string, Record<string, number>>;
type PostRow = { x_m: number; y_m: number; height_m: number; size_m: number };
const NEW_POST: PostRow = { x_m: 0, y_m: 0, height_m: 0.3, size_m: 0.02 };
type BatteryRow = { name: string; x_m: number; y_m: number; z_m: number; length_m: number; width_m: number; height_m: number; across: boolean; cells: number };
const NEW_BATTERY: BatteryRow = { name: "Batarya", x_m: 0, y_m: 0, z_m: 0, length_m: 0.14, width_m: 0.065, height_m: 0.043, across: false, cells: 6 };
const BATTERY_FIELDS: { key: "x_m" | "y_m" | "z_m" | "length_m" | "width_m" | "height_m"; label: string }[] = [
  { key: "x_m", label: "İleri" },
  { key: "y_m", label: "Sol" },
  { key: "z_m", label: "Plakadan yukarı" },
  { key: "length_m", label: "Uzunluk" },
  { key: "width_m", label: "Genişlik" },
  { key: "height_m", label: "Yükseklik" },
];
type BumperRow = {
  enabled: boolean;
  rod_offset_m: number;
  rod_length_m: number;
  height_m: number;
  bar_size_m: number;
  bar_length_m: number;
  plate_text: string;
  plate_width_m: number;
  plate_height_m: number;
};
const NO_BUMPER: BumperRow = {
  enabled: false,
  rod_offset_m: 0.045,
  rod_length_m: 0.045,
  height_m: 0.12,
  bar_size_m: 0.02,
  bar_length_m: 0,
  plate_text: "",
  plate_width_m: 0.26,
  plate_height_m: 0.055,
};
const BUMPER_FIELDS: { key: Exclude<keyof BumperRow, "enabled" | "plate_text">; label: string; hint?: string }[] = [
  { key: "rod_offset_m", label: "Kısa çubuklar ortadan ne kadar yanda" },
  { key: "rod_length_m", label: "Kısa çubukların boyu (öne)" },
  { key: "bar_length_m", label: "Uzun çubuğun boyu", hint: "0: lastikten lastiğe." },
  { key: "bar_size_m", label: "Çubuk kalınlığı" },
  { key: "height_m", label: "Uzun çubuğun yerden yüksekliği", hint: "Çubuğun ortası. Plakanın üstü çubuğun üstüyle hizalıdır." },
  { key: "plate_width_m", label: "Plaka genişliği" },
  { key: "plate_height_m", label: "Plaka yüksekliği" },
];
const toCm = (m: number) => Math.round(m * 1000) / 10;
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function readBg(): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  return v || "#0a111b";
}

export function RobotPage() {
  const can = useStore((s) => s.can);
  const toast = useStore((s) => s.toast);
  const theme = useStore((s) => s.theme);
  const admin = can("admin");
  const { data: bundle, reload } = useLoad(() => api.settings(), []);
  const [draft, setDraft] = useState<Values>({});
  const [part, setPart] = useState<RobotPart | null>(null);
  const [busy, setBusy] = useState(false);
  const [showFov, setShowFov] = useState(true);
  const bg = useMemo(readBg, [theme]); // eslint-disable-line react-hooks/exhaustive-deps

  const saved = useMemo<Values>(() => {
    if (!bundle) return {};
    const out: Values = {};
    for (const g of GROUPS)
      for (const f of g.fields) {
        out[f.section] ??= {};
        out[f.section][f.key] = Number((bundle.values[f.section] as Record<string, unknown>)[f.key] ?? 0);
      }
    return out;
  }, [bundle]);
  useEffect(() => setDraft(saved), [saved]);
  const savedPosts = useMemo<PostRow[]>(() => ((bundle?.values.robot as { posts?: PostRow[] })?.posts ?? []).map((p) => ({ ...p })), [bundle]);
  const [posts, setPosts] = useState<PostRow[]>([]);
  useEffect(() => setPosts(savedPosts), [savedPosts]);
  const postsDirty = JSON.stringify(posts) !== JSON.stringify(savedPosts);
  const setPost = (i: number, k: keyof PostRow, v: number) => setPosts((ps) => ps.map((p, j) => (j === i ? { ...p, [k]: v } : p)));

  const savedBats = useMemo<BatteryRow[]>(
    () => ((bundle?.values.robot as { batteries?: BatteryRow[] })?.batteries ?? []).map((b) => ({ ...b })),
    [bundle],
  );
  const [bats, setBats] = useState<BatteryRow[]>([]);
  useEffect(() => setBats(savedBats), [savedBats]);
  const setBat = (i: number, patch: Partial<BatteryRow>) => setBats((bs) => bs.map((b, j) => (j === i ? { ...b, ...patch } : b)));
  const savedBumper = useMemo<BumperRow>(
    () => ({ ...NO_BUMPER, ...(bundle?.values.robot as { front_bumper?: Partial<BumperRow> })?.front_bumper }),
    [bundle],
  );
  const [bumper, setBumper] = useState<BumperRow>(NO_BUMPER);
  useEffect(() => setBumper(savedBumper), [savedBumper]);

  const get = (s: string, k: string) => draft[s]?.[k] ?? 0;
  const set = (s: string, k: string, v: number) => setDraft((d) => ({ ...d, [s]: { ...d[s], [k]: v } }));
  const dirtySections = Object.keys(draft).filter((s) => Object.keys(draft[s]).some((k) => draft[s][k] !== saved[s]?.[k]));

  const rackCams = useMemo(() => {
    const nodes = ((bundle?.values.cameras as { nodes?: { name: string; height_mm: number; side: string; enabled: boolean }[] })?.nodes ?? []).filter(
      (n) => n.enabled,
    );
    return nodes.map((n) => ({ name: n.name, h: n.height_mm / 1000, side: n.side as "left" | "right" | "front" }));
  }, [bundle]);

  const dims: RobotDims = {
    length: get("safety", "robot_length_m") || 0.65,
    width: get("safety", "robot_width_m") || 0.5,
    deck: get("robot", "deck_height_m") || 0.22,
    wheelD: get("robot", "wheel_diameter_m") || 0.1,
    wheelW: get("robot", "wheel_width_m") || 0.09,
    track: get("robot", "track_width_m") || 0.4,
    base: get("robot", "wheelbase_m") || 0.4,
    lidar: { x: get("lidar", "x_m"), y: get("lidar", "y_m"), z: get("lidar", "z_m"), yaw: get("lidar", "yaw_deg") },
    lidarFov: get("lidar", "fov_deg") || 270,
    posts: posts.map((p): Post => ({ x: p.x_m, y: p.y_m, h: p.height_m, size: p.size_m })),
    batteries: bats.map(
      (b): Battery => ({ name: b.name, x: b.x_m, y: b.y_m, z: b.z_m, l: b.length_m || 0.01, w: b.width_m || 0.01, h: b.height_m || 0.01, across: b.across, cells: b.cells }),
    ),
    bumper: bumper.enabled
      ? ({
          rodOffset: bumper.rod_offset_m,
          rodLength: bumper.rod_length_m,
          height: bumper.height_m,
          size: bumper.bar_size_m || 0.02,
          barLength: bumper.bar_length_m,
          plate: bumper.plate_text,
          plateW: bumper.plate_width_m || 0.26,
          plateH: bumper.plate_height_m || 0.055,
        } satisfies FrontBumper)
      : null,
    cam: { x: get("depth", "x_m"), y: get("depth", "y_m"), z: get("depth", "z_m"), pitch: get("depth", "pitch_deg") },
    mastX: get("robot", "mast_x_m"),
    mastGap: get("robot", "mast_gap_m"),
    mastSize: get("robot", "mast_size_m") || 0.02,
  };

  // Robot bölümünün liste/nesne alanları (bütün olarak gönderilir).
  const robotExtra: Record<string, unknown> = {
    ...(postsDirty && { posts }),
    ...(!same(bats, savedBats) && { batteries: bats }),
    ...(!same(bumper, savedBumper) && { front_bumper: bumper }),
  };
  const extraDirty = Object.keys(robotExtra).length > 0;
  const anyDirty = dirtySections.length > 0 || extraDirty;
  const save = async () => {
    setBusy(true);
    try {
      for (const s of dirtySections) {
        const patch: Record<string, number> = {};
        for (const k of Object.keys(draft[s])) if (draft[s][k] !== saved[s]?.[k]) patch[k] = draft[s][k];
        await api.saveSettings(s, s === "robot" ? { ...patch, ...robotExtra } : patch);
      }
      if (extraDirty && !dirtySections.includes("robot")) await api.saveSettings("robot", robotExtra);
      toast("ok", "Ölçüler kaydedildi");
      reload();
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="page page-wide robot-page">
      <PageHead
        title="Robot"
        lead="Robotun ölçüleri ve sensörlerin yeri. Bir değerin üstüne gelince modelde o parça parlar; modeldeki etikete tıklayınca o bölüme gidilir."
      />
      <div className="robot-layout">
        <div className="robot-view" onMouseLeave={() => setPart(null)}>
          <Suspense fallback={<p className="muted">Model yükleniyor…</p>}>
            {bundle && (
              <RobotModel
                dims={dims}
                highlight={part}
                bg={bg}
                showFov={showFov}
                onPick={(p) => {
                  setPart(p);
                  document.getElementById(`robot-${p}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
                }}
              />
            )}
          </Suspense>
          <div className="robot-fov">
            <label>
              <input type="checkbox" checked={showFov} onChange={(e) => setShowFov(e.target.checked)} />
              Görüş alanları
            </label>
            {showFov && (
              <>
                <span>
                  <i style={{ background: "#f59e0b" }} /> LiDAR görür
                </span>
                <span>
                  <i style={{ background: "#ef4444" }} /> LiDAR kör
                </span>
                <span>
                  <i style={{ background: "#22d3ee" }} /> RealSense görür (zemindeki izi parlak)
                </span>
              </>
            )}
          </div>
          <p className="robot-help">Sürükle: döndür · tekerlek: yakınlaş · nokta bulutu ölçülerden üretilir</p>
        </div>
        <div className="robot-form">
          {GROUPS.map((g) => (
            <Card key={g.part} title={g.title}>
              <div
                id={`robot-${g.part}`}
                className={`robot-group${part === g.part ? " is-on" : ""}`}
                onMouseEnter={() => setPart(g.part)}
                onFocus={() => setPart(g.part)}
              >
                {g.lead && <p className="muted">{g.lead}</p>}
                {g.fields.map((f) => (
                  <label key={`${f.section}.${f.key}`} className="robot-field">
                    <span>
                      {f.label}
                      {f.hint && <small>{f.hint}</small>}
                    </span>
                    <NumberInput
                      value={f.unit === "cm" ? Math.round(get(f.section, f.key) * 1000) / 10 : get(f.section, f.key)}
                      unit={f.unit}
                      disabled={!admin}
                      onChange={(v) => set(f.section, f.key, f.unit === "cm" ? v / 100 : v)}
                    />
                  </label>
                ))}
              </div>
            </Card>
          ))}
          <Card title="Gövde profilleri">
            <div
              id="robot-profil"
              className={`robot-group${part === "profil" ? " is-on" : ""}`}
              onMouseEnter={() => setPart("profil")}
              onFocus={() => setPart("profil")}
            >
              <p className="muted">
                Üst plakadaki dik profiller ve üstlerindeki platform (kule platformun üstünde). Yer dönme merkezinden: ileri +, sol +.
                LiDAR'ın tarama düzlemini kesen profilin noktaları atılır; arkası LiDAR için kördür.
              </p>
              <table className="robot-posts">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>İleri (cm)</th>
                    <th>Sol (cm)</th>
                    <th>Boy (cm)</th>
                    <th>Kesit (cm)</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {posts.map((p, i) => {
                    const seen = postInLidarView({ x: p.x_m, y: p.y_m, h: p.height_m, size: p.size_m }, dims);
                    return (
                      <tr key={i}>
                        <td>
                          {i + 1}
                          {seen && (
                            <small className="robot-post-lidar" title="LiDAR bu profili görüyor: noktaları atılıyor, arkası kör">
                              LiDAR
                            </small>
                          )}
                        </td>
                        {(["x_m", "y_m", "height_m", "size_m"] as const).map((k) => (
                          <td key={k}>
                            <NumberInput
                              value={Math.round(p[k] * 1000) / 10}
                              aria-label={`Profil ${i + 1} ${{ x_m: "ileri", y_m: "sol", height_m: "boy", size_m: "kesit" }[k]} (cm)`}
                              disabled={!admin}
                              onChange={(v) => setPost(i, k, v / 100)}
                            />
                          </td>
                        ))}
                        <td>
                          {admin && (
                            <button type="button" className="link" onClick={() => setPosts((ps) => ps.filter((_, j) => j !== i))}>
                              Sil
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {admin && posts.length < 12 && (
                <Button variant="ghost" onClick={() => setPosts((ps) => [...ps, { ...NEW_POST }])}>
                  Profil ekle
                </Button>
              )}
            </div>
          </Card>
          <Card title="Bataryalar">
            <div
              id="robot-batarya"
              className={`robot-group${part === "batarya" ? " is-on" : ""}`}
              onMouseEnter={() => setPart("batarya")}
              onFocus={() => setPart("batarya")}
            >
              <p className="muted">
                Yer, bataryanın ortasının dönme merkezine göre yeridir: ileri + (geri −), sol + (sağ −). "Plakadan yukarı" bataryanın altıdır; gövdenin
                içindeyse eksi yazın. Ölçüler cm.
              </p>
              {bats.map((b, i) => {
                const seen = batteryInLidarView(dims.batteries[i] ?? { name: "", x: 0, y: 0, z: 0, l: 0, w: 0, h: 0, across: false, cells: 6 }, dims);
                return (
                  <fieldset key={i} className="robot-battery" disabled={!admin}>
                    <div className="robot-battery-head">
                      <input
                        className="input"
                        value={b.name}
                        maxLength={32}
                        aria-label={`Batarya ${i + 1} adı`}
                        onChange={(e) => setBat(i, { name: e.target.value })}
                      />
                      <span className="robot-battery-s">
                        <NumberInput
                          value={b.cells}
                          unit="S"
                          aria-label={`Batarya ${i + 1} hücre sayısı`}
                          onChange={(v) => setBat(i, { cells: Math.min(14, Math.max(1, Math.round(v))) })}
                        />
                      </span>
                      {seen && (
                        <small className="robot-post-lidar" title="Batarya LiDAR'ın tarama düzlemine denk geliyor: noktaları atılır, arkası kördür">
                          LiDAR
                        </small>
                      )}
                      {admin && (
                        <button type="button" className="link" onClick={() => setBats((bs) => bs.filter((_, j) => j !== i))}>
                          Sil
                        </button>
                      )}
                    </div>
                    <div className="robot-battery-grid">
                      {BATTERY_FIELDS.map((f) => (
                        <label key={f.key}>
                          <span>{f.label}</span>
                          <NumberInput value={toCm(b[f.key])} unit="cm" onChange={(v) => setBat(i, { [f.key]: v / 100 })} />
                        </label>
                      ))}
                    </div>
                    <label className="robot-battery-yon">
                      <input type="checkbox" checked={b.across} onChange={(e) => setBat(i, { across: e.target.checked })} />
                      Enine duruyor (uzun kenarı sağ–sol yönünde)
                    </label>
                  </fieldset>
                );
              })}
              {admin && bats.length < 6 && (
                <Button variant="ghost" onClick={() => setBats((bs) => [...bs, { ...NEW_BATTERY, name: `Batarya ${bs.length + 1}` }])}>
                  Batarya ekle
                </Button>
              )}
            </div>
          </Card>
          <Card title="Ön koruma ve plaka">
            <div
              id="robot-tampon"
              className={`robot-group${part === "tampon" ? " is-on" : ""}`}
              onMouseEnter={() => setPart("tampon")}
              onFocus={() => setPart("tampon")}
            >
              <p className="muted">
                Gövdeden öne iki kısa çubuk, uçlarında lastikten lastiğe çubuk ve plaka. Yalnız çizimdir: engel koruması "Gövde boyu"na bakar, oraya bu
                korumayı da katarak ölçtüğünüz boyu yazın.
              </p>
              <label className="robot-battery-yon">
                <input type="checkbox" checked={bumper.enabled} disabled={!admin} onChange={(e) => setBumper((b) => ({ ...b, enabled: e.target.checked }))} />
                Ön koruma var
              </label>
              {bumper.enabled && (
                <>
                  {BUMPER_FIELDS.map((f) => (
                    <label key={f.key} className="robot-field">
                      <span>
                        {f.label}
                        {f.hint && <small>{f.hint}</small>}
                      </span>
                      <NumberInput value={toCm(bumper[f.key])} unit="cm" disabled={!admin} onChange={(v) => setBumper((b) => ({ ...b, [f.key]: v / 100 }))} />
                    </label>
                  ))}
                  <label className="robot-field">
                    <span>
                      Plaka
                      <small>Boş bırakılırsa çizilmez.</small>
                    </span>
                    <input
                      className="input"
                      value={bumper.plate_text}
                      maxLength={16}
                      disabled={!admin}
                      onChange={(e) => setBumper((b) => ({ ...b, plate_text: e.target.value }))}
                    />
                  </label>
                </>
              )}
            </div>
          </Card>
          <Card title="Raf kameraları">
            <div className="robot-group">
              {rackCams.length === 0 ? (
                <p className="muted">Etkin raf kamerası yok.</p>
              ) : (
                <ul className="robot-cams">
                  {rackCams.map((c) => (
                    <li key={c.name}>
                      {c.name}: {Math.round(c.h * 100)} cm, {c.side === "left" ? "sol" : c.side === "right" ? "sağ" : "ön"}
                    </li>
                  ))}
                </ul>
              )}
              <p className="muted">Yükseklik ve yön Ayarlar → Kameralar'da.</p>
            </div>
          </Card>
          {admin ? (
            <div className="robot-actions">
              <Button
                variant="ghost"
                disabled={!anyDirty}
                onClick={() => {
                  setDraft(saved);
                  setPosts(savedPosts);
                  setBats(savedBats);
                  setBumper(savedBumper);
                }}
              >
                Geri al
              </Button>
              <Button variant="primary" busy={busy} disabled={!anyDirty} onClick={save}>
                Kaydet
              </Button>
            </div>
          ) : (
            <p className="muted">Değiştirmek için yönetici olmalısınız.</p>
          )}
        </div>
      </div>
    </main>
  );
}
