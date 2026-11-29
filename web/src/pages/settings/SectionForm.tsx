import { useEffect, useMemo, useState } from "react";
import { api } from "../../api";
import { useStore } from "../../store";
import type { SettingsBundle } from "../../types";
import { Button, Confirm, Field, NumberInput, Select, Switch, TextInput } from "../../ui";
import type { FieldDef, SectionDef } from "./sections";

/** Dizi gibi değerler içerikle karşılaştırılır (her seçimde yeni dizi oluşur). */
const same = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b);

/** Tanımdan üretilen ayar formu: taslak tutar, kaydeder, varsayılana döndürür. */
export function SectionForm({
  def,
  bundle,
  onChanged,
  readOnly,
}: {
  def: SectionDef;
  bundle: SettingsBundle;
  onChanged: () => void;
  readOnly: boolean;
}) {
  const toast = useStore((s) => s.toast);
  const warehouses = useStore((s) => s.warehouses);
  const saved = bundle.values[def.section];
  const [draft, setDraft] = useState<Record<string, unknown>>(saved);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);

  useEffect(() => {
    setDraft(saved);
    setError(null);
  }, [saved, def.section]);

  const dirty = useMemo(() => Object.keys(draft).some((k) => !same(draft[k], saved[k])), [draft, saved]);
  const isDefault = useMemo(
    () => JSON.stringify(saved) === JSON.stringify(bundle.defaults[def.section]),
    [saved, bundle.defaults, def.section],
  );
  const set = (key: string, value: unknown) => setDraft((d) => ({ ...d, [key]: value }));

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const patch: Record<string, unknown> = {};
      for (const k of Object.keys(draft)) if (!same(draft[k], saved[k])) patch[k] = draft[k];
      const res = await api.saveSettings(def.section, patch);
      toast("ok", res.changed.length ? "Ayarlar kaydedildi" : "Değişiklik yok");
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const field = (f: FieldDef, i: number) => {
    if (f.type === "heading") {
      return (
        <div key={`h${i}`} className="form-heading">
          <h3>{f.label}</h3>
          {f.hint && <p>{f.hint}</p>}
        </div>
      );
    }
    const locked = readOnly || (def.section === "robot" && f.key === "simulation" && bundle.simulation_locked);
    if (f.type === "checks") {
      const chosen = Array.isArray(draft[f.key]) ? (draft[f.key] as string[]) : [];
      const toggle = (value: string, on: boolean) =>
        // Seçenek sırası korunur: kayıt her seferinde aynı biçimde olsun.
        set(
          f.key,
          f.options.map((o) => o.value).filter((v) => (v === value ? on : chosen.includes(v))),
        );
      return (
        <div key={f.key} className="fld fld-wide">
          <span className="fld-label">{f.label}</span>
          <div className="checks-grid">
            {f.options.map((o) => (
              <Switch
                key={o.value}
                checked={chosen.includes(o.value)}
                onChange={(v) => toggle(o.value, v)}
                label={o.label}
                disabled={locked}
              />
            ))}
          </div>
          {chosen.length === 0 && f.emptyNote && <p className="fld-hint">{f.emptyNote}</p>}
          {f.hint && <p className="fld-hint">{f.hint}</p>}
        </div>
      );
    }
    if (f.type === "bool") {
      return (
        <div key={f.key} className="fld fld-wide">
          <Switch
            checked={!!draft[f.key]}
            onChange={(v) => set(f.key, v)}
            label={f.label}
            disabled={locked}
            hint={
              f.key === "simulation" && bundle.simulation_locked
                ? "Sunucu bir komut satırı seçeneğiyle (--sim / --real) başlatıldığı için buradan değiştirilemez."
                : f.hint
            }
          />
        </div>
      );
    }
    return (
      <Field key={f.key} label={f.label} hint={f.hint}>
        {(id) =>
          f.type === "number" ? (
            <NumberInput id={id} value={Number(draft[f.key] ?? 0)} onChange={(v) => set(f.key, v)} unit={f.unit} disabled={locked} />
          ) : f.type === "warehouse" ? (
            <Select
              id={id}
              value={draft[f.key] == null ? "" : String(draft[f.key])}
              onChange={(e) => set(f.key, e.target.value === "" ? null : Number(e.target.value))}
              disabled={locked}
            >
              <option value="">İlk depo</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </Select>
          ) : f.type === "select" ? (
            <Select id={id} value={String(draft[f.key] ?? "")} onChange={(e) => set(f.key, e.target.value)} disabled={locked}>
              {f.options.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          ) : (
            <TextInput
              id={id}
              value={String(draft[f.key] ?? "")}
              placeholder={f.placeholder}
              autoComplete="off"
              spellCheck={false}
              disabled={locked}
              onChange={(e) => set(f.key, e.target.value)}
            />
          )
        }
      </Field>
    );
  };

  return (
    <form
      className="settings-form"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <header className="settings-head">
        <h2>{def.title}</h2>
        <p>{def.lead}</p>
      </header>
      <div className="form form-grid">{def.fields.map(field)}</div>
      {error && (
        <p className="error" role="alert">
          Kaydedilemedi: {error}
        </p>
      )}
      {readOnly ? (
        <p className="muted">Ayarları yalnız yöneticiler değiştirebilir.</p>
      ) : (
        <div className="form-actions sticky">
          <Button variant="primary" type="submit" busy={busy} disabled={!dirty}>
            Kaydet
          </Button>
          <Button variant="ghost" disabled={!dirty || busy} onClick={() => setDraft(saved)}>
            Geri al
          </Button>
          <span className="spacer" />
          <Button variant="ghost" disabled={isDefault || busy} onClick={() => setConfirmReset(true)}>
            Varsayılana döndür
          </Button>
        </div>
      )}
      {confirmReset && (
        <Confirm
          title={`${def.title}: varsayılana döndür`}
          confirmLabel="Varsayılana döndür"
          danger
          onClose={() => setConfirmReset(false)}
          onConfirm={async () => {
            try {
              await api.resetSettings(def.section);
              toast("ok", "Varsayılan ayarlar yüklendi");
              onChanged();
            } catch (e) {
              toast("error", (e as Error).message);
            }
          }}
        >
          <p>Bu bölümdeki bütün ayarlar fabrika değerlerine döner. Sahada ölçüp girdiğiniz değerler silinir.</p>
        </Confirm>
      )}
    </form>
  );
}
