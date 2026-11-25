import { useEffect, useState } from "react";
import { api } from "../../api";
import { fmtBytes, fmtFull, fmtNum, fmtSeconds, fmtTime } from "../../format";
import type { AuditEntry, LogLine } from "../../types";
import { Badge, Button, Card, Empty, Select, TextInput, useInterval, useLoad } from "../../ui";

const ACTION: Record<string, string> = {
  "auth.setup": "İlk kurulum",
  "auth.login": "Giriş",
  "auth.login_failed": "Hatalı giriş",
  "auth.logout": "Çıkış",
  "auth.password_changed": "Parola değiştirdi",
  "user.created": "Kullanıcı ekledi",
  "user.updated": "Kullanıcıyı güncelledi",
  "user.password_reset": "Parola verdi",
  "user.deleted": "Kullanıcıyı sildi",
  "apikey.created": "API anahtarı oluşturdu",
  "apikey.revoked": "API anahtarını iptal etti",
  "settings.updated": "Ayar değiştirdi",
  "settings.reset": "Ayarı varsayılana döndürdü",
  "robot.estop": "Acil duruş",
  "robot.estop_reset": "Acil duruşu kaldırdı",
  "robot.pose_set": "Robot konumunu ayarladı",
  "robot.restart": "Cihazları yeniden bağladı",
  "mission.started": "Görev başlattı",
  "mission.stopped": "Görevi durdurdu",
  "mapping.started": "Haritalamayı başlattı",
  "mapping.saved": "Haritayı kaydetti",
  "mapping.cancelled": "Çizilen haritayı sildi",
  "map.renamed": "Haritanın adını değiştirdi",
  "map.deleted": "Haritayı sildi",
  "map.tracked": "Haritada konumlandı",
  "robot.goto": "Robotu hedefe gönderdi",
  "robot.goto_stopped": "Otonom gidişi durdurdu",
  "review.approve": "Sonucu onayladı",
  "review.correct": "Sahada düzeltildi dedi",
  "stock.imported": "Stok içe aktardı",
  "warehouse.created": "Depo ekledi",
  "warehouse.updated": "Depoyu güncelledi",
  "warehouse.deleted": "Depoyu sildi",
  "rack.created": "Raf ekledi",
  "rack.updated": "Rafı güncelledi",
  "rack.deleted": "Rafı sildi",
  "scan.deleted": "Taramayı sildi",
  "map.reset": "Haritayı sıfırladı",
  "system.backup": "Yedek indirdi",
};

const GROUPS: [string, string][] = [
  ["", "Bütün işlemler"],
  ["auth", "Giriş ve parola"],
  ["user", "Kullanıcılar"],
  ["settings", "Ayarlar"],
  ["robot", "Robot"],
  ["mission", "Görevler"],
  ["review", "İnceleme"],
  ["stock", "Stok"],
  ["rack", "Depo düzeni"],
];

function detailText(d: AuditEntry["detail"]): string {
  if (!d) return "";
  return Object.entries(d)
    .map(([k, v]) => (Array.isArray(v) && v.length === 2 ? `${k}: ${JSON.stringify(v[0])} → ${JSON.stringify(v[1])}` : `${k}: ${JSON.stringify(v)}`))
    .join(" · ");
}

const AUDIT_PAGE = 50;

