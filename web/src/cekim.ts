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
  /** Son kaydın dosyaları; ekran boyutu değiştiyse birden çok. */
  dosyalar: ArayuzDosyasi[];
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
  dosyalar: [],
}));

// Yüksekten düşüğe: 4K60 → 4K30 → 1080p60 → tarayıcının seçtiği; en son webm.
const BICIMLER = ["video/mp4;codecs=avc1.640034", "video/mp4;codecs=avc1.640033", "video/mp4;codecs=avc1.64002a", "video/mp4", "video/webm;codecs=vp9", "video/webm"];

interface Bolum {
  rec: MediaRecorder;
  parca: Blob[];
  w: number;
  h: number;
  t0: number;
  sure: number;
}
let kayit: { akis: MediaStream; bicim?: string; bolumler: Bolum[]; saat: number } | null = null;

const bekle = (ms: number) => new Promise<void>((r) => window.setTimeout(r, ms));
const boyut = (iz: MediaStreamTrack): [number, number] => {
  const { width = 1920, height = 1080 } = iz.getSettings();
  return [width, height];
};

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
        ham = await robotBasla(s.ad);
      } catch (e) {
        hata(e); // robot kaydı açılmasa da arayüz kaydı sürsün
        if (!arayuz) return;
      }
    }
    window.addEventListener("beforeunload", cikarkenSor);
    useCekim.setState({ basladi: Date.now(), arayuz, ham });
    if (s.arayuzSec && !arayuz)
      useStore.getState().toast("error", "Yalnız robotun kameraları kaydediliyor: bu adreste arayüz videosu çekilemez. Chrome'da localhost:8000 kullanın.");
  } catch (e) {
    if ((e as DOMException).name !== "NotAllowedError") hata(e); // izin penceresini kapattı
  } finally {
    useCekim.setState({ mesgul: false });
  }
}

/** Robot zaten kaydediyorsa (sayfa yenilenmiş, sekme kapanmış) o kayıt sürer; bitirince ikisi biter. */
async function robotBasla(ad: string): Promise<boolean> {
  try {
    await api.cekimBasla(ad);
  } catch (e) {
    if (!(await api.cekim()).aktif) throw e;
    useStore.getState().toast("ok", "Robotun süren kaydına devam ediliyor");
  }
  return true;
}

/** Sayfa açılınca: robotta süren kayıt varsa düğmeler "Kaydı bitir" olsun. */
export async function robotKaydinaBak(): Promise<void> {
  const aktif = (await api.cekim().catch(() => null))?.aktif;
  const s = useCekim.getState();
  if (aktif && s.basladi == null && !s.mesgul) useCekim.setState({ basladi: Date.now() - aktif.sure_s * 1000, arayuz: false, ham: true });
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
  // Tarayıcının "Paylaşımı durdur" düğmesi de kaydı düzgün bitirsin.
  iz.addEventListener("ended", () => void cekimBitir());
  // Paylaşım çubuğu açılırken sekmenin boyutu bir an oynar: oturmasını bekle (en çok 4 sn).
  let son = boyut(iz).join();
  for (let sabit = 0, i = 0; sabit < 8 && i < 40; i++) {
    await bekle(100);
    const simdi = boyut(iz).join();
    sabit = simdi === son ? sabit + 1 : 0;
    son = simdi;
  }
  if (iz.readyState === "ended") throw new Error("Ekran paylaşımı kapatıldı");
  const bicim = BICIMLER.find((b) => MediaRecorder.isTypeSupported(b));
  try {
    kayit = { akis, bicim, bolumler: [bolumBasla(akis, bicim)], saat: 0 };
  } catch (e) {
    akis.getTracks().forEach((t) => t.stop());
    throw e;
  }
  kayit.saat = window.setInterval(boyutIzle, 50);
}

function bolumBasla(akis: MediaStream, bicim?: string): Bolum {
  const iz = akis.getVideoTracks()[0];
  const [w, h] = boyut(iz);
  const fps = iz.getSettings().frameRate ?? 60;
  // Ekrandaki ince yazılar bulanmasın: piksel başına ~0,2 bit (1080p60 ≈ 25, 4K60 ≈ 80 Mbit/sn).
  const hiz = Math.round(Math.min(80e6, Math.max(25e6, w * h * Math.max(30, fps) * 0.2)));
  const rec = new MediaRecorder(akis, { mimeType: bicim, videoBitsPerSecond: hiz });
  const b: Bolum = { rec, parca: [], w, h, t0: performance.now(), sure: 0 };
  rec.ondataavailable = (e) => e.data.size && b.parca.push(e.data);
  rec.start(1000);
  return b;
}

/**
 * Chrome mp4'ün başına yalnız ilk görüntü boyutunu yazar: kayıt sürerken sekmenin boyutu değişirse
 * (tam ekran, pencere) dosyanın gerisi açılmaz, video ilk karede donar. Boyut değişince bölüm
 * kapatılır, yeni boyutla yenisi açılır. Eski dosyalar: araclar/video_onar.py.
 */
function boyutIzle(): void {
  const k = kayit;
  if (!k) return;
  const iz = k.akis.getVideoTracks()[0];
  const b = k.bolumler[k.bolumler.length - 1];
  const [w, h] = boyut(iz);
  if (iz.readyState === "ended" || (w === b.w && h === b.h)) return;
  void bolumBitir(b);
  k.bolumler.push(bolumBasla(k.akis, k.bicim));
}

function bolumBitir(b: Bolum): Promise<void> {
  if (b.rec.state === "inactive") return Promise.resolve();
  b.sure = (performance.now() - b.t0) / 1000;
  return new Promise((bitti) => {
    b.rec.addEventListener("stop", () => bitti(), { once: true });
    b.rec.stop();
  });
}

export async function cekimBitir(): Promise<void> {
  const s = useCekim.getState();
  if (s.basladi == null || s.mesgul) return;
  useCekim.setState({ mesgul: true });
  const k = kayit;
  kayit = null;
  try {
    if (k) {
      window.clearInterval(k.saat);
      await bolumBitir(k.bolumler[k.bolumler.length - 1]);
      k.akis.getTracks().forEach((t) => t.stop());
      await bekle(50); // boyut değişirken kapanan bölümün son parçası da gelsin
      // Tam ekrana geçerken oluşan bir saniyelik kırıntılar atılır.
      const tam = k.bolumler.filter((b) => b.sure >= 1.5 && b.parca.length);
      const bolumler = tam.length ? tam : k.bolumler.filter((b) => b.parca.length);
      const an = new Date(s.basladi).toLocaleString("sv").replace(/[-:]/g, "").replace(" ", "-");
      const dosyalar = bolumler.map((b, i): ArayuzDosyasi => {
        const tur = b.rec.mimeType.split(";")[0] || "video/mp4";
        const blob = new Blob(b.parca, { type: tur });
        return {
          url: URL.createObjectURL(blob),
          ad: `depogoz-arayuz-${an}${bolumler.length > 1 ? `-${i + 1}` : ""}.${tur.includes("webm") ? "webm" : "mp4"}`,
          mb: blob.size / 1e6,
          sure: b.sure,
          w: b.w,
          h: b.h,
        };
      });
      s.dosyalar.forEach((d) => URL.revokeObjectURL(d.url));
      useCekim.setState({ dosyalar });
      for (const d of dosyalar) {
        indir(d);
        await bekle(300); // tarayıcı art arda inen dosyaları yutmasın
      }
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
