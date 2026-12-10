/**
 * Kabin görünümü: forklift kabininden sürüyormuş gibi tam ekran sürüş.
 *
 * Kabin fotoğrafının (prototipler/kokpit) hareketli parçaları ayrı katmanlardır; her biri
 * gerçek bir işe bağlıdır:
 *   ön cam        robotun ön kamerası (RealSense), dönüşe göre bükülen renkli yol çizgileri,
 *                 ekran bilgileri
 *   yan camlar    koyu film: yanlara bakan canlı görüntü yok (katmanlar.py zemine işler)
 *   büyük ekran   radar: LiDAR çevre görünümü (sürüş sayfasındaki "Çevre" ile aynı)
 *   küçük ekran   QR okuyan raf kameraları (Pi); dokununca (K) görüntü sağdaki mafsallı
 *                 monitörde büyür, alt şeridine dokununca sıradaki kameraya geçer. Açılışta
 *                 sinyali olan ilkinden başlar; sinyal yoksa "SİNYAL YOK"
 *   sağ monitör   seçili raf kamerasının canlı akışı; yan camın önüne açılır, ön görüşü ve
 *                 kumandaları kapatmaz
 *   joystick      sürükle ya da W/A/S/D: yukarı seçili yöne, aşağı tersine gider; yanlar dönüş
 *                 (İLERİ'de aşağı = geri, GERİ'de aşağı = ileri; tek çubuk)
 *   yön seçici    GERİ · N · İLERİ (Q/E). N'de robot yürümez; hareket hâlinde ya da kol
 *                 tutulurken yalnız N'e geçilir
 *   hız düğmesi   HASSAS · NORMAL · HIZLI (V): elle sürüş hızının 1/3, 2/3, tamamı
 *   anahtar       ön camda renkli / derinlik görüntüsü
 *   mantar        acil dur; acil duruştayken basmak kaldırır (operatör)
 *   lambalar      STOP, ENGEL, YAVAŞ, LiDAR, HAZIR, BAĞLANTI (yalnız gösterge)
 *
 * Komutlar teleop'un ekran kumandası girişinden gider: basılı tutulmadıkça (sürükleme ya da
 * tuş) ölü adam anahtarı bırakılmış sayılır ve robot durur. Sürüş tuşlarıyla tarayıcının tam
 * ekranı açılmaz (geçiş anında tuş bırakma olayı kaybolabilir); F ya da düğmeyle açılır.
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { api } from "../../api";
import { CanliKamera } from "../../components/CanliKamera";
import { HaritaTuval } from "../../components/HaritaTuval";
import { MODE, fmtNum } from "../../format";
import { degisimCizimi, gidiyor, haritaTazele, hucreAlan, islenecekVar, sureYaz, useDegisimHucreleri, useHarita, useHaritalama } from "../../haritalama";
import { attempt, useStore } from "../../store";
import type { Teleop } from "../../teleop";
import type { CameraInfo, SavedMap, TeleopState } from "../../types";
import { useInterval } from "../../ui";
import Y from "./kabin-yerlesim.json";
import { SPEED_MODES } from "./prefs";
import { SurroundView } from "./SurroundView";
import type { SafetyCfg } from "./surroundings";
import { useFrontFrame, type FrameIntr } from "./useFrontFrame";
import "./kabin.css";

const IMG = `${import.meta.env.BASE_URL}kabin/`;
/** Görsel adreslerine eklenen içerik özeti: katmanlar yenilenince tarayıcı eskisini göstermez. */
const V = `?v=${Y.surum}`;
const FW = Y.foto.w;
const FH = Y.foto.h;
const SES_KEY = "depogoz.drive.kabinSes";

// Döner düğmelerin çentik açıları (0 = yukarı, saat yönü +); fotoğraftaki baskılara göre
// (yerleşim dosyasında: GERİ/N/İLERİ ve HASSAS/NORMAL/HIZLI sırasıyla).
const YON_ACI: Record<string, number> = { "-1": Y.yon.acilar[0], "0": Y.yon.acilar[1], "1": Y.yon.acilar[2] };
const HIZ_ACI = Y.hiz.acilar;
/** Panele basılı yazılar: [x, y, yazı, boy, basıklık, tür, değer] (fotoğraftaki bozuk baskının yerine). */
const YAZILAR = Y.yazilar as unknown as [number, number, string, number, number, "yon" | "hiz", number][];
const YON_AD: Record<string, string> = { "-1": "GERİ", "0": "BOŞ", "1": "İLERİ" };
export const KIP_AD = ["HASSAS", "NORMAL", "HIZLI"];

const LAMBA_AD = ["ACİL STOP", "ENGEL · DUR", "ENGEL · YAVAŞ", "LiDAR", "HAZIR", "BAĞLANTI"];
const LAMBA_RENK = ["255,40,30", "255,70,60", "255,150,30", "40,230,90", "60,255,110", "60,140,255"];

export const ONCAM = (() => {
  const xs = Y.oncam.map((p) => p[0]);
  const ys = Y.oncam.map((p) => p[1]);
  const x = Math.min(...xs);
  const y = Math.min(...ys);
  const w = Math.max(...xs) - x;
  const h = Math.max(...ys) - y;
  const clip = `polygon(${Y.oncam.map((p) => `${(((p[0] - x) / w) * 100).toFixed(3)}% ${(((p[1] - y) / h) * 100).toFixed(3)}%`).join(",")})`;
  return { x, y, w, h, clip };
})();

const MASKE_URL = `url("${IMG}oncam-maske.png${V}")`;
const ONCAM_MASKE = {
  maskImage: MASKE_URL,
  WebkitMaskImage: MASKE_URL,
  maskSize: "100% 100%",
  WebkitMaskSize: "100% 100%",
  maskRepeat: "no-repeat",
  WebkitMaskRepeat: "no-repeat",
} as const;

/**
 * Camın kenarı (SVG yolu, fotoğraf koordinatı): katman aracının uydurduğu dört köşe ve köşe
 * yarıçapları. Acil duruşun kırmızı çerçevesi bu yolu izler; önce dikdörtgen kutuya çiziliyordu,
 * yamuk camın yanlarında kesik görünüyordu.
 */
const CAM_YOLU = (() => {
  const g = Y.oncam_geometri;
  const k = g.koseler;
  const n = k.length;
  const nok = (i: number) => k[(i + n) % n];
  const teget = (i: number) => {
    const [px, py] = nok(i);
    const birim = (q: number[]) => {
      const dx = q[0] - px;
      const dy = q[1] - py;
      const l = Math.hypot(dx, dy);
      return [dx / l, dy / l];
    };
    const u1 = birim(nok(i - 1));
    const u2 = birim(nok(i + 1));
    const yari = Math.acos(Math.max(-1, Math.min(1, u1[0] * u2[0] + u1[1] * u2[1]))) / 2;
    const t = g.yaricap[i] / Math.tan(yari);
    return { a: [px + u1[0] * t, py + u1[1] * t], b: [px + u2[0] * t, py + u2[1] * t], r: g.yaricap[i] };
  };
  const T = k.map((_, i) => teget(i));
  const f = (v: number) => v.toFixed(1);
  let d = `M${f(T[0].b[0])} ${f(T[0].b[1])}`;
  for (let i = 1; i <= n; i++) {
    const c = T[i % n];
    d += `L${f(c.a[0])} ${f(c.a[1])}A${f(c.r)} ${f(c.r)} 0 0 1 ${f(c.b[0])} ${f(c.b[1])}`;
  }
  return `${d}Z`;
})();

type Kutu = { x: number; y: number; w: number; h: number };
const kutu = (b: Kutu) => ({ left: b.x, top: b.y, width: b.w, height: b.h });

