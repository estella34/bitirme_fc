import { useEffect } from "react";
import { createPortal } from "react-dom";
import { api } from "../api";
import { MISSION_KIND, MISSION_STATUS, SCAN_MODE, SCAN_STATUS, fmtDuration, fmtFull, fmtNum, fmtPercent } from "../format";
import type { ScanReportData } from "../types";
import { Button, useLoad } from "../ui";

/** Tek sayfalık tarama raporu: eksik, yanlış yerdeki ve kayıt dışı koliler, okunamayan gözler.
 * Tarayıcının yazdırma penceresinden "PDF olarak kaydet" ile PDF olur (sayfanın geri kalanı
 * yazdırılmaz). */
export function ScanReport({ scanId, onClose }: { scanId: string; onClose: () => void }) {
  const { data: r, error } = useLoad<ScanReportData>(() => api.scanReport(scanId), [scanId]);

  useEffect(() => {
    const title = document.title;
    document.title = `Tarama raporu ${scanId}`; // PDF dosyasının önerilen adı
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => {
      document.title = title;
      window.removeEventListener("keydown", esc);
    };
  }, [scanId, onClose]);

  return createPortal(
    <div className="print-report-layer" role="dialog" aria-label="Tarama raporu">
      <div className="print-report-bar no-print">
        <span>Yazdırma penceresinde hedef olarak “PDF olarak kaydet”i seçin.</span>
        <Button variant="primary" icon="download" disabled={!r} onClick={() => window.print()}>
          Yazdır / PDF
        </Button>
        <Button variant="ghost" onClick={onClose}>
          Kapat
        </Button>
      </div>
      {error && <p className="error no-print">Rapor alınamadı: {error}</p>}
      {!r && !error && <p className="muted no-print">Yükleniyor…</p>}
      {r && <ReportBody r={r} />}
    </div>,
    document.body,
  );
}

