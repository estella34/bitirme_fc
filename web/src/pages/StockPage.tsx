import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { STATUS, STOCK_STATE, fmtAgo } from "../format";
import { attempt, useStore } from "../store";
import type { DataFormat, LocationState, Status, StockState } from "../types";
import { Button, Empty, LocTag, Modal, PageHead, Select, Switch, Tabs, TextInput, useLoad } from "../ui";

const PAGE_SIZE = 100;

type Gorunum = "gozler" | "koliler";
/** Göz süzgeci: tek durum, "sorunlu" (çelişki + okunamadı) ya da hepsi. */
type GozSuzgec = Status | "pending" | "sorunlu" | null;

const GOZ_SUZGEC: { id: Exclude<GozSuzgec, null>; ad: string }[] = [
  { id: "sorunlu", ad: "Sorunlu" },
  { id: "conflict", ad: STATUS.conflict.label },
  { id: "unreadable", ad: STATUS.unreadable.label },
  { id: "verified", ad: STATUS.verified.label },
  { id: "empty", ad: STATUS.empty.label },
  { id: "observed", ad: STATUS.observed.label },
  { id: "pending", ad: STATUS.pending.label },
];

function gozUyar(l: LocationState, s: GozSuzgec) {
  if (s === null) return true;
  if (s === "sorunlu") return l.status === "conflict" || l.status === "unreadable";
  return (l.status ?? "pending") === s;
}

/**
 * Envanter (WMS mantığı): iki görünüm.
 *   Gözler   her raf gözü: beklenen / okunan koli, fark, son durum, inceleme. Süzgeçler: raf,
 *            durum, inceleme bekleyen; göz ya da koli koduyla arama. İnceleme satırdan yapılır.
 *   Koliler  stok kaydındaki her koli ve son taramada bulunup bulunmadığı.
 * Genel bakıştaki durum kutularından gelince (#envanter/<durum>) göz görünümü o duruma süzülür.
 */
