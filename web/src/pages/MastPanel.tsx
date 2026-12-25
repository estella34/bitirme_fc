import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useStore } from "../store";
import type { MastState } from "../types";
import { Badge, Button, Card, useInterval } from "../ui";

type Direction = -1 | 1;

/**
 * Direk motoru denemesi. Yukarı / Aşağı bir kez basılınca "Dur"a (ya da aynı düğmeye) basılana
 * kadar sürer. Durum sorgusu aynı zamanda canlılık işaretidir: bu panel kapanır, sekme gizlenir
 * ya da ağ koparsa sunucu motoru 3 sn içinde durdurur (robot/mast.py).
 */
export function MastPanel() {
  const toast = useStore((s) => s.toast);
  const [state, setState] = useState<MastState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const moving = useRef(false); // hareket istendi, henüz durdurulmadı
  const pending = useRef<Promise<unknown> | null>(null);
  const muteUntil = useRef(0); // dur ulaşmadıysa yoklama kesilir: sunucu kendisi durdurur
  const seq = useRef(0);

  const show = (s: MastState) => {
    moving.current = s.direction !== 0;
    setState(s);
    setError(null);
  };

  const poll = () => {
    if (Date.now() < muteUntil.current) return;
    const n = seq.current;
    api
      .mast()
      .then((s) => n === seq.current && show(s))
      .catch((e) => n === seq.current && setError((e as Error).message));
  };
  useInterval(poll, 500);
  useEffect(() => {
    poll();
    return () => {
      if (moving.current) void api.mastMove(0).catch(() => undefined);
    };
  }, []);

  const move = async (direction: Direction) => {
    const n = ++seq.current;
    moving.current = true;
    muteUntil.current = 0;
    const request = api.mastMove(direction);
    pending.current = request;
    try {
      const s = await request;
      if (n === seq.current) show(s);
    } catch (e) {
      if (n === seq.current) toast("error", (e as Error).message);
    } finally {
      if (pending.current === request) pending.current = null;
    }
  };

  const stop = async () => {
    const n = ++seq.current;
    const earlier = pending.current;
    try {
      let s = await api.mastMove(0);
      if (earlier) {
        // Yoldaki hareket komutu "dur"dan sonra varmış olabilir: o bitince bir daha durdur.
        await earlier.catch(() => undefined);
        if (n !== seq.current) return;
        s = await api.mastMove(0);
      }
      if (n === seq.current) show(s);
    } catch {
      if (n !== seq.current) return;
      muteUntil.current = Date.now() + 4000;
      toast("error", "Dur komutu ulaşmadı. Motor hâlâ dönüyorsa 12 V’u kesin.");
    }
  };

  const direction = state?.direction ?? 0;
  const ready = !!state?.connected && !state.estop && !error;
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

  const arrow = (d: Direction, label: string) => (
    <Button
      variant={direction === d ? "primary" : "default"}
      aria-pressed={direction === d}
      disabled={!ready}
      onClick={() => (direction === d ? stop() : move(d))}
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
        Limit anahtarı yok: direk uca gelince motor kendiliğinden durmaz. Ucu görünce Dur’a basın, 12 V’u kesebilecek
        kadar yakında durun.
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
      <p className="muted">Bu sayfadan çıkınca ya da sekmeyi gizleyince motor durur.</p>
    </Card>
  );
}
