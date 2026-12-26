"""Sahne 4 sonu ve sahne 5'in arka planı: direğin gerçek yükselişi (ters oynatma), yakınlaşma, sanal rafın belirmesi,
üst etiketin okunuşu, iniş ve alt etiketin okunuşu. Çıktı: arka/s5/<küresel kare no>.jpg (30 fps, 1920x1080)."""
import cv2, numpy as np, json, os, sys, glob
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from renk import duzelt
cv2.setNumThreads(1); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T); FPS = 30
Z = json.load(open("veri/zaman.json")); TG = Z["sahne"]["s4"] + Z["s4"]["G"]; T0, T1 = 69.0, 80.6
DZ = json.load(open("veri/direk_z.json")); dt, dz = np.array(DZ["t"]), np.array(DZ["z"]); _s = (dt >= 36) & (dt <= 103); dt, dz = dt[_s], np.minimum.accumulate(dz[_s]); dz = dz - np.arange(len(dz)) * 1e-6
yum = lambda t: (lambda t: t * t * t * (t * (6 * t - 15) + 10))(max(0., min(1., t)))
def kaynak(t):
    """Küresel zaman -> telefon videosundaki saniye."""
    if t < 72.02: z = 2.58 + .204 * max(0, t - TG); return float(np.interp(-min(z, 3.134), -dz[::1], dt)) if z < 3.133 else 36.2
    if t < 76.15: return 35.5 + (t - 72.02)
    if t < 77.62: u = (t - 76.15) / 1.47; u = u * u * (3 - 2 * u); return 39.7 + (102.0 - 39.7) * u
    return 102.0 + (t - 77.62)
def kam(t):
    """Kırpma penceresi (4K piksel): merkez ve büyütme."""
    u = yum((t - 71.35) / 2.65); s = max(0, min(1, (t - 73.6) / 7.0)); z = float(np.exp(np.log(1) + (np.log(2.42) - np.log(1)) * u)) * (1 + .035 * s)
    zz = 2.42; f = (1 - 1 / z) / (1 - 1 / zz) if z > 1 else 0; f = min(f, 1.0); return 1920 + (2200 - 1920) * f, 1080 + (500 - 1080) * f, z
def ac(t): return max(0., min(1., (t - 72.35) / 1.45))           # sanal rafın belirme oranı
R4 = None
def hazir():
    global R4, S4
    a = cv2.imread("render/w5/tam.png"); b = cv2.imread("render/w5/kirp.png"); a = cv2.resize(a, (3840, 2160), interpolation=cv2.INTER_CUBIC); b = cv2.resize(b, (1600, 900), interpolation=cv2.INTER_AREA); m = np.zeros((900, 1600), np.float32); m[14:-14, 14:-14] = 1; m = cv2.GaussianBlur(m, (0, 0), 5)[..., None]; a[50:950, 1400:3000] = a[50:950, 1400:3000] * (1 - m) + b * m
    r = a.astype(np.float32); r = r * np.array([.93, .945, .965], np.float32); r = np.clip(r, 0, 255); g = np.random.RandomState(1).normal(0, 1.7, r.shape[:2]).astype(np.float32); R4 = np.clip(cv2.GaussianBlur(r, (0, 0), .8) + cv2.GaussianBlur(g, (0, 0), .7)[..., None] * 1.6, 0, 255)
    P = np.array([(-400, 412), (1963, 762), (2350, 674), (3840, 333), (3840, -50), (-400, -50)], np.int32); S4 = np.zeros((2160, 3840), np.uint8); cv2.fillPoly(S4, [P], 255, cv2.LINE_AA); S4 = cv2.GaussianBlur(S4, (0, 0), 1.2).astype(np.float32) / 255
_c = {}
def oku(p, f=1): return cv2.imread(p, f)
def kare_tam(ts):
    """4K tuvalde kare ve robot maskesi (yalnız üst bölge maskeli)."""
    if ts <= 37.6 and ts >= 35.5: i = int(round((ts - 35.5) * 30)) + 1; i = min(i, 66); return oku(f"klip/tam/{i:04d}.jpg").astype(np.float32), maske4("k1m", i)
    return None, None
def maske4(d, i):
    m = np.zeros((2160, 3840), np.float32); q = oku(f"klip/{d}/{i:04d}.png", 0); m[50:950, 1400:3000] = q.astype(np.float32) / 255; return m