function ReportBody({ r }: { r: ScanReportData }) {
  const s = r.scan;
  const m = r.mission;
  const diffs = r.count_diffs ?? [];
  const problems =
    r.missing.length + r.misplaced.length + r.unregistered.length + r.unreadable.length + diffs.length;
  return (
    <article className="print-report">
      <header>
        <div>
          <small>DepoGöz · Tarama raporu</small>
          <h1>{r.warehouse ?? "Depo"}</h1>
          <p>
            {s.id} · {SCAN_MODE[s.mode]} taraması · {SCAN_STATUS[s.status]}
          </p>
        </div>
        <dl>
          <div>
            <dt>Başladı</dt>
            <dd>{fmtFull(s.started_at)}</dd>
          </div>
          <div>
            <dt>Süre</dt>
            <dd>{fmtDuration(s.started_at, s.finished_at)}</dd>
          </div>
          {m && (
            <div>
              <dt>Görev</dt>
              <dd>
                {MISSION_KIND[m.kind].label} · {MISSION_STATUS[m.status]} · {m.created_by}
              </dd>
            </div>
          )}
        </dl>
      </header>

      <section className="rr-tiles">
        <Tile label="Taranan göz" value={r.locations} />
        <Tile label="Okunan koli" value={r.boxes_read} sub={r.boxes_expected ? `beklenen ${r.boxes_expected}` : undefined} />
        <Tile label="Eksik" value={r.missing.length} bad={r.missing.length > 0} />
        <Tile label="Yanlış yerde" value={r.misplaced.length} bad={r.misplaced.length > 0} />
        <Tile label="Kayıt dışı" value={r.unregistered.length} bad={r.unregistered.length > 0} />
        <Tile label="Okunamayan göz" value={r.unreadable.length} warn={r.unreadable.length > 0} />
      </section>

      {m && (m.message || m.distance_m != null) && (
        <p className="rr-note">
          {m.message}
          {m.distance_m != null && <> · yol {fmtNum(m.distance_m)} m</>}
          {m.read_rate != null && <> · okuma oranı {fmtPercent(m.read_rate)}</>}
          {m.home_ok === false && <b> · Robot başlangıca dönemedi.</b>}
        </p>
      )}

      {problems === 0 ? (
        <p className="rr-ok">Taranan gözlerde eksik, fazla ya da yanlış yerde koli bulunmadı.</p>
      ) : (
        <>
          {r.missing.length > 0 && (
            <ReportTable title="Eksik koliler" head={["Koli", "Olması gereken göz", "Not"]}>
              {r.missing.map((x) => (
                <tr key={`${x.code}-${x.location}`}>
                  <td className="mono">{x.code}</td>
                  <td className="mono">{x.location}</td>
                  <td>{x.found_at ? `${x.found_at} gözünde bulundu` : "Hiçbir taranan gözde görülmedi"}</td>
                </tr>
              ))}
            </ReportTable>
          )}
          {diffs.length > 0 && (
            <ReportTable title="Adet farkları" head={["Ürün (KL)", "Göz", "Sayılan", "Stokta", "Fark"]}>
              {diffs.map((x) => (
                <tr key={`${x.code}-${x.location}`}>
                  <td className="mono">{x.code}</td>
                  <td className="mono">{x.location}</td>
                  <td>{x.seen}</td>
                  <td>{x.expected}</td>
                  <td>{x.seen > x.expected ? `+${x.seen - x.expected}` : x.seen - x.expected}</td>
                </tr>
              ))}
            </ReportTable>
          )}
          {r.misplaced.length > 0 && (
            <ReportTable title="Yanlış yerdeki koliler" head={["Koli", "Bulunduğu göz", "Olması gereken göz"]}>
              {r.misplaced.map((x) => (
                <tr key={`${x.code}-${x.location}`}>
                  <td className="mono">{x.code}</td>
                  <td className="mono">{x.location}</td>
                  <td className="mono">{x.should_be.join(", ")}</td>
                </tr>
              ))}
            </ReportTable>
          )}
          {r.unregistered.length > 0 && (
            <ReportTable title="Kayıt dışı koliler (stokta yok)" head={["Koli", "Bulunduğu göz"]}>
              {r.unregistered.map((x) => (
                <tr key={`${x.code}-${x.location}`}>
                  <td className="mono">{x.code}</td>
                  <td className="mono">{x.location}</td>
                </tr>
              ))}
            </ReportTable>
          )}
          {r.unreadable.length > 0 && (
            <ReportTable title="Okunamayan gözler" head={["Göz", "Görünen koli", "Açıklama"]}>
              {r.unreadable.map((x) => (
                <tr key={x.location}>
                  <td className="mono">{x.location}</td>
                  <td>{x.box_count ?? "—"}</td>
                  <td>{x.reason}</td>
                </tr>
              ))}
            </ReportTable>
          )}
        </>
      )}

      {(r.products ?? []).length > 0 && (
        <ReportTable title="Ürün sayımı (taranan gözler)" head={["Ürün (KL)", "Sayılan koli", "Stokta", "Fark"]}>
          {r.products!.map((x) => (
            <tr key={x.code} className={x.seen !== x.expected ? "bad" : undefined}>
              <td className="mono">{x.code}</td>
              <td>{x.seen}</td>
              <td>{x.expected}</td>
              <td>{x.seen === x.expected ? "—" : x.seen > x.expected ? `+${x.seen - x.expected}` : x.seen - x.expected}</td>
            </tr>
          ))}
        </ReportTable>
      )}

      {r.ignored.length > 0 && (
        <ReportTable title="Yok sayılan kodlar (koli kodu değil, sayılmadı)" head={["Kod", "Görüldüğü göz"]}>
          {r.ignored.map((x) => (
            <tr key={`${x.code}-${x.location}`}>
              <td className="mono">{x.code}</td>
              <td className="mono">{x.location}</td>
            </tr>
          ))}
        </ReportTable>
      )}

      <footer>
        Oluşturuldu: {fmtFull(new Date().toISOString())}
        {r.pending_review > 0 && <> · {r.pending_review} göz incelemede, henüz onaylanmadı</>}
        {" · "}Sonuçlar yalnız bu taramada okunan gözleri kapsar.
      </footer>
    </article>
  );
}

function Tile({ label, value, sub, bad, warn }: { label: string; value: number; sub?: string; bad?: boolean; warn?: boolean }) {
  return (
    <div className={bad ? "bad" : warn ? "warn" : undefined}>
      <b>{value}</b>
      <span>{label}</span>
      {sub && <small>{sub}</small>}
    </div>
  );
}

function ReportTable({ title, head, children }: { title: string; head: string[]; children: React.ReactNode }) {
  return (
    <section>
      <h2>{title}</h2>
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </section>
  );
}
