/** Sürüş ekranının bu tarayıcıda hatırlanan tercihleri (gizli pencerede oturumla sınırlı kalır). */

export const PREF = {
  autoCockpit: "depogoz.drive.autoCockpit",
  scale: "depogoz.drive.scale",
  touch: "depogoz.drive.touch",
} as const;

/**
 * Hız kipleri: elle sürüş hızının (Ayarlar → Robot) bu oranı. 0,30 m/s ayarında 0,10 / 0,20 / 0,30.
 * Robottaki kol da aynı kipi kullanır.
 */
export const SPEED_MODES = [
  { scale: 1 / 3, label: "Hassas", hint: "raf hizalama, yanaşma" },
  { scale: 2 / 3, label: "Normal", hint: "koridor" },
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
