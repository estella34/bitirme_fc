import { useEffect, useState } from "react";
import { api } from "../api";
import { useStatusCounts } from "../components/Overlay";
import { MISSION_KIND, MODE, ROBOT_STATE, SCAN_MODE, SCAN_STATUS, STATUS, fmtAgo, fmtDuration, fmtNum, fmtPercent, fmtTime } from "../format";
import { attempt, useStore } from "../store";
import type { Device, Rack, Scan, Status } from "../types";
import { Badge, Button, Card, Empty, PageHead, useInterval, useLoad } from "../ui";

/** Genel bakış: deponun ve robotun durumu tek ekranda. Kahramanı raf haritasıdır. */
export function OverviewPage() {
  const twin = useStore((s) => s.twin);
  const summary = useStore((s) => s.summary);
  const warehouseId = useStore((s) => s.warehouseId);
  const lastMission = useStore((s) => s.lastMission);
  const go = useStore((s) => s.go);
  const counts = useStatusCounts();
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const scanned = total - counts.pending;
  const issues = counts.conflict + counts.unreadable;

  const scans = useLoad(() => (warehouseId == null ? Promise.resolve([]) : api.scans(warehouseId, 8)), [
    warehouseId,
    summary?.last_scan?.id,
    summary?.last_scan?.status,
    lastMission?.status,
  ]);

  return (
    <main className="page page-wide">
      <PageHead
        title="Genel bakış"
        lead={
          scanned === 0 ? (
            <>Bu depoda henüz tarama sonucu yok. İlk taramayı Sürüş ve görev ekranından başlatın.</>
          ) : issues === 0 ? (
            <>
              Taranan <b>{scanned}</b> gözün hepsi stok kaydıyla uyumlu.
            </>
          ) : (
            <>
              <b className="bad">{issues} göz</b> kontrol bekliyor · {scanned}/{total} göz tarandı ·{" "}
              {fmtPercent(summary?.verified_ratio ?? null)} doğrulandı
            </>
          )
        }
        actions={
          <>
            {(summary?.pending_review ?? 0) > 0 && (
              <Button icon="review" onClick={() => go("inceleme")}>
                İncelemeyi aç ({summary?.pending_review})
              </Button>
            )}
            <Button variant="primary" icon="drive" onClick={() => go("surus")}>
              Sürüş ve görev
            </Button>
          </>
        }
      />

      <Card
        className="rackmap-card"
        title="Raf haritası"
        aside={
          <ul className="legend-inline" aria-label="Göz durumları">
            {(["verified", "conflict", "unreadable", "empty", "pending"] as const).map((k) => (
              <li key={k}>
                <i style={{ background: STATUS[k].color }} />
                {STATUS[k].label} <b>{counts[k]}</b>
              </li>
            ))}
          </ul>
        }
      >
        {twin && twin.racks.length > 0 ? (
          <div className="rackmap">
            {twin.racks.map((r) => (
              <RackBlock key={r.id} rack={r} />
            ))}
          </div>
        ) : (
          <Empty title="Bu depoda raf tanımlı değil.">Rafları Ayarlar → Depo düzeni bölümünden ekleyin.</Empty>
        )}
      </Card>

      <div className="overview-grid">
        <RobotCard />
        <DevicesCard />
        <Card
          title="Son taramalar"
          aside={
            <button type="button" className="link" onClick={() => go("taramalar")}>
              Tümü
            </button>
          }
        >
          {scans.data && scans.data.length === 0 && <p className="muted">Henüz tarama yok.</p>}
          <ul className="rows">
            {scans.data?.map((s) => (
              <ScanRow key={s.id} scan={s} />
            ))}
          </ul>
        </Card>
        <EventsCard />
      </div>
    </main>
  );
}