/* ---------- dikdörtgeni fotoğraftaki ekran camına (dörtgen) oturtan matris ---------- */
type M3 = number[];
const adj = (m: M3): M3 => [
  m[4] * m[8] - m[5] * m[7], m[2] * m[7] - m[1] * m[8], m[1] * m[5] - m[2] * m[4],
  m[5] * m[6] - m[3] * m[8], m[0] * m[8] - m[2] * m[6], m[2] * m[3] - m[0] * m[5],
  m[3] * m[7] - m[4] * m[6], m[1] * m[6] - m[0] * m[7], m[0] * m[4] - m[1] * m[3],
];
const mm = (a: M3, b: M3): M3 => {
  const c: M3 = [];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) c[3 * i + j] = a[3 * i] * b[j] + a[3 * i + 1] * b[3 + j] + a[3 * i + 2] * b[6 + j];
  return c;
};
const mv = (m: M3, v: number[]) => [
  m[0] * v[0] + m[1] * v[1] + m[2] * v[2],
  m[3] * v[0] + m[4] * v[1] + m[5] * v[2],
  m[6] * v[0] + m[7] * v[1] + m[8] * v[2],
];
function taban(p: number[]): M3 {
  const m = [p[0], p[2], p[4], p[1], p[3], p[5], 1, 1, 1];
  const v = mv(adj(m), [p[6], p[7], 1]);
  return mm(m, [v[0], 0, 0, 0, v[1], 0, 0, 0, v[2]]);
}
function oturt(w: number, h: number, q: number[][]): string {
  const t = mm(taban([q[0][0], q[0][1], q[1][0], q[1][1], q[2][0], q[2][1], q[3][0], q[3][1]]), adj(taban([0, 0, w, 0, w, h, 0, h])));
  const n = t.map((x) => x / t[8]);
  return `matrix3d(${[n[0], n[3], 0, n[6], n[1], n[4], 0, n[7], 0, 0, 1, 0, n[2], n[5], 0, n[8]].join(",")})`;
}
// Büyük ekran: radar (LiDAR çevre görünümü). Küçük ekran: QR okuyan raf kameraları.
// İç boyutlar camın oranından: görüntü çekiştirilmeden oturur.
const oran = (q: number[][]) => Math.hypot(q[3][0] - q[0][0], q[3][1] - q[0][1]) / Math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]);
// Monitörün alt çerçevesindeki tuş şeridi: fotoğraftaki çerçevenin eğimine oturur.
const TUS_W = 900;
const TUS_H = 48;
const TUS_MATRIS = oturt(TUS_W, TUS_H, [
  [Y.radar[3][0] + 34, Y.radar[3][1] + 5],
  [Y.radar[2][0] - 66, Y.radar[2][1] + 5],
  [Y.radar[2][0] - 66, Y.radar[2][1] + 37],
  [Y.radar[3][0] + 30, Y.radar[3][1] + 37],
]);
const RADAR_W = 900;
const RADAR_H = Math.round(RADAR_W * oran(Y.radar));
const RADAR_MATRIS = oturt(RADAR_W, RADAR_H, Y.radar);
const QR_W = 400;
const QR_H = Math.round(QR_W * oran(Y.qr));
const QR_MATRIS = oturt(QR_W, QR_H, Y.qr);
/**
 * Sağdaki mafsallı monitör (büyütülmüş QR kamerası). Koyu yan camın önünde, sürücüye dönük durur:
 * sağ kenarı yakın olduğu için biraz büyüktür. Ön camın göstergelerine ve yön seçiciye değmez.
 * Küçük ekranda sahne yanlardan kırpıldığı için (bkz. olcekle) monitör daha dardır.
 */
const MON_W = 900;
const MON_H = 750;
const MON_MATRIS = oturt(MON_W, MON_H, [[1968, 212], [2712, 180], [2712, 812], [1968, 786]]);
const MON_MATRIS_DAR = oturt(MON_W, MON_H, [[1950, 306], [2560, 284], [2560, 802], [1950, 776]]);
const kapsa = (q: number[][]) => {
  const xs = q.map((p) => p[0]);
  const ys = q.map((p) => p[1]);
  return { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) };
};

/** Küçük ekranın altında, sıradaki kameraya geçiren şeridin yüksekliği (fotoğraf pikseli). */
const QR_SERIT = 62;

/** Ekranın köşesindeki büyüt / küçült işareti. */
function BuyutIsareti({ kucult }: { kucult: boolean }) {
  return (
    <svg className="kb-buyut" viewBox="0 0 24 24" aria-hidden="true">
      <path d={kucult ? "M20 4l-6 6M14 5v5h5M4 20l6-6M10 19v-5H5" : "M14 10l6-6M15 4h5v5M10 14l-6 6M9 20H4v-5"} />
    </svg>
  );
}

/** Monitörü yan duvara bağlayan mafsallı kol (fotoğraf koordinatı): duvar flanşı, boru, bilye. */
function MonitorKolu({ dar }: { dar: boolean }) {
  const x = dar ? 2330 : 2400;
  const ust = dar ? 780 : 790;
  return (
    <svg className="kb-mon-kol" viewBox={`0 0 ${FW} ${FH}`} aria-hidden="true">
      <defs>
        <linearGradient id="kb-kol-boru" x1="0" x2="1" y1="0" y2="0">
          <stop offset="0" stopColor="#0c0f0e" />
          <stop offset="0.32" stopColor="#59625e" />
          <stop offset="0.55" stopColor="#2c3230" />
          <stop offset="1" stopColor="#080a0a" />
        </linearGradient>
        <radialGradient id="kb-kol-bilye" cx="0.36" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#6d7772" />
          <stop offset="0.45" stopColor="#2a302e" />
          <stop offset="1" stopColor="#070908" />
        </radialGradient>
      </defs>
      <ellipse cx={x + 34} cy={958} rx={74} ry={26} fill="rgba(0,0,0,.45)" />
      <ellipse cx={x + 28} cy={946} rx={60} ry={21} fill="#171b1a" stroke="#4a534f" strokeWidth={2} />
      {[-40, -14, 14, 40].map((d, i) => (
        <circle key={d} cx={x + 28 + d} cy={i % 3 === 0 ? 946 : 958} r={4} fill="#79847e" stroke="#0a0c0b" strokeWidth={1.5} />
      ))}
      <path d={`M${x - 17} ${ust}L${x + 11} 940L${x + 45} 940L${x + 17} ${ust}Z`} fill="url(#kb-kol-boru)" />
      <circle cx={x + 28} cy={932} r={25} fill="url(#kb-kol-bilye)" />
      <circle cx={x + 1} cy={ust + 34} r={24} fill="url(#kb-kol-bilye)" />
    </svg>
  );
}

/** Döner düğme eğik panelde: dikeyi aç, döndür, yeniden bastır. */
const dondur = (b: { k: number; aci0: number }, aci: number) =>
  `scaleY(${b.k}) rotate(${aci - b.aci0}deg) scaleY(${1 / b.k})`;

/**
 * Ön camdaki yol çizgileri (prototiptekiyle aynı görünüm): alttan kırmızı → sarı → yeşil iki
 * kalın çizgi; üç çift kısa mesafe çizgisi; dönüşe göre bükülür. Mesafe çizgileri ve renk
 * geçişleri yerdeki gerçek mesafelerin görüntüdeki yerinde (23 Kasım).
 * Hareket varsa bükülme gerçek dönüş hızından, yerinde dururken kolun yatayından gelir.
 * Kamera önde olduğu için yalnız ileri giderken çizilir.
 *
 * Sürüş sayfasındaki "Ön görüş" kartı da bunu kullanır (`wdenBuk`: orada joystick yok, bükülme
 * her zaman gerçek dönüş hızından gelir).
 */
export function KabinYol({
  state,
  safety,
  yon,
  kol,
  durdu,
  wdenBuk = false,
  intr = null,
  derinlik = false,
}: {
  state: TeleopState | null;
  safety: SafetyCfg;
  yon: number;
  kol: { x: number; y: number };
  durdu: boolean;
  wdenBuk?: boolean;
  intr?: FrameIntr | null;
  derinlik?: boolean;
}) {
  const v = state?.v ?? 0;
  const w = state?.w ?? 0;
  const istenen = Math.abs(kol.y) > 0.05 ? Math.sign(yon * kol.y) : yon;
  const ileri = Math.abs(v) > 0.03 ? v > 0 : istenen > 0;
  if (durdu || yon === 0) return null;
  // Geri giderken de mesafe çizgileri kalır (önün mesafesi); yanında arka görüntü olmadığı yazar.
  // Bükülme (sağa +): kabinden sürülürken yalnız joystick'ten (anında, kararlı); robottaki
  // kolla sürülürken gerçek dönüş hızından. İkisini karıştırmak geçişte çizgiyi sağa-sola
  // titretiyordu (22 Kasım).
  const wMax = state?.limits?.turn || 1;
  const kabindenSurus = Math.abs(kol.x) > 0.01 || Math.abs(kol.y) > 0.01;
  const bukum = Math.max(-1.5, Math.min(1.5, kabindenSurus ? kol.x * 1.2 : state?.source === "kol" || wdenBuk ? (-w / wMax) * 1.5 : 0));
  // fotoğraf koordinatları (ön camın kaybolma noktası 1376, 418)
  const VX = 1376;
  const TABAN = 895;
  const T_YARI = 300;
  const U_YARI = 95;
  // Eşik çizgileri ve metreleri: kırmızı = dur, sarı = yavaşla (engel korumasının gerçek
  // eşikleri), yeşil = 2 m; tampondan itibaren. Yükseklikleri gerçek: yerdeki o mesafe kameranın
  // yeri, eğimi (Robot sayfası) ve iç parametreleriyle görüntüye izdüşürülür. Kameranın
  // göremediği kadar yakındaki eşik çizilmez. (Önce sabit yüksekliklerdeydi, 23 Kasım.)
  const proj = projector(safety, intr, derinlik);
  const front = safety.robot_length_m / 2;
  const yAt = (d: number) => proj(front + d, 0)?.[1] ?? null;
  const ham = [
    { renk: "rgba(255,80,60,.85)", d: safety.stop_distance_m },
    { renk: "rgba(255,200,70,.8)", d: safety.slow_distance_m },
    { renk: "rgba(90,230,130,.75)", d: 2 },
  ].map((m) => ({ ...m, y: yAt(m.d) }));
  const ust = ONCAM.y + 40;
  const gorunen = ham.filter((m): m is typeof m & { y: number } => m.y != null && m.y < TABAN - 4 && m.y > ust);
  // Çizgiler en uzak işarete kadar uzar (ufuk), yoksa eski yüksekliğinde biter.
  const UFUK = Math.max(ust, Math.min(594, ...gorunen.map((m) => m.y - 24)));
  const uOf = (y: number | null) => (y == null ? null : (TABAN - y) / (TABAN - UFUK));
  const kenar = (taraf: number) => {
    const x0 = VX + taraf * T_YARI;
    const x1 = VX + taraf * U_YARI + bukum * 170;
    const cx = VX + taraf * T_YARI * 0.55 + bukum * 40;
    return `M${x0} ${TABAN} Q${cx} ${(TABAN + UFUK) / 2} ${x1} ${UFUK}`;
  };
  // Renk geçişi de gerçek eşiklerde: dur eşiğine kadar kırmızı, yavaşla eşiğinde sarı.
  const kes = (u: number | null, yedek: number) => Math.max(0, Math.min(1, u ?? yedek));
  const uDur = kes(uOf(ham[0].y), 0);
  const uYavas = Math.max(uDur, kes(uOf(ham[1].y), 0.35));
  return (
    <>
    {!ileri && <span className="kb-yol-not">GERİ · ARKA GÖRÜNTÜ YOK</span>}
    <svg
      className="kb-yol"
      viewBox={`${ONCAM.x} ${ONCAM.y} ${ONCAM.w} ${ONCAM.h}`}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="kb-yol-renk" gradientUnits="userSpaceOnUse" x1="0" y1={TABAN} x2="0" y2={UFUK}>
          <stop offset="0" stopColor="rgba(255,80,60,.85)" />
          <stop offset={uDur} stopColor="rgba(255,80,60,.85)" />
          <stop offset={uYavas} stopColor="rgba(255,200,70,.75)" />
          <stop offset="1" stopColor="rgba(90,230,130,.55)" />
        </linearGradient>
      </defs>
      {[-1, 1].map((t) => (
        <path key={t} d={kenar(t)} fill="none" stroke="url(#kb-yol-renk)" strokeWidth={5} strokeLinecap="round" />
      ))}
      {gorunen.map(({ y, renk, d }) => {
        const u = (TABAN - y) / (TABAN - UFUK);
        const kay = bukum * 170 * u * u;
        const yari = T_YARI + (U_YARI - T_YARI) * u;
        const sol = VX - yari + kay;
        const sag = VX + yari + kay;
        const yazi = `${fmtNum(d, d < 1 ? 2 : 1)} m`;
        return (
          <g key={d}>
            <path d={`M${sol} ${y} H${sol + 40} M${sag} ${y} H${sag - 40}`} stroke={renk} strokeWidth={4} strokeLinecap="round" />
            <text x={sag + 14} y={y + 8} className="kb-yol-metre" fill={renk}>
              {yazi}
            </text>
            <text x={sol - 14} y={y + 8} className="kb-yol-metre" fill={renk} textAnchor="end">
              {yazi}
            </text>
          </g>
        );
      })}
    </svg>
    </>
  );
}

