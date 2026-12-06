import type { MissionKind, MissionStatus, Role, RobotMode, ScanMode, ScanStatus, Status, StockState } from "./types";

/**
 * Durum adları ve renkleri. Renkler CSS değişkenidir (styles.css), böylece temaya uyar.
 * 3B sahnedeki karşılıkları theme.ts → SCENE[tema].status içindedir.
 */
export const STATUS: Record<Status | "pending", { label: string; color: string }> = {
  verified: { label: "Doğrulandı", color: "var(--st-verified)" },
  conflict: { label: "Çelişki", color: "var(--st-conflict)" },
  unreadable: { label: "Okunamadı", color: "var(--st-unreadable)" },
  empty: { label: "Boş", color: "var(--st-empty)" },
  observed: { label: "Stok bilgisi yok", color: "var(--st-observed)" },
  pending: { label: "Taranmadı", color: "var(--st-pending)" },
};

export const STATUS_ORDER: (Status | "pending")[] = [
  "conflict",
  "unreadable",
  "verified",
  "empty",
  "observed",
  "pending",
];

/** Robotun o an ne yaptığı (çalışma zamanının `state` alanı). */
export const ROBOT_STATE: Record<string, string> = {
  idle: "Hazır",
  offline: "Sürüş kartı bağlı değil",
  estop: "Acil duruş",
  manual: "Elle sürüş",
  starting: "Başlıyor",
  moving: "İlerliyor",
  turning: "Dönüyor",
  settling: "Titreşim yatışıyor",
  capturing: "Fotoğraf çekiyor",
  scanning: "Kameralar okuyor",
  auto: "Otonom",
  mast: "Kamerayı konumluyor",
};

/** Süren okumanın aşaması (görevin `reading.stage` alanı). */
export const READ_STAGE: Record<string, string> = {
  capturing: "Çekiliyor",
  decoding: "Çözülüyor",
  refocusing: "Yeniden odaklanıyor",
  saving: "Kaydediliyor",
};

export const MODE: Record<RobotMode, string> = {
  idle: "Hazır",
  manual: "Elle sürüş",
  auto: "Otonom görev",
  estop: "Acil duruş",
  offline: "Bağlı değil",
};

export const ROLE: Record<Role, { label: string; hint: string }> = {
  viewer: { label: "İzleyici", hint: "Yalnız görüntüler; acil duruşa basabilir" },
  operator: { label: "Operatör", hint: "Robotu sürer, tarama başlatır, incelemeyi işler" },
  admin: { label: "Yönetici", hint: "Kullanıcılar, ayarlar, depo düzeni ve stok" },
};

export const MISSION_KIND: Record<MissionKind, { label: string; hint: string }> = {
  manual: {
    label: "Elle tarama",
    hint: "Robotu siz sürersiniz; kameralar belirli aralıklarla çekip okur.",
  },
  aisle: {
    label: "Koridor taraması",
    hint: "Robotu rafın yanına, ona paralel koyun. LiDAR ile rafı izleyerek kendi ilerler, raf bitince durur.",
  },
  tour: {
    label: "Tam tur",
    hint: "Bütün rafları sırayla dolaşır. Robot kayıtlı haritada konumlu ve raflar o haritaya yerleştirilmiş olmalı.",
  },
  speed: {
    label: "Hız ölçümü",
    hint: "Duvara aynı etiketten birkaç tane eşit aralıkla yapıştırın, robotu ilkinin önüne paralel koyun. Robot her etiketi öncekinden hızlı geçerek çeker; hepsini okuduğu en yüksek hız tam turun okuma hızı olur.",
  },
};

export const MISSION_STATUS: Record<MissionStatus, string> = {
  running: "Sürüyor",
  paused: "Duraklatıldı",
  completed: "Tamamlandı",
  failed: "Başarısız",
  cancelled: "Durduruldu",
};

export const SCAN_MODE: Record<ScanMode, string> = { robot: "Robot", manual: "Elle", demo: "Simülasyon" };
export const SCAN_STATUS: Record<ScanStatus, string> = {
  running: "Sürüyor",
  completed: "Tamamlandı",
  failed: "Hata",
  cancelled: "Durduruldu",
};

export const STOCK_STATE: Record<StockState, { label: string; color: string }> = {
  found: { label: "Bulundu", color: "var(--st-verified)" },
  missing: { label: "Eksik", color: "var(--st-conflict)" },
  unreadable: { label: "Okunamadı", color: "var(--st-unreadable)" },
  unscanned: { label: "Taranmadı", color: "var(--st-pending)" },
};

/** Robotun turuncu vurgusu: iki temada da aynı (robot sahnedeki bir nesne, tema değil). */
export const BEAM = "#f2791c";

const timeFmt = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const dateTimeFmt = new Intl.DateTimeFormat("tr-TR", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});
const fullFmt = new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium", timeStyle: "medium" });
const numFmt = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });

export const fmtTime = (iso: string) => timeFmt.format(new Date(iso));
export const fmtDateTime = (iso: string | null) => (iso ? dateTimeFmt.format(new Date(iso)) : "—");
export const fmtFull = (iso: string | null) => (iso ? fullFmt.format(new Date(iso)) : "—");
export const fmtNum = (n: number, digits = 1) =>
  new Intl.NumberFormat("tr-TR", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
export const fmtPercent = (ratio: number | null) => (ratio == null ? "—" : `%${numFmt.format(ratio * 100)}`);

export function fmtDuration(startIso: string, endIso: string | null): string {
  const ms = (endIso ? new Date(endIso) : new Date()).getTime() - new Date(startIso).getTime();
  return fmtSeconds(ms / 1000);
}

export function fmtSeconds(total: number): string {
  const s = Math.max(0, Math.round(total));
  if (s < 60) return `${s} sn`;
  if (s < 3600) return `${Math.floor(s / 60)} dk ${s % 60} sn`;
  if (s < 86400) return `${Math.floor(s / 3600)} sa ${Math.floor((s % 3600) / 60)} dk`;
  return `${Math.floor(s / 86400)} gün ${Math.floor((s % 86400) / 3600)} sa`;
}

/** "3 dk önce" gibi; 1 günden eskiyse tarih. */
export function fmtAgo(iso: string | null): string {
  if (!iso) return "—";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 45) return "az önce";
  if (s < 3600) return `${Math.round(s / 60)} dk önce`;
  if (s < 86400) return `${Math.round(s / 3600)} sa önce`;
  return fmtDateTime(iso);
}

export function fmtBytes(bytes: number): string {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = bytes;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${numFmt.format(v)} ${units[i]}`;
}

/** Kod metninden kararlı küçük sayı: kolilere tutarlı boy farkı vermek için. */
export function hash01(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 1000) / 1000;
}
