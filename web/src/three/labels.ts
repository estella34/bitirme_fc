/**
 * 3B sahnenin üstündeki HTML etiketleri (raf tabelaları, seçili göz etiketi).
 *
 * Etiketler tuvalin dışında, normal DOM öğeleridir (components/SceneLabels.tsx). Sahnedeki
 * `LabelProjector` her karede etiketin dünya konumunu ekrana izdüşürüp öğenin `transform`unu
 * yazar. Böylece etiketler React'in ana ağacında yaşar; sahne kapanırken ayrı bir React kökü
 * sökülmez (drei `Html` bunu yapıyordu ve sayfadan çıkarken çift silme hatası üretiyordu).
 */
import type { Rack } from "../types";

export interface Anchor {
  /** three.js koordinatında konum (x sağ, y yukarı, z izleyiciye). */
  pos: [number, number, number];
  el: HTMLElement;
}

export const anchors = new Map<string, Anchor>();

/** Rafın yerel eksenindeki bir noktayı (lx: gözler boyunca, up: yukarı, lz: derinlik −) three koordinatına çevirir. */
export function rackPoint(rack: Rack, lx: number, up: number, lz: number): [number, number, number] {
  const yaw = (rack.yaw_deg * Math.PI) / 180;
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  // Raf grubu w(rack.x, rack.y, 0) konumunda ve y ekseni etrafında yaw kadar dönük.
  return [rack.x + c * lx + s * lz, up, -rack.y - s * lx + c * lz];
}
