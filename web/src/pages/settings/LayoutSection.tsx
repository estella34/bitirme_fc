import { useState } from "react";
import { api } from "../../api";
import { attempt, useStore } from "../../store";
import type { Rack, Warehouse } from "../../types";
import { Button, Confirm, Empty, Field, Modal, NumberInput, TextInput } from "../../ui";

/** Depo düzeni: depolar ve raflar. Dijital ikiz, görevler ve simülasyon bu düzenden kurulur. */
export function LayoutSection({ readOnly }: { readOnly: boolean }) {
  const warehouses = useStore((s) => s.warehouses);
  const warehouseId = useStore((s) => s.warehouseId);
  const twin = useStore((s) => s.twin);
  const loadWarehouses = useStore((s) => s.loadWarehouses);
  const loadWarehouse = useStore((s) => s.loadWarehouse);
  const [adding, setAdding] = useState<"warehouse" | "rack" | null>(null);
  const [removing, setRemoving] = useState<Rack | Warehouse | null>(null);
  const wh = twin?.warehouse;

  const refresh = async () => {
    await loadWarehouses();
    const id = useStore.getState().warehouseId;
    if (id != null) await loadWarehouse(id);
  };

  return (
    <div className="settings-form">
      <header className="settings-head">
        <h2>Depo düzeni</h2>
        <p>
          Rafların konumu depo ekseninde metre cinsindendir: köken bir köşe, x doğuya, y kuzeye. Yön 0° iken rafın ön
          yüzü güneye (−y) bakar. Gözler <code>RAF-SEVİYE-POZİSYON</code> biçiminde kendiliğinden adlandırılır.
        </p>
      </header>

      <div className="wh-tabs">
        {warehouses.map((w) => (
          <button key={w.id} type="button" className="chip-btn" aria-pressed={w.id === warehouseId} onClick={() => attempt(() => loadWarehouse(w.id))}>
            {w.name} <small>{w.code}</small>
          </button>
        ))}
        {!readOnly && (
          <Button size="sm" icon="plus" onClick={() => setAdding("warehouse")}>
            Depo ekle
          </Button>
        )}
      </div>

      {wh && twin && (
        <>
          <WarehouseForm key={wh.id} warehouse={wh} readOnly={readOnly} onSaved={refresh} onDelete={() => setRemoving(wh)} canDelete={warehouses.length > 1} />
          <FloorPlan warehouse={wh} racks={twin.racks} />
          <div className="settings-subhead">
            <h3>Raflar ({twin.racks.length})</h3>
            <div className="actions">
              <a className="btn sm" href={api.labelSheetUrl(wh.id)} target="_blank" rel="noreferrer">
                Adres etiketlerini yazdır
              </a>
              {!readOnly && (
                <Button size="sm" variant="primary" icon="plus" onClick={() => setAdding("rack")}>
                  Raf ekle
                </Button>
              )}
            </div>
          </div>
          {twin.racks.length === 0 ? (
            <Empty title="Bu depoda raf yok.">İlk rafı ekleyin; gözler ve adres etiketleri kendiliğinden oluşur.</Empty>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Raf</th>
                    <th scope="col">x (m)</th>
                    <th scope="col">y (m)</th>
                    <th scope="col">Yön (°)</th>
                    <th scope="col">Seviye × göz</th>
                    <th scope="col">Göz ölçüsü</th>
                    <th scope="col">
                      <span className="sr-only">İşlemler</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {twin.racks.map((r) => (
                    <RackRow key={r.id} rack={r} readOnly={readOnly} onSaved={refresh} onDelete={() => setRemoving(r)} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {adding === "warehouse" && <WarehouseDialog onClose={() => setAdding(null)} onDone={refresh} />}
      {adding === "rack" && wh && <RackDialog warehouse={wh} onClose={() => setAdding(null)} onDone={refresh} />}
      {removing && (
        <Confirm
          title={"levels" in removing ? `${removing.code} rafını sil` : `${removing.name} deposunu sil`}
          confirmLabel="Sil"
          danger
          onClose={() => setRemoving(null)}
          onConfirm={async () => {
            const ok = await attempt(
              () => ("levels" in removing ? api.deleteRack(removing.id) : api.deleteWarehouse(removing.id)),
              "Silindi",
            );
            if (ok) await refresh();
          }}
        >
          {"levels" in removing ? (
            <p>
              Rafın {removing.levels * removing.positions} gözü, bu gözlerin stok kaydı ve tarama sonuçları da silinir.
              Bu işlem geri alınamaz.
            </p>
          ) : (
            <p>Deponun bütün rafları, stok kaydı, taramaları ve haritası silinir. Bu işlem geri alınamaz.</p>
          )}
        </Confirm>
      )}
    </div>
  );
}

function WarehouseForm({
  warehouse,
  readOnly,
  onSaved,
  onDelete,
  canDelete,
}: {
  warehouse: Warehouse;
  readOnly: boolean;
  onSaved: () => Promise<void>;
  onDelete: () => void;
  canDelete: boolean;
}) {
  const [name, setName] = useState(warehouse.name);
  const [width, setWidth] = useState(warehouse.width_m);
  const [length, setLength] = useState(warehouse.length_m);
  const dirty = name !== warehouse.name || width !== warehouse.width_m || length !== warehouse.length_m;
  return (
    <div className="form form-grid">
      <Field label="Depo adı">{(id) => <TextInput id={id} value={name} disabled={readOnly} onChange={(e) => setName(e.target.value)} />}</Field>
      <Field label="Genişlik (x)">{(id) => <NumberInput id={id} value={width} unit="m" disabled={readOnly} onChange={setWidth} />}</Field>
      <Field label="Uzunluk (y)">{(id) => <NumberInput id={id} value={length} unit="m" disabled={readOnly} onChange={setLength} />}</Field>
      {!readOnly && (
        <div className="fld fld-end">
          <Button
            variant="primary"
            disabled={!dirty}
            onClick={async () => {
              if (await attempt(() => api.updateWarehouse(warehouse.id, { name, width_m: width, length_m: length }), "Depo güncellendi"))
                await onSaved();
            }}
          >
            Kaydet
          </Button>
          <Button variant="ghost" icon="trash" disabled={!canDelete} title={canDelete ? undefined : "Son depo silinemez"} onClick={onDelete}>
            Depoyu sil
          </Button>
        </div>
      )}
    </div>
  );
}

function RackRow({ rack, readOnly, onSaved, onDelete }: { rack: Rack; readOnly: boolean; onSaved: () => Promise<void>; onDelete: () => void }) {
  const [x, setX] = useState(rack.x);
  const [y, setY] = useState(rack.y);
  const [yaw, setYaw] = useState(rack.yaw_deg);
  const dirty = x !== rack.x || y !== rack.y || yaw !== rack.yaw_deg;
  return (
    <tr>
      <td>
        <b className="rack-code">{rack.code}</b>
      </td>
      <td>
        <NumberInput value={x} onChange={setX} disabled={readOnly} aria-label={`${rack.code} x`} />
      </td>
      <td>
        <NumberInput value={y} onChange={setY} disabled={readOnly} aria-label={`${rack.code} y`} />
      </td>
      <td>
        <NumberInput value={yaw} onChange={setYaw} disabled={readOnly} aria-label={`${rack.code} yön`} />
      </td>
      <td>
        {rack.levels} × {rack.positions}
      </td>
      <td className="muted">
        {rack.bay_width_m} × {rack.depth_m} × {rack.level_height_m} m
      </td>
      <td className="row-actions">
        {!readOnly && (
          <>
            <Button
              size="sm"
              variant="primary"
              disabled={!dirty}
              onClick={async () => {
                if (await attempt(() => api.updateRack(rack.id, { x, y, yaw_deg: yaw }), `${rack.code} güncellendi`)) await onSaved();
              }}
            >
              Kaydet
            </Button>
            <Button size="sm" variant="ghost" icon="trash" onClick={onDelete} aria-label={`${rack.code} rafını sil`} />
          </>
        )}
      </td>
    </tr>
  );
}

function WarehouseDialog({ onClose, onDone }: { onClose: () => void; onDone: () => Promise<void> }) {
  const loadWarehouse = useStore((s) => s.loadWarehouse);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [width, setWidth] = useState(20);
  const [length, setLength] = useState(12);
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title="Depo ekle"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button
            variant="primary"
            busy={busy}
            disabled={!code.trim() || !name.trim()}
            onClick={async () => {
              setBusy(true);
              const wh = await attempt(() => api.createWarehouse({ code: code.trim(), name: name.trim(), width_m: width, length_m: length }), "Depo eklendi");
              setBusy(false);
              if (wh) {
                await onDone();
                await loadWarehouse(wh.id);
                onClose();
              }
            }}
          >
            Depoyu ekle
          </Button>
        </>
      }
    >
      <div className="form form-grid">
        <Field label="Kod" hint="Kısa ve benzersiz, ör. IST1">
          {(id) => <TextInput id={id} value={code} maxLength={32} autoFocus onChange={(e) => setCode(e.target.value.toUpperCase())} />}
        </Field>
        <Field label="Ad">{(id) => <TextInput id={id} value={name} maxLength={128} onChange={(e) => setName(e.target.value)} />}</Field>
        <Field label="Genişlik (x)">{(id) => <NumberInput id={id} value={width} unit="m" onChange={setWidth} />}</Field>
        <Field label="Uzunluk (y)">{(id) => <NumberInput id={id} value={length} unit="m" onChange={setLength} />}</Field>
      </div>
    </Modal>
  );
}

function RackDialog({ warehouse, onClose, onDone }: { warehouse: Warehouse; onClose: () => void; onDone: () => Promise<void> }) {
  const [v, setV] = useState({ code: "", x: 2, y: 5, yaw_deg: 0, levels: 3, positions: 4, bay_width_m: 1.2, depth_m: 0.8, level_height_m: 0.5 });
  const [busy, setBusy] = useState(false);
  const num = (key: keyof typeof v, label: string, unit?: string, hint?: string) => (
    <Field label={label} hint={hint}>
      {(id) => <NumberInput id={id} value={v[key] as number} unit={unit} onChange={(n) => setV((s) => ({ ...s, [key]: n }))} />}
    </Field>
  );
  return (
    <Modal
      title="Raf ekle"
      onClose={onClose}
      wide
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Vazgeç
          </Button>
          <Button
            variant="primary"
            busy={busy}
            disabled={!v.code.trim()}
            onClick={async () => {
              setBusy(true);
              const ok = await attempt(
                () => api.createRack({ ...v, code: v.code.trim(), levels: Math.round(v.levels), positions: Math.round(v.positions), warehouse_id: warehouse.id }),
                `${v.code} rafı eklendi: ${Math.round(v.levels) * Math.round(v.positions)} göz`,
              );
              setBusy(false);
              if (ok) {
                await onDone();
                onClose();
              }
            }}
          >
            Rafı ekle
          </Button>
        </>
      }
    >
      <div className="form form-grid">
        <Field label="Raf kodu" hint="ör. A01. Göz kodları A01-1-1 biçiminde olur.">
          {(id) => <TextInput id={id} value={v.code} maxLength={32} autoFocus onChange={(e) => setV((s) => ({ ...s, code: e.target.value.toUpperCase() }))} />}
        </Field>
        {num("yaw_deg", "Yön", "°", "0: ön yüz güneye (−y) bakar · 180: kuzeye")}
        {num("x", "Ön-sol köşe x", "m")}
        {num("y", "Ön-sol köşe y", "m")}
        {num("levels", "Seviye sayısı")}
        {num("positions", "Göz sayısı (yan yana)")}
        {num("bay_width_m", "Göz genişliği", "m")}
        {num("level_height_m", "Seviye yüksekliği", "m")}
        {num("depth_m", "Derinlik", "m")}
      </div>
    </Modal>
  );
}

/** Deponun kuş bakışı krokisi: rafların doğru yere ve yöne konduğunu gözle doğrulamak için. */
function FloorPlan({ warehouse, racks }: { warehouse: Warehouse; racks: Rack[] }) {
  const robot = useStore((s) => s.robot);
  const W = warehouse.width_m;
  const L = warehouse.length_m;
  const pad = 0.6;
  return (
    <svg className="floorplan" viewBox={`${-pad} ${-pad} ${W + 2 * pad} ${L + 2 * pad}`} role="img" aria-label="Depo krokisi">
      <rect className="fp-floor" x={0} y={0} width={W} height={L} />
      {racks.map((r) => {
        const len = r.positions * r.bay_width_m;
        // Dünya y ekseni yukarı; SVG y aşağı: y'yi çevir, dönüş açısının işaretini değiştir.
        return (
          <g key={r.id} transform={`translate(${r.x} ${L - r.y}) rotate(${-r.yaw_deg})`}>
            <rect className="fp-rack" x={0} y={-r.depth_m} width={len} height={r.depth_m} />
            <line className="fp-front" x1={0} y1={0} x2={len} y2={0} />
            <text className="fp-label" x={len / 2} y={-r.depth_m / 2} transform={`rotate(${r.yaw_deg} ${len / 2} ${-r.depth_m / 2})`}>
              {r.code}
            </text>
          </g>
        );
      })}
      {robot?.online && (
        <g transform={`translate(${robot.x} ${L - robot.y}) rotate(${(-robot.yaw * 180) / Math.PI})`}>
          <rect className="fp-robot" x={-0.33} y={-0.25} width={0.66} height={0.5} rx={0.06} />
          <path className="fp-robot-dir" d="M0.33 0 L0.6 0" />
        </g>
      )}
    </svg>
  );
}