function RackBlock({ rack }: { rack: Rack }) {
  const locations = useStore((s) => s.locations);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  const levels = Array.from({ length: rack.levels }, (_, i) => rack.levels - i);
  const positions = Array.from({ length: rack.positions }, (_, i) => i + 1);
  const byPos = new Map(rack.locations.map((l) => [`${l.level}-${l.position}`, l.id]));
  return (
    <div className="rackblock">
      <span className="rackblock-code">{rack.code}</span>
      <div className="rackblock-grid" style={{ gridTemplateColumns: `repeat(${rack.positions}, 1fr)` }}>
        {levels.flatMap((lv) =>
          positions.map((p) => {
            const id = byPos.get(`${lv}-${p}`);
            const loc = id != null ? locations[id] : undefined;
            const st = loc?.status ?? null;
            return (
              <button
                key={`${lv}-${p}`}
                type="button"
                className={`cell${st === "conflict" ? " is-bad" : ""}`}
                style={{ background: st ? STATUS[st].color : undefined }}
                aria-label={`${loc?.code ?? ""} — ${st ? STATUS[st].label : "Taranmadı"}`}
                title={`${loc?.code ?? ""} · ${st ? STATUS[st].label : "Taranmadı"}`}
                onClick={() => {
                  if (id != null) {
                    focus(id);
                    go("ikiz");
                  }
                }}
              />
            );
          }),
        )}
      </div>
    </div>
  );
}

function RobotCard() {
  const robot = useStore((s) => s.robot);
  const go = useStore((s) => s.go);
  const can = useStore((s) => s.can);
  const [busy, setBusy] = useState(false);
  const online = !!robot?.online;
  const mission = online ? robot?.mission : null;

  const startDemo = async () => {
    setBusy(true);
    await attempt(async () => {
      await api.simSpeed(8);
      await api.startMission("tour", { scenario_seed: 7 });
      go("ikiz");
    });
    setBusy(false);
  };

  return (
    <Card
      title="Robot"
      aside={
        online ? (
          <Badge tone={robot?.mode === "estop" ? "bad" : robot?.mode === "offline" ? "warn" : robot?.sim ? "sim" : "ok"}>
            {robot?.sim ? "Simülasyon" : robot?.mode === "offline" ? "Sürüş kartı yok" : "Bağlı"}
          </Badge>
        ) : (
          <Badge>Çevrimdışı</Badge>
        )
      }
    >
      {!online ? (
        <p className="muted">
          Robot çalışma zamanından veri gelmiyor. Jetson açıksa Cihazlar sayfasından bağlantıları kontrol edin.
        </p>
      ) : (
        <>
          <dl className="kv kv-grid">
            <div>
              <dt>Durum</dt>
              <dd>{robot?.mode ? MODE[robot.mode] : (ROBOT_STATE[robot?.state ?? ""] ?? robot?.state)}</dd>
            </div>
            <div>
              <dt>Hız</dt>
              <dd>{fmtNum(robot?.v ?? 0, 2)} m/s</dd>
            </div>
            <div>
              <dt>Konum</dt>
              <dd>
                {fmtNum(robot?.x ?? 0, 1)} · {fmtNum(robot?.y ?? 0, 1)} m
              </dd>
            </div>
            <div>
              <dt>Konum kaynağı</dt>
              <dd className={robot?.pose_reliable ? undefined : "warn"}>
                {{ sim: "Simülasyon", enkoder: "Enkoder", komut: "Tahmin (enkodersiz)", yok: "Yok" }[robot?.pose_source ?? "yok"] ??
                  robot?.pose_source}
              </dd>
            </div>
            <div>
              <dt>Engel koruması</dt>
              <dd>
                {{ clear: "Yol açık", slow: "Yavaşlatıyor", stop: "Durdurdu", blind: "Arka görülmüyor: yavaş", unknown: "Sensör verisi yok", off: "Kapalı" }[
                  robot?.safety?.level ?? "unknown"
                ]}
              </dd>
            </div>
            <div>
              <dt>Batarya</dt>
              <dd className={robot?.battery_low ? "bad" : undefined}>
                {robot?.battery_v != null ? `${fmtNum(robot.battery_v, 1)} V` : "Ölçüm yok"}
              </dd>
            </div>
          </dl>
          {mission ? (
            <div className="mission-inline">
              <b>{MISSION_KIND[mission.kind].label}</b>
              <span>
                {mission.status === "paused" ? `Duraklatıldı: ${mission.pause_reason ?? ""}` : mission.message} ·{" "}
                {mission.captures} çekim · {mission.codes} kod
              </span>
              <div className="bar">
                <i style={{ width: `${Math.max(3, mission.progress * 100)}%` }} />
              </div>
            </div>
          ) : (
            robot?.sim &&
            can("operator") && (
              <div className="sim-start">
                <p>
                  Sanal robot demo deposunu baştan sona dolaşır. Senaryoda bilerek konmuş 7 sorun (kayıp, hasarlı
                  etiketli, yanlış yere konmuş ve kayıt dışı koliler) vardır; kaçının yakalandığı tur sonunda
                  gösterilir.
                </p>
                <Button variant="primary" icon="play" busy={busy} disabled={robot.mode === "estop"} onClick={startDemo}>
                  Simülasyon turunu başlat
                </Button>
              </div>
            )
          )}
        </>
      )}
    </Card>
  );
}

