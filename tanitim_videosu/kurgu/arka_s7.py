"""Sahne 7: insan önüne çıkınca durma. Kareler 60 fps kaynaktan ağır çekimle alınır, renk düzeltilir; insan maskesi
yazı ve alanların önüne geçsin diye saydam PNG olarak yazılır. Duvar ve zemin yerleri veri/s7.json'a yazılır."""
import cv2, json, os, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.interpolate import PchipInterpolator
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from renk import duzelt
cv2.setNumThreads(1); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T); FPS = 30; T0, T1 = 97.4, 106.0
KY = PchipInterpolator([97.4, 98.0, 101.0, 104.2, 105.2, 106.0], [331.0, 331.6, 334.6, 337.8, 338.4, 338.58])   # 1x; yalnız sonda, geçişte yavaşlar
KENAR = np.clip((560 - np.tile(np.arange(1920, dtype=np.float32), (1080, 1))) / 560, 0, 1) ** 1.3
ZEMIN = None
def hazir():
    """Boş sahne (kişi girmeden önceki karelerin ortancası) ve soldaki masa/sandalyenin yerine geçen sanal raf (blender/w7.py)."""
    global ZEMIN, RAF, RA, YAN, YA
    ZEMIN = np.median(np.stack([cv2.resize(cv2.imread(f"klip/s7b/{i:04d}.jpg"), (1920, 1080), interpolation=cv2.INTER_AREA) for i in range(2, 118, 7)]), 0).astype(np.float32)
    r = cv2.imread("render/w7.png", -1).astype(np.float32); RA = r[..., 3:] / 255; r = r[..., :3]; L = r @ np.array([.114, .587, .299], np.float32); r = (L[..., None] + (r - L[..., None]) * .93) * np.array([1.0, .985, .965], np.float32) * .97
    pr = cv2.GaussianBlur(np.dstack([r * RA, RA]), (0, 0), .65); RA = pr[..., 3:]; g = np.random.RandomState(7).normal(0, 1.6, r.shape[:2]).astype(np.float32); RAF = pr[..., :3] + cv2.GaussianBlur(g, (0, 0), .7)[..., None] * 1.6 * RA
    y = cv2.resize(cv2.imread("render/w7y.png", -1), (1920, 1080), interpolation=cv2.INTER_LINEAR).astype(np.float32); ya = y[..., 3:] / 255; yr = cv2.GaussianBlur(np.dstack([y[..., :3] * ya, ya]), (0, 0), sigmaX=3, sigmaY=11); YA = yr[..., 3:] * .17; YAN = yr[..., :3] * .17
def insan(i, g):
    """Kişi maskesi: Vision çıktısı + boş sahneden fark (el ve bilek gibi kaçan yerler)."""
    m = cv2.resize(cv2.imread(f"klip/s7bm/{i:04d}.png", 0), (1920, 1080), interpolation=cv2.INTER_LINEAR).astype(np.float32); m = np.clip((cv2.GaussianBlur(m, (0, 0), 1.6) - 105) / 90, 0, 1); cek = (m > .5).astype(np.uint8)
    if cek.sum() < 4000: return m
    f = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0); z = cv2.GaussianBlur(ZEMIN, (0, 0), 1.0); d = np.abs(f - z).max(2); q = (f + 6) / (z + 6); golge = (q.max(2) - q.min(2) < .10) & (q.mean(2) > .45) & (q.mean(2) < 1.12)
    e = ((d > 26) & ~golge).astype(np.uint8); e[:, 900:] = 0; e[760:] = 0; e &= cv2.dilate(cek, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (91, 91))); e = cv2.morphologyEx(e, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); e = cv2.morphologyEx(e | cek, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    n, l, s, _ = cv2.connectedComponentsWithStats(e); k = np.zeros_like(e)
    for j in range(1, n):
        if s[j, 4] > 900: k[l == j] = 1
    return np.maximum(m, cv2.GaussianBlur(cv2.erode(k, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.3))
def karele(n):
    ts = float(KY(n / FPS)); i = min(456, max(1, int(round((ts - 331) * 60)) + 1)); g = cv2.resize(cv2.imread(f"klip/s7b/{i:04d}.jpg"), (1920, 1080), interpolation=cv2.INTER_AREA); m = insan(i, g); a = (np.clip(m, 0, 1) * 255).astype(np.uint8); M = m[..., None]
    o = duzelt(g, 1.05).astype(np.float32); r = o * (1 - YA) + YAN; r = r * (1 - RA) + RAF; o = r * (1 - M) + o * M; o = o * (1 - KENAR[..., None] * .20)
    cv2.imwrite(f"arka/s7/{n:05d}.jpg", np.clip(o, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95]); cv2.imwrite(f"arka/s7m/{n:05d}.png", cv2.merge([a, a, a, a]), [cv2.IMWRITE_PNG_COMPRESSION, 4]); return ts, float(m.mean())
if __name__ == "__main__":
    for d in ("arka/s7", "arka/s7m"): os.makedirs(d, exist_ok=True)
    hazir(); L = list(range(int(round(T0 * FPS)), int(round(T1 * FPS)) + 1))
    with ThreadPoolExecutor(5) as ex: R = list(ex.map(karele, L))
    k = json.load(open("calisma/k335.json")); Rm, t = np.array(k["R"]), np.array(k["t"]); f = k["f"] / 2; C = -Rm.T @ t
    def yere(u, v): d = Rm.T @ np.array([(u - 960) / f, (v - 540) / f, 1.0]); s = -C[2] / d[2]; return C + s * d
    def iz(X): Y = Rm @ np.asarray(X, float) + t; return [float(f * Y[0] / Y[2] + 960), float(f * Y[1] / Y[2] + 540)]
    P = np.array([yere(*p) for p in ((400, 545), (620, 520), (1105, 447))]); d = P[2] - P[0]; d /= np.linalg.norm(d); print("duvar noktaları", P.round(2).tolist(), "yön", d.round(3), "kamera", C.round(2))
    pz = json.load(open("veri/s7_konum.json")); s = np.array(pz["s"]); konum = [float(np.interp(r[0], pz["t0"] + np.arange(len(s)) / 30, s)) for r in R]
    json.dump(dict(n0=L[0], ts=[r[0] for r in R], insan=[r[1] for r in R], konum=konum, R=Rm.tolist(), t=t.tolist(), f=f, duvar=dict(p=P[0].tolist(), d=d.tolist())), open("veri/s7.json", "w")); print("kare", len(L), "robotun yolu", round(konum[0], 2), round(konum[-1], 2))
    # duvardaki yazı alanı denemesi
    g = cv2.imread("arka/s7/03040.jpg")
    for a, b, z0, z1 in ((.0, 3.6, 1.15, 2.15),): q = [iz(P[0] + d * x + np.array([0, 0, z])) for x, z in ((a, z0), (b, z0), (b, z1), (a, z1))]; cv2.polylines(g, [np.array(q, np.int32).reshape(-1, 1, 2)], True, (0, 90, 255), 3); print(q)
    cv2.imwrite("kare/s7duvar.jpg", g)
