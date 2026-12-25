/**
 * Arayüzden sürüş: /api/robot/teleop WebSocket'i ve giriş kaynakları.
 *
 * Üç kaynak aynı anda dinlenir; öncelik sırası: oyun kolu > ekran kumandası > klavye.
 *   Klavye        W/S ya da ↑/↓ ileri-geri, A/D ya da ←/→ dönüş. Tuş basılıyken sürer (ölü adam
 *                 anahtarı tuşun kendisidir). Shift: hassas kip. Boşluk: acil dur.
 *   Ekran kumandası  Basılı tutup sürüklenir; bırakınca durur.
 *   Oyun kolu     Bilgisayara bağlı PS4 kolu (tarayıcının Gamepad API'si), robottaki kolla aynı
 *                 düzen: L1 basılı tutulur, sol çubuk (seçili yöne / tersine, dönüş), ○/□ yön,
 *                 △/✕ hız kademesi, L2 ön görüntü, R2 acil dur, R1+R2 ya da OPTIONS kaldır.
 *
 * Komutlar 15 Hz yinelenir. Sayfa kapanır, ağ kopar ya da sekme arka plana geçerse komut
 * kesilir ve robot kendiliğinden durur (sunucu ve sürüş kartındaki bekçiler).
 *
 * Not: Tarayıcılar Gamepad API'sini yalnız güvenli bağlamda (https ya da localhost) açabilir.
 * Jetson'a http://<ip>:8000 ile bağlanınca kol görünmüyorsa: kolu doğrudan Jetson'a bağlayın
 * ya da sunucuyu HTTPS ile başlatın (docs/robot/DEVREYE_ALMA.md).
 */
import type { TeleopState } from "./types";

const SEND_HZ = 15;
const DEADZONE = 0.12;
const EXPO = 0.45;
const PRECISION = 0.3;
/**
 * Klavyede ileri + dönüş: araba gibi virajda yavaşla, tam dön. İleri hız bu orana iner, dönüş
 * tamdır. Dönüşü kısmak yüksek hızda yayı neredeyse düz yapıyordu (20 Kasım: 0,6 m/s'de sol/sağ
 * güç %62/%100). Yalnız sağ ya da sol: yerinde tam dönüş. Dokunmatik kollar ve kol çubukları
 * orantılıdır, ne kadar itilirse o kadar.
 */
const TURN_SPEED = 0.6;

export interface DriveInput {
  v: number; // [−1, 1] ileri +
  w: number; // [−1, 1] sola +
  deadman: boolean;
  source: "kol" | "kumanda" | "klavye" | null;
}

export interface PadInfo {
  available: boolean; // tarayıcı Gamepad API'sine izin veriyor mu
  connected: boolean;
  name: string | null;
}

function shape(value: number): number {
  const mag = Math.abs(value);
  if (mag <= DEADZONE) return 0;
  const t = Math.min(1, (mag - DEADZONE) / (1 - DEADZONE));
  return Math.sign(value) * ((1 - EXPO) * t + EXPO * t ** 3);
}

const DRIVE_KEYS: Record<string, [number, number]> = {
  KeyW: [1, 0],
  ArrowUp: [1, 0],
  KeyS: [-1, 0],
  ArrowDown: [-1, 0],
  KeyA: [0, 1],
  ArrowLeft: [0, 1],
  KeyD: [0, -1],
  ArrowRight: [0, -1],
};

function typingInField(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return !!el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}

/** Kol tuşlarına atanabilen işler (sunucudaki `PAD_ACTIONS` ile aynı). */
export type PadAction =
  | "deadman"
  | "estop"
  | "estop_reset"
  | "reset_modifier"
  | "gear_up"
  | "gear_down"
  | "speed_up"
  | "speed_down"
  | "view_toggle";

export interface PadConfig {
  bindings: Partial<Record<PadAction, string>>;
  drive_stick: "left" | "right";
  dpad_drive: boolean;
}