def ters(ts0, ts1):
    """Yükseliş: 10 fps kareleri zaman aralığı boyunca ortalar (hareket bulanıklığı)."""
    a, b = sorted((ts0, ts1)); L = [int(round((x - 36.0) * 10)) + 1 for x in np.linspace(a, b, max(2, min(6, int((b - a) * 10) + 1)))]; L = [min(670, max(1, i)) for i in L]; return np.mean([cv2.imread(f"klip/ters/{i:04d}.jpg").astype(np.float32) for i in L], 0)
def yakin(ts0, ts1):
    """Yakın plan (1600x900 kırpma) ve maske; hızlı inişte kareler ortalanır."""
    def tek(ts):
        if ts < 40.0: d, i, n = "k1", int(round((ts - 35.5) * 30)) + 1, 150
        elif ts < 72.0: d, i, n = "k2a", int(round((ts - 40) * 5)) + 1, 160
        elif ts < 101.5: d, i, n = "k2b", int(round((ts - 72) * 5)) + 1, 155
        else: d, i, n = "k3", int(round((ts - 101.5) * 30)) + 1, 135
        i = max(1, min(n, i)); g = oku(f"klip/{d}/{i:04d}.jpg").astype(np.float32); m = oku(f"klip/{d}m/{i:04d}.png", 0).astype(np.float32) / 255; return g, m
    if ts1 - ts0 < .3: return tek(ts0)
    A = [tek(x) for x in np.linspace(ts0, ts1, max(2, min(7, int((ts1 - ts0) * 5) + 1)))]; return np.mean([a[0] for a in A], 0), np.mean([a[1] for a in A], 0)
def karele(n):
    t = n / FPS; ts = kaynak(t); cx, cy, z = kam(t); w, h = 3840 / z, 2160 / z; x0, y0 = cx - w / 2, cy - h / 2; g_ac = ac(t)
    if t < 72.02:
        im = ters(ts, kaynak(t + .6 / FPS)); s = 2304 / 3840; M = np.array([[s * w / 1920, 0, x0 * s], [0, s * h / 1080, y0 * s]], np.float32); o = cv2.warpAffine(im, M, (1920, 1080), flags=cv2.INTER_AREA if s * w / 1920 > 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE) if False else cv2.warpAffine(im, M, (1920, 1080), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    else:
        if ts <= 37.55 and z < 2.40:
            im, m = kare_tam(ts); ox, oy = 0, 0; k = w / 1920; rk = R4; sm = S4
        else: im, m = yakin(ts, kaynak(t + .75 / FPS)); ox, oy = 1400, 50; rk = R4[50:950, 1400:3000]; sm = S4[50:950, 1400:3000]
        k = w / 1920; b = max(0, (k - 1) * .45)
        M = np.array([[k, 0, x0 - ox], [0, k, y0 - oy]], np.float32); W = lambda a, i=cv2.INTER_LINEAR: cv2.warpAffine(cv2.GaussianBlur(a, (0, 0), b) if b > .15 else a, M, (1920, 1080), flags=cv2.WARP_INVERSE_MAP | i, borderMode=cv2.BORDER_REPLICATE)
        o = W(im, cv2.INTER_CUBIC if k < 1 else cv2.INTER_LINEAR)
    o = np.clip(o, 0, 255); o = duzelt(o, ondalik=True)
    if g_ac > 0:
        r = W(rk); a = W(sm) * (1 - W(m)); xs = np.arange(1920, dtype=np.float32); on = -120 + g_ac * (1920 + 240); acik = np.clip((on - xs) / 46, 0, 1)[None, :] if g_ac < 1 else 1.0
        # rafın üstüne telefon görüntüsünün ışık dağılımından hafif bir iz
        a = (a * acik)[..., None]; o = o * (1 - a) + r * a
    cv2.imwrite(f"arka/s5/{n:05d}.jpg", np.clip(o + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
if __name__ == "__main__":
    os.makedirs("arka/s5", exist_ok=True); hazir(); L = list(range(int(round(T0 * FPS)), int(round(T1 * FPS)) + 1)); L = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else L
    with ThreadPoolExecutor(5) as ex: list(ex.map(karele, L))
    json.dump(dict(t0=T0, kam=[kam(n / FPS) for n in range(int(round(T0 * FPS)), int(round(T1 * FPS)) + 1)], kaynak=[kaynak(n / FPS) for n in range(int(round(T0 * FPS)), int(round(T1 * FPS)) + 1)]), open("veri/s5.json", "w")); print(len(L))