/**
 * Robot eksenindeki yer noktasını (ileri X, sol Y; m) ön camdaki fotoğraf koordinatına çevirir.
 * Kameranın yeri ve eğimi ayarlardan, iç parametreleri gelen kareden; kare `object-fit: cover`
 * ile ön cama yerleştiği için aynı kırpma uygulanır. Kamera görmüyorsa (arkasında) null.
 */
export function projector(safety: SafetyCfg, intr: FrameIntr | null, derinlik: boolean) {
  const cam = safety.cam ?? { x: 0.2, y: 0, z: 0.3, pitch: 0 };
  // Kareden bilgi gelmezse D435'in kâğıt üstündeki görüş açıları (renkli 69°×42°, derinlik 87°×58°)
  const [hf, vf] = derinlik ? [87, 58] : [69, 42];
  const I = intr ?? {
    fx: 0.5 / Math.tan((hf * Math.PI) / 360),
    fy: 0.5 / Math.tan((vf * Math.PI) / 360),
    cx: 0.5,
    cy: 0.5,
    w: 16,
    h: 9,
  };
  const sc = Math.max(ONCAM.w / I.w, ONCAM.h / I.h);
  const ox = ONCAM.x + (ONCAM.w - I.w * sc) / 2;
  const oy = ONCAM.y + (ONCAM.h - I.h * sc) / 2;
  const p = (cam.pitch * Math.PI) / 180;
  const cp = Math.cos(p);
  const sp = Math.sin(p);
  return (X: number, Y: number): [number, number] | null => {
    const dx = X - cam.x;
    const dy = Y - cam.y;
    const dz = -cam.z;
    const zc = cp * dx - sp * dz; // kameranın bakış yönünde uzaklık
    if (zc < 0.05) return null;
    const yc = -sp * dx - cp * dz; // görüntüde aşağı
    const xc = -dy; // görüntüde sağ
    const u = (I.cx + (I.fx * xc) / zc) * I.w;
    const vv = (I.cy + (I.fy * yc) / zc) * I.h;
    return [ox + u * sc, oy + vv * sc];
  };
}

