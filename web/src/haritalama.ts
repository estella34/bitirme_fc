/**
 * Haritalama durumu: sunucudan yoklanır, açık olan bütün görünümler (Haritalama sayfası, sürüş
 * kabini) aynı veriyi paylaşır. Görünüm kalmayınca yoklama durur.
 */
import { useEffect, useState } from "react";
import { create } from "zustand";
import { api } from "./api";
import { readPalette } from "./pages/drive/surroundings";
import type { MapChangeCells, MapChanges, MappingSource, MappingStatus, MapFrame } from "./types";

interface HaritaState {
  durum: MappingStatus | null;
  iz: [number, number][];
  resim: HTMLCanvasElement | null;
  kare: MapFrame | null;
  hata: string | null;
}

export const useHarita = create<HaritaState>(() => ({ durum: null, iz: [], resim: null, kare: null, hata: null }));

const rgb = (color: string): [number, number, number] => {
  const c = document.createElement("canvas").getContext("2d")!;
  c.fillStyle = color || "#888";
  c.fillRect(0, 0, 1, 1);
  const d = c.getImageData(0, 0, 1, 1).data;
  return [d[0], d[1], d[2]];
};

/** Boyanmış haritanın hücreleri (0 boş, 1 dolu, 2 bilinmiyor), satır 0 haritanın üstü. */
const izgaralar = new WeakMap<HTMLCanvasElement, Uint8Array>();

export type BolgeDurumu = "bos" | "dolu" | "bilinmiyor";

/**
 * Harita ekseninde (x, y) noktası ve `r` metre çevresi: içinde dolu hücre varsa "dolu", noktanın
 * kendisi bilinmeyen alandaysa "bilinmiyor", değilse "bos". Harita yoksa null.
 */
export function bolgeDurumu(resim: HTMLCanvasElement | null, kare: MapFrame | null, x: number, y: number, r: number): BolgeDurumu | null {
  const g = resim ? izgaralar.get(resim) : undefined;
  if (!g || !kare || !resim) return null;
  const w = resim.width;
  const h = resim.height;
  const hucre = (cx: number, cy: number) => {
    const c = Math.floor((cx - kare.x) / kare.res);
    const s = h - 1 - Math.floor((cy - kare.y) / kare.res);
    return c < 0 || s < 0 || c >= w || s >= h ? 2 : g[s * w + c];
  };
  const n = Math.ceil(r / kare.res);
  for (let i = -n; i <= n; i++)
    for (let j = -n; j <= n; j++) {
      if (Math.hypot(i, j) * kare.res > r) continue;
      if (hucre(x + i * kare.res, y + j * kare.res) === 1) return "dolu";
    }
  return hucre(x, y) === 2 ? "bilinmiyor" : "bos";
}

/** Sunucunun gri harita görüntüsünü (254 boş, 0 dolu, 205 bilinmiyor) arayüz renklerine boyar. */
export async function haritaBoya(blob: Blob): Promise<HTMLCanvasElement> {
  const bmp = await createImageBitmap(blob);
  const el = document.createElement("canvas");
  el.width = bmp.width;
  el.height = bmp.height;
  const c = el.getContext("2d", { willReadFrequently: true })!;
  c.drawImage(bmp, 0, 0);
  bmp.close();
  const img = c.getImageData(0, 0, el.width, el.height);
  const P = readPalette();
  const bos = rgb(P.floor);
  const dolu = rgb(P.wall);
  const d = img.data;
  const g = new Uint8Array(el.width * el.height);
  for (let i = 0; i < d.length; i += 4) {
    const v = d[i];
    g[i >> 2] = v > 230 ? 0 : v < 60 ? 1 : 2;
    const k = v > 230 ? bos : v < 60 ? dolu : null;
    if (k) {
      d[i] = k[0];
      d[i + 1] = k[1];
      d[i + 2] = k[2];
    } else d[i + 3] = 0;
  }
  c.putImageData(img, 0, 0);
  izgaralar.set(el, g);
  return el;
}

let abone = 0;
let zaman = 0;
let surum = 0;
let iz: [number, number][] = [];
let oturum = -1;
let ucusta = false;
let izlenen: string | null = null;

