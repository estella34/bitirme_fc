import { useEffect, useState } from "react";

/** Kameranın iç parametreleri (görüntü boyutuna bölünmüş) ve gelen görüntünün boyutu. */
export interface FrameIntr {
  fx: number;
  fy: number;
  cx: number;
  cy: number;
  w: number;
  h: number;
}

/** Sunucu "yeni kareyi bekle"yi bilmiyorsa (eski sürüm) yoklama aralığı. */
const FRAME_MS = 33;

/**
 * Ön kameradan kareleri tek tek çeker, kameranın kendi temposunda.
 *
 * Her istek bir önceki karenin numarasını (`after`) yollar; sunucu yeni kare çıkınca yanıt
 * verir. Önceden sabit aralıkla yokluyorduk: kamera 15 kare/sn verirken istekler 20–30/sn
 * gidiyor, bazı kareler iki kez gösterilip bazıları atlanıyordu. Robot dururken fark
 * edilmiyor, sürerken görüntü takılır gibi akıyordu (22 Kasım).
 *
 * Kare, gösterilmeden önce çözülür (decode): yeni kare ekrana yarım ya da gecikmeli
 * düşmez, çözme işi sayfanın geri kalanını bekletmez.
 *
 * Neden akış (multipart MJPEG) değil: kamera bir an kopunca ya da Wi-Fi takılınca akış biter,
 * Safari bunu hata olarak bildirmez ve görüntü sayfa yenilenene kadar siyah kalırdı. Kare
 * kare çekmede başarısız bir istek yalnız o kareyi kaçırır; sonraki istek görüntüyü geri
 * getirir.
 */
export function useFrontFrame(
  view: "color" | "depth",
  enabled: boolean,
  width = 640,
): { src: string | null; lost: boolean; fps: number; intr: FrameIntr | null } {
  const [src, setSrc] = useState<string | null>(null);
  const [intr, setIntr] = useState<FrameIntr | null>(null);
  const [lost, setLost] = useState(false);
  const [fps, setFps] = useState(0);
  useEffect(() => {
    if (!enabled) {
      setSrc(null);
      return;
    }
    let alive = true;
    let url: string | null = null;
    let seq: string | null = null; // son gösterilen karenin numarası
    let intrKey = "";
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
          const after = seq != null ? `&after=${seq}` : "";
          const res = await fetch(`/api/robot/front.jpg?view=${view}&w=${width}${after}`, {
            credentials: "same-origin",
            cache: "no-store",
          });
          if (!res.ok) throw new Error(String(res.status));
          const got = res.headers.get("X-Frame");
          const ih = res.headers.get("X-Intrinsics");
          const blob = await res.blob();
          if (!alive) return;
          misses = 0;
          setLost(false);
          if (got == null || got !== seq) {
            // yeni kare: önce çöz, sonra göster
            const next = URL.createObjectURL(blob);
            const img = new Image();
            img.src = next;
            try {
              await img.decode();
            } catch {
              /* çözülemedi: yine de gösterilsin, tarayıcı kendisi dener */
            }
            if (!alive) {
              URL.revokeObjectURL(next);
              return;
            }
            const key = `${ih}|${img.naturalWidth}x${img.naturalHeight}`;
            if (key !== intrKey) {
              intrKey = key;
              const v = (ih ?? "").split(",").map(Number);
              setIntr(
                v.length === 4 && v.every(Number.isFinite) && img.naturalWidth > 0
                  ? { fx: v[0], fy: v[1], cx: v[2], cy: v[3], w: img.naturalWidth, h: img.naturalHeight }
                  : null,
              );
            }
            if (url) URL.revokeObjectURL(url);
            url = next;
            setSrc(next);
            frames += 1;
          }
          seq = got;
          const now = performance.now();
          if (now - since >= 2000) {
            setFps(Math.round((frames * 1000) / (now - since)));
            frames = 0;
            since = now;
          }
          // Sunucu yeni kareyi bekleyip veriyorsa hemen sonrakini iste; eski sunucuda
          // istek ne kadar sürdüyse o kadar az bekle.
          wait = got != null ? 0 : Math.max(0, FRAME_MS - (now - started));
        } catch {
          misses += 1;
          seq = null;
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
  return { src, lost, fps: lost ? 0 : fps, intr };
}