const DEVICE_TONE: Record<Device["state"], string> = { ok: "ok", sim: "sim", offline: "bad", disabled: "off" };

function DevicesCard() {
  const go = useStore((s) => s.go);
  const [devices, setDevices] = useState<Device[] | null>(null);
  const load = () =>
    api
      .devices()
      .then((d) => setDevices(d.devices))
      .catch(() => setDevices([]));
  useEffect(() => void load(), []);
  useInterval(load, 5000);
  return (
    <Card
      title="Cihazlar"
      aside={
        <button type="button" className="link" onClick={() => go("cihazlar")}>
          Ayrıntı
        </button>
      }
    >
      {devices?.length === 0 && <p className="muted">Cihaz bilgisi alınamadı.</p>}
      <ul className="device-dots">
        {devices?.map((d) => (
          <li key={d.id} title={d.detail ?? undefined}>
            <i className={`dot dot-${DEVICE_TONE[d.state]}`} />
            <span>{d.name}</span>
            <small>{{ ok: "Bağlı", sim: "Sanal", offline: "Bağlı değil", disabled: "Kapalı" }[d.state]}</small>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ScanRow({ scan }: { scan: Scan }) {
  const go = useStore((s) => s.go);
  const total = Object.values(scan.counts).reduce((a, b) => a + (b ?? 0), 0);
  const issues = (scan.counts.conflict ?? 0) + (scan.counts.unreadable ?? 0);
  return (
    <li>
      <button type="button" className="row-link" onClick={() => go("taramalar", scan.id)}>
        <div>
          <b>
            {SCAN_MODE[scan.mode]} · {fmtAgo(scan.started_at)}
          </b>
          <small className="muted">
            {SCAN_STATUS[scan.status]} · {fmtDuration(scan.started_at, scan.finished_at)} · {total} göz
            {issues > 0 && <span className="bad"> · {issues} sorunlu</span>}
          </small>
        </div>
        <div className="statusbar slim" aria-hidden="true">
          {(Object.keys(scan.counts) as Status[]).map((k) => (
            <i key={k} style={{ flexGrow: scan.counts[k], background: STATUS[k].color }} />
          ))}
        </div>
      </button>
    </li>
  );
}

function EventsCard() {
  const events = useStore((s) => s.events);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  return (
    <Card title="Olay akışı">
      {events.length === 0 ? (
        <p className="muted">Robot çalıştıkça olaylar burada görünür.</p>
      ) : (
        <ol className="feed">
          {events.slice(0, 14).map((e) => (
            <li key={e.id} className={`feed-${e.level}`}>
              <time dateTime={e.ts}>{fmtTime(e.ts)}</time>
              {e.location_id ? (
                <button
                  type="button"
                  onClick={() => {
                    focus(e.location_id!);
                    go("ikiz");
                  }}
                >
                  {e.text}
                </button>
              ) : (
                <span>{e.text}</span>
              )}
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
