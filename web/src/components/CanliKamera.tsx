import { useEffect, useRef, useState } from "react";
import { api } from "../api";

/**
 * Bir raf kamerasının canlı akışı (büyütülmüş görüntü için). Küçük ekranlar saniyede bir yenilenen
 * kare kullanır: tarayıcı aynı sunucuya 6 bağlantıdan fazlasını açmaz, akış yalnız büyütülen tek
 * kamerada açılır. Bileşen kalkınca adres boşaltılır; yoksa tarayıcı akışı açık tutabiliyor ve
 * birkaç aç-kapadan sonra bağlantılar bitiyor.
 */
export function CanliKamera({ id, ad, fps = 8 }: { id: string; ad: string; fps?: number }) {
  const ref = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let bekle = 0;
    const ac = () => {
      el.src = api.cameraStreamUrl(id, fps, Date.now());
    };
    const hata = () => {
      bekle = window.setTimeout(ac, 2000);
    };
    el.addEventListener("error", hata);
    ac();
    return () => {
      window.clearTimeout(bekle);
      el.removeEventListener("error", hata);
      el.removeAttribute("src");
    };
  }, [id, fps]);
  // Akışın ilk karesi gelene kadar (~1 sn) siyah kalmasın: arkada son tek kare durur.
  const [ilk] = useState(() => api.cameraSnapshotUrl(id, Date.now()));
  return <img ref={ref} alt={`${ad} canlı görüntüsü`} style={{ background: `url("${ilk}") center / contain no-repeat` }} />;
}
