import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { STATUS, fmtNum } from "../format";
import { attempt, useStore } from "../store";
import type { CameraInfo, CameraRead, DiscoveredCamera } from "../types";
import { Badge, Button, Card, Empty, Field, LocTag, PageHead, Switch, TextInput, useInterval } from "../ui";

const KIND: Record<CameraInfo["kind"], string> = { pi: "Raspberry Pi", jetson_csi: "Jetson CSI", sim: "Sanal" };

/** Raf kameraları: canlı görüntü, odak ve çek-ve-oku. */
export function CameraPage() {
  const warehouseId = useStore((s) => s.warehouseId);
  const can = useStore((s) => s.can);
  const go = useStore((s) => s.go);
  const [cams, setCams] = useState<CameraInfo[] | null>(null);
  const [found, setFound] = useState<DiscoveredCamera[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [read, setRead] = useState<CameraRead | null>(null);
  const [toTwin, setToTwin] = useState(true);
  const [location, setLocation] = useState("");
  const [streamKey, setStreamKey] = useState(0);
  const [tick, setTick] = useState(0);
  const [focus, setFocus] = useState<number | null>(null);
  const operator = can("operator");

  const refresh = useCallback(async () => {
    try {
      const d = await api.cameras();
      setCams(d.cameras);
      setFound(d.discovered);
      setSelected((cur) => (cur && d.cameras.some((c) => c.id === cur) ? cur : (d.cameras[0]?.id ?? null)));
    } catch {
      setCams([]);
    }
  }, []);

  useEffect(() => void refresh(), [refresh]);
  useInterval(() => {
    setTick((t) => t + 1);
    refresh();
  }, 2500);

  const cam = cams?.find((c) => c.id === selected) ?? null;
  useEffect(() => {
    if (!busy) setFocus(cam?.focus.position ?? null);
  }, [cam?.id, cam?.focus.position, busy]);

  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    await attempt(fn);
    setBusy(null);
    refresh();
  };

  const doRead = (ids?: string[]) =>
    run("read", async () => {
      setRead(
        await api.cameraRead({
          warehouse_id: toTwin && warehouseId != null ? warehouseId : undefined,
          location_code: toTwin && location.trim() ? location.trim() : undefined,
          cameras: ids,
        }),
      );
    });

  if (cams && cams.length === 0) {
    return (
      <main className="page">
        <PageHead title="Kameralar" />
        <Empty title="Etkin kamera yok.">
          Kameralar Ayarlar → Kameralar bölümünde tanımlanır.
          {can("admin") && (
            <p>
              <Button variant="primary" onClick={() => go("ayarlar", "kameralar")}>
                Kamera ayarlarını aç
              </Button>
            </p>
          )}
        </Empty>
        <Discovered found={found} />
      </main>
    );
  }

  const entry = read?.cameras.find((c) => c.camera === selected);
  const unconfigured = found.filter((f) => !f.configured);

  return (
    <main className="page page-wide">
      <PageHead
        title="Kameralar"
        lead="Her kamera kendi Raspberry Pi'sinden ağ üzerinden gelir. Okunan kodlar görüntüde işaretlenir; aynı karedeki raf adres etiketi ya da stok listesi, kolinin hangi göze ait olduğunu belirler."
      />
      <div className="cam-layout">
        <div>
          <div className="cam-thumbs" role="tablist" aria-label="Kamera seçimi">
            {cams?.map((c) => (
              <button
                key={c.id}
                type="button"
                role="tab"
                aria-selected={c.id === selected}
                className={`cam-thumb${c.online ? "" : " is-off"}`}
                onClick={() => (setSelected(c.id), setStreamKey((k) => k + 1))}
              >
                {c.online && c.id !== selected ? (
                  <img src={api.cameraSnapshotUrl(c.id, tick)} alt="" />
                ) : (
                  <span className="cam-thumb-ph">{c.online ? "Canlı" : "Bağlı değil"}</span>
                )}
                <b>{c.name}</b>
                <small>
                  {Math.round(c.height_mm / 10)} cm{c.looking_at ? ` · ${c.looking_at}` : ""}
                </small>
              </button>
            ))}
          </div>

          <figure className="cam-stage">
            {cam?.online ? (
              <img
                key={`${cam.id}-${streamKey}`}
                src={api.cameraStreamUrl(cam.id, 8, streamKey)}
                alt={`${cam.name} canlı görüntüsü`}
                onError={() => window.setTimeout(() => setStreamKey((k) => k + 1), 2000)}
              />
            ) : (
              <p className="viewport-msg">
                {cam?.error ?? "Kamera bağlı değil."}
                <small>Pi açık mı, ağ kablosu takılı mı? Cihazlar sayfasına bakın.</small>
              </p>
            )}
            {entry?.ok && entry.width && entry.height && (
              <svg viewBox={`0 0 ${entry.width} ${entry.height}`} preserveAspectRatio="none" aria-hidden="true">
                {entry.codes.map((c) => (
                  <g key={`${c.text}-${c.polygon[0].join()}`} className={c.kind === "label" ? "is-label" : undefined}>
                    <polygon points={c.polygon.map((p) => p.join(",")).join(" ")} className="cam-code" strokeWidth={entry.width! / 300} />
                    <text x={c.polygon[0][0]} y={c.polygon[0][1] - entry.width! / 120} className="cam-code-text" fontSize={entry.width! / 46}>
                      {c.text}
                    </text>
                  </g>
                ))}
              </svg>
            )}
          </figure>
          {cam && (
            <p className="meta">
              {KIND[cam.kind]}
              {cam.model && <> · {cam.model}</>}
              {cam.width && (
                <>
                  {" "}
                  · {cam.width}×{cam.height}
                </>
              )}
              {cam.fps != null && <> · {fmtNum(cam.fps, 1)} kare/s</>}
              {cam.address && <> · {cam.address}</>}
              {cam.temp_c != null && <> · {fmtNum(cam.temp_c, 0)} °C</>}
              {cam.warning && <span className="warn"> · {cam.warning}</span>}
            </p>
          )}
        </div>

        <aside className="cam-panel">
          <Card title="Odak">
            {!cam?.focus.supported ? (
              <p className="muted">Bu kamerada odak denetimi yok.</p>
            ) : (
              <>
                <Button
                  variant="primary"
                  icon="target"
                  disabled={!operator || !cam.online || !!busy}
                  busy={busy === "af"}
                  onClick={() =>
                    run("af", async () => {
                      const r = await api.cameraAutofocus(cam.id);
                      setFocus(r.status.focus.position ?? null);
                    })
                  }
                >
                  Otomatik odakla
                </Button>
                <label className="range">
                  <span>
                    Elle odak <b>{focus != null ? fmtNum(focus, cam.focus.step && cam.focus.step < 1 ? 2 : 0) : "—"}</b>
                    <small>{cam.focus.unit === "diyoptri" ? "diyoptri: 1 ≈ 1 m, 2 ≈ 0,5 m" : "sol: yakın · sağ: uzak"}</small>
                  </span>
                  <input
                    type="range"
                    min={cam.focus.min ?? 0}
                    max={cam.focus.max ?? 10}
                    step={cam.focus.step ?? 0.1}
                    value={focus ?? cam.focus.min ?? 0}
                    disabled={!operator || !cam.online || !!busy}
                    onChange={(e) => setFocus(Number(e.target.value))}
                    onPointerUp={() => focus != null && run("focus", async () => void (await api.cameraFocus(cam.id, focus)))}
                    onKeyUp={() => focus != null && run("focus", async () => void (await api.cameraFocus(cam.id, focus)))}
                  />
                </label>
              </>
            )}
          </Card>

          <Card title="Çek ve oku">
            <Switch checked={toTwin} onChange={setToTwin} label="Okunanları depoya işle" hint="Kapalıyken yalnız okunur; hiçbir şey kaydedilmez." />
            {toTwin && (
              <Field label="Göz (isteğe bağlı)" hint="Boş bırakın: göz, adres etiketinden ya da stok listesinden bulunur.">
                {(id) => <TextInput id={id} value={location} placeholder="ör. A01-2-3" onChange={(e) => setLocation(e.target.value)} />}
              </Field>
            )}
            <div className="actions">
              <Button variant="primary" icon="camera" disabled={!operator || !!busy} busy={busy === "read"} onClick={() => doRead()}>
                Bütün kameralar
              </Button>
              <Button disabled={!operator || !cam?.online || !!busy} onClick={() => cam && doRead([cam.id])}>
                Yalnız {cam?.name ?? "bu kamera"}
              </Button>
            </div>
            {!operator && <p className="muted">Okuma yapmak için operatör yetkisi gerekir.</p>}
            {read && (
              <div className="cam-results">
                <p className="headline">
                  {read.total_codes === 0 ? "Koli kodu bulunamadı." : (
                    <>
                      <b className="ok">{read.total_codes}</b> koli kodu okundu
                    </>
                  )}
                </p>
                {read.cameras.map((v) => (
                  <div key={v.camera} className="cam-result">
                    <h3>
                      {v.name}
                      {v.ok && <span className="muted"> · keskinlik {v.sharpness}</span>}
                    </h3>
                    {!v.ok ? (
                      <p className="error">{v.error}</p>
                    ) : v.codes.length === 0 ? (
                      <p className="muted">Kod yok</p>
                    ) : (
                      <ul className="codes">
                        {v.codes.map((c) => (
                          <li key={c.text} className={c.kind === "label" ? "code-label" : "code-ok"}>
                            <span className="mark" aria-hidden="true">
                              {c.kind === "label" ? "◆" : "✓"}
                            </span>
                            <code>{c.text}</code>
                            <span className="desc">{c.kind === "label" ? "adres etiketi" : (c.location_code ?? "göz belirlenemedi")}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                    {v.locations.map((l) =>
                      l.location ? (
                        <p key={l.capture_id} className="cam-loc">
                          <LocTag code={l.location.code} />
                          <span style={{ color: STATUS[l.location.status ?? "pending"].color }}>
                            {STATUS[l.location.status ?? "pending"].label}
                          </span>
                        </p>
                      ) : (
                        <p key={l.capture_id} className="muted">
                          Göz belirlenemedi: konumsuz okuma olarak saklandı.
                        </p>
                      ),
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
          {unconfigured.length > 0 && <Discovered found={unconfigured} />}
        </aside>
      </div>
    </main>
  );
}

function Discovered({ found }: { found: DiscoveredCamera[] }) {
  if (found.length === 0) return null;
  return (
    <Card title="Ağda bulunan kamera düğümleri">
      <ul className="rows">
        {found.map((f) => (
          <li key={f.id}>
            <div>
              <b>{f.id}</b>
              <small className="muted">
                {f.ip}:{f.port} · {f.model || "kamera"} · sürüm {f.version}
              </small>
            </div>
            <Badge tone={f.configured ? "ok" : "warn"}>{f.configured ? "Tanımlı" : "Ayarlarda yok"}</Badge>
          </li>
        ))}
      </ul>
    </Card>
  );
}