/* ---------- kısa mekanik sesler (WebAudio; kapatılabilir) ---------- */
let ac: AudioContext | null = null;
function tik(acik: boolean, guc = 0.5, frek = 2400) {
  if (!acik) return;
  try {
    ac ??= new AudioContext();
    if (ac.state === "suspended") void ac.resume();
    const n = Math.floor(ac.sampleRate * 0.04);
    const buf = ac.createBuffer(1, n, ac.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 6;
    const src = ac.createBufferSource();
    src.buffer = buf;
    const bp = ac.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.value = frek;
    bp.Q.value = 1.4;
    const g = ac.createGain();
    g.gain.value = guc * 0.8;
    src.connect(bp).connect(g).connect(ac.destination);
    src.start();
  } catch {
    /* ses yoksa sessiz geç */
  }
}

function readSes(): boolean {
  try {
    return localStorage.getItem(SES_KEY) !== "0";
  } catch {
    return true;
  }
}

export function Kabin({
  state,
  link,
  safety,
  teleop,
  canDrive,
  scale,
  onScale,
  onClose,
  scan,
  lidar,
}: {
  state: TeleopState | null;
  link: { ok: boolean; error?: string };
  safety: SafetyCfg;
  teleop: Teleop;
  scan: { current: number[] };
  lidar: { x: number; y: number };
  canDrive: boolean;
  scale: number;
  onScale: (v: number) => void;
  onClose: () => void;
}) {
  const can = useStore((s) => s.can);
  const kap = useRef<HTMLDivElement>(null);
  const sahne = useRef<HTMLDivElement>(null);
  const tuval = useRef<HTMLDivElement>(null);
  const joyImg = useRef<HTMLImageElement>(null);
  // Yön ve görüntü türü sunucuda: robottaki kol (○/□, L2) ile ortak; ikisi de değiştirir.
  const yon = state?.gear ?? 0;
  const derinlik = state?.front_view === "depth";
  const [ses, setSes] = useState(readSes);
  const [fs, setFs] = useState(false);
  const [portrait, setPortrait] = useState(() => !!window.matchMedia?.("(orientation: portrait)").matches);
  const [mesaj, setMesaj] = useState<{ t: string; n: number } | null>(null);
  const [saat, setSaat] = useState("");
  const [cams, setCams] = useState<CameraInfo[]>([]);
  const [kare, setKare] = useState(0);
  const [qrSira, setQrSira] = useState<number | null>(null); // küçük ekrandaki kamera
  const [qrBuyuk, setQrBuyuk] = useState(false); // sağdaki mafsallı monitör açık mı
  const [dar, setDar] = useState(false); // sahne küçük ekran için kırpıldı
  const [cevir, setCevir] = useState(false);
  const [kol, setKol] = useState({ x: 0, y: 0 });

  const view = derinlik ? "depth" : "color";
  const hasDepth = !!state?.depth;
  const { src, lost, fps, intr } = useFrontFrame(view, hasDepth, 1280);
  const mode = state?.mode ?? "offline";
  const estop = mode === "estop";
  const blocked = !canDrive || !link.ok || estop || mode === "offline";
  const kip = Math.max(0, SPEED_MODES.findIndex((m) => Math.abs(m.scale - scale) < 1e-6));
  const level = state?.safety?.level ?? "off";
  const busyElsewhere = !!state?.holder && !state.control;

  // döngünün okuduğu güncel değerler
  const canli = useRef<{ yon: number; blocked: boolean; ses: boolean; v: number; kol: [number, number] | null; oto: [number, number] | null }>({ yon, blocked, ses, v: 0, kol: null, oto: null });
  // Otonomda kol robotun yaptığını gösterir: ileri hız ve dönüş (komut göndermez).
  const oto: [number, number] | null =
    state?.mode === "auto" ? [Math.max(-1, Math.min(1, -(state.w ?? 0) / 0.8)), Math.max(-1, Math.min(1, (state.v ?? 0) / 0.2))] : null;
  canli.current = { yon, blocked, ses, v: state?.v ?? 0, kol: state?.pad_stick ?? null, oto };
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  const goster = (t: string) => setMesaj({ t, n: performance.now() });

  /* ---------- haritalama (büyük ekran) ---------- */
  const harita = useHaritalama();
  const hDurum = harita.durum;
  const hCiziyor = hDurum?.state === "calisiyor";
  const hAcik = hCiziyor || hDurum?.state === "bitiriliyor";
  const [radarMod, setRadarMod] = useState<"radar" | "harita">(() => (useHarita.getState().durum?.state === "calisiyor" ? "harita" : "radar"));
  const [hBitirSor, setHBitirSor] = useState(false);
  const [secim, setSecim] = useState(false);
  const hIzliyor = hDurum?.state === "izliyor";
  const nav = hDurum?.nav;
  const yolda = gidiyor(hDurum);
  const [hedefArmed, setHedefArmed] = useState(false);
  const [hedefTaslak, setHedefTaslak] = useState<{ hedef: [number, number]; yol: [number, number][]; boy: number; yaw?: number; near?: [number, number]; why?: string } | null>(null);
  const hedefModu = hedefArmed && hIzliyor && !!hDurum?.located && !yolda;
  // Robotun öğrendikleri (yeni alan, kalkan / yeni engel): haritada çizilir, İŞLE ile haritaya yazılır.
  const degisim = hIzliyor ? (hDurum?.changes ?? null) : null;
  const degisimHucre = useDegisimHucreleri(hIzliyor ? hDurum?.map?.id : undefined, degisim?.version);
  const [isleSor, setIsleSor] = useState(false);
  useEffect(() => {
    if (yolda || !hIzliyor) {
      setHedefArmed(false);
      setHedefTaslak(null);
    }
    if (yolda) setRadarMod("harita");
  }, [yolda, hIzliyor]);
  // Kaydedince ya da harita açılınca ekran haritaya geçer.
  useEffect(() => {
    if (hIzliyor) {
      setRadarMod("harita");
      setSecim(false);
    }
  }, [hIzliyor]);
  // Varış / durma haberi
  const navOnce = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (navOnce.current && (navOnce.current === "gidiyor" || navOnce.current === "bekliyor") && (nav?.state === "vardi" || nav?.state === "durdu")) goster(nav.message.split(";")[0]);
    navOnce.current = nav?.state;
  }, [nav?.state]); // eslint-disable-line react-hooks/exhaustive-deps
  const hedefSec = async (x: number, y: number, yaw?: number) => {
    try {
      const p = await api.mappingPlan(x, y);
      setHedefTaslak({ hedef: [x, y], yol: p.path, boy: p.length_m, yaw, near: p.near ?? undefined, why: p.why });
    } catch (e) {
      setHedefTaslak(null);
      goster((e as Error).message);
    }
  };
  // Harita seçme ekranı: açık harita yokken ya da HARİTA tuşuna ikinci kez basınca.
  const [kayitli, setKayitli] = useState<SavedMap[] | null>(null);
  const [aciliyor, setAciliyor] = useState<string | null>(null);
  const secimAc = () => {
    setRadarMod("harita");
    setSecim(true);
    api.maps().then(setKayitli).catch((e) => goster((e as Error).message));
  };
  const haritaAc = async (id: string | null) => {
    setAciliyor(id ?? "oto");
    try {
      await api.mappingTrack(id);
      setSecim(false);
      goster(id ? "Harita açıldı" : "Robotun bulunduğu harita açıldı");
    } catch (e) {
      goster((e as Error).message);
    } finally {
      setAciliyor(null);
      haritaTazele();
    }
  };
  const haritaYap = async (is: () => Promise<unknown>, tamam: string) => {
    setHBitirSor(false);
    setIsleSor(false);
    try {
      await is();
      goster(tamam);
    } catch (e) {
      goster((e as Error).message);
    } finally {
      haritaTazele();
    }
  };
  const ekranNotu: { metin: string; ton: "warn" | "bad" } | null =
    hCiziyor && hDurum?.warnings?.[0]
      ? hDurum.warnings[0]
      : hIzliyor && hDurum?.lost
        ? { metin: "Konum kayboldu", ton: "bad" }
        : hIzliyor && !hDurum?.located
          ? { metin: hDurum?.message ?? "Konum aranıyor", ton: "warn" }
          : yolda && nav?.state === "bekliyor"
            ? { metin: nav.message, ton: "warn" }
            : hBitirSor
              ? { metin: `${fmtNum(hDurum?.distance_m ?? 0, 1)} m harita kaydedilsin mi?`, ton: "warn" }
              : isleSor && degisim
                ? {
                    metin: `Haritaya işlensin mi? Yeni alan ${hucreAlan(degisim.extended ?? 0)}`,
                    ton: "warn",
                  }
              : hedefTaslak
                ? hedefTaslak.near
                  ? { metin: `Yol yok: ${hedefTaslak.why} · en yakın noktadan bakar · GİT`, ton: "warn" }
                  : { metin: `${fmtNum(hedefTaslak.boy, 1)} m yol · GİT ile başlar`, ton: "warn" }
                : hedefModu
                  ? { metin: "Haritada hedefe dokunun ya da BAŞA DÖN", ton: "warn" }
                  : null;
  type Tus = { ad: string; is?: () => void; basili?: boolean; kapali?: boolean; ton?: string; isik?: string };
  const oper = can("operator");
  const radarTus: Tus = { ad: "RADAR", basili: radarMod === "radar", isik: radarMod === "radar" ? "kehribar" : undefined, is: () => (setSecim(false), setRadarMod("radar")) };
  const haritaTus: Tus = { ad: "HARİTA", basili: radarMod === "harita", isik: radarMod === "harita" ? "kehribar" : undefined, is: () => {
    if (hCiziyor || yolda) return setRadarMod("harita");
    if (!hIzliyor) return secimAc();
    if (radarMod === "harita") return secim ? setSecim(false) : secimAc();
    setSecim(false);
    setRadarMod("harita");
  } };
  const BOS: Tus = { ad: "" };
  const tuslarListe: Tus[] = isleSor
    ? [
        { ad: "İŞLE", ton: "yesil", isik: "yesil", is: () => void haritaYap(() => api.mapChangesApply(hDurum!.map!.id), "Haritaya işlendi") },
        { ad: "VAZGEÇ", is: () => setIsleSor(false) },
        BOS,
        BOS,
      ]
    : hBitirSor
    ? [
        { ad: "KAYDET", ton: "yesil", isik: "yesil", is: () => void haritaYap(() => api.mappingFinish(), "Harita kaydediliyor") },
        { ad: "DEVAM", is: () => setHBitirSor(false) },
        { ad: "SİL", ton: "kirmizi", is: () => void haritaYap(() => api.mappingCancel(), "Çizilen harita silindi") },
        BOS,
      ]
    : hedefTaslak
      ? [
          { ad: "GİT", ton: "yesil", isik: "yesil", is: () => void haritaYap(() => api.mappingGoto(...hedefTaslak.hedef, hedefTaslak.yaw), "Otonom gidiş başladı") },
          { ad: "VAZGEÇ", is: () => (setHedefTaslak(null), setHedefArmed(false)) },
          BOS,
          BOS,
        ]
      : yolda
        ? [radarTus, haritaTus, BOS, { ad: "DUR", ton: "kirmizi", isik: "kirmizi", kapali: !oper, is: () => void haritaYap(() => api.mappingStop(), "Otonom gidiş durduruldu") }]
        : hedefModu
          ? [radarTus, haritaTus, { ad: "BAŞA DÖN", is: () => void hedefSec(0, 0, 0) }, { ad: "VAZGEÇ", is: () => setHedefArmed(false) }]
        : [
            radarTus,
            haritaTus,
            hCiziyor
              ? { ad: "BİTİR", ton: "kirmizi", isik: "kirmizi", kapali: !oper, is: () => setHBitirSor(true) }
              : {
                  ad: "HARİTALA",
                  kapali: !oper || hAcik || !state?.lidar,
                  is: () => {
                    setRadarMod("harita");
                    void haritaYap(() => api.mappingStart("birlikte"), "Haritalama başladı");
                  },
                },
            {
              ad: "OTONOM",
              basili: hedefModu,
              isik: hedefModu ? "yesil" : undefined,
              kapali: !oper || hAcik || !state?.lidar,
              is: () => {
                setRadarMod("harita");
                if (hedefArmed) return setHedefArmed(false);
                setHedefArmed(true);
                setSecim(false);
                if (!hIzliyor) void haritaAc(null);
              },
            },
          ];
  useEffect(() => {
    if (!mesaj) return;
    const id = window.setTimeout(() => setMesaj(null), 1800);
    return () => window.clearTimeout(id);
  }, [mesaj]);


  /* ---------- ölçek: fotoğrafı alana sığdır; kısa ekranda koltuğu ve kenarları kırp ---------- */
  useEffect(() => {
    const el = kap.current;
    if (!el) return;
    const olcekle = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      setDar(h < 520);
      const g = h < 520 ? { x: 420, y: 150, w: 2160, h: 1220 } : { x: 0, y: 0, w: FW, h: FH };
      const f = Math.min(w / g.w, h / g.h);
      if (sahne.current) {
        sahne.current.style.width = `${Math.round(g.w * f)}px`;
        sahne.current.style.height = `${Math.round(g.h * f)}px`;
      }
      if (tuval.current) tuval.current.style.transform = `scale(${f}) translate(${-g.x}px,${-g.y}px)`;
    };
    olcekle();
    const ro = new ResizeObserver(olcekle);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  /* ---------- sürüş girişi: sürükleme + tuşlar → joystick → teleop ---------- */
  const joy = useRef({ hx: 0, hy: 0, x: 0, y: 0, drag: null as null | { id: number; x0: number; y0: number; r: number } });
  const tuslar = useRef(new Set<string>());

  useEffect(() => {
    teleop.keyDrive = false; // W/A/S/D'yi kabin yorumlar (yön seçici, gaz/fren)
    teleop.driveEnabled = true; // bu tarayıcıdan sürüş yalnız kabin açıkken
    let raf = 0;
    let onceki = performance.now();
    let uyari = 0;
    let yayin = 0;
    let son = { x: 0, y: 0 };
    const dongu = (t: number) => {
      const dt = Math.min(0.05, (t - onceki) / 1000);
      onceki = t;
      const j = joy.current;
      const c = canli.current;
      // klavye hedefi (sürükleme yoksa)
      let yerel = !!j.drag;
      if (!j.drag) {
        const k = tuslar.current;
        let x = (k.has("KeyD") || k.has("ArrowRight") ? 1 : 0) - (k.has("KeyA") || k.has("ArrowLeft") ? 1 : 0);
        let y = (k.has("KeyW") || k.has("ArrowUp") ? 1 : 0) - (k.has("KeyS") || k.has("ArrowDown") ? 1 : 0);
        if (c.blocked) x = y = 0;
        if (x && y) y *= 0.6; // virajda yavaşla, tam dön (arayüzdeki klavyeyle aynı)
        yerel = x !== 0 || y !== 0;
        if (!yerel && c.oto) {
          j.hx = c.oto[0];
          j.hy = c.oto[1];
        } else if (yerel || !c.kol) {
          j.hx = x;
          j.hy = y;
        } else {
          // Robottaki kolla sürülüyor: ekrandaki joystick kolun çubuğunu izler (yalnız gösterir,
          // komut göndermez).
          j.hx = c.kol[0];
          j.hy = c.kol[1];
        }
      }
      const yum = 1 - Math.exp(-dt * (j.drag ? 40 : 16));
      j.x += (j.hx - j.x) * yum;
      j.y += (j.hy - j.y) * yum;
      if (Math.abs(j.x) < 0.002) j.x = 0;
      if (Math.abs(j.y) < 0.002) j.y = 0;
      if (joyImg.current) {
        // Kol yukarıdan bakılarak görülüyor: ileri itilince uzaklaşıp kısalır; geri çekilince
        // sürücüye doğru yatar, yine kısalır ve topuzu yaklaştığı için hafif büyür. (Önceden
        // geri çekince yukarı uzuyordu, 22 Kasım.)
        const ileri = Math.max(0, j.y);
        const geri = Math.max(0, -j.y);
        const sy = 1 - 0.12 * ileri - 0.2 * geri;
        const sx = 1 - 0.02 * ileri + 0.05 * geri;
        joyImg.current.style.transform = `rotate(${(j.x * 13).toFixed(2)}deg) scale(${sx.toFixed(3)},${sy.toFixed(3)})`;
      }
      // tutuluyor mu: sürükleme ya da sürüş tuşu (ölü adam anahtarı)
      const tutuluyor = !c.blocked && yerel;
      if (tutuluyor) {
        // yukarı: seçili yöne; aşağı: tersine (İLERİ'de geri, GERİ'de ileri)
        teleop.stick = { v: c.yon * j.y, w: c.yon === 0 ? 0 : -j.x, active: true };
        if (c.yon === 0 && (Math.abs(j.y) > 0.3 || Math.abs(j.x) > 0.3) && t - uyari > 2500) {
          uyari = t;
          setMesaj({ t: "YÖN BOŞTA · önce İLERİ ya da GERİ seçin (Q/E)", n: t });
        }
      } else if (teleop.stick.active) {
        teleop.stick = { v: 0, w: 0, active: false };
      }
      // yol çizgileri için kolun yerini ~15 Hz yayınla
      if (t - yayin > 66 && (Math.abs(j.x - son.x) > 0.01 || Math.abs(j.y - son.y) > 0.01)) {
        yayin = t;
        son = { x: j.x, y: j.y };
        setKol(son);
      }
      raf = requestAnimationFrame(dongu);
    };
    raf = requestAnimationFrame(dongu);
    return () => {
      cancelAnimationFrame(raf);
      teleop.driveEnabled = false;
      teleop.stick = { v: 0, w: 0, active: false };
    };
  }, [teleop]);

  /* ---------- kumanda eylemleri ---------- */
  const yonDegistir = (adim: number) => {
    if (estop) return goster("ACİL DURUŞ ETKİN");
    if (!canDrive) return goster("Sürmek için operatör yetkisi gerekir");
    const y = Math.max(-1, Math.min(1, yon + adim));
    if (y === yon) return tik(ses, 0.15, 900);
    // Sürerken de değişir; sunucu robotu ivme sınırıyla yavaşlatıp çevirir (23 Kasım).
    teleop.setGear(y);
    tik(ses, 0.6, 2100);
    goster(`YÖN · ${YON_AD[String(y)]}`);
  };
  const kipDegistir = (adim: number) => {
    const k = kip + adim;
    if (k < 0 || k > 2) return tik(ses, 0.15, 900);
    onScale(SPEED_MODES[k].scale);
    tik(ses, 0.5, 2400);
    goster(`HIZ KADEMESİ · ${KIP_AD[k]}`);
  };
  const gorunumDegistir = () => {
    if (!hasDepth) return goster("ÖN KAMERA BAĞLI DEĞİL");
    teleop.setView(derinlik ? "color" : "depth");
    tik(ses, 0.7, 1800);
    goster(derinlik ? "ÖN CAM · RENKLİ" : "ÖN CAM · DERİNLİK");
  };
  const mantar = () => {
    if (!estop) {
      teleop.estop();
      void attempt(() => api.estop("Kabinden acil dur"));
      tik(ses, 0.9, 1200);
      return;
    }
    if (!can("operator")) return goster("Acil duruşu kaldırmak için operatör yetkisi gerekir");
    setCevir(true);
    tik(ses, 0.5, 1500);
    window.setTimeout(() => {
      setCevir(false);
      void attempt(() => api.estopReset());
    }, 300);
  };
  const qrSonraki = (adim = 1) => {
    if (!cams.length) return goster("TANIMLI RAF KAMERASI YOK");
    const i = ((qrSira ?? -adim) + adim + cams.length) % cams.length;
    setQrSira(i);
    tik(ses, 0.4, 2800);
    goster(`${cams[i].name}${cams[i].online ? "" : " · SİNYAL YOK"}`);
  };
  const qrBuyut = () => {
    if (!cams.length) return goster("TANIMLI RAF KAMERASI YOK");
    setQrBuyuk(!qrBuyuk);
    tik(ses, 0.6, qrBuyuk ? 1500 : 2000);
  };
  const tamEkran = () => {
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
    else void kap.current?.parentElement?.requestFullscreen?.().catch(() => {});
  };

  const kipRef = useRef(kip);
  kipRef.current = kip;
  const eylem = useRef({ yonDegistir, kipDegistir, gorunumDegistir, tamEkran, qrBuyut, qrBuyuk });
  eylem.current = { yonDegistir, kipDegistir, gorunumDegistir, tamEkran, qrBuyut, qrBuyuk };

  /* ---------- klavye, odak kaybı, tam ekran, yön ---------- */
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const SURUS = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"]);
    const down = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (el && ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName)) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (SURUS.has(e.code)) {
        e.preventDefault();
        tuslar.current.add(e.code);
        return;
      }
      if (e.repeat) return;
      const a = eylem.current;
      if (e.key === "Escape") {
        // Esc önce büyütülmüş kamerayı kapatır, sonra kabinden çıkar.
        if (a.qrBuyuk) a.qrBuyut();
        else closeRef.current();
      } else if (e.code === "KeyK") a.qrBuyut();
      else if (e.code === "KeyQ") a.yonDegistir(-1);
      else if (e.code === "KeyE") a.yonDegistir(1);
      else if (e.code === "KeyV") a.kipDegistir(kipRef.current >= 2 ? -2 : 1);
      else if (e.code === "KeyL") a.gorunumDegistir();
      else if (e.code === "KeyF") a.tamEkran();
    };
    const up = (e: KeyboardEvent) => tuslar.current.delete(e.code);
    const birak = () => {
      tuslar.current.clear();
      joy.current.drag = null;
      joy.current.hx = joy.current.hy = 0;
    };
    const onFs = () => setFs(!!document.fullscreenElement);
    const mq = window.matchMedia?.("(orientation: portrait)");
    const onOrient = () => setPortrait(!!mq?.matches);
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("blur", birak);
    document.addEventListener("visibilitychange", birak);
    document.addEventListener("fullscreenchange", onFs);
    mq?.addEventListener?.("change", onOrient);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", birak);
      document.removeEventListener("visibilitychange", birak);
      document.removeEventListener("fullscreenchange", onFs);
      mq?.removeEventListener?.("change", onOrient);
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
    };
  }, []);
  /* ---------- raf kameraları ve saat ---------- */
  const kameralar = () =>
    api
      .cameras()
      .then((d) => {
        const liste = d.cameras.filter((c) => c.enabled);
        setCams(liste);
        // İlk açılışta sinyali olan ilk kameradan başla.
        setQrSira((s) => (s != null && s < liste.length ? s : liste.length ? Math.max(0, liste.findIndex((c) => c.online)) : null));
      })
      .catch(() => {});
  useEffect(() => void kameralar(), []);
  useInterval(() => {
    setKare((n) => n + 1);
    if (kare % 5 === 4) void kameralar();
  }, 1200);
  useInterval(() => {
    const d = new Date();
    const iki = (n: number) => String(n).padStart(2, "0");
    setSaat(`${iki(d.getHours())}:${iki(d.getMinutes())}:${iki(d.getSeconds())}`);
  }, 1000);

  /* ---------- joystick sürükleme ---------- */
  const JOY_G = 150;
  const joyAlan = { x: Y.joystick.px - JOY_G / 2, y: Y.joystick.y - 12, w: JOY_G, h: Y.joystick.py - Y.joystick.y + 100 };
  const joyDown = (e: ReactPointerEvent<HTMLButtonElement>) => {
    if (blocked) return goster(estop ? "ACİL DURUŞ ETKİN" : !canDrive ? "Sürmek için operatör yetkisi gerekir" : "ROBOT BAĞLANTISI YOK");
    try {
      e.currentTarget.setPointerCapture(e.pointerId);
    } catch {
      /* yoksay */
    }
    const r = e.currentTarget.getBoundingClientRect();
    joy.current.drag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, r: 90 * (r.width / JOY_G) };
    tik(ses, 0.2, 1600);
  };
  const joyMove = (e: ReactPointerEvent<HTMLButtonElement>) => {
    const d = joy.current.drag;
    if (!d || e.pointerId !== d.id) return;
    let x = (e.clientX - d.x0) / d.r;
    let y = -(e.clientY - d.y0) / d.r;
    const m = Math.hypot(x, y);
    if (m > 1) {
      x /= m;
      y /= m;
    }
    joy.current.hx = x;
    joy.current.hy = y;
  };
  const joyUp = () => {
    joy.current.drag = null;
    joy.current.hx = joy.current.hy = 0;
  };

  /* ---------- lambalar (gerçek durum) ---------- */
  const lat = teleop.latencyMs;
  const ariza = !!state?.drive_fault;
  const gucKesik = !!state?.motor_power_cut && !ariza;
  // Geri gidiyor mu: vitese değil gerçek gidişe bakılır (İLERİ'de S'ye basmak da, GERİ'de W'ye
  // basmak da geri gitmektir). Hareket yoksa kolun istediği yön.
  const geriGidis = Math.abs(state?.v ?? 0) > 0.03 ? (state?.v ?? 0) < 0 : yon * kol.y < -0.05;
  const lamba: { acik: boolean; yanson?: boolean; deger: string }[] = [
    {
      acik: estop || ariza || gucKesik,
      yanson: estop || ariza || gucKesik,
      deger: estop ? state?.estop_reason ?? "etkin" : ariza ? "sürücü arızası" : gucKesik ? "motor gücü kesik" : "kapalı",
    },
    // Sağ üst kırmızı: engel yüzünden durma ya da geri gidiş (yanıp söner).
    {
      acik: level === "stop" || geriGidis,
      yanson: true,
      deger: level === "stop" ? `${fmtNum(state?.safety?.front_m ?? 0, 2)} m` : geriGidis ? "geri gidiyor" : "yok",
    },
    // Sarı: engel yüzünden yavaşlama. Geri giderken yanmaz ("arka görülmüyor" geri gidişin
    // olağan hâli; geri gidişi sağ üstteki kırmızı gösterir).
    {
      acik: level === "slow" && !geriGidis,
      deger: level === "slow" && !geriGidis ? `${fmtNum(state?.safety?.front_m ?? 0, 2)} m` : "yok",
    },
    { acik: !!state?.lidar, deger: state?.lidar ? "bağlı" : "bağlı değil" },
    { acik: link.ok && !estop && mode !== "offline" && yon !== 0, deger: yon === 0 ? "yön boşta" : "hazır" },
    { acik: link.ok, yanson: link.ok && lat != null && lat > 250, deger: link.ok ? (lat != null ? `${lat} ms` : "bağlı") : "yok" },
  ];

  const v = state?.v ?? 0;
  const w = state?.w ?? 0;
  const kaynak = state?.mode === "auto" ? "OTONOM" : state?.source === "kol" ? "ROBOTTAKİ KOL" : state?.source === "web" ? "ARAYÜZ" : "—";
  const goruntuVar = hasDepth && !!src && !lost;
  const qrCam = qrSira != null ? cams[qrSira] : undefined;
  // Küçük ekranın dokunma alanı: üstü büyütür, birden çok kamera varsa alt şeridi sıradakine geçer.
  const qrKutu = kapsa(Y.qr);
  const qrAlan = cams.length > 1 ? { ...qrKutu, h: qrKutu.h - QR_SERIT } : qrKutu;

  return (
    <div className="kabin" role="dialog" aria-modal="true" aria-label="Kabin görünümü: tam ekran sürüş">
      <div className="kb-kap" ref={kap}>
        <div className="kb-sahne" ref={sahne}>
          <div className="kb-tuval" ref={tuval}>
            <img className="kb-zemin" src={`${IMG}zemin.jpg${V}`} alt="" draggable={false} />

            {/* ön cam = ön kamera ekranı */}
            {/* Cam şekli fotoğraftaki yeşilden çıkarılmış yumuşak kenarlı maske: yuvarlak alt
                köşelere oturur, silecekler de görüntünün altında kalır. */}
            <div className="kb-oncam" style={{ ...kutu(ONCAM), ...ONCAM_MASKE }}>
              {goruntuVar ? (
                <>
                  <img src={src} alt={derinlik ? "Robotun önü, derinlik görüntüsü" : "Robotun önü, renkli kamera"} />
                  <KabinYol state={state} safety={safety} yon={yon} kol={kol} durdu={estop} intr={intr} derinlik={derinlik} />
                </>
              ) : (
                <p className="kb-sinyal">
                  {!hasDepth ? "ÖN KAMERA BAĞLI DEĞİL" : src ? "GÖRÜNTÜ KESİLDİ · YENİDEN BAĞLANIYOR" : "GÖRÜNTÜ BEKLENİYOR"}
                </p>
              )}
              <i className="kb-tarama" />
              <i className="kb-yansima" />
              <div className="kb-osd">
                <div className="kb-osd-ust">
                  <span className="kb-canli">
                    <i className={goruntuVar ? "kb-rec" : "kb-rec is-off"} />
                    {derinlik ? "DERİNLİK" : "ÖN KAMERA"} · {goruntuVar ? `${fps || "…"} FPS` : "YOK"}
                  </span>
                  <span className={`kb-etiket${estop ? " is-bad" : ""}`}>{MODE[mode].toLocaleUpperCase("tr")}</span>
                  <span className="kb-etiket is-dim">KUMANDA: {kaynak}</span>
                  <span className={`kb-etiket${!link.ok ? " is-bad" : lat != null && lat > 250 ? " is-warn" : ""}`}>
                    LINK {link.ok ? (lat != null ? `${lat} ms` : "—") : "YOK"}
                  </span>
                  <span>{saat}</span>
                </div>
                {mesaj && (
                  <div className="kb-mesaj" key={mesaj.n}>
                    {mesaj.t}
                  </div>
                )}
                {ariza && !estop && (
                  <div className="kb-mesaj is-kalici is-ariza">SÜRÜCÜ ARIZASI · MOTORLAR DURDURULDU · KOLU BIRAKIN</div>
                )}
                {gucKesik && !estop && (
                  <div className="kb-mesaj is-kalici is-ariza">MOTOR GÜCÜ KESİK · RÖLEYİ VE BESLEMEYİ KONTROL EDİN</div>
                )}
                {busyElsewhere && <div className="kb-mesaj is-kalici">DENETİM ŞU AN {state?.holder?.toLocaleUpperCase("tr")} KULLANICISINDA</div>}
                {!canDrive && <div className="kb-mesaj is-kalici">İZLEYİCİ · SÜRMEK İÇİN OPERATÖR YETKİSİ GEREKİR</div>}
                <div className="kb-osd-alt">
                  <div className="kb-gosterge">
                    <span>HIZ</span>
                    <b>
                      {fmtNum(Math.abs(v), 2)} <small>m/s{v < -0.01 ? " GERİ" : ""}</small>
                    </b>
                    <span>KİP: {KIP_AD[kip]}</span>
                  </div>
                  <div className="kb-vites" aria-hidden="true">
                    {[-1, 0, 1].map((g) => (
                      <span key={g} className={g === yon ? "is-aktif" : undefined}>
                        {g < 0 ? "G" : g > 0 ? "İ" : "N"}
                      </span>
                    ))}
                  </div>
                  <div className="kb-gosterge is-sag">
                    <span>DÖNÜŞ</span>
                    <b>
                      {w >= 0 ? "+" : "−"}
                      {fmtNum(Math.abs((w * 180) / Math.PI), 0)} <small>°/s</small>
                    </b>
                    <span className={level === "stop" ? "is-bad" : level === "slow" || level === "blind" ? "is-warn" : undefined}>
                      {level === "off" ? "KORUMA KAPALI" : level === "stop" ? "ENGEL · DUR" : level === "slow" ? "ENGEL · YAVAŞ" : level === "blind" ? "ARKA GÖRÜLMÜYOR" : "YOL AÇIK"}
                    </span>
                  </div>
                </div>
                {estop && (
                  <svg
                    className="kb-stop-cerceve"
                    viewBox={`${ONCAM.x} ${ONCAM.y} ${ONCAM.w} ${ONCAM.h}`}
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    <defs>
                      <filter id="kb-stop-isima" x="-5%" y="-5%" width="110%" height="110%">
                        <feGaussianBlur stdDeviation="14" />
                      </filter>
                    </defs>
                    <path className="kb-stop-isima" d={CAM_YOLU} filter="url(#kb-stop-isima)" />
                    <path className="kb-stop-kenar" d={CAM_YOLU} />
                  </svg>
                )}
                {estop && (
                  <div className="kb-stop-ekran" role="alert">
                    <b>ACİL DURUŞ</b>
                    <span>{state?.estop_reason ?? ""}</span>
                    <small>
                      {can("operator") ? "Kaldırmak için mantar düğmeye yeniden basın ya da Boşluk'a iki kez basın" : "Kaldırmak için operatör yetkisi gerekir"} · Robottaki kolda: L1 ve çubuğu bırakıp R1 + R2
                    </small>
                  </div>
                )}
              </div>
            </div>

            {/* büyük ekran: radar ya da harita; tuşları ekranın altındaki çerçevede */}
            <div className="kb-ekran kb-radar" style={{ transform: RADAR_MATRIS, width: RADAR_W, height: RADAR_H }}>
              {radarMod === "radar" ? (
                <SurroundView className="kb-radar-tuval" scan={scan} state={state} safety={safety} lidar={lidar} range={2.5} originY={0.7} compact />
              ) : (
                <HaritaTuval
                  key={hIzliyor && !yolda ? "sabit" : "takip"}
                  className={`kb-radar-tuval${hedefModu ? " is-hedef" : ""}`}
                  takip={!hIzliyor || yolda}
                  menzil={4}
                  onNokta={hedefModu ? (x, y) => void hedefSec(x, y) : undefined}
                  veri={{
                    resim: harita.resim,
                    kare: harita.kare,
                    iz: harita.iz,
                    tarama: hCiziyor || hIzliyor ? hDurum?.scan : undefined,
                    poz: hDurum?.pose ?? null,
                    yol: yolda ? nav?.path : hedefTaslak?.yol,
                    hedef: yolda ? (nav?.goal ?? null) : (hedefTaslak?.hedef ?? null),
                    degisim: degisimCizimi(degisimHucre),
                    taslak: !yolda,
                    baslangic: true,
                  }}
                />
              )}
              <i className="kb-tarama" />
              <div className="kb-ekran-osd">
                <b>{radarMod === "radar" ? "RADAR · LiDAR" : hIzliyor ? (hDurum?.map?.name ?? "HARİTA") : "HARİTA · LiDAR"}</b>
                <span className="kb-ekran-saat">{saat}</span>
                {hCiziyor && (
                  <span className="kb-harita-rec">
                    <i /> KAYIT {sureYaz(hDurum?.elapsed_s ?? 0)} · {fmtNum(hDurum?.distance_m ?? 0, 1)} m
                  </span>
                )}
                {yolda && (
                  <span className="kb-harita-rec is-oto">
                    <i /> OTONOM · {fmtNum(nav?.remaining_m ?? 0, 1)} m
                  </span>
                )}
                {degisim && (degisim.extended ?? 0) >= 200 && <span className="kb-harita-rec is-sakin">YENİ ALAN · {hucreAlan(degisim.extended ?? 0)}</span>}
                {hDurum?.state === "bitiriliyor" && <span className="kb-harita-rec is-sakin">KAYDEDİLİYOR %{Math.round((hDurum.progress ?? 0) * 100)}</span>}
                {radarMod === "harita" && !hAcik && !hIzliyor && !secim && <span className="kb-harita-bos">{aciliyor ? "Robotun yeri aranıyor…" : "Açık harita yok · HARİTA tuşuna basın"}</span>}
                {ekranNotu && <span className={`kb-harita-uyari is-${ekranNotu.ton}`}>{ekranNotu.metin}</span>}
                <span className="kb-ekran-durum">
                  {state?.lidar && <i />}
                  {!state?.lidar
                    ? "VERİ YOK"
                    : radarMod === "radar"
                      ? "2,5 m"
                      : hIzliyor
                        ? hDurum?.located
                          ? `Konum %${Math.round((hDurum?.score ?? 0) * 100)}`
                          : "Konum aranıyor"
                        : hDurum?.return_error
                          ? `Başa dönüş ${fmtNum(hDurum.return_error[0] * 100, 1)} cm`
                          : hCiziyor
                            ? `Başlangıca ${fmtNum(hDurum?.home_m ?? 0, 1)} m`
                            : "Hazır"}
                </span>
              </div>
              {radarMod === "harita" && secim && !hAcik && !yolda && (
                <div className="kb-secim" role="menu" aria-label="Harita seç">
                  <b>HARİTA SEÇ</b>
                  <ul>
                    {hIzliyor && oper && islenecekVar(degisim) && !yolda && (
                      <li>
                        <button type="button" className="is-oto" onClick={() => (setSecim(false), setIsleSor(true))}>
                          <span>ÖĞRENİLENLERİ İŞLE</span>
                          <small>yeni alan {hucreAlan(degisim?.extended ?? 0)} · haritaya yazar</small>
                        </button>
                      </li>
                    )}
                    {kayitli && kayitli.length > 0 && oper && (
                      <li>
                        <button type="button" className="is-oto" disabled={!!aciliyor} onClick={() => void haritaAc(null)}>
                          <span>{aciliyor === "oto" ? "Aranıyor…" : "OTOMATİK BUL"}</span>
                          <small>robot hangi haritadaysa</small>
                        </button>
                      </li>
                    )}
                    {kayitli?.slice(0, 4).map((m) => (
                      <li key={m.id}>
                        <button type="button" disabled={!!aciliyor || !oper} aria-current={hDurum?.map?.id === m.id} onClick={() => void haritaAc(m.id)}>
                          <span>{aciliyor === m.id ? "Açılıyor…" : m.name}</span>
                          <small>
                            {fmtNum(m.frame.w * m.frame.res, 0)} × {fmtNum(m.frame.h * m.frame.res, 0)} m{hDurum?.map?.id === m.id ? " · açık" : ""}
                          </small>
                        </button>
                      </li>
                    ))}
                  </ul>
                  {kayitli && kayitli.length === 0 && <p>Kayıtlı harita yok. HARİTALA tuşuyla çizin.</p>}
                </div>
              )}
              <i className="kb-parlama" />
            </div>

            {/* monitörün alt çerçevesindeki basmalı tuşlar (fotoğraftaki çerçeveye oturur) */}
            <div className="kb-tuslar" role="toolbar" aria-label="Ekran tuşları" style={{ transform: TUS_MATRIS, width: TUS_W, height: TUS_H }}>
              {tuslarListe.map((t, i) => (
                <button key={i} type="button" className={t.ton ? `is-${t.ton}` : undefined} aria-pressed={t.basili} disabled={t.kapali || !t.ad} onClick={t.is} aria-label={t.ad || "boş tuş"}>
                  <i className={t.isik ? `is-${t.isik}` : undefined} />
                  <span>{t.ad}</span>
                </button>
              ))}
            </div>

            {/* küçük ekran: QR okuyan raf kameraları; dokununca sağdaki monitörde büyür */}
            {(() => {
              const c = qrCam;
              return (
                <div className="kb-ekran kb-qr" style={{ transform: QR_MATRIS, width: QR_W, height: QR_H }}>
                  {qrBuyuk && c ? (
                    <p className="is-buyuk">SAĞ EKRANDA</p>
                  ) : c?.online ? (
                    <img src={api.cameraSnapshotUrl(c.id, kare)} alt={`${c.name} görüntüsü`} />
                  ) : (
                    <p>{c ? "SİNYAL YOK" : "KAMERA YOK"}</p>
                  )}
                  <i className="kb-tarama" />
                  <div className="kb-ekran-osd">
                    <b>{c?.name ?? "QR"}</b>
                    <span className="kb-ekran-saat">{saat}</span>
                    <span className="kb-ekran-durum">
                      {c?.online && <i />}
                      {cams.length ? `${(qrSira ?? 0) + 1}/${cams.length}` : "—"}
                      {c?.looking_at ? ` · ${c.looking_at}` : ""}
                    </span>
                    {c && <BuyutIsareti kucult={qrBuyuk} />}
                  </div>
                  <i className="kb-parlama" />
                </div>
              );
            })()}

            {/* lambalar: sönük hâl zeminde, yanık hâl ayrı katman */}
            {Y.lambalar.map((b, i) => {
              const R = b.r * 2.6;
              const cls = `${lamba[i].acik ? " is-acik" : ""}${lamba[i].acik && lamba[i].yanson ? " is-yanson" : ""}`;
              return (
                <span key={i}>
                  <span
                    className={`kb-hale${cls}`}
                    style={{
                      left: b.cx - R,
                      top: b.cy - R,
                      width: 2 * R,
                      height: 2 * R,
                      background: `radial-gradient(circle, rgba(${LAMBA_RENK[i]},.75) 0, rgba(${LAMBA_RENK[i]},.18) 34%, transparent 66%)`,
                    }}
                  />
                  <img className={`kb-lamba${cls}`} src={`${IMG}lamba-${i}.png${V}`} alt="" style={kutu(b)} draggable={false} />
                </span>
              );
            })}

            <span className={`kb-anahtar-isik${derinlik ? " is-acik" : ""}`} style={kutu({ x: Y.anahtar_isik.x - 12, y: Y.anahtar_isik.y - 10, w: Y.anahtar_isik.w + 24, h: Y.anahtar_isik.h + 20 })} />

            {/* panele basılı yazılar (fotoğraftaki bozuk baskının yerine) */}
            <svg className="kb-baski" viewBox={`0 0 ${FW} ${FH}`} aria-hidden="true">
              {YAZILAR.map(([x, y, t, boy, basik, tur, deger]) => {
                const secili = tur === "yon" ? yon === deger : kip === deger;
                return (
                  <text
                    key={t}
                    x={x}
                    y={y}
                    textAnchor="middle"
                    fontSize={boy}
                    className={secili ? "is-secili" : undefined}
                    transform={`translate(${x} ${y}) scale(1 ${basik}) translate(${-x} ${-y})`}
                  >
                    {t}
                  </text>
                );
              })}
              {Y.yon.acilar.map((a) => {
                const r = (a * Math.PI) / 180;
                const b = Y.yon;
                return (
                  <line
                    key={a}
                    className="kb-cizik"
                    x1={b.px + Math.sin(r) * (b.r - 2)}
                    y1={b.py - Math.cos(r) * (b.r - 2) * b.k}
                    x2={b.px + Math.sin(r) * (b.r + 6)}
                    y2={b.py - Math.cos(r) * (b.r + 6) * b.k}
                  />
                );
              })}
            </svg>

            {/* hareketli parçalar */}
            <img
              className="kb-parca kb-yay"
              src={`${IMG}anahtar.png${V}`}
              alt=""
              draggable={false}
              style={{ ...kutu(Y.anahtar), transform: derinlik ? `translate(${Y.anahtar.dx}px,${Y.anahtar.dy}px)` : undefined }}
            />
            <img
              className="kb-parca kb-dugme"
              src={`${IMG}yon.png${V}`}
              alt=""
              draggable={false}
              style={{ ...kutu(Y.yon), transformOrigin: `${Y.yon.px - Y.yon.x}px ${Y.yon.py - Y.yon.y}px`, transform: dondur(Y.yon, YON_ACI[String(yon)]) }}
            />
            <img
              className="kb-parca kb-dugme"
              src={`${IMG}hiz.png${V}`}
              alt=""
              draggable={false}
              style={{ ...kutu(Y.hiz), transformOrigin: `${Y.hiz.px - Y.hiz.x}px ${Y.hiz.py - Y.hiz.y}px`, transform: dondur(Y.hiz, HIZ_ACI[kip]) }}
            />
            <img
              ref={joyImg}
              className="kb-parca kb-joy"
              src={`${IMG}joystick.png${V}`}
              alt=""
              draggable={false}
              style={{ ...kutu(Y.joystick), transformOrigin: `${Y.joystick.px - Y.joystick.x}px ${Y.joystick.py - Y.joystick.y}px` }}
            />
            <img
              className={`kb-parca kb-stop${estop ? " is-basili" : ""}${cevir ? " is-cevir" : ""}`}
              src={`${IMG}stop.png${V}`}
              alt=""
              draggable={false}
              style={kutu(Y.stop)}
            />

            {/* dokunma alanları (görünmez; odakta belirir). Joystick önce: komşuları üstte kalsın */}
            <button
              type="button"
              className="kb-alan is-kare is-joy"
              style={kutu(joyAlan)}
              aria-label="Joystick: sürükleyin; yukarı seçili yöne, aşağı tersine, yanlar dönüş"
              onPointerDown={joyDown}
              onPointerMove={joyMove}
              onPointerUp={joyUp}
              onPointerCancel={joyUp}
              onLostPointerCapture={joyUp}
            />
            <button
              type="button"
              className="kb-alan is-kare"
              style={kutu(qrAlan)}
              aria-label={`QR kamera ekranı: ${qrCam?.name ?? "kamera yok"}; ${qrBuyuk ? "küçült" : "büyüt"}`}
              title={qrBuyuk ? "Küçült (K)" : "Büyüt (K)"}
              aria-pressed={qrBuyuk}
              onClick={qrBuyut}
            />
            {cams.length > 1 && (
              <button
                type="button"
                className="kb-alan is-kare"
                style={kutu({ ...qrAlan, y: qrAlan.y + qrAlan.h, h: QR_SERIT })}
                aria-label="Sıradaki raf kamerası"
                title="Sıradaki kamera"
                onClick={() => qrSonraki()}
              />
            )}
            {Y.lambalar.map((b, i) => (
              <button
                key={i}
                type="button"
                className="kb-alan kb-lamba-alan"
                style={{ left: b.cx - b.r - 4, top: b.cy - b.r - 4, width: 2 * b.r + 8, height: 2 * b.r + 8 }}
                aria-label={`${LAMBA_AD[i]}: ${lamba[i].deger}`}
                onClick={() => {
                  tik(ses, 0.35, 2600);
                  goster(`${LAMBA_AD[i]} · ${lamba[i].deger.toLocaleUpperCase("tr")}`);
                }}
              />
            ))}
            <button
              type="button"
              className="kb-alan"
              style={{ left: Y.yon.px - Y.yon.r, top: Y.yon.py - Y.yon.r, width: 2 * Y.yon.r, height: 2 * Y.yon.r }}
              aria-label={`Yön seçici, şu an ${YON_AD[String(yon)]}: sol yarıya dokun geri, sağ yarıya dokun ileri`}
              onClick={(e) => {
                const r = e.currentTarget.getBoundingClientRect();
                yonDegistir(e.detail === 0 ? 1 : e.clientX < r.left + r.width / 2 ? -1 : 1);
              }}
            />
            <button
              type="button"
              className="kb-alan"
              style={{ left: Y.hiz.px - Y.hiz.r, top: Y.hiz.py - Y.hiz.r, width: 2 * Y.hiz.r, height: 2 * Y.hiz.r }}
              aria-label={`Hız kademesi, şu an ${KIP_AD[kip]}: sol yarıya dokun azalt, sağ yarıya dokun artır`}
              onClick={(e) => {
                const r = e.currentTarget.getBoundingClientRect();
                kipDegistir(e.detail === 0 ? 1 : e.clientX < r.left + r.width / 2 ? -1 : 1);
              }}
            />
            <button
              type="button"
              className="kb-alan is-kare"
              style={kutu(Y.anahtar_alan)}
              aria-label={`Ön cam görüntüsü anahtarı, şu an ${derinlik ? "derinlik" : "renkli"}`}
              onClick={gorunumDegistir}
            />
            <button
              type="button"
              className="kb-alan"
              style={{ left: Y.stop.x - 12, top: Y.stop.y - 12, width: Y.stop.w + 24, height: Y.stop.h + 70 }}
              aria-label={estop ? "Acil duruşu kaldır" : "Acil dur"}
              onClick={mantar}
            />

            {/* sağdaki mafsallı monitör: büyütülmüş QR kamerası */}
            <div className={`kb-monitor${qrBuyuk ? " is-acik" : ""}`} role="group" aria-label="Büyütülmüş QR kamerası" aria-hidden={!qrBuyuk}>
              <MonitorKolu dar={dar} />
              <div className="kb-mon-yer" style={{ transform: dar ? MON_MATRIS_DAR : MON_MATRIS, width: MON_W, height: MON_H }}>
                <div className="kb-mon-govde">
                  <i className="kb-vida" />
                  <i className="kb-vida" />
                  <i className="kb-vida" />
                  <i className="kb-vida" />
                  <div className="kb-mon-cam">
                    {qrCam?.online ? (
                      qrBuyuk && <CanliKamera key={qrCam.id} id={qrCam.id} ad={qrCam.name} />
                    ) : (
                      <p>{qrCam ? "SİNYAL YOK" : "KAMERA YOK"}</p>
                    )}
                    <div className="kb-ekran-osd">
                      <b>{qrCam?.name ?? "QR"}</b>
                      <span className="kb-ekran-saat">{saat}</span>
                      <span className="kb-ekran-durum">
                        {qrCam?.online && <i />}
                        {qrCam?.online ? "CANLI" : "KAPALI"}
                        {cams.length > 1 ? ` · ${(qrSira ?? 0) + 1}/${cams.length}` : ""}
                        {qrCam?.looking_at ? ` · ${qrCam.looking_at}` : ""}
                      </span>
                    </div>
                    <i className="kb-parlama" />
                  </div>
                  <div className="kb-tuslar kb-mon-tuslar" role="toolbar" aria-label="Kamera ekranı tuşları">
                    <button type="button" disabled={cams.length < 2} onClick={() => qrSonraki(-1)} aria-label="Önceki kamera">
                      <span>◀ ÖNCEKİ</span>
                    </button>
                    <button type="button" disabled={cams.length < 2} onClick={() => qrSonraki()} aria-label="Sonraki kamera">
                      <span>SONRAKİ ▶</span>
                    </button>
                    <button type="button" onClick={qrBuyut} title="Küçült (K)">
                      <i className="is-kehribar" />
                      <span>KÜÇÜLT</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="kb-dugmeler">
        <button
          type="button"
          aria-pressed={ses}
          onClick={() => {
            setSes(!ses);
            try {
              localStorage.setItem(SES_KEY, ses ? "0" : "1");
            } catch {
              /* gizli pencere */
            }
          }}
        >
          {ses ? "Ses açık" : "Ses kapalı"}
        </button>
        <button type="button" onClick={tamEkran} title="Tarayıcıyı tam ekran yap (F)">
          {fs ? "Pencere" : "Tam ekran"}
        </button>
        <button type="button" onClick={onClose} aria-label="Kabinden çık (Esc)" title="Çık (Esc)">
          ✕
        </button>
      </div>
      {portrait && <p className="kb-cevir">Telefonu yatay çevirin; kumandalar büyür.</p>}
    </div>
  );
}
