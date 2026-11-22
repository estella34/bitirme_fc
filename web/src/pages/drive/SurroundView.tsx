import { useEffect, useRef } from "react";
import { useStore } from "../../store";
import type { TeleopState } from "../../types";
import { drawSurroundings, readPalette, type SafetyCfg } from "./surroundings";

/** LiDAR çevre görünümü (kat planı gibi); her karede son tarama ve durumla yeniden çizilir. */
export function SurroundView({
  scan,
  state,
  safety,
  lidar,
  range,
  originY,
  compact,
  className,
}: {
  scan: { current: number[] };
  state: TeleopState | null;
  safety: SafetyCfg;
  lidar: { x: number; y: number };
  range: number;
  originY: number;
  compact?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const latest = useRef({ state, safety, lidar, range, originY, compact });
  latest.current = { state, safety, lidar, range, originY, compact };
  const theme = useStore((s) => s.theme);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d")!;
    const colors = readPalette();
    let raf = 0;
    // Yalnız veri ya da boyut değişince çiz: veri saniyede ~10 kez gelir, ekran 60–120 kez
    // yenilenir. Her karede baştan çizmek boşuna işlemci ve pil harcıyordu.
    let drawnOpts: unknown = null;
    let drawnScan: unknown = null;
    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (w > 0 && h > 0) {
        const resized = canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr);
        if (resized) {
          canvas.width = Math.round(w * dpr);
          canvas.height = Math.round(h * dpr);
        }
        if (resized || drawnOpts !== latest.current || drawnScan !== scan.current) {
          drawnOpts = latest.current;
          drawnScan = scan.current;
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          drawSurroundings(ctx, w, h, {
            ...latest.current,
            scan: scan.current,
            colors,
          });
        }
      }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [scan, theme]);

  return (
    <canvas
      ref={ref}
      className={className}
      aria-label="Robotun çevresi yukarıdan: açık renk görülen boş zemin, çizgiler duvar ve engeller, koyu alan görülmeyen yer"
    />
  );
}
