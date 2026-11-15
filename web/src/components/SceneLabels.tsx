import { useEffect, useRef } from "react";
import { STATUS } from "../format";
import { useStore } from "../store";
import { anchors, rackPoint } from "../three/labels";
import type { ReactNode } from "react";
import type { LocationState } from "../types";

/** Sahnenin üstündeki etiket katmanı: raf tabelaları ve seçili / üzerine gelinen gözün etiketi. */
export function SceneLabels() {
  const racks = useStore((s) => s.twin?.racks);
  const selectedId = useStore((s) => s.selectedId);
  const hoverId = useStore((s) => s.hoverId);
  const locations = useStore((s) => s.locations);
  if (!racks) return null;
  const tagged = [...new Set([selectedId, hoverId])]
    .map((id) => (id != null ? locations[id] : undefined))
    .filter((l): l is LocationState => !!l);
  return (
    <div className="scene-labels" aria-hidden="true">
      {racks.map((r) => (
        <Label key={`rack-${r.id}`} id={`rack-${r.id}`} pos={rackPoint(r, 0.05, r.levels * r.level_height_m + 0.42, 0)}>
          <div className="rack-sign">{r.code}</div>
        </Label>
      ))}
      {tagged.map((loc) => {
        const rack = racks.find((r) => r.id === loc.rack_id);
        if (!rack) return null;
        const pos = rackPoint(rack, (loc.position - 0.5) * rack.bay_width_m, loc.level * rack.level_height_m + 0.15, 0.14);
        return (
          <Label key={`loc-${loc.id}`} id={`loc-${loc.id}`} pos={pos} center>
            <div className={`cell-tag${loc.id === selectedId ? " is-selected" : ""}`}>
              <b>{loc.code}</b>
              <i style={{ background: loc.status ? STATUS[loc.status].color : STATUS.pending.color }} />
            </div>
          </Label>
        );
      })}
    </div>
  );
}

function Label({ id, pos, center, children }: { id: string; pos: [number, number, number]; center?: boolean; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [x, y, z] = pos;
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    anchors.set(id, { pos: [x, y, z], el });
    return () => void anchors.delete(id);
  }, [id, x, y, z]);
  // İlk kare izdüşürülene kadar görünmesin (sol üst köşede belirip atlamasın).
  return (
    <div ref={ref} className={`scene-label${center ? " is-center" : ""}`} style={{ display: "none" }}>
      {children}
    </div>
  );
}

