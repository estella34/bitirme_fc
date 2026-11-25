import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Evidence } from "../components/Evidence";
import { fmtNum, fmtTime } from "../format";
import { useStore } from "../store";
import type { CameraInfo, DecodeResult } from "../types";
import { Button, PageHead, Select, Switch, Tabs, useInterval } from "../ui";

type Kip = "robot" | "kamera" | "dosya";

/** Tarayıcı kameraya yalnız güvenli bağlantıda (HTTPS ya da localhost) izin verir. */
const kameraVar = () => typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia && window.isSecureContext;

/**
 * Okuma testi: robotla aynı çözücüyle QR ve barkod okuma.
 *   Robot kamerası  raftaki kodu robotun (Pi) kamerasıyla canlı okur; HTTPS gerekmez.
 *   Kamera  bu cihazın kamerasından canlı görüntü. "Canlı okuma" açıkken kareler sürekli çözülür,
 *           bulunan kodlar görüntüde işaretlenir ve listede birikir; "Fotoğraf çek ve oku" tek
 *           kareyi ayrıntılı çözer.
 *   Dosya   bir fotoğraf yükleyin ya da sürükleyip bırakın.
 * Görüntüler kaydedilmez.
 */
export function DecodePage() {
  const [kip, setKip] = useState<Kip>(kameraVar() ? "kamera" : "robot");
  const [sonuc, setSonuc] = useState<{ url: string; result: DecodeResult } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => () => void (sonuc && URL.revokeObjectURL(sonuc.url)), [sonuc]);

  const coz = async (blob: Blob) => {
    setError(null);
    setBusy(true);
    try {
      const result = await api.decode(blob, true);
      setSonuc({ url: URL.createObjectURL(blob), result });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="page">
      <PageHead
        title="Okuma testi"
        lead="Koli etiketlerini robotla aynı çözücüyle deneyin: robotun ya da bu cihazın kamerasıyla canlı okuyun ya da bir fotoğraf yükleyin. Görüntü kaydedilmez."
        actions={
          <a className="btn" href="/api/test-sheet" target="_blank" rel="noreferrer">
            Test sayfasını yazdır (PDF)
          </a>
        }
      />

      <Tabs
        label="Kaynak"
        value={kip}
        onChange={(k) => (setKip(k), setSonuc(null), setError(null))}
        items={[
          { id: "robot", label: "Robot kamerası" },
          { id: "kamera", label: "Bu cihazın kamerası" },
          { id: "dosya", label: "Dosya yükle" },
        ]}
      />

      {kip === "robot" && <RobotKamera onCek={coz} cekiliyor={busy} />}
      {kip === "kamera" && <Kamera onCek={coz} cekiliyor={busy} />}
      {kip === "dosya" && <DosyaSec onSec={coz} />}

      {busy && <p className="muted">Kodlar aranıyor…</p>}
      {error && <p className="error">Görüntü işlenemedi: {error}</p>}
      {sonuc && <Sonuc url={sonuc.url} result={sonuc.result} />}
    </main>
  );
}

/* ---------- dosya ---------- */

