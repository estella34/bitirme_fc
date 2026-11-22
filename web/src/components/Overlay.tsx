import { useMemo, useState } from "react";
import { api } from "../api";
import { STATUS, STATUS_ORDER } from "../format";
import { attempt, useStore, type CameraMode } from "../store";
import type { Status } from "../types";
import { Button, Confirm, Field, Modal, NumberInput } from "../ui";

export function useStatusCounts() {
  const locations = useStore((s) => s.locations);
  return useMemo(() => {
    const counts: Record<Status | "pending", number> = {
      verified: 0,
      conflict: 0,
      unreadable: 0,
      empty: 0,
      observed: 0,
      pending: 0,
    };
    for (const l of Object.values(locations)) counts[l.status ?? "pending"]++;
    return counts;
  }, [locations]);
}

const CAMERAS: { id: CameraMode; label: string }[] = [
  { id: "perspektif", label: "Perspektif" },
  { id: "ust", label: "Üstten" },
  { id: "takip", label: "Robotu izle" },
  { id: "serbest", label: "Serbest" },
];

export function Overlay() {
  const counts = useStatusCounts();
  const layers = useStore((s) => s.layers);
  const toggle = useStore((s) => s.toggleLayer);
  const camera = useStore((s) => s.camera.mode);
  const setCamera = useStore((s) => s.setCamera);
  const robot = useStore((s) => s.robot);
  const operator = useStore((s) => s.can("operator"));
  const warehouseId = useStore((s) => s.warehouseId);
  const [posing, setPosing] = useState(false);
  const [clearing, setClearing] = useState(false);

  return (
    <>
      <ul className="legend" aria-label="Göz durumları">
        {STATUS_ORDER.filter((k) => counts[k] > 0 || k === "conflict" || k === "verified").map((k) => (
          <li key={k}>
            <i className={`swatch swatch-${k}`} style={{ background: STATUS[k].color }} />
            <span>{STATUS[k].label}</span>
            <b>{counts[k]}</b>
          </li>
        ))}
      </ul>

      {robot?.online && (
        <dl className="readout" aria-label="Robot konumu">
          <div>
            <dt>x</dt>
            <dd>{robot.x.toFixed(2)} m</dd>
          </div>
          <div>
            <dt>y</dt>
            <dd>{robot.y.toFixed(2)} m</dd>
          </div>
          <div>
            <dt>yön</dt>
            <dd>{Math.round((robot.yaw * 180) / Math.PI)}°</dd>
          </div>
          {robot.pose_source && robot.pose_source !== "sim" && (
            <div className={robot.pose_reliable ? undefined : "is-warn"} title="Enkoder yokken konum, verilen komuttan tahmin edilir ve zamanla kayar.">
              <dt>konum</dt>
              <dd>{{ enkoder: "enkoder", komut: "tahmin", yok: "yok" }[robot.pose_source] ?? robot.pose_source}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="scene-tools">
        <div className="seg" role="group" aria-label="Kamera">
          {CAMERAS.map((c) => (
            <button
              key={c.id}
              aria-pressed={camera === c.id}
              onClick={() => setCamera(c.id)}
              title={c.id === "serbest" ? "W/A/S/D gezin · Q/E alçal-yüksel · Shift hızlı · sağ tuşu basılı tutup fareyle bak" : undefined}
            >
              {c.label}
            </button>
          ))}
        </div>
        <div className="seg" role="group" aria-label="Katmanlar">
          <button aria-pressed={layers.map} onClick={() => toggle("map")}>
            LiDAR haritası
          </button>
          <button aria-pressed={layers.beam} onClick={() => toggle("beam")}>
            Anlık tarama
          </button>
          <button aria-pressed={layers.trail} onClick={() => toggle("trail")}>
            Robot izi
          </button>
        </div>
        {operator && (
          <div className="seg" role="group" aria-label="Harita ve konum">
            {robot?.online && robot.mode !== undefined && <button onClick={() => setPosing(true)}>Konumu ayarla</button>}
            <button onClick={() => setClearing(true)}>Haritayı sıfırla</button>
          </div>
        )}
      </div>

      {posing && robot && <PoseDialog x={robot.x} y={robot.y} yaw={robot.yaw} onClose={() => setPosing(false)} />}
      {clearing && warehouseId != null && (
        <Confirm
          title="Haritayı sıfırla"
          confirmLabel="Haritayı sıfırla"
          danger
          onClose={() => setClearing(false)}
          onConfirm={async () => void (await attempt(() => api.resetMap(warehouseId), "Harita sıfırlandı"))}
        >
          <p>Birikmiş LiDAR haritası ve robot izi silinir; raf sonuçları etkilenmez. Robot sürdükçe harita yeniden oluşur.</p>
        </Confirm>
      )}
    </>
  );
}

/** Robotun haritadaki yerini elle düzeltir (enkodersiz konum tahmini kaydığında). */
function PoseDialog({ x, y, yaw, onClose }: { x: number; y: number; yaw: number; onClose: () => void }) {
  const [px, setX] = useState(Math.round(x * 100) / 100);
  const [py, setY] = useState(Math.round(y * 100) / 100);
  const [deg, setDeg] = useState(Math.round((yaw * 180) / Math.PI));
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title="Robotun konumunu ayarla"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button
            variant="primary"
            busy={busy}
            onClick={async () => {
              setBusy(true);
              const ok = await attempt(() => api.setPose(px, py, (deg * Math.PI) / 180), "Konum güncellendi");
              setBusy(false);
              if (ok) onClose();
            }}
          >
            Konumu kaydet
          </Button>
        </>
      }
    >
      <p className="muted">
        Robotun depodaki gerçek yerini girin. Köken deponun güneybatı köşesidir; x doğuya, y kuzeye artar. Yön 0° doğuya
        bakar, saat yönünün tersine artar.
      </p>
      <div className="form form-grid">
        <Field label="x">{(id) => <NumberInput id={id} value={px} unit="m" onChange={setX} />}</Field>
        <Field label="y">{(id) => <NumberInput id={id} value={py} unit="m" onChange={setY} />}</Field>
        <Field label="Yön">{(id) => <NumberInput id={id} value={deg} unit="°" onChange={setDeg} />}</Field>
      </div>
    </Modal>
  );
}
