/**
 * Depo düzenindeki rafları LiDAR haritasına yerleştirme. Dönüşüm (x, y, yaw): harita = R(yaw) · depo
 * + (x, y). Operatör iki raf köşesinin haritadaki gerçek yerini gösterir; dönüşüm bu iki noktadan
 * bulunur. Sunucudaki karşılığı `backend/envanter/robot/hizalama.py`.
 */
import { useState } from "react";
import type { MapDepo, MapFrame, RackBase } from "./types";

export type Donusum = [number, number, number];
type Nokta = [number, number];

export const haritaya = (t: Donusum, [x, y]: Nokta): Nokta => {
  const c = Math.cos(t[2]);
  const s = Math.sin(t[2]);
  return [t[0] + c * x - s * y, t[1] + s * x + c * y];
};

/** Harita → depo ekseni (`haritaya`nın tersi). */
export const depoya = (t: Donusum, [x, y]: Nokta): Nokta => {
  const c = Math.cos(t[2]);
  const s = Math.sin(t[2]);
  const dx = x - t[0];
  const dy = y - t[1];
  return [c * dx + s * dy, -s * dx + c * dy];
};

/** Haritada çizilen rafın önizlemesi: ön kenar p1 → p2 (önünde durup bakınca sol → sağ), gövde
 * kenarın solunda (yukarıdan bakınca), `derinlik` kadar. */
export const cizimKoseleri = (p1: Nokta, p2: Nokta, derinlik: number): Nokta[] => {
  const dx = p2[0] - p1[0];
  const dy = p2[1] - p1[1];
  const l = Math.hypot(dx, dy) || 1;
  const nx = (-dy / l) * derinlik;
  const ny = (dx / l) * derinlik;
  return [p1, p2, [p2[0] + nx, p2[1] + ny], [p1[0] + nx, p1[1] + ny]];
};

/** Rafın yerel ekseninden (x boyunca, y gövdeye doğru; ön yüz y = 0) depo eksenine. */
export const yerel = (r: RackBase, lx: number, ly: number): Nokta => {
  const a = (r.yaw_deg * Math.PI) / 180;
  return [r.x + Math.cos(a) * lx - Math.sin(a) * ly, r.y + Math.sin(a) * lx + Math.cos(a) * ly];
};

/** Rafın dört köşesi (depo ekseni): ön-sol, ön-sağ, arka-sağ, arka-sol. */
export const rafKoseleri = (r: RackBase): Nokta[] => {
  const boy = r.positions * r.bay_width_m;
  return [yerel(r, 0, 0), yerel(r, boy, 0), yerel(r, boy, r.depth_m), yerel(r, 0, r.depth_m)];
};

/** İki noktadan dönüşüm ve ölçek oranı (harita / depo). Noktalar çok yakınsa null. */
export function ikiNokta(dA: Nokta, dB: Nokta, hA: Nokta, hB: Nokta): { t: Donusum; olcek: number } | null {
  const ld = Math.hypot(dB[0] - dA[0], dB[1] - dA[1]);
  const lh = Math.hypot(hB[0] - hA[0], hB[1] - hA[1]);
  if (ld < 0.2 || lh < 0.2) return null;
  const yaw = Math.atan2(hB[1] - hA[1], hB[0] - hA[0]) - Math.atan2(dB[1] - dA[1], dB[0] - dA[0]);
  const cd: Nokta = [(dA[0] + dB[0]) / 2, (dA[1] + dB[1]) / 2];
  const ch: Nokta = [(hA[0] + hB[0]) / 2, (hA[1] + hB[1]) / 2];
  const [rx, ry] = haritaya([0, 0, yaw], cd);
  return { t: [ch[0] - rx, ch[1] - ry, Math.atan2(Math.sin(yaw), Math.cos(yaw))], olcek: lh / ld };
}