export const DEFAULT_PAD_CONFIG: PadConfig = {
  bindings: {
    deadman: "l1",
    estop: "r2",
    estop_reset: "options",
    reset_modifier: "r1",
    gear_up: "circle",
    gear_down: "square",
    speed_up: "triangle",
    speed_down: "cross",
    view_toggle: "l2",
  },
  drive_stick: "left",
  dpad_drive: true,
};

/** Tarayıcının standart kol düzeninde tuş sırası. */
const STD_INDEX: Record<string, number> = {
  cross: 0, circle: 1, square: 2, triangle: 3, l1: 4, r1: 5, l2: 6, r2: 7,
  share: 8, options: 9, l3: 10, r3: 11, ps: 16,
}; // prettier-ignore

/** Boşluk tuşuna bu sürede iki kez basılırsa acil duruş kaldırılır. */
const SPACE_DOUBLE_MS = 500;

export class Teleop {
  /** Bilgisayara bağlı kolun tuş atamaları; sürüş sayfası ayarlardan doldurur. */
  padConfig: PadConfig = DEFAULT_PAD_CONFIG;
  /** Hız sınırının oranı (0,1–1): operatörün seçtiği "ne kadar hızlı". */
  scale = 0.6;
  /** Ekran kumandasının o anki değeri; bileşen yazar. */
  stick: { v: number; w: number; active: boolean } = { v: 0, w: 0, active: false };
  /** Bu arayüzden şu an sürülüyor mu (son gönderimde). Okumak yan etkisizdir. */
  driving = false;
  /** Ölü adam şu an basılı mı (tuş, dokunmatik ya da bilgisayardaki kol). */
  deadman = false;
  /**
   * Klavyenin sürüş tuşları (W/A/S/D, oklar) doğrudan sürsün mü. Kapalı: sürüş yalnız kabinden
   * yapılır ve kabin tuşları kendisi yorumlar (yön seçici, gaz/fren), ekran kumandası girişinden
   * yollar. Boşluk (acil dur) her durumda çalışır.
   */
  keyDrive = false;
  /**
   * Bu tarayıcıdan sürülebilir mi? Yalnız kabin açıkken (22 Kasım: ana sayfada sürüş olmasın).
   * Kapalıyken klavye, ekran kumandası ve bilgisayardaki kol robotu yürütmez; acil dur (Boşluk,
   * kolda R2) ve kolun yön / hız / görüntü düğmeleri çalışmaya devam eder.
   */
  driveEnabled = false;
  /** Son ölçülen bağlantı gecikmesi (ms, gidiş-dönüş); ölçülmediyse null. */
  latencyMs: number | null = null;
  private padScale: number | null = null;
  private pingAt = new Map<number, number>();
  private pingN = 0;
  private pingTimer: number | undefined;
  onState: (s: TeleopState) => void = () => {};
  onStatus: (connected: boolean, error?: string) => void = () => {};
  /** Koldan hız kademesi isteği (+1 / −1); sürüş sayfası uygular. */
  onSpeedStep: (step: number) => void = () => {};
  /** Koldan acil duruşu kaldırma isteği (R1+R2 ya da OPTIONS). */
  onEstopReset: () => void = () => {};
  /** Canlı bağlantı kopukken acil dur: komut HTTP ile gönderilir. */
  onEstopOffline: () => void = () => {};
  /** Sunucudan gelen son durum (yön, görüntü türü). */
  last: TeleopState | null = null;
  private estopAt = 0;
  private lastSpace = 0;

  private ws: WebSocket | null = null;
  private keys = new Set<string>();
  private timer: number | undefined;
  private retry: number | undefined;
  private closed = false;
  private wasDeadman = false;
  private padButtons: boolean[] = [];

  start(): void {
    this.closed = false;
    this.connect();
    window.addEventListener("keydown", this.keyDown);
    window.addEventListener("keyup", this.keyUp);
    window.addEventListener("blur", this.releaseAll);
    document.addEventListener("visibilitychange", this.releaseAll);
    this.timer = window.setInterval(this.tick, 1000 / SEND_HZ);
    this.pingTimer = window.setInterval(this.ping, 1000);
  }

