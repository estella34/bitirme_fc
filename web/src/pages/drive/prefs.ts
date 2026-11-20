/** Sürüş ekranının bu tarayıcıda hatırlanan tercihleri (gizli pencerede oturumla sınırlı kalır). */

export const PREF = {
  autoCockpit: "depogoz.drive.autoCockpit",
  scale: "depogoz.drive.scale",
  touch: "depogoz.drive.touch",
} as const;

/** Hız sınırı kademeleri: hız ayarının (Ayarlar → Robot) bu oranı kadar sürülür. */
export const SPEED_STEPS = [0.25, 0.5, 0.75, 1] as const;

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
  return SPEED_STEPS.includes(v as (typeof SPEED_STEPS)[number]) ? v : 0.5;
}

export function writeScale(value: number): void {
  write(PREF.scale, String(value));
}

/** Dokunmatik ekran mı (telefon, tablet)? */
export function touchScreen(): boolean {
  if (typeof window === "undefined") return false;
  return !!window.matchMedia?.("(any-pointer: coarse)").matches || navigator.maxTouchPoints > 0;
}
