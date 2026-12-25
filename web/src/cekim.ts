/**
 * Video çekimi: tek düğmeyle iki kayıt.
 *   arayüz  bu tarayıcı sekmesi, ekranın gerçek pikseliyle, 60 kare/sn mp4 (bitince iner)
 *   ham     robotun kameraları ve sürüş verisi, Jetson'da ayrı ayrı (services/cekim.py)
 * Tarayıcı ekran kaydına yalnız güvenli adreste izin verir: https ya da localhost. Robotun
 * http://depogoz.local adresinde kapalıdır; o yüzden arayüz bir SSH tüneliyle localhost'tan açılır.
 */
import { create } from "zustand";
import { api } from "./api";
import { useStore } from "./store";

export const TUNEL = "ssh -N -L 8000:localhost:8000 depogoz_fc@depogoz.local";

export const ekranKaydiVar = (): boolean =>
  window.isSecureContext && !!navigator.mediaDevices?.getDisplayMedia && typeof MediaRecorder !== "undefined";

export interface ArayuzDosyasi {
  url: string;
  ad: string;
  mb: number;
  sure: number;
  w: number;
  h: number;
}

interface CekimDurumu {
  ad: string;
  arayuzSec: boolean;
  hamSec: boolean;
  imlec: boolean;
  /** Kayıt başladıysa anı (ms), değilse null. */
  basladi: number | null;
  arayuz: boolean;
  ham: boolean;
  mesgul: boolean;
  dosya: ArayuzDosyasi | null;
}

export const useCekim = create<CekimDurumu>(() => ({
  ad: "",
  arayuzSec: true,
  hamSec: true,
  imlec: false,
  basladi: null,
  arayuz: false,
  ham: false,
  mesgul: false,
  dosya: null,
}));

// Yüksekten düşüğe: 4K60 → 4K30 → 1080p60 → tarayıcının seçtiği; en son webm.
const BICIMLER = ["video/mp4;codecs=avc1.640034", "video/mp4;codecs=avc1.640033", "video/mp4;codecs=avc1.64002a", "video/mp4", "video/webm;codecs=vp9", "video/webm"];

let kayit: { rec: MediaRecorder; akis: MediaStream; parca: Blob[]; w: number; h: number; t0: number } | null = null;

const hata = (e: unknown) => useStore.getState().toast("error", (e as Error).message || "Kayıt başlatılamadı");
const cikarkenSor = (e: BeforeUnloadEvent) => e.preventDefault();

export async function cekimBasla(): Promise<void> {
  const s = useCekim.getState();
  if (s.basladi != null || s.mesgul) return;
  const arayuz = s.arayuzSec && ekranKaydiVar();
  if (!arayuz && !s.hamSec) return hata(new Error("Bu adreste ekran kaydı yapılamıyor (Video çekimi sayfasına bakın)"));
  useCekim.setState({ mesgul: true });
  try {
    // Ekran izni tıklamadan hemen sonra istenmeli: önce o, sonra robot.
    if (arayuz) await arayuzBasla(s.imlec);
    let ham = false;
    if (s.hamSec) {
      try {
        await api.cekimBasla(s.ad);
        ham = true;
      } catch (e) {
        hata(e); // robot kaydı açılmasa da arayüz kaydı sürsün
        if (!arayuz) return;
      }
    }
    window.addEventListener("beforeunload", cikarkenSor);
    useCekim.setState({ basladi: Date.now(), arayuz, ham });
  } catch (e) {
    if ((e as DOMException).name !== "NotAllowedError") hata(e); // izin penceresini kapattı
  } finally {
    useCekim.setState({ mesgul: false });
  }
}

async function arayuzBasla(imlec: boolean): Promise<void> {
  const akis = await navigator.mediaDevices.getDisplayMedia({
    video: {
      width: { ideal: 3840 },
      height: { ideal: 2160 },
      frameRate: { ideal: 60 },
      displaySurface: "browser",
      cursor: imlec ? "always" : "never",
    },
    audio: false,
    preferCurrentTab: true,
    selfBrowserSurface: "include",
    surfaceSwitching: "exclude",
  } as DisplayMediaStreamOptions);
  const iz = akis.getVideoTracks()[0];
  const { width: w = 1920, height: h = 1080, frameRate: fps = 60 } = iz.getSettings();
  const bicim = BICIMLER.find((b) => MediaRecorder.isTypeSupported(b));
  // Ekrandaki ince yazılar bulanmasın: piksel başına ~0,2 bit (1080p60 ≈ 25, 4K60 ≈ 80 Mbit/sn).
  const hiz = Math.round(Math.min(80e6, Math.max(25e6, w * h * Math.max(30, fps) * 0.2)));
  let rec: MediaRecorder;
  try {
    rec = new MediaRecorder(akis, { mimeType: bicim, videoBitsPerSecond: hiz });
  } catch (e) {
    akis.getTracks().forEach((t) => t.stop());
    throw e;
  }
  const parca: Blob[] = [];
  rec.ondataavailable = (e) => e.data.size && parca.push(e.data);
  // Tarayıcının "Paylaşımı durdur" düğmesi de kaydı düzgün bitirsin.
  iz.addEventListener("ended", () => void cekimBitir());
  rec.start(1000);
  kayit = { rec, akis, parca, w, h, t0: performance.now() };
}

export async function cekimBitir(): Promise<void> {
  const s = useCekim.getState();
  if (s.basladi == null || s.mesgul) return;
  useCekim.setState({ mesgul: true });
  const k = kayit;
  kayit = null;
  try {
    if (k) {
      const sure = (performance.now() - k.t0) / 1000;
      const ayar = k.akis.getVideoTracks()[0]?.getSettings(); // gerçek boy ilk kareyle belli olur
      if (k.rec.state !== "inactive") {
        await new Promise<void>((bitti) => {
          k.rec.onstop = () => bitti();
          k.rec.stop();
        });
      }
      k.akis.getTracks().forEach((t) => t.stop());
      const tur = k.rec.mimeType.split(";")[0] || "video/mp4";
      const blob = new Blob(k.parca, { type: tur });
      const an = new Date(s.basladi).toLocaleString("sv").replace(/[-:]/g, "").replace(" ", "-");
      const dosya: ArayuzDosyasi = {
        url: URL.createObjectURL(blob),
        ad: `depogoz-arayuz-${an}.${tur.includes("webm") ? "webm" : "mp4"}`,
        mb: blob.size / 1e6,
        sure,
        w: ayar?.width ?? k.w,
        h: ayar?.height ?? k.h,
      };
      if (s.dosya) URL.revokeObjectURL(s.dosya.url);
      useCekim.setState({ dosya });
      indir(dosya);
    }
    if (s.ham) await api.cekimBitir();
    useStore.getState().toast("ok", k ? "Kayıt bitti, arayüz videosu indiriliyor" : "Kayıt bitti, robotta saklandı");
  } catch (e) {
    hata(e);
  } finally {
    window.removeEventListener("beforeunload", cikarkenSor);
    useCekim.setState({ basladi: null, arayuz: false, ham: false, mesgul: false });
  }
}

export function indir(d: ArayuzDosyasi): void {
  const a = document.createElement("a");
  a.href = d.url;
  a.download = d.ad;
  a.click();
}

/** Kayıt açılırken bir an tepki gelmez; sabırsız ikinci basış yeni başlayan kaydı bitirmesin. */
export function cekimDegistir(): void {
  const { basladi } = useCekim.getState();
  if (basladi == null) void cekimBasla();
  else if (Date.now() - basladi > 1500) void cekimBitir();
}