function DosyaSec({ onSec }: { onSec: (f: File) => void }) {
  const [drag, setDrag] = useState(false);
  return (
    <label
      className={`dropzone${drag ? " is-drag" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        const f = e.dataTransfer.files[0];
        if (f) onSec(f);
      }}
    >
      <input
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onSec(f);
          e.target.value = "";
        }}
      />
      <strong>Fotoğraf seçin ya da buraya bırakın</strong>
      <span>JPEG, PNG veya WebP</span>
    </label>
  );
}

/* ---------- robot kamerası (Pi): kareler sunucudan alınır, HTTPS gerekmez ---------- */

const ORAN_KARE = 20; // okuma oranı son bu kadar kareden

function RobotKamera({ onCek, cekiliyor }: { onCek: (b: Blob) => void; cekiliyor: boolean }) {
  const can = useStore((s) => s.can);
  const toast = useStore((s) => s.toast);
  const operator = can("operator");
  const [kameralar, setKameralar] = useState<CameraInfo[] | null>(null);
  const [secili, setSecili] = useState<string>("");
  const [canli, setCanli] = useState(true);
  const [kare, setKare] = useState<{ url: string; w: number; h: number; codes: DecodeResult["codes"]; ms: number; keskinlik: number; sure: number } | null>(null);
  const [bulunan, setBulunan] = useState<Map<string, Bulunan>>(new Map());
  const [oran, setOran] = useState<boolean[]>([]);
  const [hata, setHata] = useState<string | null>(null);
  const [odak, setOdak] = useState<number | null>(null);
  const [mesgul, setMesgul] = useState<string | null>(null);

  const yenile = useCallback(async () => {
    try {
      const d = await api.cameras();
      const acik = d.cameras.filter((c) => c.enabled !== false);
      setKameralar(acik);
      setSecili((s) => (s && acik.some((c) => c.id === s) ? s : (acik.find((c) => c.online)?.id ?? acik[0]?.id ?? "")));
    } catch {
      setKameralar([]);
    }
  }, []);
  useEffect(() => void yenile(), [yenile]);
  useInterval(() => void yenile(), 4000);

  const cam = kameralar?.find((c) => c.id === secili) ?? null;
  useEffect(() => {
    if (!mesgul) setOdak(cam?.focus.position ?? null);
  }, [cam?.id, cam?.focus.position, mesgul]);
  useEffect(() => {
    setOran([]);
    setKare(null);
  }, [secili]);

  // Kare al → çöz → göster: çerçeve tam o karenin üstüne çizilir (görüntüyle arası açılmaz).
  useEffect(() => {
    if (!secili || !canli || mesgul || cekiliyor) return;
    let calisiyor = true;
    let url: string | null = null;
    let zaman: ReturnType<typeof setTimeout> | undefined;
    const dongu = async () => {
      if (!calisiyor) return;
      const t0 = performance.now();
      let bekle = 60;
      try {
        if (!document.hidden) {
          const b = await api.cameraSnapshot(secili);
          const r = await api.decode(b, false);
          if (!calisiyor) return;
          const yeni = URL.createObjectURL(b);
          setKare({ url: yeni, w: r.width, h: r.height, codes: r.codes, ms: r.elapsed_ms, keskinlik: r.sharpness, sure: performance.now() - t0 });
          if (url) URL.revokeObjectURL(url);
          url = yeni;
          setHata(null);
          setOran((o) => [...o, r.codes.length > 0].slice(-ORAN_KARE));
          if (r.codes.length) {
            const simdi = Date.now();
            setBulunan((eski) => {
              const m = new Map(eski);
              for (const c of r.codes) {
                const b0 = m.get(c.text);
                m.set(c.text, b0 ? { ...b0, sayi: b0.sayi + 1, son: simdi } : { text: c.text, symbology: c.symbology, sayi: 1, ilk: simdi, son: simdi });
                if (!b0) bip();
              }
              return m;
            });
          }
        }
      } catch (e) {
        if (calisiyor) setHata((e as Error).message);
        bekle = 1500;
      }
      if (calisiyor) zaman = setTimeout(dongu, bekle);
    };
    void dongu();
    return () => {
      calisiyor = false;
      clearTimeout(zaman);
      if (url) setTimeout(() => url && URL.revokeObjectURL(url), 4000);
    };
  }, [secili, canli, mesgul, cekiliyor]);

  const yap = async (ad: string, is: () => Promise<void>) => {
    setMesgul(ad);
    try {
      await is();
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setMesgul(null);
      void yenile();
    }
  };

  if (kameralar && kameralar.length === 0)
    return (
      <div className="cam-uyari">
        <b>Robotta etkin kamera yok.</b>
        <p className="muted">Kameralar Ayarlar → Kameralar bölümünde tanımlanır.</p>
      </div>
    );
  const liste = [...bulunan.values()].sort((a, b) => b.son - a.son);
  const okunan = oran.filter(Boolean).length;

  return (
    <div className="cam-test">
      <div className="cam-sahne">
        {kare && <img src={kare.url} alt={`${cam?.name ?? "Robot kamerası"} görüntüsü`} />}
        {kare && kare.codes.length > 0 && (
          <svg className="cam-isaret" viewBox={`0 0 ${kare.w} ${kare.h}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
            {kare.codes.map((c) => (
              <g key={c.text + c.polygon[0].join()}>
                <polygon points={c.polygon.map((p) => p.join(",")).join(" ")} />
                <text x={c.polygon[0][0]} y={c.polygon[0][1] - 10}>
                  {c.text}
                </text>
              </g>
            ))}
          </svg>
        )}
        {(hata || !kare || mesgul) && (
          <p className="cam-hata">{mesgul === "af" ? "Odaklanıyor…" : mesgul === "cek" ? "Tam çözünürlük çekiliyor…" : (hata ?? (cam && !cam.online ? "Kamera bağlı değil (Pi açık mı?)" : "Görüntü bekleniyor…"))}</p>
        )}
      </div>
      <div className="cam-yan">
        <div className="cam-kontrol">
          {(kameralar?.length ?? 0) > 1 && (
            <Select aria-label="Robot kamerası" value={secili} onChange={(e) => setSecili(e.target.value)}>
              {kameralar!.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                  {c.online ? "" : " (bağlı değil)"}
                </option>
              ))}
            </Select>
          )}
          <Switch
            checked={canli}
            onChange={setCanli}
            label="Canlı okuma"
            hint={kare ? `${kare.w}×${kare.h} · saniyede ${fmtNum(1000 / Math.max(kare.sure, 1), 1)} kare · çözme ${Math.round(kare.ms)} ms` : "Kareler sürekli çözülür"}
          />
          <dl className="cam-oran">
            <div>
              <dt>Okuma oranı (son {oran.length || ORAN_KARE} kare)</dt>
              <dd className={oran.length ? (okunan / oran.length > 0.8 ? "is-iyi" : okunan ? "is-orta" : "is-kotu") : undefined}>{oran.length ? `%${Math.round((okunan / oran.length) * 100)}` : "—"}</dd>
            </div>
            <div>
              <dt>Keskinlik</dt>
              <dd>{kare ? Math.round(kare.keskinlik) : "—"}</dd>
            </div>
          </dl>
          {cam?.focus.supported && operator && (
            <>
              <Button
                icon="target"
                busy={mesgul === "af"}
                disabled={!cam.online || !!mesgul}
                onClick={() =>
                  yap("af", async () => {
                    const r = await api.cameraAutofocus(cam.id);
                    setOdak(r.status.focus.position ?? null);
                    setOran([]);
                  })
                }
              >
                Otomatik odakla
              </Button>
              <label className="range">
                <span>
                  Elle odak <b>{odak != null ? fmtNum(odak, 2) : "—"}</b>
                  <small>{cam.focus.unit === "diyoptri" ? `diyoptri${odak ? ` · ≈ ${fmtNum(1 / odak, 2)} m` : " · sonsuz"}` : "sol: yakın · sağ: uzak"}</small>
                </span>
                <input
                  type="range"
                  min={cam.focus.min ?? 0}
                  max={cam.focus.max ?? 10}
                  step={cam.focus.step ?? 0.1}
                  value={odak ?? cam.focus.min ?? 0}
                  disabled={!cam.online || !!mesgul}
                  onChange={(e) => setOdak(Number(e.target.value))}
                  onPointerUp={() => odak != null && yap("odak", async () => void (await api.cameraFocus(cam.id, odak)))}
                  onKeyUp={() => odak != null && yap("odak", async () => void (await api.cameraFocus(cam.id, odak)))}
                />
              </label>
            </>
          )}
          <Button
            variant="primary"
            icon="camera"
            busy={cekiliyor || mesgul === "cek"}
            disabled={!cam?.online || !!mesgul}
            onClick={() => yap("cek", async () => onCek(await api.cameraSnapshot(secili, true)))}
          >
            Tam çözünürlük çek ve oku
          </Button>
        </div>
        <BulunanListe liste={liste} temizle={() => (setBulunan(new Map()), setOran([]))} />
      </div>
    </div>
  );
}

