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
}

/**
 * Harita görünümü: doluluk ızgarası, geçilen iz, son tarama ve robot.
 * `takip`: robot ortada ve yukarı bakar (sürüş ekranı). Değilse harita sabittir; sürükleyerek
 * kaydırılır, tekerlekle yakınlaştırılır, çift tıkla tümü sığdırılır.
 */
export function HaritaTuval({ veri, takip, menzil = 5, className }: { veri: HaritaVeri; takip?: boolean; menzil?: number; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const son = useRef({ veri, takip, menzil });
  son.current = { veri, takip, menzil };
  const bak = useRef<{ x: number; y: number; ppm: number } | null>(null); // elle ayarlanmış görünüm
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
    const ciz = () => {
      raf = requestAnimationFrame(ciz);
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (!w || !h || (!kirli.current && w === bw && h === bh)) return;
      kirli.current = false;
      const dpr = window.devicePixelRatio || 1;
      if (w !== bw || h !== bh) {
        el.width = Math.round(w * dpr);
        el.height = Math.round(h * dpr);
        bw = w;
        bh = h;
      }
      const { veri: v, takip: t, menzil: m } = son.current;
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
        ppm = Math.min(w, h * 1.1) / (2 * m);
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
      if (v.resim || poz) {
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
    if (!el || takip) return;
    const simdi = () => ({ x: Number(el.dataset.mx ?? 0), y: Number(el.dataset.my ?? 0), ppm: Number(el.dataset.ppm ?? 30) });
    let surukle: { px: number; py: number; b: { x: number; y: number; ppm: number } } | null = null;
    const bas = (e: PointerEvent) => {
      surukle = { px: e.clientX, py: e.clientY, b: simdi() };
      el.setPointerCapture(e.pointerId);
    };
    const oynat = (e: PointerEvent) => {
      if (!surukle) return;
      const { b } = surukle;
      bak.current = { x: b.x - (e.clientX - surukle.px) / b.ppm, y: b.y + (e.clientY - surukle.py) / b.ppm, ppm: b.ppm };
      kirli.current = true;
    };
    const birak = () => {
      surukle = null;
    };
    const teker = (e: WheelEvent) => {
      e.preventDefault();
      const b = simdi();
      const k = el.getBoundingClientRect();
      const dx = e.clientX - k.left - k.width / 2;
      const dy = k.top + k.height / 2 - e.clientY;
      const ppm = Math.min(300, Math.max(3, b.ppm * Math.exp(-e.deltaY * 0.0015)));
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
