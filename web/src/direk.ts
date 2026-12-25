/**
 * Direk motoru kumandası: Cihazlar sayfasındaki panel ile kabindeki iki anahtar aynı kodu kullanır.
 * Panelde yön bir kez basılınca "dur"a (ya da aynı düğmeye) basılana kadar sürer; kabinde yalnız
 * basılı tutuldukça (move / stop). Durum sorgusu aynı zamanda canlılık işaretidir: ekran kapanır, sekme gizlenir ya da ağ koparsa sunucu motoru 3 sn
 * içinde durdurur (robot/mast.py). Acil duruşların hepsi motoru sunucuda durdurur.
 */
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { api } from "./api";
import { useStore } from "./store";
import type { MastState } from "./types";
import { useInterval } from "./ui";

export type DirekYonu = -1 | 1;

export function useDirek(acik = true) {
  const toast = useStore((s) => s.toast);
  const [state, setState] = useState<MastState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const moving = useRef(false); // hareket istendi, henüz durdurulmadı
  const pending = useRef<Promise<unknown> | null>(null);
  const muteUntil = useRef(0); // dur ulaşmadıysa yoklama kesilir: sunucu kendisi durdurur
  const seq = useRef(0);

  const show = (s: MastState) => {
    moving.current = s.direction !== 0;
    setState(s);
    setError(null);
  };

  const poll = () => {
    if (!acik || Date.now() < muteUntil.current) return;
    const n = seq.current;
    api
      .mast()
      .then((s) => n === seq.current && show(s))
      .catch((e) => n === seq.current && setError((e as Error).message));
  };
  useInterval(poll, 500);
  useEffect(() => {
    poll();
    return () => {
      const dur = () => void api.mastMove(0).catch(() => undefined);
      if (moving.current) dur();
      pending.current?.then(dur, dur); // yoldaki hareket komutu "dur"dan sonra varmış olabilir
    };
  }, []);

  const move = async (direction: DirekYonu) => {
    const n = ++seq.current;
    moving.current = true;
    muteUntil.current = 0;
    const request = api.mastMove(direction);
    pending.current = request;
    try {
      const s = await request;
      if (n === seq.current) show(s);
    } catch (e) {
      if (n === seq.current) toast("error", (e as Error).message);
    } finally {
      if (pending.current === request) pending.current = null;
    }
  };

  const stop = async () => {
    const n = ++seq.current;
    const earlier = pending.current;
    try {
      let s = await api.mastMove(0);
      if (earlier) {
        // Yoldaki hareket komutu "dur"dan sonra varmış olabilir: o bitince bir daha durdur.
        await earlier.catch(() => undefined);
        if (n !== seq.current) return;
        s = await api.mastMove(0);
      }
      if (n === seq.current) show(s);
    } catch {
      if (n !== seq.current) return;
      muteUntil.current = Date.now() + 4000;
      toast("error", "Dur komutu ulaşmadı. Motor hâlâ dönüyorsa 12 V’u kesin.");
    }
  };

  const direction = state?.direction ?? 0;
  return {
    state,
    error,
    direction,
    ready: !!state?.connected && !state.estop && !error,
    move,
    stop,
    /** Dönen yöne yeniden basmak durdurur. */
    toggle: (d: DirekYonu) => (direction === d ? stop() : move(d)),
  };
}

/** Klavyede Ğ yukarı, Ü aşağı (İngilizce düzende aynı yerdeki [ ve ]). */
export function direkTusu(e: { key: string }): DirekYonu | null {
  if (["ğ", "Ğ", "["].includes(e.key)) return 1;
  if (["ü", "Ü", "]"].includes(e.key)) return -1;
  return null;
}

/** Boşluk her zaman acil durdur: odaktaki yön düğmesini "tıklamasın" (motoru yeniden başlatmasın). */
export const boslukTiklamaz = {
  onKeyDown: (e: KeyboardEvent) => {
    if (e.code === "Space") e.preventDefault();
  },
  onKeyUp: (e: KeyboardEvent) => {
    if (e.code === "Space") e.preventDefault();
  },
};