export function AuditSection() {
  const [query, setQuery] = useState("");
  const [applied, setApplied] = useState("");
  const [group, setGroup] = useState("");
  const [page, setPage] = useState(0);
  const { data, error } = useLoad(
    () => api.audit({ q: applied || undefined, action: group || undefined, limit: AUDIT_PAGE, offset: page * AUDIT_PAGE }),
    [applied, group, page],
  );
  return (
    <div className="settings-form">
      <header className="settings-head">
        <h2>Denetim kaydı</h2>
        <p>Kim, ne zaman, hangi adresten ne yaptı. Kayıtlar değiştirilemez ve silinemez.</p>
      </header>
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(0);
          setApplied(query.trim());
        }}
      >
        <div className="search">
          <TextInput type="search" placeholder="Kullanıcı, işlem ya da hedef ara" aria-label="Kayıtlarda ara" value={query} onChange={(e) => setQuery(e.target.value)} />
          <Button type="submit" icon="search">
            Ara
          </Button>
        </div>
        <Select aria-label="İşlem türü" value={group} onChange={(e) => (setGroup(e.target.value), setPage(0))}>
          {GROUPS.map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </Select>
      </form>
      {error && <p className="error">Kayıtlar alınamadı: {error}</p>}
      {data && data.items.length === 0 ? (
        <Empty title="Bu süzgece uyan kayıt yok." />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Zaman</th>
                <th scope="col">Kim</th>
                <th scope="col">İşlem</th>
                <th scope="col">Hedef</th>
                <th scope="col">Ayrıntı</th>
                <th scope="col">Adres</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((a) => (
                <tr key={a.id}>
                  <td className="muted">{fmtFull(a.ts)}</td>
                  <td>
                    <b>{a.actor}</b>
                  </td>
                  <td>
                    {a.action === "auth.login_failed" || a.action === "robot.estop" ? (
                      <Badge tone="warn">{ACTION[a.action]}</Badge>
                    ) : (
                      (ACTION[a.action] ?? a.action)
                    )}
                  </td>
                  <td>{a.target && <code>{a.target}</code>}</td>
                  <td className="wrap muted">{detailText(a.detail)}</td>
                  <td className="muted">{a.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > AUDIT_PAGE && (
        <div className="pager">
          <span className="muted">
            {page * AUDIT_PAGE + 1}–{Math.min(data.total, (page + 1) * AUDIT_PAGE)} / {data.total}
          </span>
          <Button size="sm" disabled={page === 0} onClick={() => setPage(page - 1)}>
            Daha yeni
          </Button>
          <Button size="sm" disabled={(page + 1) * AUDIT_PAGE >= data.total} onClick={() => setPage(page + 1)}>
            Daha eski
          </Button>
        </div>
      )}
    </div>
  );
}

export function SystemSection({ admin }: { admin: boolean }) {
  const { data: info, reload } = useLoad(() => api.system(), []);
  useInterval(reload, 10000);
  const [level, setLevel] = useState("info");
  const [logs, setLogs] = useState<LogLine[] | null>(null);
  const loadLogs = () => {
    if (admin) api.logs(level).then(setLogs).catch(() => setLogs([]));
  };
  useEffect(loadLogs, [level, admin]); // eslint-disable-line react-hooks/exhaustive-deps
  useInterval(loadLogs, 4000);

  const st = info?.storage;
  const used = st ? st.disk_total_bytes - st.disk_free_bytes : 0;
  return (
    <div className="settings-form">
      <header className="settings-head">
        <h2>Sistem</h2>
        <p>Sunucunun durumu, depolama ve günlük. Sahada SSH açmadan bakmak için.</p>
      </header>
      {info && st && (
        <div className="detail-grid">
          <Card title="Sunucu">
            <dl className="kv">
              <div>
                <dt>Sürüm</dt>
                <dd>DepoGöz {info.version}</dd>
              </div>
              <div>
                <dt>Bilgisayar</dt>
                <dd>
                  {info.hostname} {info.jetson && <Badge tone="info">Jetson</Badge>}
                </dd>
              </div>
              <div>
                <dt>İşletim sistemi</dt>
                <dd>{info.platform}</dd>
              </div>
              <div>
                <dt>Python</dt>
                <dd>{info.python}</dd>
              </div>
              <div>
                <dt>Çalışma süresi</dt>
                <dd>{fmtSeconds(info.uptime_s)}</dd>
              </div>
              <div>
                <dt>Adres</dt>
                <dd>
                  {info.addresses.length ? info.addresses.map((a) => <code key={a}>{`http://${a}:${location.port || 80}`} </code>) : "—"}
                </dd>
              </div>
              <div>
                <dt>Kip</dt>
                <dd>{info.simulation ? "Simülasyon" : "Gerçek donanım"}</dd>
              </div>
            </dl>
          </Card>
          <Card title="Donanım">
            <dl className="kv">
              <div>
                <dt>İşlemci sıcaklığı</dt>
                <dd>{info.host.cpu_temp_c != null ? `${fmtNum(info.host.cpu_temp_c, 0)} °C` : "—"}</dd>
              </div>
              <div>
                <dt>Yük (1 dk)</dt>
                <dd>{info.host.load1 ?? "—"}</dd>
              </div>
              <div>
                <dt>Bellek</dt>
                <dd>
                  {info.host.mem_total_bytes != null && info.host.mem_free_bytes != null
                    ? `${fmtBytes(info.host.mem_total_bytes - info.host.mem_free_bytes)} / ${fmtBytes(info.host.mem_total_bytes)}`
                    : "—"}
                </dd>
              </div>
            </dl>
          </Card>
          <Card
            title="Depolama"
            aside={
              admin && (
                <a className="btn sm" href={api.backupUrl}>
                  Veritabanı yedeğini indir
                </a>
              )
            }
          >
            <div className="meter" role="img" aria-label={`Disk: ${fmtBytes(used)} dolu, ${fmtBytes(st.disk_free_bytes)} boş`}>
              <i style={{ width: `${(used / st.disk_total_bytes) * 100}%` }} className={st.disk_free_bytes < 2e9 ? "is-bad" : undefined} />
            </div>
            <dl className="kv">
              <div>
                <dt>Boş alan</dt>
                <dd className={st.disk_free_bytes < 2e9 ? "bad" : undefined}>
                  {fmtBytes(st.disk_free_bytes)} / {fmtBytes(st.disk_total_bytes)}
                </dd>
              </div>
              <div>
                <dt>Kanıt görüntüleri</dt>
                <dd>
                  {fmtBytes(st.captures_bytes)} · {st.captures_files} dosya
                </dd>
              </div>
              <div>
                <dt>Veritabanı</dt>
                <dd>{fmtBytes(st.db_bytes)}</dd>
              </div>
              <div>
                <dt>Veri klasörü</dt>
                <dd>
                  <code>{st.data_dir}</code>
                </dd>
              </div>
            </dl>
          </Card>
        </div>
      )}

      {admin && (
        <Card
          title="Günlük"
          className="log-card"
          aside={
            <Select aria-label="En düşük düzey" value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="info">Bilgi ve üstü</option>
              <option value="warning">Uyarı ve üstü</option>
              <option value="error">Yalnız hatalar</option>
            </Select>
          }
        >
          {logs && logs.length === 0 ? (
            <p className="muted">Bu düzeyde günlük satırı yok.</p>
          ) : (
            <ol className="log">
              {logs
                ?.slice()
                .reverse()
                .map((l) => (
                  <li key={l.id} className={`log-${l.level}`}>
                    <time>{fmtTime(l.ts)}</time>
                    <span className="log-src">{l.logger.replace("depogoz.", "")}</span>
                    <span className="log-text">{l.text}</span>
                  </li>
                ))}
            </ol>
          )}
        </Card>
      )}
    </div>
  );
}