function BulunanListe({ liste, temizle }: { liste: Bulunan[]; temizle: () => void }) {
  return (
    <div className="cam-bulunan">
      <div className="cam-bulunan-bas">
        <b>Okunan kodlar {liste.length > 0 && <span className="muted">({liste.length})</span>}</b>
        {liste.length > 0 && (
          <button type="button" className="link" onClick={temizle}>
            Temizle
          </button>
        )}
      </div>
      {liste.length === 0 ? (
        <p className="muted">Kodu kameraya gösterin; okunanlar burada birikir.</p>
      ) : (
        <ul className="codes">
          {liste.map((b) => (
            <li key={b.text} className="code-ok">
              <span className="mark" aria-hidden="true">
                ✓
              </span>
              <code>{b.text}</code>
              <span className="desc">
                {b.symbology} · {b.sayi} kez · {fmtTime(new Date(b.son).toISOString())}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ---------- kamera: canlı okuma ve tek çekim ---------- */

interface Bulunan {
  text: string;
  symbology: string;
  sayi: number;
  ilk: number;
  son: number;
}

const CANLI_GENISLIK = 1280; // canlı okumada gönderilen karenin genişliği (hız için)

/** Tarayıcının kendi barkod algılayıcısı (Chrome'da var): çerçeveyi her görüntü karesinde,
 * kodun üstünde çizmek için. Okuma ve liste yine sunucudaki çözücüyle (robotla aynı) yapılır. */
type Algilanan = { rawValue: string; cornerPoints: { x: number; y: number }[] };
type Algilayici = { detect: (k: HTMLVideoElement) => Promise<Algilanan[]> };
type AlgilayiciSinifi = {
  new (o?: { formats?: string[] }): Algilayici;
  getSupportedFormats?: () => Promise<string[]>;
};
const ISTENEN_BICIMLER = ["qr_code", "data_matrix", "code_128", "code_39", "ean_13", "ean_8", "upc_a", "itf", "aztec", "pdf417"];

async function yerelAlgilayici(): Promise<Algilayici | null> {
  const Sinif = (window as unknown as { BarcodeDetector?: AlgilayiciSinifi }).BarcodeDetector;
  if (!Sinif) return null;
  try {
    const var_ = (await Sinif.getSupportedFormats?.()) ?? ISTENEN_BICIMLER;
    const bicim = ISTENEN_BICIMLER.filter((b) => var_.includes(b));
    return bicim.length ? new Sinif({ formats: bicim }) : null;
  } catch {
    return null;
  }
}
const IZ_ARA_MS = 66; // yerel algılayıcı ~15 kez/sn
const CANLI_ARA_MS = 250;

function Kamera(props: { onCek: (b: Blob) => void; cekiliyor: boolean }) {
  if (!kameraVar()) {
    return (
      <div className="cam-uyari">
        <b>Bu bağlantıda kamera açılamıyor.</b>
        <p className="muted">
          Tarayıcılar kameraya yalnız güvenli bağlantıda (HTTPS) ya da bu bilgisayarın kendisinde (localhost) izin verir. Robotun
          adresinde “Robot kamerası” ya da “Dosya yükle”yi kullanın.
          Telefonda dosya seçici kamerayı da önerir.
        </p>
      </div>
    );
  }
  return <KameraAkisi {...props} />;
}

function KameraAkisi({ onCek, cekiliyor }: { onCek: (b: Blob) => void; cekiliyor: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const tuval = useRef<HTMLCanvasElement>(null);
  const [akim, setAkim] = useState<MediaStream | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [cihazlar, setCihazlar] = useState<MediaDeviceInfo[]>([]);
  const [cihaz, setCihaz] = useState<string>("");
  const [canli, setCanli] = useState(true);
  const [kare, setKare] = useState<{ w: number; h: number; codes: DecodeResult["codes"]; ms: number } | null>(null);
  const [bulunan, setBulunan] = useState<Map<string, Bulunan>>(new Map());
  // Kodun üstünde duran çerçeve: tarayıcı algılayıcısı varsa her karede, yoksa sunucunun son
  // okumasından (o zaman yarım saniyede söner; önce ekranda asılı kalıyordu).
  const [iz, setIz] = useState<{ w: number; h: number; kutular: { text: string; pts: [number, number][] }[] } | null>(null);
  const [yerel, setYerel] = useState(false);
  const [sunucuSayac, setSunucuSayac] = useState(0);

  useEffect(() => {
    if (!akim) return;
    let calisiyor = true;
    let raf = 0;
    let son = 0;
    void yerelAlgilayici().then((det) => {
      if (!det || !calisiyor) return;
      setYerel(true);
      let mesgul = false;
      const dongu = (t: number) => {
        if (!calisiyor) return;
        raf = requestAnimationFrame(dongu);
        const v = video.current;
        if (mesgul || t - son < IZ_ARA_MS || !v || !v.videoWidth) return;
        son = t;
        mesgul = true;
        det
          .detect(v)
          .then((bul) => {
            if (!calisiyor) return;
            setIz({
              w: v.videoWidth,
              h: v.videoHeight,
              kutular: bul.map((b) => ({ text: b.rawValue, pts: b.cornerPoints.map((p) => [p.x, p.y] as [number, number]) })),
            });
          })
          .catch(() => {})
          .finally(() => (mesgul = false));
      };
      raf = requestAnimationFrame(dongu);
    });
    return () => {
      calisiyor = false;
      cancelAnimationFrame(raf);
      setYerel(false);
      setIz(null);
    };
  }, [akim]);

  useEffect(() => {
    let iptal = false;
    let s: MediaStream | null = null;
    setHata(null);
    navigator.mediaDevices
      .getUserMedia({
        video: cihaz ? { deviceId: { exact: cihaz }, width: { ideal: 1920 }, height: { ideal: 1080 } } : { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      })
      .then(async (st) => {
        if (iptal) return st.getTracks().forEach((t) => t.stop());
        s = st;
        setAkim(st);
        if (video.current) {
          video.current.srcObject = st;
          await video.current.play().catch(() => {});
        }
        const liste = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
        setCihazlar(liste);
      })
      .catch((e: Error) => setHata(e.name === "NotAllowedError" ? "Kamera izni verilmedi. Tarayıcının adres çubuğundan izin verin." : e.name === "NotFoundError" ? "Bu cihazda kamera bulunamadı." : e.message));
    return () => {
      iptal = true;
      s?.getTracks().forEach((t) => t.stop());
      setAkim(null);
    };
  }, [cihaz]);

  const kareAl = useCallback((genislik: number | null, kalite: number): Promise<Blob | null> => {
    const v = video.current;
    const c = tuval.current;
    if (!v || !c || !v.videoWidth) return Promise.resolve(null);
    const k = genislik ? Math.min(1, genislik / v.videoWidth) : 1;
    c.width = Math.round(v.videoWidth * k);
    c.height = Math.round(v.videoHeight * k);
    c.getContext("2d")!.drawImage(v, 0, 0, c.width, c.height);
    return new Promise((res) => c.toBlob((b) => res(b), "image/jpeg", kalite));
  }, []);

  // Canlı okuma: bir kare çözülünce sıradakini gönder (istekler birikmesin).
  useEffect(() => {
    if (!canli || !akim) {
      setKare(null);
      return;
    }
    let calisiyor = true;
    let zaman: ReturnType<typeof setTimeout> | undefined;
    const dongu = async () => {
      if (!calisiyor) return;
      const t0 = performance.now();
      try {
        if (!document.hidden) {
          const b = await kareAl(CANLI_GENISLIK, 0.85);
          if (b && calisiyor) {
            const r = await api.decode(b, false);
            if (!calisiyor) return;
            setKare({ w: r.width, h: r.height, codes: r.codes, ms: r.elapsed_ms });
            if (r.codes.length) setSunucuSayac((n) => n + 1);
            if (r.codes.length) {
              const simdi = Date.now();
              setBulunan((eski) => {
                const yeni = new Map(eski);
                for (const c of r.codes) {
                  const b0 = yeni.get(c.text);
                  yeni.set(c.text, b0 ? { ...b0, sayi: b0.sayi + 1, son: simdi } : { text: c.text, symbology: c.symbology, sayi: 1, ilk: simdi, son: simdi });
                  if (!b0) bip();
                }
                return yeni;
              });
            }
          }
        }
      } catch {
        /* tek kare kaçtı; sıradakiyle devam */
      }
      zaman = setTimeout(dongu, Math.max(0, CANLI_ARA_MS - (performance.now() - t0)));
    };
    void dongu();
    return () => {
      calisiyor = false;
      clearTimeout(zaman);
    };
  }, [canli, akim, kareAl]);

  const liste = [...bulunan.values()].sort((a, b) => b.son - a.son);

  return (
    <div className="cam-test">
      <div className="cam-sahne">
        <video ref={video} playsInline muted aria-label="Kamera görüntüsü" />
        {yerel && iz && (
          <svg className="cam-isaret" viewBox={`0 0 ${iz.w} ${iz.h}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
            {iz.kutular.map((k, i) => (
              <g key={i}>
                <polygon points={k.pts.map((p) => p.join(",")).join(" ")} />
                <text x={Math.min(...k.pts.map((p) => p[0]))} y={Math.min(...k.pts.map((p) => p[1])) - 10}>
                  {k.text}
                </text>
              </g>
            ))}
          </svg>
        )}
        {!yerel && kare && kare.codes.length > 0 && (
          <svg
            key={sunucuSayac}
            className="cam-isaret is-soner"
            viewBox={`0 0 ${kare.w} ${kare.h}`}
            preserveAspectRatio="xMidYMid meet"
            aria-hidden="true"
          >
            {kare.codes.map((c) => (
              <g key={c.text + c.polygon[0].join()}>
                <polygon points={c.polygon.map((p) => p.join(",")).join(" ")} />
                <text x={c.polygon[0][0]} y={c.polygon[0][1] - 10}>
                  {c.text}
                </text>
              </g>
            ))}
          </svg>
        )}
        {hata && <p className="cam-hata">{hata}</p>}
        {!hata && !akim && <p className="cam-hata">Kamera açılıyor…</p>}
        <canvas ref={tuval} hidden />
      </div>
      <div className="cam-yan">
        <div className="cam-kontrol">
          {cihazlar.length > 1 && (
            <Select aria-label="Kamera" value={cihaz} onChange={(e) => setCihaz(e.target.value)}>
              <option value="">Varsayılan kamera</option>
              {cihazlar.map((d, i) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label || `Kamera ${i + 1}`}
                </option>
              ))}
            </Select>
          )}
          <Switch checked={canli} onChange={setCanli} label="Canlı okuma" hint={kare ? `Son kare ${kare.w}×${kare.h} · ${Math.round(kare.ms)} ms` : "Kareler sürekli çözülür"} />
          <Button
            variant="primary"
            icon="camera"
            busy={cekiliyor}
            disabled={!akim}
            onClick={async () => {
              const b = await kareAl(null, 0.95);
              if (b) onCek(b);
            }}
          >
            Fotoğraf çek ve oku
          </Button>
        </div>
        <BulunanListe liste={liste} temizle={() => setBulunan(new Map())} />
      </div>
    </div>
  );
}

/** Yeni kod okununca kısa bir bip (tarayıcı izin verirse). */
let ses: AudioContext | null = null;
function bip() {
  try {
    ses ??= new AudioContext();
    const o = ses.createOscillator();
    const g = ses.createGain();
    o.frequency.value = 1760;
    g.gain.setValueAtTime(0.08, ses.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, ses.currentTime + 0.12);
    o.connect(g).connect(ses.destination);
    o.start();
    o.stop(ses.currentTime + 0.13);
  } catch {
    /* ses yok */
  }
}

/* ---------- ayrıntılı sonuç ---------- */

function Sonuc({ url, result }: { url: string; result: DecodeResult }) {
  return (
    <div className="decode-result">
      <Evidence src={url} width={result.width} height={result.height} reads={result.codes} alt="Çekilen görüntü ve bulunan kodlar" />
      <div>
        <p className="headline">
          {result.codes.length === 0 ? (
            <>Kod bulunamadı.</>
          ) : (
            <>
              <b className="ok">{result.codes.length}</b> kod bulundu
            </>
          )}
        </p>
        <p className="meta">
          {result.width}×{result.height} px · keskinlik {result.sharpness} · {result.elapsed_ms} ms · denenen: {result.methods_tried.join(" → ")}
        </p>
        {result.codes.length === 0 && (
          <p className="muted">Etikete daha yakından, düz açıyla ve iyi ışıkta çekmeyi deneyin. Keskinlik değeri düşükse görüntü bulanıktır.</p>
        )}
        <ul className="codes">
          {result.codes.map((c) => (
            <li key={c.text + c.polygon[0].join()} className="code-ok">
              <span className="mark" aria-hidden="true">
                ✓
              </span>
              <code>{c.text}</code>
              <span className="desc">
                {c.symbology} · {c.method}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