/** Kayıtlı yerleşim yoksa: rafların ortası haritanın ortasına, döndürmeden. */
export function ilkDonusum(raflar: RackBase[], kare: MapFrame | null): Donusum {
  const k = raflar.flatMap(rafKoseleri);
  if (!k.length || !kare) return [0, 0, 0];
  const xs = k.map((p) => p[0]);
  const ys = k.map((p) => p[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
  const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  return [kare.x + (kare.w * kare.res) / 2 - cx, kare.y + (kare.h * kare.res) / 2 - cy, 0];
}

type Adim = "kose1" | "yer1" | "kose2" | "yer2" | "hazir";

const ADIM_METIN: Record<Adim, string> = {
  kose1: "Mavi raf planında bir köşeye dokunun (uzak iki köşe en doğrusunu verir).",
  yer1: "Şimdi o köşenin haritadaki gerçek yerine dokunun (LiDAR'ın gördüğü raf ya da duvar köşesi).",
  kose2: "İkinci köşeye dokunun; ilkinden olabildiğince uzak olsun.",
  yer2: "İkinci köşenin haritadaki gerçek yerine dokunun.",
  hazir: "Raflar haritaya oturdu. Okla ince ayar yapıp kaydedin.",
};

/**
 * Yerleştirme durumu. `dokun` haritaya dokunulunca çağrılır; `cizim` tuvale verilecek raflar ve
 * işaretler (harita ekseninde).
 */
export function useRafYerlesim(raflar: RackBase[], kare: MapFrame | null, kayitli: MapDepo | null | undefined) {
  const [t, setT] = useState<Donusum | null>(null);
  const [adim, setAdim] = useState<Adim>("kose1");
  const [secim, setSecim] = useState<{ d: Nokta; h?: Nokta }[]>([]);
  const [olcek, setOlcek] = useState<number | null>(null);

  const acik = t !== null;
  const baslat = () => {
    setT(kayitli ? [kayitli.x, kayitli.y, kayitli.yaw] : ilkDonusum(raflar, kare));
    setAdim(kayitli ? "hazir" : "kose1");
    setSecim([]);
    setOlcek(null);
  };
  const kapat = () => setT(null);
  const yeniden = () => {
    setAdim("kose1");
    setSecim([]);
    setOlcek(null);
  };

  const enYakinKose = (x: number, y: number, tt: Donusum): Nokta | null => {
    let iyi: Nokta | null = null;
    let enAz = 1.0; // en çok 1 m uzaktaki köşe seçilir
    for (const p of raflar.flatMap(rafKoseleri)) {
      const [hx, hy] = haritaya(tt, p);
      const d = Math.hypot(hx - x, hy - y);
      if (d < enAz) {
        enAz = d;
        iyi = p;
      }
    }
    return iyi;
  };

  /** Dokunma: sonuç operatöre gösterilecek uyarı (yoksa null). */
  const dokun = (x: number, y: number): string | null => {
    if (!t) return null;
    if (adim === "kose1" || adim === "kose2") {
      const k = enYakinKose(x, y, t);
      if (!k) return "Bir raf köşesinin yakınına dokunun";
      if (adim === "kose2" && Math.hypot(k[0] - secim[0].d[0], k[1] - secim[0].d[1]) < 0.5)
        return "İkinci köşe ilkinden en az 50 cm uzak olmalı";
      setSecim((s) => [...s, { d: k }]);
      setAdim(adim === "kose1" ? "yer1" : "yer2");
      return null;
    }
    if (adim === "yer1") {
      // Önizleme: planı, seçilen köşe dokunulan yere gelecek şekilde kaydır.
      const [hx, hy] = haritaya(t, secim[0].d);
      setT([t[0] + x - hx, t[1] + y - hy, t[2]]);
      setSecim((s) => [{ ...s[0], h: [x, y] }]);
      setAdim("kose2");
      return null;
    }
    if (adim === "yer2") {
      const a = secim[0];
      const b = secim[1];
      const r = ikiNokta(a.d, b.d, a.h!, [x, y]);
      if (!r) return "Noktalar birbirine çok yakın";
      setT(r.t);
      setOlcek(r.olcek);
      setSecim((s) => [s[0], { ...s[1], h: [x, y] }]);
      setAdim("hazir");
    }
    return null;
  };

  /** İnce ayar: dx, dy metre (harita ekseni), dyaw radyan (rafların ortası çevresinde). */
  const kaydir = (dx: number, dy: number, dyaw = 0) => {
    if (!t) return;
    if (!dyaw) return setT([t[0] + dx, t[1] + dy, t[2]]);
    const k = raflar.flatMap(rafKoseleri).map((p) => haritaya(t, p));
    const cx = k.reduce((a, p) => a + p[0], 0) / Math.max(1, k.length);
    const cy = k.reduce((a, p) => a + p[1], 0) / Math.max(1, k.length);
    const c = Math.cos(dyaw);
    const s = Math.sin(dyaw);
    // merkez sabit kalacak şekilde döndür
    const nx = cx + c * (t[0] - cx) - s * (t[1] - cy);
    const ny = cy + s * (t[0] - cx) + c * (t[1] - cy);
    setT([nx, ny, t[2] + dyaw]);
  };

  const cizim = t
    ? {
        raflar: raflar.map((r) => ({ kod: r.code, kose: rafKoseleri(r).map((p) => haritaya(t, p)) })),
        isaretler: secim.flatMap((s, i) => [
          { p: haritaya(t, s.d), renk: "#60a5fa", etiket: String(i + 1) },
          ...(s.h ? [{ p: s.h, renk: "#f2a23a", etiket: String(i + 1) }] : []),
        ]),
      }
    : null;

  return { acik, t, adim, metin: ADIM_METIN[adim], olcek, baslat, kapat, yeniden, dokun, kaydir, cizim };
}
