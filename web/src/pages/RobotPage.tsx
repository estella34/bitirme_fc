/**
 * Robot: ölçüler ve sensörlerin yeri tek sayfada. Solda robotun nokta bulutu modeli (ölçüler
 * değiştikçe güncellenir), sağda değerler santimetre ve derece olarak. Değerler birkaç ayar
 * bölümünde durur (robot, engel koruması, LiDAR, derinlik kamerası); burada birlikte kaydedilir.
 */
import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useStore } from "../store";
import type { RobotDims, RobotPart } from "../three/RobotModel";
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
      { section: "robot", key: "mast_x_m", label: "Direğin yeri (merkezden ileri +)", unit: "cm" },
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
      { section: "depth", key: "pitch_deg", label: "Eğim (aşağı +)", unit: "°" },
    ],
  },
];

type Values = Record<string, Record<string, number>>;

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
    cam: { x: get("depth", "x_m"), y: get("depth", "y_m"), z: get("depth", "z_m"), pitch: get("depth", "pitch_deg") },
    mastX: get("robot", "mast_x_m"),
    rackCams,
  };

  const save = async () => {
    setBusy(true);
    try {
      for (const s of dirtySections) {
        const patch: Record<string, number> = {};
        for (const k of Object.keys(draft[s])) if (draft[s][k] !== saved[s]?.[k]) patch[k] = draft[s][k];
        await api.saveSettings(s, patch);
      }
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
                onPick={(p) => {
                  setPart(p);
                  document.getElementById(`robot-${p}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
                }}
              />
            )}
          </Suspense>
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
          <Card title="Raf kameraları">
            <div id="robot-rafkam" className="robot-group" onMouseEnter={() => setPart("rafkam")}>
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
              <Button variant="ghost" disabled={!dirtySections.length} onClick={() => setDraft(saved)}>
                Geri al
              </Button>
              <Button variant="primary" busy={busy} disabled={!dirtySections.length} onClick={save}>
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
