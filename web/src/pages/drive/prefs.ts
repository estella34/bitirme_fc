/** Sürüş ekranının bu tarayıcıda hatırlanan tercihleri (gizli pencerede oturumla sınırlı kalır). */

export const PREF = {
  scale: "depogoz.drive.scale",
  touch: "depogoz.drive.touch",
} as const;

/**
 * Hız kipleri: elle sürüş hızının ve dönüşünün (Ayarlar → Robot) bu oranı. 0,6 m/s ve 2 rad/s
 * ayarında Hassas ~0,07 m/s / 0,24 rad/s, Normal 0,27 m/s, Hızlı 0,6 m/s. Robottaki kol da
 * aynı kipi kullanır.
 *
 * Hassas: motorların yapabildiği en küçük, en yavaş hareket (yanaşma, hizalama). Önce 1/3'tü;
 * 0,6 m/s ayarında hâlâ 0,2 m/s ve ~%45 güç ediyordu, kipler birbirine benziyordu (22 Kasım).
 * Robot hassasta hiç kıpırdamıyorsa Ayarlar → Robot → en küçük PWM artırılır.
 */
export const SPEED_MODES = [
  { scale: 0.12, label: "Hassas", hint: "en küçük hareket: yanaşma, hizalama" },
  { scale: 0.45, label: "Normal", hint: "koridor" },
  { scale: 1, label: "Hızlı", hint: "boş alanda taşıma" },
] as const;

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* gizli pencere: tercih bu oturumla sınırlı kalır */
  }
}

export function readFlag(key: string, fallback: boolean): boolean {
  const v = read(key);
  return v == null ? fallback : v === "1";
}

export function writeFlag(key: string, value: boolean): void {
  write(key, value ? "1" : "0");
}

export function readScale(): number {
  const v = Number(read(PREF.scale));
  return SPEED_MODES.find((m) => Math.abs(m.scale - v) < 1e-6)?.scale ?? SPEED_MODES[1].scale;
}

export function writeScale(value: number): void {
  write(PREF.scale, String(value));
}

/** Dokunmatik ekran mı (telefon, tablet)? */
export function touchScreen(): boolean {
  if (typeof window === "undefined") return false;
  return !!window.matchMedia?.("(any-pointer: coarse)").matches || navigator.maxTouchPoints > 0;
}
