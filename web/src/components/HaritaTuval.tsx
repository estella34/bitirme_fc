import { useEffect, useRef } from "react";
import { readPalette } from "../pages/drive/surroundings";
import { useStore } from "../store";
import type { MapFrame } from "../types";

export interface HaritaVeri {
  resim: HTMLCanvasElement | null;
  kare: MapFrame | null;
  iz: [number, number][];
  /** Dünya ekseninde [x, y, x, y…] */
  tarama?: number[];
  /** x, y, yaw; yoksa robot çizilmez (kayıtlı harita). */
  poz?: number[] | null;
  /** Gidilecek yol ve hedef (dünya ekseni). */
  yol?: [number, number][];
  hedef?: [number, number] | null;
  /** Yalnız önizleme: yol kesik çizilir. */
  taslak?: boolean;
  /** Başlangıç işareti (haritanın sıfırı) gösterilsin mi */
  baslangic?: boolean;
  /** Depo düzenindeki raflar (harita ekseninde köşeler) ve yerleştirmede seçilen noktalar. */
  raflar?: { kod: string; kose: [number, number][]; durus?: { p: [number, number]; tamam: boolean } }[];
  /** Raflar yalnız bilgi için (soluk) mı, yoksa yerleştiriliyor mu (belirgin). */
  rafSoluk?: boolean;
  isaretler?: { p: [number, number]; renk: string; etiket?: string }[];
  /** Robotun yola kattığı (haritada olmayan) engeller: kırmızı kareler. */
  engeller?: [number, number][];
  /** Dolaşırken öğrenilen harita değişiklikleri (hücre ortaları [x, y, x, y…]). */
  degisim?: { res: number; eklenen: number[]; alcak: number[]; kalkan: number[]; acilan: number[]; yeni: number[] } | null;
}

/** Harita değişikliklerinin renkleri (lejant da bunları kullanır). */
export const DEGISIM_RENK = {
  eklenen: "rgba(249,115,22,0.85)",
  alcak: "rgba(234,179,8,0.85)",
  kalkan: "rgba(16,185,129,0.75)",
  acilan: "rgba(16,185,129,0.30)",
  yeni: "rgba(56,189,248,0.95)",
} as const;

/**
 * Harita görünümü: doluluk ızgarası, geçilen iz, son tarama ve robot.
 * `takip`: robot ortada ve yukarı bakar (sürüş ekranı). Değilse harita sabittir; sürükleyerek
 * kaydırılır, tekerlekle yakınlaştırılır, çift tıkla tümü sığdırılır. `onNokta`: dokunulan yer.
 * `onYer`: basıp sürükleyerek yer ve yön gösterme (robotun konumunu bildirmek için).
 */
