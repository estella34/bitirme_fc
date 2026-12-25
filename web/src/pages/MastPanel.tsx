import { useEffect, useRef } from "react";
import { api } from "../api";
import { boslukTiklamaz, useDirek, type DirekYonu } from "../direk";
import { attempt } from "../store";
import { Badge, Button, Card } from "../ui";

/** Cihazlar sayfasındaki direk motoru düğmeleri (kabindeki iki anahtarla aynı kumanda: direk.ts). */
export function MastPanel() {
  const { state, error, direction, ready, stop, toggle } = useDirek();

  // Boşluk: acil dur (sürüş sayfasındaki gibi). Direği ve robotu birlikte durdurur.
  const dur = useRef(stop);
  dur.current = stop;
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.code !== "Space" || e.metaKey || e.ctrlKey || e.altKey) return;
      if (el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName))) return;
      if (document.querySelector("dialog[open]")) return;
      e.preventDefault();
      if (e.repeat) return;
      void attempt(() => api.estop("Cihazlar sayfasından acil dur (Boşluk)"));
      void dur.current(); // acil duruş yolda kalırsa motor yine dursun
    };
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, []);

  const status = error
    ? `Sunucuya ulaşılamıyor: ${error}`
    : !state
      ? "Direk kartı aranıyor…"
      : state.estop
        ? "Acil duruş etkin. Hareket için önce kaldırın."
        : !state.connected
          ? (state.error ?? "Direk kartı aranıyor…")
          : direction === 1
            ? "Yukarı çekiyor"
            : direction === -1
              ? "Aşağı indiriyor"
              : state.stopped_by
                ? `Durdu: ${state.stopped_by}`
                : "Duruyor";

  const arrow = (d: DirekYonu, label: string) => (
    <Button
      variant={direction === d ? "primary" : "default"}
      aria-pressed={direction === d}
      disabled={!ready}
      onClick={() => void toggle(d)}
      {...boslukTiklamaz}
    >
      {label}
    </Button>
  );

  return (
    <Card
      title="Direk motoru denemesi"
      className="mast-panel"
      aside={
        <Badge tone={state?.simulated ? "sim" : state?.connected ? "ok" : "bad"}>
          {state?.simulated ? "Sanal" : state?.connected ? "Bağlı" : "Bağlı değil"}
        </Badge>
      }
    >
      <p className="note warn">
        Limit anahtarı yok: direk uca gelince motor kendiliğinden durmaz. Ucu görünce Dur’a ya da Boşluk’a basın, 12 V’u
        kesebilecek kadar yakında durun.
      </p>
      <div className="mast-buttons" role="group" aria-label="Direk motoru">
        {arrow(1, "Yukarı")}
        {arrow(-1, "Aşağı")}
        <Button variant="danger" icon="stop" onClick={stop}>
          Dur
        </Button>
      </div>
      <p className="mast-status" aria-live="polite">
        {status}
      </p>
      <p className="muted">
        Boşluk tuşu acil durdurur. Bu sayfadan çıkınca ya da sekmeyi gizleyince motor durur. Sürüş kabininde de iki
        düğme var (Ğ / Ü); onlar yalnız basılı tutuldukça çalışır.
      </p>
    </Card>
  );
}
