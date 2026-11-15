import { useRef, useState } from "react";
import { api } from "../api";
import { STOCK_STATE, fmtAgo } from "../format";
import { attempt, useStore } from "../store";
import type { StockState } from "../types";
import { Button, Empty, LocTag, Modal, PageHead, Switch, TextInput, useLoad } from "../ui";

const PAGE_SIZE = 100;

/** Envanter: WMS'ten gelen beklenen stok ve her kolinin son taramadaki durumu. */
export function StockPage() {
  const warehouseId = useStore((s) => s.warehouseId);
  const can = useStore((s) => s.can);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  const summary = useStore((s) => s.summary);
  const [query, setQuery] = useState("");
  const [applied, setApplied] = useState("");
  const [state, setState] = useState<StockState | null>(null);
  const [page, setPage] = useState(0);
  const [importing, setImporting] = useState(false);

  const { data, error, reload } = useLoad(
    () =>
      warehouseId == null
        ? Promise.resolve(null)
        : api.stock(warehouseId, { q: applied, state: state ?? undefined, limit: PAGE_SIZE, offset: page * PAGE_SIZE }),
    [warehouseId, applied, state, page, summary?.scanned, summary?.last_scan?.id],
  );
  const counts = data?.counts ?? {};
  const all = Object.values(counts).reduce((a, b) => a + (b ?? 0), 0);

  return (
    <main className="page page-wide">
      <PageHead
        title="Envanter"
        lead="Stok kaydına göre hangi koli hangi gözde olmalı ve robot son taramada onu buldu mu?"
        actions={
          warehouseId != null && (
            <>
              <a className="btn" href={api.labelSheetUrl(warehouseId)} target="_blank" rel="noreferrer">
                Adres etiketleri (PDF)
              </a>
              <a className="btn" href={api.stockExportUrl(warehouseId)} download>
                CSV indir
              </a>
              {can("admin") && (
                <Button variant="primary" icon="upload" onClick={() => setImporting(true)}>
                  Stok içe aktar
                </Button>
              )}
            </>
          )
        }
      />

      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(0);
          setApplied(query.trim());
        }}
      >
        <div className="search">
          <TextInput
            type="search"
            placeholder="Koli kodu, göz ya da ürün ara"
            aria-label="Stokta ara"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              if (e.target.value === "") {
                setPage(0);
                setApplied("");
              }
            }}
          />
          <Button type="submit" icon="search">
            Ara
          </Button>
        </div>
        <div className="filter-row" role="group" aria-label="Durum süzgeci">
          <button type="button" className="chip-btn" aria-pressed={state === null} onClick={() => (setState(null), setPage(0))}>
            Tümü {all}
          </button>
          {(Object.keys(STOCK_STATE) as StockState[]).map((k) => (
            <button
              key={k}
              type="button"
              className="chip-btn"
              aria-pressed={state === k}
              onClick={() => (setState(state === k ? null : k), setPage(0))}
            >
              <i style={{ background: STOCK_STATE[k].color }} />
              {STOCK_STATE[k].label} {counts[k] ?? 0}
            </button>
          ))}
        </div>
      </form>

      {error && <p className="error">Stok alınamadı: {error}</p>}
      {data && data.total === 0 && (
        <Empty title={applied || state ? "Aramaya uyan kayıt yok." : "Bu depo için stok kaydı yok."}>
          {!applied && !state && (
            <>
              WMS'ten aldığınız CSV dosyasını içe aktarın. Sütunlar: <code>location_code;code;quantity;description</code>
            </>
          )}
        </Empty>
      )}
      {data && data.total > 0 && (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Koli kodu</th>
                  <th scope="col">Ürün</th>
                  <th scope="col">Adet</th>
                  <th scope="col">Göz</th>
                  <th scope="col">Son durum</th>
                  <th scope="col">Görülme</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((it) => (
                  <tr key={it.id}>
                    <td>
                      <code>{it.code}</code>
                    </td>
                    <td className="wrap">{it.description ?? <span className="muted">—</span>}</td>
                    <td>{it.quantity}</td>
                    <td>
                      <LocTag
                        code={it.location_code}
                        onClick={() => {
                          focus(it.location_id);
                          go("ikiz");
                        }}
                      />
                    </td>
                    <td>
                      <span className="chip" style={{ ["--c" as string]: STOCK_STATE[it.state].color }}>
                        {STOCK_STATE[it.state].label}
                      </span>
                    </td>
                    <td className="muted">{it.seen_at ? fmtAgo(it.seen_at) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <span className="muted">
              {page * PAGE_SIZE + 1}–{Math.min(data.total, (page + 1) * PAGE_SIZE)} / {data.total} kayıt · {data.locations} raf gözü
            </span>
            <Button size="sm" disabled={page === 0} onClick={() => setPage(page - 1)}>
              Önceki
            </Button>
            <Button size="sm" disabled={(page + 1) * PAGE_SIZE >= data.total} onClick={() => setPage(page + 1)}>
              Sonraki
            </Button>
          </div>
        </>
      )}

      {importing && warehouseId != null && (
        <ImportDialog
          warehouseId={warehouseId}
          onClose={() => setImporting(false)}
          onDone={() => {
            setImporting(false);
            reload();
          }}
        />
      )}
    </main>
  );
}

function ImportDialog({ warehouseId, onClose, onDone }: { warehouseId: number; onClose: () => void; onDone: () => void }) {
  const toast = useStore((s) => s.toast);
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [replace, setReplace] = useState(true);
  const [busy, setBusy] = useState(false);
  const [unknown, setUnknown] = useState<string[] | null>(null);

  const submit = async () => {
    if (!file) return;
    setBusy(true);
    const res = await attempt(() => api.importStock(warehouseId, file, replace));
    setBusy(false);
    if (!res) return;
    toast("ok", `${res.added} stok kaydı içe aktarıldı`);
    if (res.unknown_locations.length) setUnknown(res.unknown_locations);
    else onDone();
  };

  return (
    <Modal
      title="Stok içe aktar"
      onClose={unknown ? onDone : onClose}
      footer={
        unknown ? (
          <Button variant="primary" onClick={onDone}>
            Tamam
          </Button>
        ) : (
          <>
            <Button variant="ghost" onClick={onClose}>
              Vazgeç
            </Button>
            <Button variant="primary" icon="upload" busy={busy} disabled={!file} onClick={submit}>
              İçe aktar
            </Button>
          </>
        )
      }
    >
      {unknown ? (
        <>
          <p>
            Dosyadaki <b>{unknown.length}</b> göz bu depoda tanımlı değil; bu satırlar atlandı:
          </p>
          <p className="code-list">
            {unknown.slice(0, 60).map((c) => (
              <code key={c}>{c}</code>
            ))}
            {unknown.length > 60 && <span className="muted"> ve {unknown.length - 60} tane daha</span>}
          </p>
          <p className="muted">Rafları Ayarlar → Depo düzeni bölümünden ekleyip dosyayı yeniden aktarabilirsiniz.</p>
        </>
      ) : (
        <div className="form">
          <p className="muted">
            WMS'ten dışa aktarılan CSV. Başlık satırı zorunlu: <code>location_code</code>, <code>code</code>; isteğe
            bağlı <code>quantity</code>, <code>description</code>. Ayraç <code>;</code> ya da <code>,</code> olabilir.
          </p>
          <input
            ref={input}
            type="file"
            accept=".csv,text/csv"
            className="file-input"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <Switch
            checked={replace}
            onChange={setReplace}
            label="Mevcut stok kaydının yerine geçsin"
            hint="Açıkken bu deponun bütün beklenen stoku silinir ve dosyadakiyle değiştirilir. Kapalıyken dosyadakiler eklenir."
          />
        </div>
      )}
    </Modal>
  );
}
