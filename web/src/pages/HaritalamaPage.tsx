/**
 * Haritalama: robot elle sürülürken LiDAR'la harita çıkarılır. Solda canlı harita, sağda başlat /
 * kaydet, ölçümler ve uyarılar; altta kayıtlı haritalar.
 */
import { useEffect, useState } from "react";
import { api } from "../api";
import { HaritaTuval } from "../components/HaritaTuval";
import { fmtNum } from "../format";
import { KAYNAK, gidiyor, haritaBoya, haritaTazele, sureYaz, useHaritalama } from "../haritalama";
import { useStore } from "../store";
import type { MappingSource, SavedMap } from "../types";
import { Badge, Button, Card, Confirm, Empty, Field, Icon, PageHead, TextInput, useLoad } from "../ui";

export function HaritalamaPage() {
  const can = useStore((s) => s.can);
  const toast = useStore((s) => s.toast);
  const go = useStore((s) => s.go);
  const { durum, iz, resim, kare, hata } = useHaritalama();
  const { data: haritalar, reload } = useLoad(() => api.maps(), []);
  const [kaynak, setKaynak] = useState<MappingSource>("birlikte");
  const [ad, setAd] = useState("");
  const [mesgul, setMesgul] = useState(false);
  const [iptalSor, setIptalSor] = useState(false);
  const [sil, setSil] = useState<SavedMap | null>(null);
  const [secili, setSecili] = useState<{ info: SavedMap; resim: HTMLCanvasElement } | null>(null);

  const calisiyor = durum?.state === "calisiyor";
  const bitiyor = durum?.state === "bitiriliyor";
  const acik = calisiyor || bitiyor;
  const izliyor = durum?.state === "izliyor";
  const nav = durum?.nav;
  const yolda = gidiyor(durum);
  const [taslak, setTaslak] = useState<{ hedef: [number, number]; yol: [number, number][]; boy: number; yaw?: number } | null>(null);
  const [yerSec, setYerSec] = useState(false);
  const operator = can("operator");

  // Kayıt bitince listeyi tazele ve yeni haritayı aç.
  const sonKayit = durum?.state === "bos" ? durum.last_saved : undefined;
  useEffect(() => {
    if (sonKayit) reload();
  }, [sonKayit]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (acik || izliyor) setSecili(null);
    if (!izliyor) setTaslak(null);
  }, [acik, izliyor]);
  useEffect(() => {
    if (yolda) setTaslak(null);
  }, [yolda]);

  const yap = async (is: () => Promise<unknown>, tamam?: string) => {
    setMesgul(true);
    try {
      await is();
      if (tamam) toast("ok", tamam);
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setMesgul(false);
      haritaTazele();
    }
  };
  const goster = async (m: SavedMap) => {
    try {
      const [info, res] = await Promise.all([api.mapInfo(m.id), fetch(api.mapPngUrl(m.id), { credentials: "same-origin" })]);
      setSecili({ info, resim: await haritaBoya(await res.blob()) });
    } catch (e) {
      toast("error", (e as Error).message);
    }
  };

  const hedefSec = async (x: number, y: number, yaw?: number) => {
    try {
      const p = await api.mappingPlan(x, y);
      setTaslak({ hedef: [x, y], yol: p.path, boy: p.length_m, yaw });
    } catch (e) {
      setTaslak(null);
      toast("error", (e as Error).message);
    }
  };
  const haritaAc = (id: string, pose?: [number, number, number]) => {
    setYerSec(false);
    void yap(() => api.mappingTrack(id, pose), pose ? "Gösterilen yerde aranıyor" : "Robotun yeri haritada aranıyor");
  };

  const veri = acik
    ? { resim, kare, iz, tarama: calisiyor ? durum?.scan : undefined, poz: durum?.pose }
    : izliyor
      ? {
          resim,
          kare,
          iz: [],
          tarama: durum?.scan,
          poz: durum?.pose,
          yol: yolda ? nav?.path : taslak?.yol,
          hedef: yolda ? (nav?.goal ?? null) : (taslak?.hedef ?? null),
          taslak: !yolda,
          baslangic: true,
        }
    : secili
      ? { resim: secili.resim, kare: secili.info.frame, iz: secili.info.trail ?? [], poz: null }
      : { resim: null, kare: null, iz: [], poz: null };

  return (
    <main className="page page-wide harita-page">
      <PageHead
        title="Haritalama"
        lead="Robotu elle, yavaşça gezdirin; harita LiDAR'dan kendiliğinden çizilir. Başladığınız yere dönüp kaydedin."
        actions={
          <Button icon="drive" onClick={() => go("surus")}>
            Sürüşe git
          </Button>
        }
      />
      <div className="harita-duzen">
        <section className="harita-ekran" aria-label="Harita">
          <HaritaTuval
            veri={veri}
            className={`harita-tuval${izliyor && durum?.located && !yolda && operator ? " is-hedef" : ""}${yerSec ? " is-hedef" : ""}`}
            onNokta={izliyor && durum?.located && !yolda && operator && !yerSec ? (x, y) => void hedefSec(x, y) : undefined}
            onYer={izliyor && yerSec && durum?.map ? (x, y, yaw) => haritaAc(durum.map!.id, [x, y, yaw]) : undefined}
          />
          {!acik && !secili && !izliyor && (
            <div className="harita-bos">
              <Icon name="layout" size={30} />
              <b>Çizilen harita yok</b>
              <span>Sağdan başlatın ya da kayıtlı bir haritayı açın.</span>
            </div>
          )}
          <div className="harita-ust">
            {calisiyor && (
              <span className="harita-rec">
                <i /> Çiziliyor · {sureYaz(durum?.elapsed_s ?? 0)}
              </span>
            )}
            {bitiyor && <span className="harita-rec is-sakin">Döngüler kapatılıyor · %{Math.round((durum?.progress ?? 0) * 100)}</span>}
            {!acik && secili && (
              <span className="harita-rec is-sakin">
                {secili.info.name}
                <button type="button" onClick={() => setSecili(null)} aria-label="Haritayı kapat">
                  <Icon name="close" size={14} />
                </button>
              </span>
            )}
          </div>
          {izliyor && (
            <div className="harita-ust is-sag">
              <span className={`harita-rec ${yolda ? "is-oto" : "is-sakin"}`}>
                {yolda ? (
                  <>
                    <i className="is-yesil" /> Otonom · {fmtNum(nav?.remaining_m ?? 0, 1)} m kaldı
                  </>
                ) : (
                  durum?.map?.name
                )}
              </span>
            </div>
          )}
          {izliyor && (yerSec || !durum?.located || durum?.lost || nav?.state === "bekliyor") && (
            <ul className="harita-uyari" role="status">
              <li className={durum?.lost ? "is-bad" : "is-warn"}>
                {yerSec ? "Robotun durduğu yere basın, baktığı yöne sürükleyip bırakın" : nav?.state === "bekliyor" ? nav.message : durum?.no_scan ? "LiDAR verisi gelmiyor" : durum?.message}
              </li>
            </ul>
          )}
          {calisiyor && (durum?.warnings ?? []).length > 0 && (
            <ul className="harita-uyari" role="status">
              {durum!.warnings!.map((u) => (
                <li key={u.kod} className={`is-${u.ton}`}>
                  {u.metin}
                </li>
              ))}
            </ul>
          )}
          {!acik && secili && operator && (
            <div className="harita-kullan">
              <Button variant="primary" icon="target" busy={mesgul} onClick={() => haritaAc(secili.info.id)}>
                Bu haritada konumlan
              </Button>
            </div>
          )}
          <p className="harita-yardim">Sürükle: kaydır · tekerlek: yakınlaş · çift tık: sığdır</p>
        </section>

        <div className="harita-yan">
          {izliyor && (
            <Card
              title={durum?.map?.name ?? "Harita"}
              aside={<Badge tone={durum?.lost ? "bad" : durum?.located ? "ok" : "warn"}>{durum?.lost ? "Konum kayıp" : durum?.located ? `Konum iyi · %${Math.round((durum?.score ?? 0) * 100)}` : "Aranıyor"}</Badge>}
            >
              {yolda ? (
                <div className="harita-git is-yolda">
                  <b>{nav?.state === "bekliyor" ? "Bekliyor" : "Hedefe gidiyor"}</b>
                  <span>{nav?.message}</span>
                  <span className="harita-kalan">{fmtNum(nav?.remaining_m ?? 0, 1)} m</span>
                  <Button variant="danger" icon="stop" disabled={!operator} onClick={() => yap(() => api.mappingStop(), "Robot durduruldu")}>
                    DUR
                  </Button>
                </div>
              ) : taslak ? (
                <div className="harita-git">
                  <b>{fmtNum(taslak.boy, 1)} m yol bulundu</b>
                  <span>Robot hedefe kendi gidecek. Yanında durun, acil duruş elinizin altında olsun.</span>
                  <div className="harita-dugme">
                    <Button variant="primary" icon="play" busy={mesgul} onClick={() => yap(() => api.mappingGoto(...taslak.hedef, taslak.yaw), "Robot hedefe gidiyor")}>
                      Git
                    </Button>
                    <Button variant="ghost" onClick={() => setTaslak(null)}>
                      Vazgeç
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="harita-git">
                  <b>{durum?.located ? "Hedefi haritada seçin" : "Robotun yeri aranıyor"}</b>
                  <span>{durum?.located ? "Boş (açık renk) bir yere dokunun; yol önce gösterilir, robot siz “Git” deyince yürür." : durum?.message}</span>
                  {nav && (nav.state === "vardi" || nav.state === "durdu") && <span className={`harita-son is-${nav.state}`}>{nav.message}</span>}
                </div>
              )}
              {operator && !yolda && (
                <div className="harita-dugme">
                  {durum?.located && !taslak && (
                    <Button icon="refresh" onClick={() => void hedefSec(0, 0, 0)}>
                      Başlangıca dön
                    </Button>
                  )}
                  <Button icon="target" onClick={() => setYerSec((v) => !v)}>
                    {yerSec ? "Vazgeç" : "Robotun yerini göster"}
                  </Button>
                  <Button variant="ghost" onClick={() => yap(() => api.mappingUntrack())}>
                    Haritayı kapat
                  </Button>
                </div>
              )}
            </Card>
          )}
          {acik ? (
            <Card title={durum?.name || "Yeni harita"} aside={<Badge tone={bitiyor ? "info" : durum?.lost ? "bad" : durum?.degenerate ? "warn" : "ok"}>{bitiyor ? "Kaydediliyor" : durum?.lost ? "Konum kayıp" : durum?.degenerate ? "Düz koridor" : "Konum iyi"}</Badge>}>
              <dl className="harita-olcum">
                <div>
                  <dt>Yol</dt>
                  <dd>
                    {fmtNum(durum?.distance_m ?? 0, 1)} <small>m</small>
                  </dd>
                </div>
                <div>
                  <dt>Süre</dt>
                  <dd>{sureYaz(durum?.elapsed_s ?? 0)}</dd>
                </div>
                <div>
                  <dt>Uyum</dt>
                  <dd>
                    %{Math.round((durum?.score ?? 0) * 100)}
                  </dd>
                </div>
                <div>
                  <dt>Başlangıca</dt>
                  <dd>
                    {fmtNum(durum?.home_m ?? 0, 1)} <small>m</small>
                  </dd>
                </div>
              </dl>
              <div className={`harita-donus${durum?.return_error ? " is-var" : ""}`}>
                <span>Başa dönüş hatası</span>
                {durum?.return_error ? (
                  <b>
                    {fmtNum(durum.return_error[0] * 100, 1)} cm <i>·</i> {fmtNum(durum.return_error[1], 1)}°
                  </b>
                ) : (
                  <small>Başladığınız yere dönünce ölçülür.</small>
                )}
              </div>
              <p className="muted harita-kaynak">
                {KAYNAK[durum?.source as MappingSource]?.ad ?? KAYNAK.birlikte.ad} · odometri: {durum?.odom === "enkoder" ? "enkoder" : durum?.odom === "sim" ? "simülasyon" : "yok"}
              </p>
              {operator && (
                <>
                  <Field label="Harita adı">
                    {(id) => <TextInput id={id} value={ad} maxLength={48} placeholder="ör. Okul koridoru" onChange={(e) => setAd(e.target.value)} disabled={bitiyor} />}
                  </Field>
                  <div className="harita-dugme">
                    <Button variant="primary" icon="check" busy={mesgul || bitiyor} disabled={bitiyor} onClick={() => yap(() => api.mappingFinish(ad), "Harita kaydediliyor")}>
                      Bitir ve kaydet
                    </Button>
                    <Button variant="ghost" disabled={mesgul || bitiyor} onClick={() => setIptalSor(true)}>
                      Sil
                    </Button>
                  </div>
                </>
              )}
            </Card>
          ) : (
            <Card title="Yeni harita">
              <div className="harita-kaynaklar" role="radiogroup" aria-label="Konum kaynağı">
                {(Object.keys(KAYNAK) as MappingSource[]).map((k) => (
                  <button key={k} type="button" role="radio" aria-checked={kaynak === k} className={kaynak === k ? "is-on" : undefined} disabled={!operator} onClick={() => setKaynak(k)}>
                    <b>{KAYNAK[k].ad}</b>
                    <small>{KAYNAK[k].aciklama}</small>
                  </button>
                ))}
              </div>
              <ol className="harita-adim">
                <li>Yere bantla başlangıç işareti koyun, robotu üstüne alın.</li>
                <li>Başlatın, 0,15–0,2 m/s ile bütün koridorları gezin. Dönüşleri yavaş alın.</li>
                <li>İşarete geri dönün, başa dönüş hatasını okuyun, kaydedin.</li>
              </ol>
              <Button variant="primary" icon="play" busy={mesgul} disabled={!operator} onClick={() => yap(() => api.mappingStart(kaynak, ad), "Haritalama başladı")}>
                Haritalamayı başlat
              </Button>
              {!operator && <p className="muted">Başlatmak için operatör yetkisi gerekir.</p>}
              {(durum?.error || hata) && <p className="form-error">{durum?.error ?? hata}</p>}
            </Card>
          )}

          <Card title="Kayıtlı haritalar" aside={<Badge>{haritalar?.length ?? 0}</Badge>}>
            {operator && !acik && !izliyor && (haritalar?.length ?? 0) > 0 && (
              <div className="harita-dugme harita-oto">
                <Button icon="search" busy={mesgul} onClick={() => yap(() => api.mappingTrack(null), "Robotun bulunduğu harita açıldı")}>
                  Robot hangi haritada? Otomatik bul
                </Button>
              </div>
            )}
            {!haritalar?.length ? (
              <Empty title="Kayıtlı harita yok">İlk haritayı kaydedince burada görünür.</Empty>
            ) : (
              <ul className="harita-liste">
                {haritalar.map((m) => (
                  <li key={m.id} className={secili?.info.id === m.id ? "is-on" : undefined}>
                    <button type="button" className="harita-kart" disabled={acik} onClick={() => goster(m)}>
                      <span className="harita-kucuk">
                        <img src={api.mapPngUrl(m.id)} alt="" loading="lazy" />
                      </span>
                      <span>
                        <b>{m.name}</b>
                        <small>
                          {KAYNAK[m.source]?.ad ?? "Yalnız enkoder (eski)"} · {fmtNum(m.distance_m, 0)} m yol · {fmtNum(m.frame.w * m.frame.res, 0)} × {fmtNum(m.frame.h * m.frame.res, 0)} m
                        </small>
                        <small>{m.return_error ? `Başa dönüş: ${fmtNum(m.return_error[0] * 100, 1)} cm, ${fmtNum(m.return_error[1], 1)}°` : "Başa dönüş ölçülmedi"}</small>
                      </span>
                    </button>
                    <span className="harita-islem">
                      <a className="icon-btn" href={api.mapZipUrl(m.id)} title="İndir (ROS harita dosyaları)" aria-label={`${m.name} indir`}>
                        <Icon name="download" size={16} />
                      </a>
                      {operator && (
                        <button type="button" className="icon-btn" title="Sil" aria-label={`${m.name} sil`} onClick={() => setSil(m)}>
                          <Icon name="trash" size={16} />
                        </button>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      {iptalSor && (
        <Confirm title="Çizilen harita silinsin mi?" confirmLabel="Sil" danger onClose={() => setIptalSor(false)} onConfirm={() => yap(() => api.mappingCancel(), "Harita silindi")}>
          <p>{fmtNum(durum?.distance_m ?? 0, 1)} m'lik çizim kaydedilmeden silinir.</p>
        </Confirm>
      )}
      {sil && (
        <Confirm
          title="Harita silinsin mi?"
          confirmLabel="Kalıcı olarak sil"
          danger
          onClose={() => setSil(null)}
          onConfirm={async () => {
            await yap(() => api.mapDelete(sil.id), "Harita silindi");
            if (secili?.info.id === sil.id) setSecili(null);
            reload();
          }}
        >
          <p>
            “{sil.name}” ve dosyaları silinir, geri alınamaz.
          </p>
        </Confirm>
      )}
    </main>
  );
}
