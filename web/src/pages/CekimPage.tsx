import { useEffect, useState } from "react";
import { api } from "../api";
import { TUNEL, cekimDegistir, ekranKaydiVar, indir, useCekim } from "../cekim";
import { fmtNum } from "../format";
import { useStore } from "../store";
import type { CekimBilgisi } from "../types";
import { Badge, Button, Card, Field, PageHead, Switch, TextInput, useInterval } from "../ui";

const KAYNAK: Record<string, string> = { on_kamera: "Ön kamera", derinlik: "Derinlik", derinlik_ham: "3B derinlik" };
const sure = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Video çekimi: arayüzü mp4'e, robotun kameralarını ve sürüş verisini Jetson'a kaydeder. */
export function CekimPage() {
  const c = useCekim();
  const can = useStore((s) => s.can);
  const operator = can("operator");
  const [veri, setVeri] = useState<CekimBilgisi | null>(null);
  const [, tazele] = useState(0);
  const ekran = ekranKaydiVar();
  const kayitta = c.basladi != null;

  const yenile = () => {
    if (operator) void api.cekim().then(setVeri).catch(() => {});
  };
  useEffect(yenile, [kayitta, operator]);
  useInterval(() => {
    tazele((n) => n + 1);
    if (kayitta || veri?.aktif) yenile();
  }, 1000);

  return (
    <main className="page">
      <PageHead
        title="Video çekimi"
        lead="Arayüzü ve robotun kameralarını aynı anda kaydeder. Kaydı başlatıp istediğiniz sayfaya geçin; her sayfada Shift + R başlatır ve bitirir."
        actions={
          <a className="btn" href="/api/cekim/bilgi.json" download>
            Robot bilgilerini indir
          </a>
        }
      />

      <Card
        title="Kayıt"
        aside={<Badge tone={kayitta ? "bad" : "neutral"}>{kayitta ? `Kayıtta ${sure((Date.now() - c.basladi!) / 1000)}` : "Hazır"}</Badge>}
      >
        {!ekran && (
          <div className="note warn">
            <p>
              <b>Bu adreste arayüz kaydedilemez.</b> Tarayıcı ekran kaydına yalnız localhost ya da https adreslerinde izin
              veriyor. Bilgisayarın terminalinde şunu çalıştırıp açık bırakın, sonra Chrome'da <code>http://localhost:8000</code>{" "}
              adresini açın:
            </p>
            <pre>{TUNEL}</pre>
          </div>
        )}
        <div className="cekim-form">
          <Field label="Çekimin adı">{(id) => <TextInput id={id} value={c.ad} disabled={kayitta} placeholder="ör. 3 QR, dış mekân" maxLength={60} onChange={(e) => useCekim.setState({ ad: e.target.value })} />}</Field>
          <Switch checked={c.arayuzSec && ekran} disabled={kayitta || !ekran} onChange={(v) => useCekim.setState({ arayuzSec: v })} label="Arayüz (mp4)" hint="Bu sekme, ekranın gerçek çözünürlüğünde, 60 kare/sn." />
          <Switch checked={c.hamSec} disabled={kayitta || !operator} onChange={(v) => useCekim.setState({ hamSec: v })} label="Robotun kameraları ve verisi" hint="Ön kamera, derinlik, raf kameraları, konum ve okunan kodlar. Jetson'da saklanır." />
          <Switch checked={c.imlec} disabled={kayitta || !ekran} onChange={(v) => useCekim.setState({ imlec: v })} label="Fare imleci görünsün" />
        </div>
        <div className="cekim-dugme">
          <Button variant={kayitta ? "danger" : "primary"} busy={c.mesgul} disabled={!operator || (!kayitta && !(c.arayuzSec && ekran) && !c.hamSec)} onClick={cekimDegistir}>
            {kayitta ? "Kaydı bitir" : "Kaydı başlat"}
          </Button>
          {veri?.aktif && (
            <span className="muted">
              Robotta {fmtNum(veri.aktif.mb, 0)} MB ·{" "}
              {Object.entries(veri.aktif.akislar)
                .map(([k, n]) => `${KAYNAK[k] ?? k} ${n} kare`)
                .join(" · ")}
              {veri.aktif.hata ? ` · ${veri.aktif.hata}` : ""}
            </span>
          )}
          {veri?.aktif && !kayitta && (
            <Button size="sm" onClick={() => void api.cekimBitir().then(yenile, yenile)}>
              Robottaki kaydı bitir
            </Button>
          )}
        </div>
        {!kayitta &&
          c.dosyalar.map((d) => (
            <p key={d.url} className="note">
              Son arayüz videosu: {d.w}×{d.h}, {sure(d.sure)}, {fmtNum(d.mb, 0)} MB.{" "}
              <button type="button" className="link" onClick={() => indir(d)}>
                Yeniden indir
              </button>
            </p>
          ))}
      </Card>

      <Card title="Robottaki çekimler">
        {veri && veri.liste.length > 0 ? (
          <ul className="cekim-liste">
            {veri.liste.map((k) => (
              <li key={k.id}>
                <b>{k.ad || "Adsız çekim"}</b>
                <span className="muted">
                  {k.yarim
                    ? "Yarım kaldı, dosyaları duruyor"
                    : `${sure(k.sure_s ?? 0)} · ${Object.entries(k.akislar ?? {})
                        .map(([a, v]) => `${KAYNAK[a] ?? a} ${fmtNum(v.fps, 0)} fps`)
                        .join(" · ")}${k.hata ? ` · ${k.hata}` : ""}`}
                </span>
                <code>{k.id}</code>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Henüz çekim yok.</p>
        )}
        <p className="muted">
          Mac'e indirip mp4'e çevirmek için proje klasöründe: <code>python3 araclar/cekim_indir.py</code>
        </p>
      </Card>
    </main>
  );
}