  /** Robottaki kolun hız oranını bildirir (bağlantı kurulunca da yeniden gönderilir). */
  setPadScale(v: number): void {
    this.padScale = v;
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ t: "pad_scale", v }));
  }

  private ping = (): void => {
    const ws = this.ws;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      this.latencyMs = null;
      return;
    }
    const c = ++this.pingN;
    this.pingAt.set(c, performance.now());
    if (this.pingAt.size > 5) this.pingAt.delete(this.pingAt.keys().next().value as number);
    ws.send(JSON.stringify({ t: "ping", c }));
  };

  stop(): void {
    this.closed = true;
    window.clearInterval(this.timer);
    window.clearInterval(this.pingTimer);
    window.clearTimeout(this.retry);
    window.removeEventListener("keydown", this.keyDown);
    window.removeEventListener("keyup", this.keyUp);
    window.removeEventListener("blur", this.releaseAll);
    document.removeEventListener("visibilitychange", this.releaseAll);
    this.ws?.close();
    this.ws = null;
  }

  estop(): void {
    this.estopAt = performance.now();
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ t: "estop" }));
    else this.onEstopOffline();
  }

  /** Yön seçici (-1 GERİ, 0 N, 1 İLERİ): sunucuda tutulur, robottaki kolla ortaktır. */
  setGear(g: number): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ t: "gear", v: g }));
  }

  /** Ön görüntü türü: sunucuda tutulur, robottaki kolun L2'siyle ortaktır. */
  setView(v: "color" | "depth"): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ t: "view", v }));
  }

  pad(): PadInfo {
    let pads: (Gamepad | null)[] = [];
    let available = typeof navigator.getGamepads === "function";
    try {
      pads = available ? navigator.getGamepads() : [];
    } catch {
      available = false; // güvenli olmayan bağlam: tarayıcı erişimi reddetti
    }
    const pad = pads.find((p) => p && p.connected) ?? null;
    return { available, connected: !!pad, name: pad?.id ?? null };
  }

  /** Bütün kaynakları birleştirip o anki sürüş isteğini verir. */
  input(): DriveInput {
    const pad = this.readPad(); // kapalıyken de okunur: R2 acil dur her yerde çalışsın
    if (!this.driveEnabled) return { v: 0, w: 0, deadman: false, source: null };
    if (pad) return pad;
    if (this.stick.active) {
      return { v: this.stick.v * this.scale, w: this.stick.w * this.scale, deadman: true, source: "kumanda" };
    }
    let v = 0;
    let w = 0;
    for (const code of this.keys) {
      const k = DRIVE_KEYS[code];
      if (k) {
        v += k[0];
        w += k[1];
      }
    }
    if (v || w) {
      const slow = this.keys.has("ShiftLeft") || this.keys.has("ShiftRight") ? PRECISION : 1;
      return {
        v: Math.sign(v) * (w ? TURN_SPEED : 1) * this.scale * slow,
        w: Math.sign(w) * this.scale * slow,
        deadman: true,
        source: "klavye",
      };
    }
    return { v: 0, w: 0, deadman: false, source: null };
  }

  private readPad(): DriveInput | null {
    let pads: (Gamepad | null)[];
    try {
      pads = navigator.getGamepads?.() ?? [];
    } catch {
      return null;
    }
    const pad = pads.find((p) => p && p.connected && p.mapping === "standard");
    if (!pad) return null;
    // Tuşlar Ayarlar → Oyun kolu'ndaki atamalara göre (robottaki kolla aynı).
    const cfg = this.padConfig;
    const idx = (action: PadAction) => {
      const b = cfg.bindings[action];
      return b ? STD_INDEX[b] : -1;
    };
    const pressed = pad.buttons.map((b) => b.pressed);
    const on = (i: number) => i >= 0 && !!pressed[i];
    const edge = (i: number) => on(i) && !this.padButtons[i];
    const gear = this.last?.gear ?? 0;
    const stop = idx("estop");
    const mod = idx("reset_modifier");
    const reset = () => {
      if (performance.now() - this.estopAt >= 1000) this.onEstopReset(); // acil durdan hemen sonra kaldırmaz
    };
    if (mod >= 0 && ((edge(stop) && on(mod)) || (edge(mod) && on(stop)))) reset(); // R1 + R2
    else if (edge(stop)) this.estop();
    if (edge(idx("estop_reset"))) this.onEstopReset();
    if (edge(idx("gear_up"))) this.setGear(gear + 1);
    if (edge(idx("gear_down"))) this.setGear(gear - 1);
    if (edge(idx("speed_up"))) this.onSpeedStep(1);
    if (edge(idx("speed_down"))) this.onSpeedStep(-1);
    if (edge(idx("view_toggle"))) this.setView(this.last?.front_view === "depth" ? "color" : "depth");
    this.padButtons = pressed;
    if (!on(idx("deadman"))) return null; // ölü adam basılı değil: kol sürmüyor, diğer kaynaklara bak
    // kabin gibi yön seçiciye uyar: N'de yürümez; çubuk yukarı seçili yöne, aşağı tersine
    const [ax, ay] = cfg.drive_stick === "right" ? [2, 3] : [0, 1];
    let fwd = shape(-pad.axes[ay]);
    let turn = shape(-pad.axes[ax]);
    if (cfg.dpad_drive && (pressed[12] || pressed[13] || pressed[14] || pressed[15])) {
      fwd = (pressed[12] ? 1 : 0) - (pressed[13] ? 1 : 0);
      turn = (pressed[14] ? 1 : 0) - (pressed[15] ? 1 : 0);
    }
    return {
      v: gear * fwd * this.scale,
      w: gear ? turn * this.scale : 0,
      deadman: true,
      source: "kol",
    };
  }

  private connect(): void {
    if (this.closed) return;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/api/robot/teleop`);
    this.ws = ws;
    ws.onopen = () => {
      this.onStatus(true);
      if (this.padScale != null) ws.send(JSON.stringify({ t: "pad_scale", v: this.padScale }));
    };
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.t === "state") {
        this.last = msg as TeleopState;
        this.onState(this.last);
      }
      else if (msg.t === "pong") {
        const at = this.pingAt.get(msg.c);
        if (at != null) {
          this.latencyMs = Math.round(performance.now() - at);
          this.pingAt.delete(msg.c);
        }
      }
      else if (msg.t === "error") this.onStatus(false, msg.text);
    };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.onStatus(false);
      this.retry = window.setTimeout(() => this.connect(), 1500);
    };
  }

  private tick = (): void => {
    const ws = this.ws;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      this.driving = false;
      this.deadman = false;
      return;
    }
    // input() kol tuşlarının basılma anlarını tüketir (○ acil dur); yalnız burada çağrılır.
    const inp = this.input();
    this.deadman = inp.deadman;
    this.driving = inp.deadman && (Math.abs(inp.v) > 0.01 || Math.abs(inp.w) > 0.01);
    // Bırakıldıktan sonra bir kez "dur" yolla; boştayken hattı meşgul etme.
    if (!inp.deadman && !this.wasDeadman) return;
    this.wasDeadman = inp.deadman;
    ws.send(JSON.stringify({ t: "cmd", v: +inp.v.toFixed(3), w: +inp.w.toFixed(3), dm: inp.deadman }));
  };

  private keyDown = (e: KeyboardEvent): void => {
    if (typingInField(e.target) || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.code === "Space") {
      // Boşluk: acil dur. Yarım saniye içinde ikinci kez: acil duruşu kaldır (yetki sunucuda).
      e.preventDefault();
      if (e.repeat) return;
      const now = performance.now();
      if (now - this.lastSpace < SPACE_DOUBLE_MS) {
        this.lastSpace = 0;
        this.onEstopReset();
        return;
      }
      this.lastSpace = now;
      this.estop();
      return;
    }
    if (!this.keyDrive) return;
    if (e.code in DRIVE_KEYS || e.code.startsWith("Shift")) {
      if (e.code in DRIVE_KEYS) e.preventDefault(); // ok tuşları sayfayı kaydırmasın
      this.keys.add(e.code);
    }
  };

  private keyUp = (e: KeyboardEvent): void => {
    this.keys.delete(e.code);
  };

  private releaseAll = (): void => {
    this.keys.clear();
    this.stick = { v: 0, w: 0, active: false };
  };
}
