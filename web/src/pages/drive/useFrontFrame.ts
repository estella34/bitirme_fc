import { useEffect, useState } from "react";

/** Hedef kare aralığı: RealSense 15 kare/sn verir. Ağ ya da sunucu yavaşsa kendiliğinden düşer. */
const FRAME_MS = 33; // en çok ~30 kare/sn (kameranın verdiği kadar)

/**
 * Ön kameradan kareleri tek tek çeker (saniyede ~15'e kadar).
 *
 * Neden akış (multipart MJPEG) değil: kamera bir an kopunca ya da Wi-Fi takılınca akış biter,
 * Safari bunu hata olarak bildirmez ve görüntü sayfa yenilenene kadar siyah kalırdı. Kare kare
 * çekmede başarısız bir istek yalnız o kareyi kaçırır; sonraki istek görüntüyü geri getirir.
 */
export function useFrontFrame(
  view: "color" | "depth",
  enabled: boolean,
  width = 640,
): { src: string | null; lost: boolean; fps: number } {
  const [src, setSrc] = useState<string | null>(null);
  const [lost, setLost] = useState(false);
  const [fps, setFps] = useState(0);
  useEffect(() => {
    if (!enabled) {
      setSrc(null);
      return;
    }
    let alive = true;
    let url: string | null = null;
    let misses = 0;
    let frames = 0;
    let since = performance.now();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      const started = performance.now();
      let wait = 0;
      if (document.hidden) {
        wait = 1000; // sekme arkadayken kamera ve ağ boşuna yorulmasın
      } else {
        try {
          const res = await fetch(`/api/robot/front.jpg?view=${view}&w=${width}`, {
            credentials: "same-origin",
            cache: "no-store",
          });
          if (!res.ok) throw new Error(String(res.status));
          const next = URL.createObjectURL(await res.blob());
          if (!alive) {
            URL.revokeObjectURL(next);
            return;
          }
          if (url) URL.revokeObjectURL(url);
          url = next;
          setSrc(next);
          misses = 0;
          setLost(false);
          frames += 1;
          const now = performance.now();
          if (now - since >= 2000) {
            setFps(Math.round((frames * 1000) / (now - since)));
            frames = 0;
            since = now;
          }
          // istek ne kadar sürdüyse o kadar az bekle (yavaş ağda bekleme sıfıra iner)
          wait = Math.max(0, FRAME_MS - (now - started));
        } catch {
          misses += 1;
          if (misses >= 6) setLost(true); // ~1 sn kare gelmedi
          wait = misses >= 6 ? 1000 : 250;
        }
      }
      if (alive) timer = setTimeout(tick, wait);
    };
    void tick();
    return () => {
      alive = false;
      clearTimeout(timer);
      if (url) URL.revokeObjectURL(url);
    };
  }, [view, enabled, width]);
  return { src, lost, fps: lost ? 0 : fps };
}
