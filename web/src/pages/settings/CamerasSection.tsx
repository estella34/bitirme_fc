import { useEffect, useState } from "react";
import { api } from "../../api";
import { useStore } from "../../store";
import type { CameraNode, DiscoveredCamera, SettingsBundle } from "../../types";
import { Button, Field, NumberInput, Select, Switch, TextInput } from "../../ui";

interface CameraSettings {
  nodes: CameraNode[];
  shared_key: string;
  discovery: boolean;
  preview_width: number;
  preview_fps: number;
}

export function CamerasSection({
  bundle,
  onChanged,
  readOnly,
}: {
  bundle: SettingsBundle;
  onChanged: () => void;
  readOnly: boolean;
}) {
  const toast = useStore((s) => s.toast);
  const saved = bundle.values.cameras as unknown as CameraSettings;
  const [draft, setDraft] = useState<CameraSettings>(saved);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [found, setFound] = useState<DiscoveredCamera[]>([]);

  useEffect(() => setDraft(saved), [saved]);
  useEffect(() => {
    api
      .cameras()
      .then((d) => setFound(d.discovered))
      .catch(() => {});
  }, []);

  const dirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const setNode = (i: number, patch: Partial<CameraNode>) =>
    setDraft((d) => ({ ...d, nodes: d.nodes.map((n, k) => (k === i ? { ...n, ...patch } : n)) }));
  const add = (id?: string, address = "auto") => {
    const used = new Set(draft.nodes.map((n) => n.id));
    let n = 1;
    while (used.has(`cam${n}`)) n++;
    const nodeId = id && !used.has(id) ? id : `cam${n}`;
    setDraft((d) => ({
      ...d,
      nodes: [
        ...d.nodes,
        { id: nodeId, name: `Kamera ${d.nodes.length + 1}`, kind: "pi", address, enabled: true, height_mm: 500, side: "left", rotation: 0, vfov_deg: 49.5, focus_m: 0, focus_auto: true, edge_inset_m: 0, exposure_us: 0, gain: 0 },
      ],
    }));
  };

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.saveSettings("cameras", draft as unknown as Record<string, unknown>);
      toast("ok", "Kamera ayarları kaydedildi");
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const unknown = found.filter((f) => !draft.nodes.some((n) => n.id === f.id));

  return (
    <form
      className="settings-form"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <header className="settings-head">
        <h2>Kameralar</h2>
        <p>
          Her kamera bir Raspberry Pi'ye bağlıdır ve ağ üzerinden gelir. Adres “auto” ise Pi kendini ağda duyurur ve
          kimliğinden (cam1, cam2…) bulunur; DHCP adresi değişse de çalışır. Yükseklik, merceğin yerden yüksekliğidir.
        </p>
      </header>

      <div className="cam-nodes">
        {draft.nodes.map((n, i) => (
          <fieldset key={i} className="cam-node" disabled={readOnly}>
            <legend>
              <Switch checked={n.enabled} onChange={(v) => setNode(i, { enabled: v })} label={n.name || n.id} />
              <Button size="sm" variant="ghost" icon="trash" onClick={() => setDraft((d) => ({ ...d, nodes: d.nodes.filter((_, k) => k !== i) }))}>
                Kaldır
              </Button>
            </legend>
            <div className="form form-grid">
              <Field label="Kimlik" hint="Pi'deki DEPOGOZ_CAM_ID ile aynı">
                {(id) => <TextInput id={id} value={n.id} spellCheck={false} onChange={(e) => setNode(i, { id: e.target.value.toLowerCase() })} />}
              </Field>
              <Field label="Ad">{(id) => <TextInput id={id} value={n.name} onChange={(e) => setNode(i, { name: e.target.value })} />}</Field>
              <Field label="Tür">
                {(id) => (
                  <Select
                    id={id}
                    value={n.kind}
                    onChange={(e) => setNode(i, { kind: e.target.value as CameraNode["kind"], address: e.target.value === "pi" ? "auto" : "1" })}
                  >
                    <option value="pi">Raspberry Pi (ağ)</option>
                    <option value="jetson_csi">Jetson CSI (CamArray kanalı)</option>
                  </Select>
                )}
              </Field>
              <Field label={n.kind === "pi" ? "Adres" : "Kanal"} hint={n.kind === "pi" ? "auto ya da http://192.168.1.21:8080" : "1–4"}>
                {(id) => <TextInput id={id} value={n.address} spellCheck={false} onChange={(e) => setNode(i, { address: e.target.value })} />}
              </Field>
              <Field label="Yükseklik">
                {(id) => <NumberInput id={id} value={n.height_mm} unit="mm" onChange={(v) => setNode(i, { height_mm: v })} />}
              </Field>
              <Field label="Baktığı yön">
                {(id) => (
                  <Select id={id} value={n.side} onChange={(e) => setNode(i, { side: e.target.value as CameraNode["side"] })}>
                    <option value="left">Sol (raf solda)</option>
                    <option value="right">Sağ (raf sağda)</option>
                    <option value="front">Ön</option>
                  </Select>
                )}
              </Field>
              <Field label="Dikey görüş açısı" hint="Görüntünün yukarıdan aşağıya açısı. Kapsama planı bununla kameranın rafın hangi yüksekliklerini gördüğünü hesaplar; ölçüp girin.">
                {(id) => <NumberInput id={id} value={n.vfov_deg ?? 49.5} unit="°" onChange={(v) => setNode(i, { vfov_deg: v })} />}
              </Field>
              <Field label="Gövde kenarından içeride" hint="Merceğin, kameranın baktığı yandaki gövde kenarından ne kadar içeride olduğu. Kenardaysa 0. Odak bununla hesaplanır.">
                {(id) => <NumberInput id={id} value={n.edge_inset_m ?? 0} unit="m" onChange={(v) => setNode(i, { edge_inset_m: v })} />}
              </Field>
              <Field label="Bakış açısı sapması" hint="Kamera yana tam dik bakmıyorsa sapma açısı (sola +). Kodun hangi göze ait olduğu robotun konumu ve bu açıyla hesaplanır; rafın ortasındaki işareti görüntünün ortasına getirerek ölçün.">
                {(id) => <NumberInput id={id} value={n.yaw_offset_deg ?? 0} unit="°" onChange={(v) => setNode(i, { yaw_offset_deg: v })} />}
              </Field>
              <Field label="Odak" hint="Açıksa sistem hesaplar: rafa uzaklık − (gövde yarı genişliği − kenardan içeride) + etiket derinliği (Ayarlar → Tarama). Kapalıysa aşağıdaki uzaklık kullanılır.">
                {() => <Switch checked={n.focus_auto ?? true} onChange={(v) => setNode(i, { focus_auto: v })} label="Odağı otomatik hesapla" />}
              </Field>
              {!(n.focus_auto ?? true) && (
                <Field label="Odak uzaklığı" hint="Odak bu uzaklığa kilitlenir. 0: Pi açılışta kendi odaklar.">
                  {(id) => <NumberInput id={id} value={n.focus_m ?? 0} unit="m" onChange={(v) => setNode(i, { focus_m: v })} />}
                </Field>
              )}
              <Field label="Pozlama süresi" hint="0: otomatik. Hareket hâlinde okumak için 1000–2000 µs; görüntü kararırsa kazancı artırın ya da ışık ekleyin.">
                {(id) => <NumberInput id={id} value={n.exposure_us ?? 0} unit="µs" onChange={(v) => setNode(i, { exposure_us: Math.round(v) })} />}
              </Field>
              <Field label="Kazanç" hint="Pozlama elle verildiğinde analog kazanç (1–16). 0: değiştirme.">
                {(id) => <NumberInput id={id} value={n.gain ?? 0} onChange={(v) => setNode(i, { gain: v })} />}
              </Field>
              <Field label="Görüntüyü döndür" hint="Kamera yan ya da ters takılıysa">
                {(id) => (
                  <Select id={id} value={n.rotation} onChange={(e) => setNode(i, { rotation: Number(e.target.value) as CameraNode["rotation"] })}>
                    <option value={0}>Döndürme</option>
                    <option value={90}>90° sağa</option>
                    <option value={180}>180°</option>
                    <option value={270}>90° sola</option>
                  </Select>
                )}
              </Field>
            </div>
          </fieldset>
        ))}
      </div>

      {!readOnly && (
        <div className="actions">
          <Button icon="plus" onClick={() => add()}>
            Kamera ekle
          </Button>
          {unknown.map((f) => (
            <Button key={f.id} variant="ghost" icon="plus" onClick={() => add(f.id)}>
              Ağda bulunan {f.id} ({f.ip})
            </Button>
          ))}
        </div>
      )}

      <div className="form form-grid">
        <div className="form-heading">
          <h3>Ağ</h3>
        </div>
        <div className="fld fld-wide">
          <Switch
            checked={draft.discovery}
            onChange={(v) => setDraft((d) => ({ ...d, discovery: v }))}
            label="Ağ duyurusunu dinle"
            hint="Pi'lerin adresini kendiliğinden bulur (UDP 45454)."
            disabled={readOnly}
          />
        </div>
        <Field label="Paylaşılan anahtar" hint="Pi'lerde DEPOGOZ_KEY ile aynı olmalı. Boş: doğrulama yok.">
          {(id) => (
            <TextInput
              id={id}
              value={draft.shared_key}
              autoComplete="off"
              spellCheck={false}
              disabled={readOnly}
              onChange={(e) => setDraft((d) => ({ ...d, shared_key: e.target.value }))}
            />
          )}
        </Field>
        <Field label="Önizleme genişliği">
          {(id) => <NumberInput id={id} value={draft.preview_width} unit="px" disabled={readOnly} onChange={(v) => setDraft((d) => ({ ...d, preview_width: v }))} />}
        </Field>
        <Field label="Önizleme hızı">
          {(id) => <NumberInput id={id} value={draft.preview_fps} unit="kare/s" disabled={readOnly} onChange={(v) => setDraft((d) => ({ ...d, preview_fps: v }))} />}
        </Field>
      </div>

      {error && (
        <p className="error" role="alert">
          Kaydedilemedi: {error}
        </p>
      )}
      {!readOnly && (
        <div className="form-actions sticky">
          <Button variant="primary" type="submit" busy={busy} disabled={!dirty}>
            Kaydet
          </Button>
          <Button variant="ghost" disabled={!dirty || busy} onClick={() => setDraft(saved)}>
            Geri al
          </Button>
        </div>
      )}
    </form>
  );
}