async function yokla(): Promise<void> {
  window.clearTimeout(zaman);
  if (ucusta) return;
  ucusta = true;
  let bekle = 1500;
  try {
    const d = await api.mappingStatus(iz.length);
    if (d.state === "izliyor" && d.map) {
      bekle = 220;
      iz = [];
      surum = 0;
      oturum = -1;
      // Değişiklikler haritaya işlenince aynı haritanın yeni sürümü gelir (revision).
      const anahtar = `${d.map.id}:${d.map.revision ?? 0}`;
      if (izlenen !== anahtar) {
        izlenen = anahtar;
        const res = await fetch(api.mapPngUrl(d.map.id, d.map.revision ?? 0), { credentials: "same-origin" });
        if (res.ok) useHarita.setState({ resim: await haritaBoya(await res.blob()), kare: d.map.frame });
        else izlenen = null;
      }
      useHarita.setState({ durum: d, iz, hata: null });
    } else if (d.state === "bos") {
      izlenen = null;
      iz = [];
      surum = 0;
      oturum = -1;
      useHarita.setState((s) => ({ durum: d, iz: s.iz.length ? [] : s.iz, resim: null, kare: null, hata: null }));
    } else {
      bekle = 220;
      izlenen = null;
      // Yeni oturum: süre geri gittiyse eski izi bırak.
      if ((d.elapsed_s ?? 0) < oturum || d.trail_from !== iz.length) {
        iz = [];
        surum = 0;
        if (d.trail_from === 0) iz = d.trail ?? [];
      } else if (d.trail?.length) iz = [...iz, ...d.trail];
      oturum = d.elapsed_s ?? 0;
      useHarita.setState({ durum: d, iz, hata: null });
      if (d.version && d.version !== surum) {
        surum = d.version;
        const kare = d.frame ?? null;
        const res = await fetch(api.mappingLiveUrl(d.version), { credentials: "same-origin" });
        if (res.ok) {
          const resim = await haritaBoya(await res.blob());
          useHarita.setState({ resim, kare });
        }
      }
    }
  } catch (e) {
    useHarita.setState({ hata: (e as Error).message });
  } finally {
    ucusta = false;
    if (abone > 0) zaman = window.setTimeout(yokla, bekle);
  }
}

/** Komuttan sonra durumu hemen tazele. */
export const haritaTazele = () => void yokla();

/** Görünüm açıkken yoklamayı sürdürür; `acik` değilse bağlanmaz. */
export function useHaritalama(acik = true): HaritaState {
  useEffect(() => {
    if (!acik) return;
    abone += 1;
    void yokla();
    return () => {
      abone -= 1;
      if (abone === 0) window.clearTimeout(zaman);
    };
  }, [acik]);
  return useHarita();
}

export const KAYNAK: Record<MappingSource, { ad: string; aciklama: string }> = {
  birlikte: { ad: "LiDAR + enkoder", aciklama: "En sağlamı. Enkoder yoksa kendiliğinden yalnız LiDAR kullanılır." },
  lidar: { ad: "Yalnız LiDAR", aciklama: "Enkodersiz: ilerleme taramaların üst üste oturtulmasından bulunur." },
};

/** Robot haritada bir hedefe gidiyor mu? */
export const gidiyor = (d: MappingStatus | null): boolean => d?.nav?.state === "gidiyor" || d?.nav?.state === "bekliyor";

export const sureYaz = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Açık haritada robotun öğrendiği değişikliklerin hücreleri; katmanın sürümü değişince yeniden
 * alınır (durum yoklamasına her seferinde binlerce hücre eklenmesin). */
export function useDegisimHucreleri(mapId: string | undefined, surum: number | undefined): MapChangeCells | null {
  const [hucre, setHucre] = useState<MapChangeCells | null>(null);
  useEffect(() => {
    if (!mapId || surum == null) {
      setHucre(null);
      return;
    }
    let iptal = false;
    api
      .mapChanges(mapId)
      .then((r) => !iptal && setHucre(r.cells))
      .catch(() => undefined);
    return () => {
      iptal = true;
    };
  }, [mapId, surum]);
  return hucre;
}

/** Hücreleri harita tuvalinin biçimine çevirir. */
export const degisimCizimi = (c: MapChangeCells | null) =>
  c ? { res: c.res, eklenen: c.added, alcak: c.low, kalkan: c.removed, acilan: c.opened, yeni: c.extended ?? [] } : null;

/** Haritaya işlenecek bir şey var mı (alçak engeller işlenmez). */
export const islenecekVar = (d: MapChanges | null | undefined): boolean =>
  !!d && d.added + d.removed + d.opened + (d.extended ?? 0) > 0;

/** 5 cm'lik hücre sayısını alan yazısına çevirir. */
export const hucreAlan = (n: number): string => `${(n * 0.0025).toFixed(2).replace(".", ",")} m²`;
