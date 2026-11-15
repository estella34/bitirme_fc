import { useMemo, useState } from "react";
import { api } from "../api";
import {
  MISSION_KIND,
  MISSION_STATUS,
  SCAN_MODE,
  SCAN_STATUS,
  STATUS,
  fmtDateTime,
  fmtDuration,
  fmtFull,
  fmtNum,
} from "../format";
import { attempt, useStore } from "../store";
import type { Scan, ScanDetail, ScanObservation, Status } from "../types";
import { Badge, Button, Card, Confirm, Empty, LocTag, PageHead, useLoad } from "../ui";

export function ScansPage() {
  const scanId = useStore((s) => s.route.arg);
  return scanId ? <ScanDetailView id={scanId} /> : <ScanList />;
}

function counts(scan: Scan) {
  const total = Object.values(scan.counts).reduce((a, b) => a + (b ?? 0), 0);
  const issues = (scan.counts.conflict ?? 0) + (scan.counts.unreadable ?? 0);
  return { total, issues };
}

function ScanList() {
  const warehouseId = useStore((s) => s.warehouseId);
  const summary = useStore((s) => s.summary);
  const lastMission = useStore((s) => s.lastMission);
  const go = useStore((s) => s.go);
  const { data: scans, error } = useLoad(
    () => (warehouseId == null ? Promise.resolve([]) : api.scans(warehouseId)),
    [warehouseId, summary?.last_scan?.id, summary?.last_scan?.status, lastMission?.status],
  );

  return (
    <main className="page">
      <PageHead
        title="Taramalar"
        lead="Her tarama, robotun bir görev boyunca topladığı görüntü ve sonuçların kaydıdır. Ayrıntı için satıra tıklayın."
        actions={
          <Button variant="primary" icon="play" onClick={() => go("surus")}>
            Yeni görev
          </Button>
        }
      />
      {error && <p className="error">Taramalar alınamadı: {error}</p>}
      {scans && scans.length === 0 && (
        <Empty title="Henüz tarama yok.">İlk taramayı Sürüş ve görev ekranından başlatın.</Empty>
      )}
      {scans && scans.length > 0 && (
        <div className="table-wrap">
          <table className="table table-click">
            <thead>
              <tr>
                <th scope="col">Tarama</th>
                <th scope="col">Tür</th>
                <th scope="col">Başlangıç</th>
                <th scope="col">Süre</th>
                <th scope="col">Durum</th>
                <th scope="col">Sonuç</th>
              </tr>
            </thead>
            <tbody>
              {scans.map((s) => {
                const { total, issues } = counts(s);
                return (
                  <tr key={s.id} tabIndex={0} onClick={() => go("taramalar", s.id)} onKeyDown={(e) => e.key === "Enter" && go("taramalar", s.id)}>
                    <td>
                      <code>{s.id}</code>
                    </td>
                    <td>
                      {SCAN_MODE[s.mode]}
                      {s.note && <small className="muted"> · {s.note}</small>}
                    </td>
                    <td>{fmtDateTime(s.started_at)}</td>
                    <td>{fmtDuration(s.started_at, s.finished_at)}</td>
                    <td>
                      <Badge tone={s.status === "running" ? "info" : s.status === "completed" ? "ok" : s.status === "failed" ? "bad" : "warn"}>
                        {SCAN_STATUS[s.status]}
                      </Badge>
                    </td>
                    <td>
                      <div className="result-cell">
                        <div className="statusbar slim" aria-hidden="true">
                          {(Object.keys(s.counts) as Status[]).map((k) => (
                            <i key={k} style={{ flexGrow: s.counts[k], background: STATUS[k].color }} />
                          ))}
                        </div>
                        <span>
                          {total} göz
                          {issues > 0 && (
                            <>
                              {" "}
                              · <b className="bad">{issues} sorunlu</b>
                            </>
                          )}
                        </span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}

type Filter = "all" | "issues" | Status;

function ScanDetailView({ id }: { id: string }) {
  const go = useStore((s) => s.go);
  const can = useStore((s) => s.can);
  const focus = useStore((s) => s.focus);
  const lastMission = useStore((s) => s.lastMission);
  const liveCaptures = useStore((s) => (s.robot?.mission?.scan_id === id ? s.robot.mission.captures : 0));
  const { data: scan, error } = useLoad<ScanDetail>(() => api.scan(id), [id, lastMission?.status, liveCaptures]);
  const [filter, setFilter] = useState<Filter>("all");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const rows = useMemo(() => {
    const all = scan?.observations ?? [];
    if (filter === "all") return all;
    if (filter === "issues") return all.filter((o) => o.status === "conflict" || o.status === "unreadable");
    return all.filter((o) => o.status === filter);
  }, [scan, filter]);

  if (error)
    return (
      <main className="page">
        <BackLink />
        <p className="error">Tarama alınamadı: {error}</p>
      </main>
    );
  if (!scan)
    return (
      <main className="page">
        <BackLink />
        <p className="muted">Yükleniyor…</p>
      </main>
    );

  const { total, issues } = counts(scan);
  const scenario = scan.mission?.result?.scenario;
  const show = (locationId: number) => {
    focus(locationId);
    go("ikiz");
  };

  return (
    <main className="page page-wide">
      <BackLink />
      <PageHead
        title={scan.id}
        lead={
          <>
            {SCAN_MODE[scan.mode]} taraması · {fmtFull(scan.started_at)} · {fmtDuration(scan.started_at, scan.finished_at)}
            {scan.note && <> · {scan.note}</>}
          </>
        }
        actions={
          <>
            {total > 0 && (
              <a className="btn" href={api.exportUrl(scan.id)} download>
                CSV indir
              </a>
            )}
            {can("admin") && scan.status !== "running" && (
              <Button variant="danger" icon="trash" onClick={() => setConfirmDelete(true)}>
                Sil
              </Button>
            )}
          </>
        }
      />

      <div className="detail-grid">
        <Card title="Özet">
          <dl className="kv kv-grid">
            <div>
              <dt>Durum</dt>
              <dd>{SCAN_STATUS[scan.status]}</dd>
            </div>
            <div>
              <dt>Taranan göz</dt>
              <dd>{total}</dd>
            </div>
            <div>
              <dt>Sorunlu göz</dt>
              <dd className={issues ? "bad" : undefined}>{issues}</dd>
            </div>
            <div>
              <dt>Görüntü</dt>
              <dd>{scan.captures}</dd>
            </div>
          </dl>
          <div className="statusbar" role="img" aria-label="Göz durumlarının dağılımı">
            {(Object.keys(scan.counts) as Status[]).map((k) => (
              <i key={k} style={{ flexGrow: scan.counts[k], background: STATUS[k].color }} title={`${STATUS[k].label}: ${scan.counts[k]}`} />
            ))}
          </div>
        </Card>

        {scan.mission && (
          <Card title="Görev">
            <dl className="kv kv-grid">
              <div>
                <dt>Tür</dt>
                <dd>{MISSION_KIND[scan.mission.kind].label}</dd>
              </div>
              <div>
                <dt>Sonuç</dt>
                <dd>{MISSION_STATUS[scan.mission.status]}</dd>
              </div>
              <div>
                <dt>Başlatan</dt>
                <dd>{scan.mission.created_by}</dd>
              </div>
              {scan.mission.result?.distance_m != null && (
                <div>
                  <dt>Yol</dt>
                  <dd>{fmtNum(scan.mission.result.distance_m, 1)} m</dd>
                </div>
              )}
            </dl>
            <p className="meta">{scan.mission.message}</p>
          </Card>
        )}

        {scenario && (
          <Card
            title="Senaryo kontrolü"
            aside={
              <Badge tone={scenario.detected === scenario.anomalies && scenario.false_alarms === 0 ? "ok" : "warn"}>
                {scenario.detected}/{scenario.anomalies} yakalandı · {scenario.false_alarms} yanlış alarm
              </Badge>
            }
          >
            <ul className="scenario">
              {Object.entries(scenario.details).map(([code, text]) => {
                const obs = scan.observations.find((o) => o.code === code);
                return (
                  <li key={code}>
                    <button type="button" onClick={() => obs && show(obs.location_id)}>
                      <i style={{ background: obs ? STATUS[obs.status].color : STATUS.pending.color }} />
                      <code>{code}</code>
                      <span>{text}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </Card>
        )}
      </div>

      <div className="filter-row" role="group" aria-label="Sonuç süzgeci">
        {(
          [
            ["all", `Tümü ${total}`],
            ["issues", `Sorunlu ${issues}`],
            ...(Object.keys(scan.counts) as Status[]).map((k) => [k, `${STATUS[k].label} ${scan.counts[k]}`] as const),
          ] as [Filter, string][]
        ).map(([key, label]) => (
          <button key={key} type="button" className="chip-btn" aria-pressed={filter === key} onClick={() => setFilter(key)}>
            {label}
          </button>
        ))}
      </div>

      {rows.length === 0 ? (
        <Empty title={total === 0 ? "Bu taramada henüz göz sonucu yok." : "Bu süzgece uyan göz yok."} />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Göz</th>
                <th scope="col">Durum</th>
                <th scope="col">Okunan</th>
                <th scope="col">Eksik</th>
                <th scope="col">Beklenmeyen</th>
                <th scope="col">Koli</th>
                <th scope="col">İnceleme</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((o) => (
                <ObservationRow key={o.location_id} o={o} onShow={() => show(o.location_id)} />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {scan.unassigned.length > 0 && (
        <Card
          title={`Konumsuz okumalar (${scan.unassigned.length})`}
          className="loose-card"
          aside={<span className="muted">Hangi göze ait olduğu belirlenemeyen kareler: stok kaydına yazılmadı.</span>}
        >
          <div className="loose">
            {scan.unassigned.map((c) => (
              <a key={c.id} href={c.image_url} target="_blank" rel="noreferrer">
                <img src={c.thumb_url} alt={`${c.camera_id} görüntüsü`} loading="lazy" />
                <span>
                  {c.camera_id} · {c.reads.map((r) => r.text).join(", ") || "kod yok"}
                </span>
              </a>
            ))}
          </div>
        </Card>
      )}

      {confirmDelete && (
        <Confirm
          title="Taramayı sil"
          confirmLabel="Taramayı sil"
          danger
          onClose={() => setConfirmDelete(false)}
          onConfirm={async () => {
            if (await attempt(() => api.deleteScan(scan.id), "Tarama silindi")) go("taramalar");
          }}
        >
          <p>
            <code>{scan.id}</code> taraması, {total} göz sonucu ve {scan.captures} kanıt görüntüsüyle birlikte silinir.
            Bu işlem geri alınamaz.
          </p>
        </Confirm>
      )}
    </main>
  );
}

function ObservationRow({ o, onShow }: { o: ScanObservation; onShow: () => void }) {
  return (
    <tr>
      <td>
        <LocTag code={o.code} onClick={onShow} />
      </td>
      <td>
        <span className="chip" style={{ ["--c" as string]: STATUS[o.status].color }}>
          {STATUS[o.status].label}
        </span>
        <small className="muted cell-note">{o.reason}</small>
      </td>
      <td className="codes-cell">{o.codes.map((c) => <code key={c}>{c}</code>)}</td>
      <td className="codes-cell bad">{o.missing.map((c) => <code key={c}>{c}</code>)}</td>
      <td className="codes-cell bad">{o.unexpected.map((c) => <code key={c}>{c}</code>)}</td>
      <td>{o.box_count ?? "—"}</td>
      <td>
        {o.review_status === "pending" ? (
          <Badge tone="warn">Bekliyor</Badge>
        ) : o.review_status === "approved" ? (
          <Badge tone="ok">Onaylandı{o.reviewed_by ? ` · ${o.reviewed_by}` : ""}</Badge>
        ) : o.review_status === "corrected" ? (
          <Badge tone="ok">Düzeltildi{o.reviewed_by ? ` · ${o.reviewed_by}` : ""}</Badge>
        ) : (
          <span className="muted">—</span>
        )}
      </td>
    </tr>
  );
}

function BackLink() {
  const go = useStore((s) => s.go);
  return (
    <button type="button" className="back" onClick={() => go("taramalar")}>
      ← Taramalar
    </button>
  );
}
