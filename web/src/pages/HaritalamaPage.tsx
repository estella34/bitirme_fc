/**
 * Haritalama: robot elle sürülürken LiDAR'la harita çıkarılır. Solda canlı harita, sağda başlat /
 * kaydet, ölçümler ve uyarılar; altta kayıtlı haritalar.
 */
import { useEffect, useState } from "react";
import { api } from "../api";
import { DEGISIM_RENK, HaritaTuval, type HaritaVeri } from "../components/HaritaTuval";
import { fmtNum } from "../format";
import { KAYNAK, bolgeDurumu, degisimCizimi, gidiyor, haritaBoya, haritaTazele, islenecekVar, sureYaz, useDegisimHucreleri, useHaritalama, type BolgeDurumu } from "../haritalama";
import { cizimKoseleri, depoya, haritaya, rafKoseleri, useRafYerlesim, yerel } from "../rafYerlesim";
import { useStore } from "../store";
import type { Coverage, MappingSource, RackBase, SavedMap } from "../types";
import { Badge, Button, Card, Confirm, Empty, Field, Icon, NumberInput, PageHead, Switch, TextInput, useLoad } from "../ui";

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
  const [taslak, setTaslak] = useState<{ hedef: [number, number]; yol: [number, number][]; boy: number; yaw?: number; near?: [number, number]; why?: string } | null>(null);
  // Robotun dolaşırken öğrendiği değişiklikler: hücreler, sürümü değişince yeniden alınır.
  const degisimDurum = izliyor ? (durum?.changes ?? null) : null;
  const [degisimGoster, setDegisimGoster] = useState(true);
  const [degisimSor, setDegisimSor] = useState<"isle" | "sil" | null>(null);
  const [yerSec, setYerSec] = useState(false);
  const operator = can("operator");
  const twin = useStore((s) => s.twin);
  const warehouseId = useStore((s) => s.warehouseId);
  const raflar = twin?.racks ?? [];
  const loadWarehouse = useStore((s) => s.loadWarehouse);
  const warehouses = useStore((s) => s.warehouses);
  const robotDepo = useStore((s) => s.robot?.warehouse_id);
  // Haritada raf çizme: ön kenarın iki köşesi (harita ekseni) ve rafın bilgileri.
  const [ciz, setCiz] = useState<{ p1?: [number, number]; p2?: [number, number] } | null>(null);
  const bosForm = { kod: "", kat: 1, goz: 1, derinlik: 0.5, katYuk: 0.5, taban: 0, etiketHepsi: true, etiketAlt: 0, etiketUst: 0.5 };
  const [rafForm, setRafForm] = useState(bosForm);
  // "Üstüne ekle": yeni raf bu rafın ön kenarını aynen alır, tabanı onun tepesidir.
  const [ustune, setUstune] = useState<RackBase | null>(null);
  const [duzenle, setDuzenle] = useState<{ id: number; katYuk: number; etiketHepsi: boolean; etiketAlt: number; etiketUst: number } | null>(null);
  const { data: kapsama, reload: kapsamaTazele } = useLoad<Coverage | null>(
    () => (warehouseId != null && raflar.length ? api.coverage(warehouseId) : Promise.resolve(null)),
    [warehouseId, raflar],
  );
  const yeniKod = () => {
    let n = raflar.length + 1;
    while (raflar.some((r) => r.code === `R${n}`)) n++;
    return `R${n}`;
  };
  const [rafSil, setRafSil] = useState<RackBase | null>(null);
  const cizBaslat = () => {
    setUstune(null);
    setRafForm({ ...bosForm, kod: yeniKod() });
    setCiz({});
  };

  // Rafların bu haritadaki yeri (yalnız şu anki depoya aitse).
  const haritaId = izliyor ? durum?.map?.id : secili?.info.id;
  const depoKaydi = izliyor ? durum?.map?.depo : secili?.info.depo;
  const yerlesim = depoKaydi && depoKaydi.warehouse_id === warehouseId ? depoKaydi : null;
  const kareSimdi = acik || izliyor ? kare : (secili?.info.frame ?? null);
  const ry = useRafYerlesim(raflar, kareSimdi, yerlesim);
  useEffect(() => {
    ry.kapat();
    setCiz(null);
  }, [haritaId]); // eslint-disable-line react-hooks/exhaustive-deps
  const cizBoy = ciz?.p1 && ciz.p2 ? Math.hypot(ciz.p2[0] - ciz.p1[0], ciz.p2[1] - ciz.p1[1]) : 0;
  const rafEkle = async () => {
    if (!haritaId || !ciz?.p1 || !ciz.p2 || warehouseId == null) return;
    const { p1, p2 } = ciz;
    const kare = kareSimdi;
    await yap(async () => {
      // Bu harita bu depoya henüz oturtulmadıysa depo ekseni = haritanın sol alt köşesi.
      const t: [number, number, number] = yerlesim ? [yerlesim.x, yerlesim.y, yerlesim.yaw] : [kare?.x ?? 0, kare?.y ?? 0, 0];
      if (!yerlesim) {
        await api.mapSetDepo(haritaId, { x: t[0], y: t[1], yaw: 0, warehouse_id: warehouseId });
        if (!raflar.length && kare) await api.updateWarehouse(warehouseId, { width_m: Math.ceil(kare.w * kare.res), length_m: Math.ceil(kare.h * kare.res) });
      }
      const a = ustune ? ([ustune.x, ustune.y] as [number, number]) : depoya(t, p1);
      const b = depoya(t, p2);
      const boy = ustune ? ustune.positions * ustune.bay_width_m : Math.hypot(b[0] - a[0], b[1] - a[1]);
      const goz = Math.max(1, Math.round(rafForm.goz));
      await api.createRack({
        warehouse_id: warehouseId,
        code: rafForm.kod.trim(),
        x: a[0],
        y: a[1],
        yaw_deg: ustune ? ustune.yaw_deg : (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI,
        levels: Math.max(1, Math.round(rafForm.kat)),
        positions: goz,
        bay_width_m: boy / goz,
        depth_m: rafForm.derinlik,
        level_height_m: rafForm.katYuk,
        base_height_m: rafForm.taban,
        ...(rafForm.etiketHepsi ? {} : { label_min_m: rafForm.etiketAlt, label_max_m: rafForm.etiketUst }),
      });
      setUstune(null);
      if (secili?.info.id === haritaId) setSecili({ ...secili, info: await api.mapInfo(haritaId) });
      await loadWarehouse(warehouseId);
      reload();
      setCiz(null);
    }, `${rafForm.kod.trim()} rafı eklendi`);
  };
  const ustuneBaslat = (r: RackBase) => {
    if (!yerlesim) return;
    const t: [number, number, number] = [yerlesim.x, yerlesim.y, yerlesim.yaw];
    const [k1, k2] = rafKoseleri(r);
    const taban = (r.base_height_m ?? 0) + r.levels * r.level_height_m;
    setUstune(r);
    setRafForm({ ...bosForm, kod: yeniKod(), goz: r.positions, derinlik: r.depth_m, katYuk: r.level_height_m, taban, etiketAlt: taban, etiketUst: taban + r.level_height_m });
    setCiz({ p1: haritaya(t, k1), p2: haritaya(t, k2) });
  };
  // Rafın önü yanlış tarafa çizilmişse: ön çizgi yerinde kalır, gövde ve ön öbür yana döner
  // (sol ön köşe = eski sağ ön köşe, yön + 180°). Köşeler ters sırayla seçilince raf duvara
  // dönük oluyor, robotun duracağı nokta duvarın arkasına düşüyordu.
  const rafCevir = async (r: RackBase) => {
    if (warehouseId == null) return;
    const boy = r.positions * r.bay_width_m;
    const a = (r.yaw_deg * Math.PI) / 180;
    const yon = ((((r.yaw_deg + 360) % 360) + 360) % 360) - 180;
    await yap(async () => {
      await api.updateRack(r.id, { x: r.x + Math.cos(a) * boy, y: r.y + Math.sin(a) * boy, yaw_deg: yon });
      await loadWarehouse(warehouseId);
      kapsamaTazele();
    }, `${r.code} rafı ters çevrildi`);
  };
  const duzenleKaydet = async () => {
    if (!duzenle || warehouseId == null) return;
    const d = duzenle;
    await yap(async () => {
      await api.updateRack(d.id, {
        level_height_m: d.katYuk,
        ...(d.etiketHepsi ? { label_min_m: -1, label_max_m: -1 } : { label_min_m: d.etiketAlt, label_max_m: d.etiketUst }),
      });
      await loadWarehouse(warehouseId);
      kapsamaTazele();
      setDuzenle(null);
    }, "Raf güncellendi");
  };
  const cizOnizleme =
    ciz?.p1 && ciz.p2
      ? { kod: rafForm.kod || "?", kose: cizimKoseleri(ciz.p1, ciz.p2, rafForm.derinlik) }
      : null;
  const cizIsaret = [ciz?.p1, ciz?.p2].filter((p): p is [number, number] => !!p).map((p, i) => ({ p, renk: "#f2a23a", etiket: i ? "sağ" : "sol" }));
  const rafCizimTemel =
    ry.cizim ??
    (yerlesim && !acik
      ? { raflar: raflar.map((r) => ({ kod: r.code, kose: rafKoseleri(r).map((p) => haritaya([yerlesim.x, yerlesim.y, yerlesim.yaw], p)) })), isaretler: [] }
      : null);
  const yerlesimKaydet = async () => {
    if (!haritaId || !ry.t) return;
    const [x, y, yaw] = ry.t;
    await yap(async () => {
      const info = await api.mapSetDepo(haritaId, { x, y, yaw, warehouse_id: warehouseId ?? undefined });
      if (secili?.info.id === haritaId) setSecili({ ...secili, info });
      ry.kapat();
      reload();
    }, "Raflar haritaya yerleştirildi");
  };
  const yerlesimKaldir = async () => {
    if (!haritaId) return;
    await yap(async () => {
      const info = await api.mapClearDepo(haritaId);
      if (secili?.info.id === haritaId) setSecili({ ...secili, info });
      ry.kapat();
      reload();
    }, "Rafların yerleşimi kaldırıldı");
  };

  // Kayıt bitince listeyi tazele. Kayıttan sonra robot hemen yeni haritada konum izlemeye
  // geçer (durum "izliyor" olur): yalnız "bos"a bakılırsa liste hiç tazelenmiyordu.
  const sonKayit = durum?.last_saved ?? undefined;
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

  const izlenenId = izliyor ? durum?.map?.id : undefined;
  const degisim = useDegisimHucreleri(izlenenId, degisimDurum?.version);
  const degisimVar = islenecekVar(degisimDurum);
  const alan = (n: number) => `${fmtNum(n * 0.0025, 2)} m²`;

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
      const [info, res] = await Promise.all([api.mapInfo(m.id), fetch(api.mapPngUrl(m.id, m.revision ?? 0), { credentials: "same-origin" })]);
      setSecili({ info, resim: await haritaBoya(await res.blob()) });
    } catch (e) {
      toast("error", (e as Error).message);
    }
  };

  const hedefSec = async (x: number, y: number, yaw?: number) => {
    try {
      const p = await api.mappingPlan(x, y);
      setTaslak({ hedef: [x, y], yol: p.path, boy: p.length_m, yaw, near: p.near ?? undefined, why: p.why });
    } catch (e) {
      setTaslak(null);
      toast("error", (e as Error).message);
    }
  };
  const haritaAc = (id: string, pose?: [number, number, number]) => {
    setYerSec(false);
    void yap(() => api.mappingTrack(id, pose), pose ? "Gösterilen yerde aranıyor" : "Robotun yeri haritada aranıyor");
  };

  const veriTemel = acik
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
          engeller: yolda ? nav?.obstacles : undefined,
          degisim: degisimGoster ? degisimCizimi(degisim) : null,
          taslak: !yolda,
          baslangic: true,
        }
    : secili
      ? { resim: secili.resim, kare: secili.info.frame, iz: secili.info.trail ?? [], poz: null }
      : { resim: null, kare: null, iz: [], poz: null };
  const rafCizim =
    ciz !== null
      ? {
          raflar: [...(rafCizimTemel?.raflar ?? []), ...(cizOnizleme ? [cizOnizleme] : [])],
          isaretler: cizIsaret,
        }
      : rafCizimTemel;
  // Robotun her rafın önünde duracağı nokta (gözlerin ortası, ön yüzden "rafa uzaklık" kadar
  // önde) haritada boş mu? Değilse rafın önü büyük olasılıkla duvara dönük (Ters çevir).
  const duruslar = new Map<number, Durus>();
  if (yerlesim && kapsama && !ry.acik) {
    const t: [number, number, number] = [yerlesim.x, yerlesim.y, yerlesim.yaw];
    for (const r of raflar) {
      const boy = r.positions * r.bay_width_m;
      const p = haritaya(t, yerel(r, boy / 2, -kapsama.distance_m));
      const q = haritaya(t, yerel(r, boy / 2, kapsama.distance_m));
      const durum = bolgeDurumu(veriTemel.resim, veriTemel.kare, p[0], p[1], DURUS_PAYI);
      if (durum) duruslar.set(r.id, { p, durum, tersBos: bolgeDurumu(veriTemel.resim, veriTemel.kare, q[0], q[1], DURUS_PAYI) === "bos" });
    }
  }
  const rafDurus = (kod: string) => {
    const r = raflar.find((x) => x.code === kod);
    const d = r ? duruslar.get(r.id) : undefined;
    return d ? { p: d.p, tamam: d.durum === "bos" } : undefined;
  };
  const veriRaf: HaritaVeri = rafCizim
    ? { ...veriTemel, raflar: rafCizim.raflar.map((x) => ({ ...x, durus: rafDurus(x.kod) })), isaretler: rafCizim.isaretler, rafSoluk: !ry.acik && ciz === null }
    : veriTemel;
  // Hedefe yol yoksa robotun gidip bakacağı nokta
  const bakis = izliyor ? (yolda ? nav?.near?.point : taslak?.near) : undefined;
  const veri = bakis
    ? { ...veriRaf, isaretler: [...(veriRaf.isaretler ?? []), { p: bakis, renk: "#38bdf8", etiket: "bakış" }] }
    : veriRaf;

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
            className={`harita-tuval${(izliyor && durum?.located && !yolda && operator) || yerSec || ry.acik || ciz !== null ? " is-hedef" : ""}`}
            onNokta={
              ciz !== null && !(ciz.p1 && ciz.p2)
                ? (x, y) => setCiz((c) => (c?.p1 ? { ...c, p2: [x, y] } : { p1: [x, y] }))
                : ry.acik
                ? (x, y) => {
                    const uyari = ry.dokun(x, y);
                    if (uyari) toast("info", uyari);
                  }
                : izliyor && durum?.located && !yolda && operator && !yerSec
                  ? (x, y) => void hedefSec(x, y)
                  : undefined
            }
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
          {(ry.acik || (ciz !== null && !(ciz.p1 && ciz.p2))) && (
            <ul className="harita-uyari" role="status">
              <li className="is-warn">
                {ry.acik
                  ? ry.metin
                  : !ciz?.p1
                    ? "Rafın önünde durup rafa baktığınızı düşünün: önce rafın SOL ön köşesine dokunun."
                    : "Şimdi rafın SAĞ ön köşesine dokunun."}
              </li>
            </ul>
          )}
          {!ry.acik && izliyor && (yerSec || !durum?.located || durum?.lost || nav?.state === "bekliyor") && (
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
          {!acik && secili && operator && !ry.acik && ciz === null && (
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
                  {taslak.near ? (
                    <>
                      <b>Hedefe yol yok: {taslak.why}</b>
                      <span>
                        Robot en yakın noktaya ({fmtNum(taslak.boy, 1)} m, mavi) gidip hedefe bakacak. Yol açıldıysa (eşya kalkmışsa) hedefe devam eder, açılmadıysa nedenini söyleyip durur.
                      </span>
                    </>
                  ) : (
                    <>
                      <b>{fmtNum(taslak.boy, 1)} m yol bulundu</b>
                      <span>Robot hedefe kendi gidecek. Yanında durun, acil duruş elinizin altında olsun.</span>
                    </>
                  )}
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
          {degisimDurum && (
            <Card title="Harita değişiklikleri" aside={<Badge tone={degisimDurum.writing || degisimDurum.extending ? "ok" : "warn"}>{degisimDurum.writing ? "Öğreniyor" : degisimDurum.extending ? "Genişliyor" : "Duraklatıldı"}</Badge>}>
              <p className="muted">
                Robot dolaştıkça kalkan eşyayı ve sonradan konan engeli öğrenir; yol bunlara göre bulunur. Haritanın dışına ya da gri (bilinmeyen) yerlere sürerseniz oraları da çizer; Haritaya işle haritayı büyütür. Konum güvenilir değilken ya da dönerken yazmaz.
                {!degisimDurum.writing && <> Şu an: {degisimDurum.message}.</>}
              </p>
              <ul className="degisim-lejant">
                <li>
                  <i style={{ background: DEGISIM_RENK.eklenen }} /> Yeni engel <b>{alan(degisimDurum.added)}</b>
                </li>
                <li>
                  <i style={{ background: DEGISIM_RENK.kalkan }} /> Kalkan engel <b>{alan(degisimDurum.removed)}</b>
                </li>
                <li>
                  <i style={{ background: DEGISIM_RENK.acilan }} /> Yeni görülen boş alan <b>{alan(degisimDurum.opened)}</b>
                </li>
                <li>
                  <i style={{ background: DEGISIM_RENK.alcak }} /> Alçak engel (yalnız kamera) <b>{alan(degisimDurum.low)}</b>
                </li>
                <li>
                  <i style={{ background: DEGISIM_RENK.yeni }} /> Haritaya eklenecek yeni alan <b>{alan(degisimDurum.extended ?? 0)}</b>
                </li>
              </ul>
              <Switch label="Haritada göster" checked={degisimGoster} onChange={setDegisimGoster} />
              {operator && (
                <div className="harita-dugme">
                  <Button variant="primary" icon="check" busy={mesgul} disabled={!degisimVar || yolda} onClick={() => setDegisimSor("isle")}>
                    Haritaya işle
                  </Button>
                  <Button variant="ghost" disabled={!degisimVar && !degisimDurum.low} onClick={() => setDegisimSor("sil")}>
                    Sil
                  </Button>
                </div>
              )}
            </Card>
          )}
          {!acik && haritaId && (
            <Card title="Raflar" aside={<Badge tone={yerlesim ? "ok" : "warn"}>{yerlesim ? "Yerleştirildi" : "Yerleştirilmedi"}</Badge>}>
              {robotDepo != null && warehouseId != null && robotDepo !== warehouseId && (
                <p className="note warn">
                  Robot şu an “{warehouses.find((w) => w.id === robotDepo)?.name ?? robotDepo}” deposunda; tam tur o depoyla yürür. Bu depoyu kullanmak için Ayarlar → Genel → Depo'dan seçin.
                </p>
              )}
              {ciz !== null ? (
                <div className="raf-yerlesim">
                  {!(ciz.p1 && ciz.p2) ? (
                    <p className="muted">Haritada rafın ön kenarının iki köşesine dokunun: rafın önünde durup ona baktığınızı düşünün, önce sol köşe, sonra sağ köşe. Duvara dayalı raflar için duvarın önündeki çizginin iki ucu.</p>
                  ) : (
                    <>
                      <p className="muted">
                        {ustune
                          ? `${ustune.code} rafının üstüne: ön kenar aynı, alt kat ${fmtNum(rafForm.taban, 2)} m'den başlar.`
                          : `Ön kenar ${fmtNum(cizBoy, 2)} m. Turuncu kalın çizgi ve ok rafın önü (etiketler, robot bu yandan geçer); ters taraftaysa “Ters çevir”.`}
                      </p>
                      <div className="raf-form">
                        <Field label="Raf kodu">{(id) => <TextInput id={id} value={rafForm.kod} maxLength={12} onChange={(e) => setRafForm({ ...rafForm, kod: e.target.value })} />}</Field>
                        <Field label="Göz sayısı" hint="Robotun durup çektiği bölme sayısı; tek karede görünüyorsa 1">{(id) => <NumberInput id={id} value={rafForm.goz} onChange={(v) => setRafForm({ ...rafForm, goz: v })} />}</Field>
                        <Field label="Kat sayısı">{(id) => <NumberInput id={id} value={rafForm.kat} onChange={(v) => setRafForm({ ...rafForm, kat: v })} />}</Field>
                        <Field label="Kat yüksekliği">{(id) => <NumberInput id={id} value={rafForm.katYuk} unit="m" onChange={(v) => setRafForm({ ...rafForm, katYuk: v })} />}</Field>
                        {!ustune && <Field label="Derinlik">{(id) => <NumberInput id={id} value={rafForm.derinlik} unit="m" onChange={(v) => setRafForm({ ...rafForm, derinlik: v })} />}</Field>}
                        {!ustune && (
                          <Field label="Alt kat yerden" hint="Raf yerdeyse 0">
                            {(id) => <NumberInput id={id} value={rafForm.taban} unit="m" onChange={(v) => setRafForm({ ...rafForm, taban: v })} />}
                          </Field>
                        )}
                      </div>
                      <EtiketBolgesi
                        hepsi={rafForm.etiketHepsi}
                        alt={rafForm.etiketAlt}
                        ust={rafForm.etiketUst}
                        varsayilan={[rafForm.taban, rafForm.taban + rafForm.kat * rafForm.katYuk]}
                        onChange={(v) => setRafForm({ ...rafForm, etiketHepsi: v.hepsi, etiketAlt: v.alt, etiketUst: v.ust })}
                      />
                    </>
                  )}
                  <div className="harita-dugme">
                    <Button
                      variant="primary"
                      icon="check"
                      busy={mesgul}
                      disabled={!(ciz.p1 && ciz.p2) || !rafForm.kod.trim() || cizBoy < 0.2 || rafForm.derinlik <= 0 || rafForm.katYuk <= 0 || (!rafForm.etiketHepsi && rafForm.etiketUst <= rafForm.etiketAlt)}
                      onClick={() => void rafEkle()}
                    >
                      Rafı ekle
                    </Button>
                    {!ustune && ciz.p1 && ciz.p2 && <Button onClick={() => setCiz({ p1: ciz.p2, p2: ciz.p1 })}>Ters çevir</Button>}
                    {!ustune && ciz.p1 && <Button onClick={() => setCiz({})}>Baştan</Button>}
                    <Button
                      variant="ghost"
                      onClick={() => {
                        setCiz(null);
                        setUstune(null);
                      }}
                    >
                      Vazgeç
                    </Button>
                  </div>
                </div>
              ) : !raflar.length ? (
                <>
                  <p className="muted">Bu depoda raf yok. Rafları haritanın üstünde çizebilirsiniz: iki köşeye dokunup göz ve kat sayısını yazın.</p>
                  {operator && (
                    <div className="harita-dugme">
                      <Button icon="layout" onClick={cizBaslat}>
                        Haritada raf çiz
                      </Button>
                    </div>
                  )}
                </>
              ) : ry.acik ? (
                <div className="raf-yerlesim">
                  <ol className="harita-adim">
                    {["Plandan bir köşe", "Haritadaki yeri", "İkinci köşe", "Haritadaki yeri"].map((m, i) => (
                      <li key={m} className={["kose1", "yer1", "kose2", "yer2"].indexOf(ry.adim) === i ? "is-on" : ry.adim === "hazir" || ["kose1", "yer1", "kose2", "yer2"].indexOf(ry.adim) > i ? "is-bitti" : undefined}>
                        {m}
                      </li>
                    ))}
                  </ol>
                  {ry.olcek !== null && Math.abs(ry.olcek - 1) > 0.03 && (
                    <p className="note warn">
                      Haritadaki uzaklık plandakinden %{fmtNum(Math.abs(ry.olcek - 1) * 100, 0)} {ry.olcek > 1 ? "uzun" : "kısa"}. Depo düzenindeki raf ölçüleri ya da gösterilen noktalar yanlış olabilir.
                    </p>
                  )}
                  <div className="raf-ince" aria-label="İnce ayar">
                    <span>İnce ayar</span>
                    <Button size="sm" title="Sola 5 cm" onClick={() => ry.kaydir(-0.05, 0)}>←</Button>
                    <Button size="sm" title="Sağa 5 cm" onClick={() => ry.kaydir(0.05, 0)}>→</Button>
                    <Button size="sm" title="Yukarı 5 cm" onClick={() => ry.kaydir(0, 0.05)}>↑</Button>
                    <Button size="sm" title="Aşağı 5 cm" onClick={() => ry.kaydir(0, -0.05)}>↓</Button>
                    <Button size="sm" title="Sola 0,5° döndür" onClick={() => ry.kaydir(0, 0, Math.PI / 360)}>↺</Button>
                    <Button size="sm" title="Sağa 0,5° döndür" onClick={() => ry.kaydir(0, 0, -Math.PI / 360)}>↻</Button>
                  </div>
                  <div className="harita-dugme">
                    <Button variant="primary" icon="check" busy={mesgul} disabled={ry.adim !== "hazir"} onClick={() => void yerlesimKaydet()}>
                      Kaydet
                    </Button>
                    <Button onClick={ry.yeniden}>Baştan seç</Button>
                    <Button variant="ghost" onClick={ry.kapat}>
                      Vazgeç
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  <p className="muted">
                    {yerlesim
                      ? "Depo düzenindeki raflar bu haritaya oturtuldu. Robot bu haritada konumlanınca tam tur rafların önünden haritayla geçer; robot raf gövdesine 10 cm'den fazla yaklaşmaz."
                      : "Depo düzenindeki rafların bu haritada nerede olduğunu iki köşe göstererek bildirin. Tam tur ve “bu göze git” bununla çalışır."}
                  </p>
                  {kapsama && (
                    <RafKapsama
                      kapsama={kapsama}
                      raflar={raflar}
                      operator={operator}
                      ustune={yerlesim ? ustuneBaslat : undefined}
                      sil={operator ? setRafSil : undefined}
                      cevir={operator && yerlesim ? (r) => void rafCevir(r) : undefined}
                      duruslar={duruslar}
                      duzenle={duzenle}
                      setDuzenle={setDuzenle}
                      kaydet={() => void duzenleKaydet()}
                      mesgul={mesgul}
                    />
                  )}
                  {operator && (
                    <div className="harita-dugme">
                      <Button icon="layout" onClick={cizBaslat}>
                        Haritada raf çiz
                      </Button>
                      <Button onClick={ry.baslat}>{yerlesim ? "Yerleşimi düzelt" : "Rafları haritaya yerleştir"}</Button>
                      {yerlesim && izliyor && (
                        <Button icon="play" onClick={() => go("surus")}>
                          Tam tur
                        </Button>
                      )}
                      {yerlesim && (
                        <Button variant="ghost" title="Rafların bu haritadaki yeri unutulur; raflar silinmez" onClick={() => void yerlesimKaldir()}>
                          Yerleşimi kaldır
                        </Button>
                      )}
                    </div>
                  )}
                </>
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
      {degisimSor && izlenenId && (
        <Confirm
          title={degisimSor === "isle" ? "Değişiklikler haritaya işlensin mi?" : "Öğrenilen değişiklikler silinsin mi?"}
          confirmLabel={degisimSor === "isle" ? "Haritaya işle" : "Sil"}
          danger={degisimSor === "sil"}
          onClose={() => setDegisimSor(null)}
          onConfirm={() =>
            degisimSor === "isle"
              ? yap(() => api.mapChangesApply(izlenenId), "Değişiklikler haritaya işlendi")
              : yap(() => api.mapChangesDiscard(izlenenId), "Değişiklikler silindi")
          }
        >
          {degisimSor === "isle" ? (
            <p>
              Yeni engeller haritaya duvar olarak, kalkan engellerin yeri boş olarak yazılır; robotun çizdiği yeni alan haritaya eklenir (harita büyür, raflar yerinde kalır). Eski harita yedeklenir. Alçak engeller (sarı) haritaya yazılmaz: LiDAR onları göremediği için konumlamayı şaşırtır, değişiklik katmanında kalırlar.
            </p>
          ) : (
            <p>Robotun öğrendiği değişiklikler unutulur; harita olduğu gibi kalır.</p>
          )}
        </Confirm>
      )}
      {rafSil && (
        <Confirm
          title={`${rafSil.code} rafı silinsin mi?`}
          confirmLabel="Rafı sil"
          danger
          onClose={() => setRafSil(null)}
          onConfirm={async () => {
            const r = rafSil;
            await yap(async () => {
              await api.deleteRack(r.id);
              if (warehouseId != null) await loadWarehouse(warehouseId);
            }, `${r.code} rafı silindi`);
            setRafSil(null);
          }}
        >
          <p>Rafın {rafSil.levels * rafSil.positions} gözü ve bu gözlere bağlı beklenen koliler de silinir.</p>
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

const KAT_DURUM: Record<string, string> = { tam: "Tam görülüyor", kismi: "Kısmen görülüyor", yok: "Hiçbir kamera görmüyor", etiketsiz: "Etiket bölgesinin dışında" };

/** Etiket bölgesi: varsayılan rafın tamamı; kapatılınca alt / üst yükseklik yazılır. */
function EtiketBolgesi({
  hepsi,
  alt,
  ust,
  varsayilan,
  onChange,
}: {
  hepsi: boolean;
  alt: number;
  ust: number;
  varsayilan: [number, number];
  onChange: (v: { hepsi: boolean; alt: number; ust: number }) => void;
}) {
  return (
    <div className="raf-etiket">
      <Switch
        checked={hepsi}
        onChange={(v) => onChange({ hepsi: v, alt: v ? alt : varsayilan[0], ust: v ? ust : varsayilan[1] })}
        label="Etiketler rafın her yüksekliğinde olabilir"
        hint={hepsi ? `${fmtNum(varsayilan[0], 2)}–${fmtNum(varsayilan[1], 2)} m arası aranır.` : "Etiketlerin bulunabileceği yükseklikleri yazın (yerden)."}
      />
      {!hepsi && (
        <div className="raf-form">
          <Field label="Etiketler en alçak">{(id) => <NumberInput id={id} value={alt} unit="m" onChange={(v) => onChange({ hepsi, alt: v, ust })} />}</Field>
          <Field label="Etiketler en yüksek">{(id) => <NumberInput id={id} value={ust} unit="m" onChange={(v) => onChange({ hepsi, alt, ust: v })} />}</Field>
        </div>
      )}
    </div>
  );
}

/** Her raf için kat kat hangi kameranın gördüğü; direk varsa durak yükseklikleri. */
/** Robotun rafın önündeki duruş noktası (gövde yarı genişliği kadar çevresi boş olmalı). */
const DURUS_PAYI = 0.25;
type Durus = { p: [number, number]; durum: BolgeDurumu; tersBos: boolean };

function RafKapsama({
  kapsama,
  raflar,
  operator,
  ustune,
  sil,
  cevir,
  duruslar,
  duzenle,
  setDuzenle,
  kaydet,
  mesgul,
}: {
  kapsama: Coverage;
  raflar: RackBase[];
  operator: boolean;
  ustune?: (r: RackBase) => void;
  sil?: (r: RackBase) => void;
  cevir?: (r: RackBase) => void;
  duruslar: Map<number, Durus>;
  duzenle: { id: number; katYuk: number; etiketHepsi: boolean; etiketAlt: number; etiketUst: number } | null;
  setDuzenle: (d: { id: number; katYuk: number; etiketHepsi: boolean; etiketAlt: number; etiketUst: number } | null) => void;
  kaydet: () => void;
  mesgul: boolean;
}) {
  const ad = (id: string) => kapsama.cameras.find((c) => c.id === id)?.name ?? id;
  const yan = kapsama.side === "right" ? "sağ" : "sol";
  return (
    <div className="raf-kapsama">
      <p className="muted">
        Robot rafa {yan} yanını döner; robotun ortası rafın ön yüzünden {fmtNum(kapsama.distance_m, 2)} m uzaktan geçer (Ayarlar → Tarama → rafa uzaklık).{" "}
        {kapsama.cameras.length
          ? kapsama.cameras.map((c) => `${c.name} ${fmtNum(c.band[0], 2)}–${fmtNum(c.band[1], 2)} m arasını görür`).join(", ") + "."
          : "Bu yana bakan etkin kamera yok (Ayarlar → Kameralar)."}
        {kapsama.mast_travel_m > 0 ? ` Direk ${fmtNum(kapsama.mast_travel_m, 2)} m kalkar.` : ""} Haritada turuncu kalın çizgi ve ok rafın
        önü (etiketlerin olduğu, robotun önünden geçtiği yüz); yeşil halka robotun durduğu yer, kırmızıysa robot oraya gidemez.
      </p>
      <ul>
        {kapsama.racks.map((k) => {
          const r = raflar.find((x) => x.id === k.rack_id);
          if (!r) return null;
          const gorulmeyen = k.levels.filter((l) => l.state === "yok").length;
          const kismi = k.levels.filter((l) => l.state === "kismi").length;
          const acik = duzenle?.id === r.id;
          const durus = duruslar.get(r.id);
          return (
            <li key={k.rack_id}>
              <div className="raf-kapsama-bas">
                <b>{k.code}</b>
                <small>
                  {r.levels} kat × {r.positions} göz · {fmtNum(r.base_height_m ?? 0, 2)}–{fmtNum((r.base_height_m ?? 0) + r.levels * r.level_height_m, 2)} m
                </small>
                <Badge tone={gorulmeyen ? "bad" : kismi ? "warn" : "ok"}>{gorulmeyen ? `${gorulmeyen} kat görülmüyor` : kismi ? `${kismi} kat kısmen` : "Hepsi görülüyor"}</Badge>
                {durus && durus.durum !== "bos" && <Badge tone="bad">Önüne gidilemez</Badge>}
              </div>
              {durus && durus.durum !== "bos" && (
                <p className="raf-uyari">
                  Robotun bu rafın önünde duracağı yer {durus.durum === "dolu" ? "bir duvara ya da rafa çok yakın" : "haritalanmamış alanda (duvarın arkasında)"}.{" "}
                  {durus.tersBos ? "Rafın önü ters yana bakıyor olmalı: “Ters çevir”e basın." : "Rafı haritada doğru yere oturtun ya da rafa uzaklığı azaltın."}
                </p>
              )}
              <ol className="raf-katlar" aria-label={`${k.code} katları`}>
                {[...k.levels].reverse().map((l) => (
                  <li
                    key={l.level}
                    className={`is-${l.state}`}
                    title={`${l.level}. kat (${fmtNum(l.lo, 2)}–${fmtNum(l.hi, 2)} m): ${KAT_DURUM[l.state]}${
                      l.seen_by?.length ? " · " + [...new Set(l.seen_by.map((g) => ad(g.camera) + (kapsama.mast_travel_m > 0 ? ` (direk ${fmtNum(g.mast_m, 2)} m)` : "")))].join(", ") : ""
                    }`}
                  >
                    <span>{l.level}</span>
                    <small>{l.state === "etiketsiz" ? "etiket yok" : l.seen_by?.length ? [...new Set(l.seen_by.map((g) => ad(g.camera)))].join(", ") : "görülmüyor"}</small>
                  </li>
                ))}
              </ol>
              {kapsama.mast_travel_m > 0 && k.mast_stops.length > 0 && (
                <p className="muted raf-direk">
                  Direk durakları: {k.mast_stops.map((d) => `${fmtNum(d.mast_m, 2)} m${d.levels.length ? ` (${d.levels.join(", ")}. kat)` : ""}`).join(" · ")}
                </p>
              )}
              {acik && duzenle ? (
                <div className="raf-duzenle">
                  <div className="raf-form">
                    <Field label="Kat yüksekliği">{(id) => <NumberInput id={id} value={duzenle.katYuk} unit="m" onChange={(v) => setDuzenle({ ...duzenle, katYuk: v })} />}</Field>
                  </div>
                  <EtiketBolgesi
                    hepsi={duzenle.etiketHepsi}
                    alt={duzenle.etiketAlt}
                    ust={duzenle.etiketUst}
                    varsayilan={[r.base_height_m ?? 0, (r.base_height_m ?? 0) + r.levels * duzenle.katYuk]}
                    onChange={(v) => setDuzenle({ ...duzenle, etiketHepsi: v.hepsi, etiketAlt: v.alt, etiketUst: v.ust })}
                  />
                  <div className="harita-dugme">
                    <Button size="sm" variant="primary" busy={mesgul} disabled={duzenle.katYuk <= 0 || (!duzenle.etiketHepsi && duzenle.etiketUst <= duzenle.etiketAlt)} onClick={kaydet}>
                      Kaydet
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setDuzenle(null)}>
                      Vazgeç
                    </Button>
                  </div>
                </div>
              ) : (
                operator && (
                  <div className="harita-dugme">
                    <Button
                      size="sm"
                      onClick={() =>
                        setDuzenle({
                          id: r.id,
                          katYuk: r.level_height_m,
                          etiketHepsi: r.label_min_m == null,
                          etiketAlt: r.label_min_m ?? k.zone[0],
                          etiketUst: r.label_max_m ?? k.zone[1],
                        })
                      }
                    >
                      Yükseklikler
                    </Button>
                    {ustune && (
                      <Button size="sm" onClick={() => ustune(r)}>
                        Üstüne raf ekle
                      </Button>
                    )}
                    {cevir && (
                      <Button size="sm" onClick={() => cevir(r)} title="Rafın önü duvara dönükse: ön çizgi yerinde kalır, ön öbür yana döner">
                        Ters çevir
                      </Button>
                    )}
                    {sil && (
                      <Button size="sm" variant="ghost" icon="trash" onClick={() => sil(r)}>
                        Sil
                      </Button>
                    )}
                  </div>
                )
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
