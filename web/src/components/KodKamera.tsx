import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { KareKodu } from "../types";

const EN_AZ_MS = 80; // kareler arası en az süre
const GORUNUR_MS = 3500; // kod görüntüden çıkınca "OKUNDU" bu kadar daha durur

/**
 * Raf kamerasının canlı görüntüsü, üstünde okunan kodlar. Kare ile kodları birlikte gelir
 * (`/api/cameras/{id}/kare`): çerçeve hep doğru yerde durur. `okunan` kabin açıkken okunan ayrı
 * kodları tutar; kamera değişse de sayaç sürer. Yalnız gösterir, stoğa bir şey yazmaz.
 */
export function KodKamera({ id, ad, okunan, onYeni }: { id: string; ad: string; okunan: Set<string>; onYeni: (kod: string, sayi: number) => void }) {
  const [kare, setKare] = useState<{ url: string; w: number; h: number; kodlar: KareKodu[] } | null>(null);
  const [son, setSon] = useState<{ metinler: string[]; an: number } | null>(null);
  const [koptu, setKoptu] = useState(false);
  const yeni = useRef(onYeni);
  yeni.current = onYeni;

  useEffect(() => {
    let calisiyor = true;
    let url: string | null = null;
    let zaman = 0;
    let hata = 0;
    const dongu = async () => {
      const t0 = performance.now();
      let bekle = EN_AZ_MS;
      try {
        if (!document.hidden) {
          const { blob, kodlar } = await api.cameraKare(id);
          const u = URL.createObjectURL(blob);
          const im = new Image();
          im.src = u;
          await im.decode();
          if (!calisiyor) return URL.revokeObjectURL(u);
          setKare({ url: u, w: im.naturalWidth, h: im.naturalHeight, kodlar });
          if (url) URL.revokeObjectURL(url);
          url = u;
          hata = 0;
          setKoptu(false);
          const an = Date.now();
          if (kodlar.length) {
            setSon({ metinler: kodlar.map((k) => k.text), an });
            for (const k of kodlar) {
              if (okunan.has(k.text)) continue;
              okunan.add(k.text);
              yeni.current(k.text, okunan.size);
            }
          } else setSon((s) => (s && an - s.an > GORUNUR_MS ? null : s));
        }
      } catch {
        if (++hata >= 3) setKoptu(true);
        bekle = 800;
      }
      if (calisiyor) zaman = window.setTimeout(dongu, Math.max(0, bekle - (performance.now() - t0)));
    };
    void dongu();
    return () => {
      calisiyor = false;
      window.clearTimeout(zaman);
      if (url) URL.revokeObjectURL(url);
    };
  }, [id, okunan]);

  if (!kare) return <p>{koptu ? "SİNYAL YOK" : "GÖRÜNTÜ BEKLENİYOR"}</p>;
  return (
    <>
      <img src={kare.url} alt={`${ad} canlı görüntüsü`} />
      {kare.kodlar.length > 0 && (
        <svg className="kb-kod-cerceve" viewBox={`0 0 ${kare.w} ${kare.h}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
          {kare.kodlar.map((k) => (
            <polygon key={k.text + k.polygon[0].join()} points={k.polygon.map(([x, y]) => `${x * kare.w},${y * kare.h}`).join(" ")} />
          ))}
        </svg>
      )}
      {koptu && <span className="kb-kod-koptu">GÖRÜNTÜ KESİLDİ</span>}
      {okunan.size > 0 && <span className="kb-kod-sayi">OKUNAN {okunan.size}</span>}
      {son && (
        <span className="kb-kod-okundu" role="status">
          <b>OKUNDU</b>
          <span>{son.metinler.length > 2 ? `${son.metinler.slice(0, 2).join(" · ")} +${son.metinler.length - 2}` : son.metinler.join(" · ")}</span>
        </span>
      )}
    </>
  );
}