export function HaritaTuval({
  veri,
  takip,
  menzil = 5,
  className,
  onNokta,
  onYer,
}: {
  veri: HaritaVeri;
  takip?: boolean;
  menzil?: number;
  className?: string;
  onNokta?: (x: number, y: number) => void;
  onYer?: (x: number, y: number, yaw: number) => void;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const son = useRef({ veri, takip, menzil });
  son.current = { veri, takip, menzil };
  const olay = useRef({ onNokta, onYer });
  olay.current = { onNokta, onYer };
  const yer = useRef<{ x: number; y: number; yaw: number } | null>(null);
  const bak = useRef<{ x: number; y: number; ppm: number } | null>(null); // elle ayarlanmış görünüm
  const olcek = useRef(1); // takipte görünen alanın çarpanı (tekerlekle değişir)
  const kirli = useRef(true);
  const theme = useStore((s) => s.theme);
  kirli.current = true;

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const c = el.getContext("2d")!;
    const P = readPalette();
    let raf = 0;
    let bw = 0;
    let bh = 0;
    let bd = 0;
    const ciz = () => {
      raf = requestAnimationFrame(ciz);
      const w = el.clientWidth;
      const h = el.clientHeight;
      // Sayfa büyütülüp küçültülünce boy aynı kalıp yoğunluk değişir: tuval yeniden kurulmazsa
      // eski çizimin bir kısmı ekranda kalıp haritalar üst üste biniyordu.
      const dpr = Math.min(3, window.devicePixelRatio || 1);
      if (!w || !h || (!kirli.current && w === bw && h === bh && dpr === bd)) return;
      kirli.current = false;
      if (w !== bw || h !== bh || dpr !== bd) {
        el.width = Math.round(w * dpr);
        el.height = Math.round(h * dpr);
        bw = w;
        bh = h;
        bd = dpr;
      }
      const { veri: v, takip: t, menzil: m } = son.current;
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.clearRect(0, 0, el.width, el.height);
      c.setTransform(dpr, 0, 0, dpr, 0, 0);
      c.fillStyle = P.unknown;
      c.fillRect(0, 0, w, h);
      const poz = v.poz ?? null;

      // dünya (m; x sağ, y yukarı) → ekran
      let ppm: number;
      let mx: number;
      let my: number;
      let don = 0;
      if (t && poz) {
        ppm = Math.min(w, h * 1.1) / (2 * m * olcek.current);
        [mx, my] = poz;
        don = Math.PI / 2 - poz[2];
      } else if (bak.current) {
        ({ x: mx, y: my, ppm } = bak.current);
      } else if (v.kare) {
        const k = v.kare;
        ppm = Math.min(w / (k.w * k.res + 1.5), h / (k.h * k.res + 1.5), 120);
        mx = k.x + (k.w * k.res) / 2;
        my = k.y + (k.h * k.res) / 2;
      } else {
        ppm = Math.min(w, h) / 12;
        mx = poz?.[0] ?? 0;
        my = poz?.[1] ?? 0;
      }
      const oy = t && poz ? h * 0.62 : h / 2;
      c.save();
      c.translate(w / 2, oy);
      c.scale(ppm, -ppm);
      c.rotate(don);
      c.translate(-mx, -my);
      const mat = c.getTransform(); // yazılar ekran ekseninde çizilir (metin aynalanmasın)
      if (v.resim && v.kare) {
        const k = v.kare;
        c.save();
        c.imageSmoothingEnabled = k.res * ppm * dpr < 1.2;
        c.translate(k.x, k.y + k.h * k.res);
        c.scale(1, -1);
        c.drawImage(v.resim, 0, 0, k.w * k.res, k.h * k.res);
        c.restore();
      }
      // metre ızgarası
      const adim = ppm > 45 ? 1 : ppm > 9 ? 5 : 10;
      const r = Math.hypot(w, h) / ppm / 2 + adim;
      c.strokeStyle = P.grid;
      c.globalAlpha = 0.5;
      c.lineWidth = 1 / ppm;
      c.beginPath();
      for (let x = Math.floor((mx - r) / adim) * adim; x <= mx + r; x += adim) {
        c.moveTo(x, my - r);
        c.lineTo(x, my + r);
      }
      for (let y = Math.floor((my - r) / adim) * adim; y <= my + r; y += adim) {
        c.moveTo(mx - r, y);
        c.lineTo(mx + r, y);
      }
      c.stroke();
      c.globalAlpha = 1;
      // depo düzenindeki raflar
      const etiketler: { x: number; y: number; t: string; renk: string }[] = [];
      if (v.raflar?.length) {
        c.strokeStyle = "#60a5fa";
        c.fillStyle = v.rafSoluk ? "rgba(96,165,250,0.10)" : "rgba(96,165,250,0.22)";
        c.lineWidth = (v.rafSoluk ? 1.5 : 2.5) / ppm;
        for (const r of v.raflar) {
          c.beginPath();
          r.kose.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
          c.closePath();
          c.fill();
          c.stroke();
          if (!v.rafSoluk) {
            // köşeler: yerleştirmede dokunulacak yerler
            for (const [x, y] of r.kose) {
              c.beginPath();
              c.arc(x, y, 4 / ppm, 0, Math.PI * 2);
              c.stroke();
            }
          }
          // Ön yüz (köşe 0 → 1; etiketlerin olduğu, robotun önünden geçtiği yüz): kalın turuncu
          // çizgi ve dışa doğru ok. Gövde öbür yanda.
          if (r.kose.length === 4) {
            const [a, b, , d] = r.kose;
            const mx = (a[0] + b[0]) / 2;
            const my = (a[1] + b[1]) / 2;
            const l = Math.hypot(a[0] - d[0], a[1] - d[1]) || 1;
            const ux = (a[0] - d[0]) / l;
            const uy = (a[1] - d[1]) / l;
            const ok = 0.35;
            const uc = 0.1;
            c.save();
            c.strokeStyle = "#f2a23a";
            c.fillStyle = "#f2a23a";
            c.lineWidth = (v.rafSoluk ? 3 : 4.5) / ppm;
            c.lineCap = "round";
            c.beginPath();
            c.moveTo(a[0], a[1]);
            c.lineTo(b[0], b[1]);
            c.stroke();
            c.lineWidth = 2 / ppm;
            c.beginPath();
            c.moveTo(mx, my);
            c.lineTo(mx + ux * ok, my + uy * ok);
            c.stroke();
            c.beginPath();
            c.moveTo(mx + ux * (ok + uc), my + uy * (ok + uc));
            c.lineTo(mx + ux * ok - uy * uc * 0.7, my + uy * ok + ux * uc * 0.7);
            c.lineTo(mx + ux * ok + uy * uc * 0.7, my + uy * ok - ux * uc * 0.7);
            c.closePath();
            c.fill();
            if (r.durus) {
              const renk = r.durus.tamam ? "#22c55e" : "#ef4444";
              c.strokeStyle = renk;
              c.setLineDash([4 / ppm, 3 / ppm]);
              c.beginPath();
              c.moveTo(mx + ux * (ok + uc), my + uy * (ok + uc));
              c.lineTo(r.durus.p[0], r.durus.p[1]);
              c.stroke();
              c.setLineDash([]);
              c.lineWidth = 2.5 / ppm;
              c.beginPath();
              c.arc(r.durus.p[0], r.durus.p[1], 7 / ppm, 0, Math.PI * 2);
              c.stroke();
              if (!r.durus.tamam) etiketler.push({ x: r.durus.p[0] + 10 / ppm, y: r.durus.p[1] + 10 / ppm, t: "robot buraya gidemez", renk });
            }
            c.restore();
          }
          const ox = r.kose.reduce((a, p) => a + p[0], 0) / r.kose.length;
          const oy = r.kose.reduce((a, p) => a + p[1], 0) / r.kose.length;
          etiketler.push({ x: ox, y: oy, t: r.kod, renk: "#93c5fd" });
        }
      }
      for (const m of v.isaretler ?? []) {
        c.strokeStyle = m.renk;
        c.fillStyle = m.renk;
        c.lineWidth = 2.5 / ppm;
        c.beginPath();
        c.arc(m.p[0], m.p[1], 8 / ppm, 0, Math.PI * 2);
        c.stroke();
        c.beginPath();
        c.arc(m.p[0], m.p[1], 2.5 / ppm, 0, Math.PI * 2);
        c.fill();
        if (m.etiket) etiketler.push({ x: m.p[0] + 12 / ppm, y: m.p[1] + 12 / ppm, t: m.etiket, renk: m.renk });
      }
      // iz
      if (v.iz.length > 1) {
        c.strokeStyle = P.beam;
        c.lineWidth = 2.2 / ppm;
        c.lineJoin = "round";
        c.beginPath();
        c.moveTo(v.iz[0][0], v.iz[0][1]);
        for (const [x, y] of v.iz) c.lineTo(x, y);
        if (poz) c.lineTo(poz[0], poz[1]);
        c.stroke();
      }
      // son tarama
      if (v.tarama?.length) {
        c.fillStyle = P.warn;
        const s = 2.6 / ppm;
        for (let i = 0; i + 1 < v.tarama.length; i += 2) c.fillRect(v.tarama[i] - s / 2, v.tarama[i + 1] - s / 2, s, s);
      }
      // dolaşırken öğrenilen değişiklikler: açılan, kalkan, eklenen, alçak (üstteki baskın)
      if (v.degisim) {
        const r = v.degisim.res;
        for (const k of ["yeni", "acilan", "kalkan", "eklenen", "alcak"] as const) {
          const xy = v.degisim[k];
          if (!xy.length) continue;
          c.fillStyle = DEGISIM_RENK[k];
          for (let i = 0; i + 1 < xy.length; i += 2) c.fillRect(xy[i] - r / 2, xy[i + 1] - r / 2, r, r);
        }
      }
      // robotun gördüğü, haritada olmayan engeller
      if (v.engeller?.length) {
        c.fillStyle = "rgba(239,68,68,0.55)";
        for (const [x, y] of v.engeller) c.fillRect(x - 0.05, y - 0.05, 0.1, 0.1);
      }
      // gidilecek yol ve hedef
      if (v.yol && v.yol.length > 1) {
        c.strokeStyle = "#34d399";
        c.lineWidth = 3 / ppm;
        c.lineJoin = "round";
        c.setLineDash(v.taslak ? [9 / ppm, 7 / ppm] : []);
        c.beginPath();
        if (poz) c.moveTo(poz[0], poz[1]);
        else c.moveTo(v.yol[0][0], v.yol[0][1]);
        for (const [x, y] of v.yol) c.lineTo(x, y);
        c.stroke();
        c.setLineDash([]);
      }
      if (v.hedef) {
        const [hx, hy] = v.hedef;
        c.strokeStyle = "#34d399";
        c.fillStyle = "rgba(52,211,153,0.22)";
        c.lineWidth = 2.5 / ppm;
        c.beginPath();
        c.arc(hx, hy, 11 / ppm, 0, Math.PI * 2);
        c.fill();
        c.stroke();
        c.beginPath();
        c.arc(hx, hy, 2.5 / ppm, 0, Math.PI * 2);
        c.fillStyle = "#34d399";
        c.fill();
      }
      if (yer.current) {
        const y = yer.current;
        c.strokeStyle = "#f2a23a";
        c.lineWidth = 3 / ppm;
        c.beginPath();
        c.arc(y.x, y.y, 9 / ppm, 0, Math.PI * 2);
        c.moveTo(y.x, y.y);
        c.lineTo(y.x + (46 / ppm) * Math.cos(y.yaw), y.y + (46 / ppm) * Math.sin(y.yaw));
        c.stroke();
      }
      if ((v.resim || poz) && v.baslangic !== false) {
        // başlangıç
        c.strokeStyle = P.beam;
        c.lineWidth = 2 / ppm;
        c.beginPath();
        c.arc(0, 0, 9 / ppm, 0, Math.PI * 2);
        c.moveTo(-13 / ppm, 0);
        c.lineTo(13 / ppm, 0);
        c.moveTo(0, -13 / ppm);
        c.lineTo(0, 13 / ppm);
        c.stroke();
      }
      // robot
      if (poz) {
        c.translate(poz[0], poz[1]);
        c.rotate(poz[2]);
        const b = Math.max(0.28, 11 / ppm);
        c.fillStyle = P.beam;
        c.strokeStyle = P.unknown;
        c.lineWidth = 2 / ppm;
        c.beginPath();
        c.moveTo(b, 0);
        c.lineTo(-b * 0.75, b * 0.68);
        c.lineTo(-b * 0.4, 0);
        c.lineTo(-b * 0.75, -b * 0.68);
        c.closePath();
        c.fill();
        c.stroke();
      }
      c.restore();
      if (etiketler.length) {
        c.save();
        c.setTransform(1, 0, 0, 1, 0, 0);
        c.font = `600 ${Math.round(11 * dpr)}px 'IBM Plex Mono', monospace`;
        c.textAlign = "center";
        c.textBaseline = "middle";
        for (const e of etiketler) {
          const p = mat.transformPoint(new DOMPoint(e.x, e.y));
          c.fillStyle = e.renk;
          c.fillText(e.t, p.x, p.y);
        }
        c.restore();
      }
      // ölçek çubuğu
      const boy = ppm > 60 ? 1 : ppm > 14 ? 5 : 10;
      c.fillStyle = P.text;
      c.strokeStyle = P.text;
      c.font = "11px 'IBM Plex Mono', monospace";
      c.lineWidth = 1.5;
      const sx = w - 16 - boy * ppm;
      c.beginPath();
      c.moveTo(sx, h - 16);
      c.lineTo(sx, h - 12);
      c.lineTo(w - 16, h - 12);
      c.lineTo(w - 16, h - 16);
      c.stroke();
      c.textAlign = "right";
      c.fillText(`${boy} m`, w - 16, h - 20);
      el.dataset.ppm = String(ppm);
      el.dataset.mx = String(mx);
      el.dataset.my = String(my);
    };
    raf = requestAnimationFrame(ciz);
    return () => cancelAnimationFrame(raf);
  }, [theme]);

  // kaydırma / yakınlaştırma (takipte yok)
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    // Tekerlek ve iki parmak: dokunmatik yüzeyde delta küçük gelir (kıstırmada daha da küçük).
    const carpan = (e: WheelEvent) => {
      const d = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
      return Math.exp(-Math.max(-60, Math.min(60, d)) * (e.ctrlKey ? 0.022 : 0.009));
    };
    if (takip) {
      const yakin = (e: WheelEvent) => {
        e.preventDefault();
        olcek.current = Math.min(6, Math.max(0.25, olcek.current / carpan(e)));
        kirli.current = true;
      };
      const eski = () => {
        olcek.current = 1;
        kirli.current = true;
      };
      el.addEventListener("wheel", yakin, { passive: false });
      el.addEventListener("dblclick", eski);
      return () => {
        el.removeEventListener("wheel", yakin);
        el.removeEventListener("dblclick", eski);
      };
    }
    const simdi = () => bak.current ?? ({ x: Number(el.dataset.mx ?? 0), y: Number(el.dataset.my ?? 0), ppm: Number(el.dataset.ppm ?? 30) });
    let surukle: { px: number; py: number; b: { x: number; y: number; ppm: number }; oynadi: boolean } | null = null;
    // offsetX/Y elemanın kendi ekseninde: kabindeki eğik ekranda da doğru yeri verir.
    const dunya = (e: PointerEvent): [number, number] => {
      const b = simdi();
      return [b.x + (e.offsetX - el.clientWidth / 2) / b.ppm, b.y - (e.offsetY - el.clientHeight / 2) / b.ppm];
    };
    const bas = (e: PointerEvent) => {
      surukle = { px: e.offsetX, py: e.offsetY, b: simdi(), oynadi: false };
      el.setPointerCapture(e.pointerId);
      if (olay.current.onYer) {
        const [x, y] = dunya(e);
        yer.current = { x, y, yaw: 0 };
        kirli.current = true;
      }
    };
    const oynat = (e: PointerEvent) => {
      if (!surukle) return;
      if (Math.hypot(e.offsetX - surukle.px, e.offsetY - surukle.py) > 6) surukle.oynadi = true;
      if (yer.current) {
        const [x, y] = dunya(e);
        if (Math.hypot(x - yer.current.x, y - yer.current.y) > 0.05) yer.current.yaw = Math.atan2(y - yer.current.y, x - yer.current.x);
      } else if (surukle.oynadi) {
        const { b } = surukle;
        bak.current = { x: b.x - (e.offsetX - surukle.px) / b.ppm, y: b.y + (e.offsetY - surukle.py) / b.ppm, ppm: b.ppm };
      }
      kirli.current = true;
    };
    const birak = (e: PointerEvent) => {
      const s0 = surukle;
      surukle = null;
      if (e.type === "pointercancel") yer.current = null;
      else if (yer.current) {
        const y = yer.current;
        yer.current = null;
        olay.current.onYer?.(y.x, y.y, y.yaw);
      } else if (s0 && !s0.oynadi && olay.current.onNokta) olay.current.onNokta(...dunya(e));
      kirli.current = true;
    };
    const teker = (e: WheelEvent) => {
      e.preventDefault();
      const b = simdi();
      const dx = e.offsetX - el.clientWidth / 2;
      const dy = el.clientHeight / 2 - e.offsetY;
      const ppm = Math.min(400, Math.max(3, b.ppm * carpan(e)));
      bak.current = { x: b.x + dx / b.ppm - dx / ppm, y: b.y + dy / b.ppm - dy / ppm, ppm };
      kirli.current = true;
    };
    const sigdir = () => {
      bak.current = null;
      kirli.current = true;
    };
    el.addEventListener("pointerdown", bas);
    el.addEventListener("pointermove", oynat);
    el.addEventListener("pointerup", birak);
    el.addEventListener("pointercancel", birak);
    el.addEventListener("wheel", teker, { passive: false });
    el.addEventListener("dblclick", sigdir);
    return () => {
      el.removeEventListener("pointerdown", bas);
      el.removeEventListener("pointermove", oynat);
      el.removeEventListener("pointerup", birak);
      el.removeEventListener("pointercancel", birak);
      el.removeEventListener("wheel", teker);
      el.removeEventListener("dblclick", sigdir);
    };
  }, [takip]);

  return <canvas ref={ref} className={className} aria-label="Harita: açık alan boş zemin, çizgiler duvar ve engeller, turuncu iz robotun geçtiği yol" />;
}
