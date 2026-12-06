import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useStatusCounts } from "../components/Overlay";
import { SCAN_MODE, SCAN_STATUS, STATUS, fmtAgo, fmtDuration, fmtPercent, fmtTime } from "../format";
import { useStore } from "../store";
import type { Device, LocationState, Rack, Scan, Status } from "../types";
import { Button, Card, Empty, PageHead, useInterval, useLoad } from "../ui";

/**
 * Genel bakış: deponun ve sistemin durumu tek bakışta. Sorunlu gözler ve aksaklıklar en üstte,
 * ayrıntı bir tık uzakta (göz → dijital ikiz, durum kutusu → envanter). Robotun ve donanımın
 * teknik ayrıntıları burada değil; yalnız bir şey ters gidiyorsa "Dikkat" listesine düşer.
 */
export function OverviewPage() {
  const summary = useStore((s) => s.summary);
  const warehouseId = useStore((s) => s.warehouseId);
  const lastMission = useStore((s) => s.lastMission);
  const go = useStore((s) => s.go);
  const counts = useStatusCounts();
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const scanned = total - counts.pending;
  const issues = counts.conflict + counts.unreadable;

  const scans = useLoad(() => (warehouseId == null ? Promise.resolve([]) : api.scans(warehouseId, 6)), [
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
          (summary?.pending_review ?? 0) > 0 && (
            <Button variant="primary" icon="review" onClick={() => go("inceleme")}>
              İncelemeyi aç ({summary?.pending_review})
            </Button>
          )
        }
      />

      <DurumSeridi counts={counts} total={total} />

      <div className="ov-grid">
        <Dikkat />
        <Card
          className="rackmap-card"
          title="Raf haritası"
          aside={
            <button type="button" className="link" onClick={() => go("ikiz")}>
              Dijital ikizde aç
            </button>
          }
        >
          <RafHaritasi />
        </Card>
      </div>

      <div className="ov-alt">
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

/* ---------- durum şeridi: her durumun sayısı; tıklayınca envanter o duruma süzülür ---------- */

const SERIT: { key: Status | "pending"; sorun?: boolean; ipucu: string }[] = [
  { key: "conflict", sorun: true, ipucu: "Okunan koliler stok kaydıyla uyuşmuyor" },
  { key: "unreadable", sorun: true, ipucu: "Görüntüde kod okunamadı" },
  { key: "verified", ipucu: "Okunan koliler stok kaydıyla aynı" },
  { key: "empty", ipucu: "Gözde koli görülmedi" },
  { key: "observed", ipucu: "Kod okundu ama stok kaydı yok" },
  { key: "pending", ipucu: "Henüz taranmadı" },
];

function DurumSeridi({ counts, total }: { counts: Record<Status | "pending", number>; total: number }) {
  const go = useStore((s) => s.go);
  return (
    <ul className="ov-serit" aria-label="Göz durumları">
      {SERIT.map(({ key, sorun, ipucu }) => {
        const n = counts[key] ?? 0;
        const uyari = sorun && n > 0;
        return (
          <li key={key}>
            <button
              type="button"
              className={`ov-kutu${uyari ? " is-sorun" : ""}${n === 0 ? " is-bos" : ""}`}
              title={ipucu}
              onClick={() => go("envanter", key)}
            >
              <i style={{ background: STATUS[key].color }} />
              <b>{n}</b>
              <span>{STATUS[key].label}</span>
              <small>{total ? `%${Math.round((n / total) * 100)}` : "—"}</small>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

/* ---------- dikkat: sistem aksaklıkları + sorunlu gözler, önem sırasıyla ---------- */

interface Madde {
  anahtar: string;
  ton: "bad" | "warn" | "info";
  baslik: string;
  ayrinti: string;
  zaman?: string | null;
  eylem?: { ad: string; yap: () => void };
}

function gozAyrinti(l: LocationState): string {
  if (l.status === "unreadable") return l.reason ?? "Görüntüde kod okunamadı";
  const parca: string[] = [];
  if (l.missing.length) parca.push(`eksik ${l.missing.length}: ${l.missing.slice(0, 2).join(", ")}${l.missing.length > 2 ? "…" : ""}`);
  if (l.unexpected.length) parca.push(`fazla ${l.unexpected.length}: ${l.unexpected.slice(0, 2).join(", ")}${l.unexpected.length > 2 ? "…" : ""}`);
  return parca.join(" · ") || l.reason || "Okunanlar stok kaydıyla uyuşmuyor";
}

function Dikkat() {
  const robot = useStore((s) => s.robot);
  const lastMission = useStore((s) => s.lastMission);
  const locations = useStore((s) => s.locations);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  const [devices, setDevices] = useState<Device[] | null>(null);
  const yukle = () =>
    api
      .devices()
      .then((d) => setDevices(d.devices))
      .catch(() => setDevices(null));
  useEffect(() => void yukle(), []);
  useInterval(yukle, 10000);

  const maddeler = useMemo(() => {
    const m: Madde[] = [];
    const mission = robot?.online ? robot?.mission : null;
    if (!robot?.online) {
      m.push({ anahtar: "robot", ton: "warn", baslik: "Robot bağlı değil", ayrinti: "Robottan veri gelmiyor. Jetson açık mı?", eylem: { ad: "Cihazlar", yap: () => go("cihazlar") } });
    } else {
      if (robot.mode === "estop")
        m.push({ anahtar: "estop", ton: "bad", baslik: "Acil duruş etkin", ayrinti: robot.estop_reason ?? "Robot durduruldu", eylem: { ad: "Sürüş", yap: () => go("surus") } });
      if (robot.battery_low) m.push({ anahtar: "pil", ton: "bad", baslik: "Batarya zayıf", ayrinti: "Robotu şarja alın" });
      if (robot.mode === "offline")
        m.push({ anahtar: "kart", ton: "warn", baslik: "Sürüş kartı bağlı değil", ayrinti: "Robot hareket edemez", eylem: { ad: "Cihazlar", yap: () => go("cihazlar") } });
      if (mission?.status === "paused")
        m.push({ anahtar: "gorev", ton: "warn", baslik: "Tarama duraklatıldı", ayrinti: mission.pause_reason ?? "", eylem: { ad: "Sürüş ve görev", yap: () => go("surus") } });
      // Son tur raflarla bitti ama robot başlangıca dönemedi: yolun ortasında kalmış olabilir.
      if (!mission && lastMission?.result?.home?.ok === false)
        m.push({
          anahtar: "eve-donus",
          ton: "warn",
          baslik: "Son tur başlangıca dönemedi",
          ayrinti: lastMission.message,
          zaman: lastMission.finished_at ?? undefined,
          eylem: { ad: "Sürüş", yap: () => go("surus") },
        });
    }
    const kopuk = (devices ?? []).filter((d) => d.state === "offline");
    if (kopuk.length)
      m.push({
        anahtar: "cihaz",
        ton: "warn",
        baslik: kopuk.length === 1 ? `${kopuk[0].name} bağlı değil` : `${kopuk.length} cihaz bağlı değil`,
        ayrinti: kopuk.map((d) => d.name).join(", "),
        eylem: { ad: "Cihazlar", yap: () => go("cihazlar") },
      });
    const sorunlu = Object.values(locations)
      .filter((l) => l.status === "conflict" || l.status === "unreadable")
      .sort((a, b) => (a.status === b.status ? (b.updated_at ?? "").localeCompare(a.updated_at ?? "") : a.status === "conflict" ? -1 : 1));
    for (const l of sorunlu)
      m.push({
        anahtar: `goz-${l.id}`,
        ton: l.status === "conflict" ? "bad" : "warn",
        baslik: `${l.code} · ${STATUS[l.status as Status].label}`,
        ayrinti: gozAyrinti(l),
        zaman: l.updated_at,
        eylem: {
          ad: "Göster",
          yap: () => {
            focus(l.id);
            go("ikiz");
          },
        },
      });
    return m;
  }, [robot, lastMission, locations, devices, focus, go]);

  const GOSTER = 10;
  const gozSayisi = maddeler.filter((x) => x.anahtar.startsWith("goz-")).length;
  return (
    <Card
      className="ov-dikkat"
      title="Dikkat gerektirenler"
      aside={
        gozSayisi > 0 && (
          <button type="button" className="link" onClick={() => go("envanter", "sorunlu")}>
            Envanterde aç ({gozSayisi})
          </button>
        )
      }
    >
      {maddeler.length === 0 ? (
        <div className="ov-temiz">
          <b>Her şey yolunda</b>
          <span>Sorunlu göz ya da sistem aksaklığı yok.</span>
        </div>
      ) : (
        <ul className="ov-liste">
          {maddeler.slice(0, GOSTER).map((x) => (
            <li key={x.anahtar} className={`is-${x.ton}`}>
              <i aria-hidden="true" />
              <div>
                <b>{x.baslik}</b>
                <span>{x.ayrinti}</span>
              </div>
              {x.zaman && <small>{fmtAgo(x.zaman)}</small>}
              {x.eylem && (
                <button type="button" className="link" onClick={x.eylem.yap}>
                  {x.eylem.ad}
                </button>
              )}
            </li>
          ))}
          {maddeler.length > GOSTER && <li className="ov-devam">ve {maddeler.length - GOSTER} madde daha</li>}
        </ul>
      )}
    </Card>
  );
}

/* ---------- raf haritası ---------- */

function RafHaritasi() {
  const twin = useStore((s) => s.twin);
  if (!twin || twin.racks.length === 0) return <Empty title="Bu depoda raf tanımlı değil.">Rafları Ayarlar → Depo düzeni bölümünden ekleyin.</Empty>;
  return (
    <div className="rackmap">
      {twin.racks.map((r) => (
        <RackBlock key={r.id} rack={r} />
      ))}
    </div>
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
          {events.slice(0, 10).map((e) => (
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