export function StockPage() {
  const warehouseId = useStore((s) => s.warehouseId);
  const can = useStore((s) => s.can);
  const arg = useStore((s) => s.route.arg);
  const [gorunum, setGorunum] = useState<Gorunum>("gozler");
  const [importing, setImporting] = useState(false);
  const [bicimler, setBicimler] = useState(false);
  const [disa, setDisa] = useState(false);
  const [yenile, setYenile] = useState(0);

  return (
    <main className="page page-wide">
      <PageHead
        title="Envanter"
        lead="Hangi gözde ne olmalı, robot son taramada ne buldu? Sorunlu gözler bir tıkla süzülür; inceleme satırdan yapılır."
        actions={
          warehouseId != null && (
            <>
              <div className="menu-wrap">
                <Button icon="download" onClick={() => setDisa(!disa)} aria-expanded={disa}>
                  Dışa aktar
                </Button>
                {disa && <DisaMenusu warehouseId={warehouseId} onClose={() => setDisa(false)} onBicimler={() => (setDisa(false), setBicimler(true))} />}
              </div>
              <a className="btn" href={api.labelSheetUrl(warehouseId)} target="_blank" rel="noreferrer">
                Adres etiketleri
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

      <Tabs
        label="Görünüm"
        value={gorunum}
        onChange={setGorunum}
        items={[
          { id: "gozler", label: "Gözler" },
          { id: "koliler", label: "Koliler" },
        ]}
      />

      {gorunum === "gozler" ? <GozGorunumu baslangic={arg} /> : <KoliGorunumu yenile={yenile} />}

      {importing && warehouseId != null && (
        <ImportDialog
          warehouseId={warehouseId}
          onClose={() => setImporting(false)}
          onBicimler={() => setBicimler(true)}
          onDone={() => {
            setImporting(false);
            setYenile((n) => n + 1);
          }}
        />
      )}
      {bicimler && <BicimlerDialog onClose={() => setBicimler(false)} />}
    </main>
  );
}

/* ---------- gözler ---------- */

function GozGorunumu({ baslangic }: { baslangic: string | null }) {
  const locations = useStore((s) => s.locations);
  const twin = useStore((s) => s.twin);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  const operator = useStore((s) => s.can("operator"));
  const applyLocation = useStore((s) => s.applyLocation);
  const ilk = GOZ_SUZGEC.some((g) => g.id === baslangic) ? (baslangic as GozSuzgec) : null;
  const [suzgec, setSuzgec] = useState<GozSuzgec>(ilk);
  const [raf, setRaf] = useState<number | "">("");
  const [inceleme, setInceleme] = useState(false);
  const [ara, setAra] = useState("");
  const [sayfa, setSayfa] = useState(0);
  const [mesgul, setMesgul] = useState<number | null>(null);
  useEffect(() => setSuzgec(ilk), [baslangic]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => setSayfa(0), [suzgec, raf, inceleme, ara]);

  const rafAd = useMemo(() => new Map((twin?.racks ?? []).map((r) => [r.id, r.code])), [twin]);
  const tum = useMemo(() => Object.values(locations).sort((a, b) => a.code.localeCompare(b.code, "tr")), [locations]);
  const temel = useMemo(() => {
    const q = ara.trim().toLocaleLowerCase("tr");
    return tum.filter(
      (l) =>
        (raf === "" || l.rack_id === raf) &&
        (!inceleme || l.review_status === "pending") &&
        (!q ||
          l.code.toLocaleLowerCase("tr").includes(q) ||
          l.expected.some((c) => c.toLocaleLowerCase("tr").includes(q)) ||
          l.codes.some((c) => c.toLocaleLowerCase("tr").includes(q))),
    );
  }, [tum, raf, inceleme, ara]);
  const liste = temel.filter((l) => gozUyar(l, suzgec));
  const sayi = (s: GozSuzgec) => temel.filter((l) => gozUyar(l, s)).length;
  const incelemeSayi = tum.filter((l) => l.review_status === "pending").length;

  const karar = async (l: LocationState, action: "approve" | "correct") => {
    if (!l.observation_id) return;
    setMesgul(l.id);
    const st = await attempt(() => api.reviewAction(l.observation_id!, action), action === "approve" ? "Sonuç onaylandı" : "Düzeltildi olarak işaretlendi");
    setMesgul(null);
    if (st) applyLocation(st);
  };
  const goster = (id: number) => {
    focus(id);
    go("ikiz");
  };

  return (
    <>
      <div className="toolbar inv-toolbar">
        <div className="search">
          <TextInput type="search" placeholder="Göz ya da koli kodu ara" aria-label="Göz ya da koli kodu ara" value={ara} onChange={(e) => setAra(e.target.value)} />
        </div>
        <Select aria-label="Raf" value={raf} onChange={(e) => setRaf(e.target.value === "" ? "" : Number(e.target.value))}>
          <option value="">Bütün raflar</option>
          {(twin?.racks ?? []).map((r) => (
            <option key={r.id} value={r.id}>
              {r.code}
              {r.aisle ? ` · koridor ${r.aisle}` : ""}
            </option>
          ))}
        </Select>
        <Switch checked={inceleme} onChange={setInceleme} label={`Yalnız inceleme bekleyen (${incelemeSayi})`} />
        {incelemeSayi > 0 && (
          <button type="button" className="link" onClick={() => go("inceleme")}>
            Fotoğraflı inceleme kuyruğu →
          </button>
        )}
      </div>
      <div className="filter-row" role="group" aria-label="Durum süzgeci">
        <button type="button" className="chip-btn" aria-pressed={suzgec === null} onClick={() => setSuzgec(null)}>
          Tümü {temel.length}
        </button>
        {GOZ_SUZGEC.map((g) => (
          <button
            key={g.id}
            type="button"
            className={`chip-btn${g.id === "sorunlu" ? " is-sorunlu" : ""}`}
            aria-pressed={suzgec === g.id}
            onClick={() => setSuzgec(suzgec === g.id ? null : g.id)}
          >
            {g.id !== "sorunlu" && <i style={{ background: STATUS[g.id].color }} />}
            {g.ad} {sayi(g.id)}
          </button>
        ))}
      </div>

      {liste.length === 0 ? (
        <Empty title={tum.length === 0 ? "Bu depoda göz yok." : "Süzgece uyan göz yok."}>
          {tum.length === 0 ? "Rafları Ayarlar → Depo düzeni bölümünden ekleyin." : "Süzgeçleri gevşetin."}
        </Empty>
      ) : (
        <>
          <div className="table-wrap">
            <table className="table inv-table">
              <thead>
                <tr>
                  <th scope="col">Göz</th>
                  <th scope="col">Raf · kat · sıra</th>
                  <th scope="col" className="num">
                    Beklenen
                  </th>
                  <th scope="col" className="num">
                    Okunan
                  </th>
                  <th scope="col">Fark</th>
                  <th scope="col">Durum</th>
                  <th scope="col">Son tarama</th>
                  <th scope="col">
                    <span className="sr-only">İşlem</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {liste.slice(sayfa * PAGE_SIZE, (sayfa + 1) * PAGE_SIZE).map((l) => {
                  const st = l.status ?? "pending";
                  return (
                    <tr key={l.id} className={st === "conflict" || st === "unreadable" ? "is-sorun" : undefined}>
                      <td>
                        <LocTag code={l.code} onClick={() => goster(l.id)} />
                      </td>
                      <td className="muted">
                        {rafAd.get(l.rack_id) ?? "—"} · {l.level} · {l.position}
                      </td>
                      <td className="num">{l.expected.length}</td>
                      <td className="num">{l.status ? l.codes.length : "—"}</td>
                      <td className="wrap inv-fark">
                        {l.missing.length > 0 && <span className="bad">−{l.missing.length} eksik</span>}
                        {l.unexpected.length > 0 && <span className="warn">+{l.unexpected.length} fazla</span>}
                        {l.missing.length === 0 && l.unexpected.length === 0 && <span className="muted">—</span>}
                      </td>
                      <td>
                        <span className="chip" style={{ ["--c" as string]: STATUS[st].color }}>
                          {STATUS[st].label}
                        </span>
                        {l.review_status === "pending" && <span className="chip is-inceleme">inceleme</span>}
                        {(l.review_status === "approved" || l.review_status === "corrected") && (
                          <span className="muted inv-karar">{l.review_status === "approved" ? "onaylandı" : "düzeltildi"}</span>
                        )}
                      </td>
                      <td className="muted">{l.updated_at ? fmtAgo(l.updated_at) : "—"}</td>
                      <td className="inv-eylem">
                        {operator && l.review_status === "pending" ? (
                          <>
                            <Button size="sm" busy={mesgul === l.id} onClick={() => karar(l, "approve")} title="Robotun bulduğu sonuç doğru">
                              Onayla
                            </Button>
                            <Button size="sm" variant="primary" busy={mesgul === l.id} onClick={() => karar(l, "correct")} title="Sahada düzeltildi">
                              Düzeltildi
                            </Button>
                          </>
                        ) : (
                          <button type="button" className="link" onClick={() => goster(l.id)}>
                            Göster
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Sayfalama sayfa={sayfa} toplam={liste.length} setSayfa={setSayfa} ek={`${liste.length} göz`} />
        </>
      )}
    </>
  );
}

function Sayfalama({ sayfa, toplam, setSayfa, ek }: { sayfa: number; toplam: number; setSayfa: (n: number) => void; ek: string }) {
  if (toplam <= PAGE_SIZE) return <p className="muted pager">{ek}</p>;
  return (
    <div className="pager">
      <span className="muted">
        {sayfa * PAGE_SIZE + 1}–{Math.min(toplam, (sayfa + 1) * PAGE_SIZE)} / {ek}
      </span>
      <Button size="sm" disabled={sayfa === 0} onClick={() => setSayfa(sayfa - 1)}>
        Önceki
      </Button>
      <Button size="sm" disabled={(sayfa + 1) * PAGE_SIZE >= toplam} onClick={() => setSayfa(sayfa + 1)}>
        Sonraki
      </Button>
    </div>
  );
}

/* ---------- koliler ---------- */

function KoliGorunumu({ yenile }: { yenile: number }) {
  const warehouseId = useStore((s) => s.warehouseId);
  const focus = useStore((s) => s.focus);
  const go = useStore((s) => s.go);
  const summary = useStore((s) => s.summary);
  const [query, setQuery] = useState("");
  const [applied, setApplied] = useState("");
  const [state, setState] = useState<StockState | null>(null);
  const [page, setPage] = useState(0);

  const { data, error } = useLoad(
    () =>
      warehouseId == null
        ? Promise.resolve(null)
        : api.stock(warehouseId, { q: applied, state: state ?? undefined, limit: PAGE_SIZE, offset: page * PAGE_SIZE }),
    [warehouseId, applied, state, page, summary?.scanned, summary?.last_scan?.id, yenile],
  );
  const counts = data?.counts ?? {};
  const all = Object.values(counts).reduce((a, b) => a + (b ?? 0), 0);

  return (
    <>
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
      </form>
      <div className="filter-row" role="group" aria-label="Koli durumu süzgeci">
        <button type="button" className="chip-btn" aria-pressed={state === null} onClick={() => (setState(null), setPage(0))}>
          Tümü {all}
        </button>
        {(Object.keys(STOCK_STATE) as StockState[]).map((k) => (
          <button key={k} type="button" className="chip-btn" aria-pressed={state === k} onClick={() => (setState(state === k ? null : k), setPage(0))}>
            <i style={{ background: STOCK_STATE[k].color }} />
            {STOCK_STATE[k].label} {counts[k] ?? 0}
          </button>
        ))}
      </div>

      {error && <p className="error">Stok alınamadı: {error}</p>}
      {data && data.total === 0 && (
        <Empty title={applied || state ? "Aramaya uyan kayıt yok." : "Bu depo için stok kaydı yok."}>
          {!applied && !state && <>WMS'ten aldığınız stok listesini “Stok içe aktar” ile yükleyin.</>}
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
                  <th scope="col" className="num">
                    Adet
                  </th>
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
                    <td className="num">{it.quantity}</td>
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
              {page * PAGE_SIZE + 1}–{Math.min(data.total, (page + 1) * PAGE_SIZE)} / {data.total} koli · {data.locations} raf gözü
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
    </>
  );
}

/* ---------- dışa aktarım ve veri biçimleri ---------- */

function useBicimler() {
  return useLoad(() => api.formats(), []);
}

function DisaMenusu({ warehouseId, onClose, onBicimler }: { warehouseId: number; onClose: () => void; onBicimler: () => void }) {
  const { data } = useBicimler();
  const kok = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const dis = (e: MouseEvent) => !kok.current?.contains(e.target as Node) && onClose();
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("mousedown", dis);
    window.addEventListener("keydown", esc);
    return () => {
      window.removeEventListener("mousedown", dis);
      window.removeEventListener("keydown", esc);
    };
  }, [onClose]);
  return (
    <div className="menu" ref={kok} role="menu">
      {data?.formats
        .filter((f) => f.ad !== "tarama")
        .map((f) => (
          <a key={f.ad} role="menuitem" className="menu-item" href={api.formatExportUrl(f.ad, warehouseId)} download onClick={onClose}>
            <b>{f.baslik} (CSV)</b>
            <small>{f.amac}</small>
          </a>
        ))}
      <button type="button" role="menuitem" className="menu-item" onClick={onBicimler}>
        <b>Biçimler ve sütunlar…</b>
        <small>Hangi dosya ne için, hangi sütunlar; otomasyon için adresler</small>
      </button>
    </div>
  );
}

function BicimlerDialog({ onClose }: { onClose: () => void }) {
  const { data, error } = useBicimler();
  const warehouseId = useStore((s) => s.warehouseId);
  return (
    <Modal title="Veri biçimleri" onClose={onClose} wide>
      <p className="muted">
        Dosyalar UTF-8, başlık satırlı CSV'dir. Sütun adları ve durum kodları sabittir (otomasyon için); ayraç varsayılan{" "}
        <code>;</code> (Excel), adrese <code>&amp;ayrac=,</code> ya da <code>&amp;ayrac=tab</code> eklenebilir. Tüm tanım:{" "}
        <code>GET /api/formats</code>.
      </p>
      {error && <p className="error">{error}</p>}
      {data?.formats.map((f) => (
        <BicimKarti key={f.ad} f={f} warehouseId={warehouseId} />
      ))}
      {data && (
        <section className="bicim">
          <h3>Durum kodları</h3>
          <dl className="bicim-kodlar">
            {Object.entries(data.status_codes).map(([k, v]) => (
              <div key={k}>
                <dt>
                  <code>{k}</code>
                </dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </Modal>
  );
}

function BicimKarti({ f, warehouseId }: { f: DataFormat; warehouseId: number | null }) {
  const adres = f.ad === "tarama" || warehouseId == null ? f.adres : api.formatExportUrl(f.ad, warehouseId);
  return (
    <section className="bicim">
      <h3>
        {f.baslik} <small className="muted">· {f.yon}</small>
      </h3>
      <p>{f.amac}</p>
      <table className="table bicim-tablo">
        <thead>
          <tr>
            <th scope="col">Sütun</th>
            <th scope="col">Anlamı</th>
            <th scope="col">Örnek</th>
          </tr>
        </thead>
        <tbody>
          {f.sutunlar.map((s) => (
            <tr key={s.ad}>
              <td>
                <code>{s.ad}</code>
                {s.zorunlu && <span className="bad"> *</span>}
              </td>
              <td className="wrap">{s.aciklama}</td>
              <td>
                <code>{s.ornek}</code>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {f.notlar.length > 0 && (
        <ul className="bicim-not">
          {f.notlar.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      <p className="muted">
        Adres: <code>{adres}</code>
      </p>
    </section>
  );
}

function ImportDialog({ warehouseId, onClose, onDone, onBicimler }: { warehouseId: number; onClose: () => void; onDone: () => void; onBicimler: () => void }) {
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
            WMS'ten alınan beklenen stok listesi (CSV). Zorunlu sütunlar: <code>location_code</code>, <code>code</code>; isteğe bağlı{" "}
            <code>quantity</code>, <code>description</code>. WMS'lerin yaygın adları da tanınır (<code>bin</code>, <code>sku</code>,{" "}
            <code>barcode</code>, <code>qty</code>…).{" "}
            <button type="button" className="link" onClick={onBicimler}>
              Biçim ayrıntısı
            </button>
          </p>
          <input ref={input} type="file" accept=".csv,text/csv" className="file-input" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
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
