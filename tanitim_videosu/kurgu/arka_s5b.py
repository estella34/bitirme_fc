"""Sahne 5'in ilerleme bölümü: elde pan yapılmış çekim sabit bir tuvale oturtulur (calisma/pano5b.py dönmeleri), gerçek
robot duvardan ayrılır (calisma/maske_s5b.py + maske_s5b2.py) ve aynı kameradan çizilmiş sanal rafın (blender/w5b.py)
önüne konur. Hızlandırılır, yumuşak bir kamera kırpması uygulanır. Çıktı: arka/s5b/<küresel kare no>.jpg"""
import cv2, numpy as np, json, os, sys, glob
from concurrent.futures import ThreadPoolExecutor
from scipy.spatial.transform import Rotation as Ro
sys.path.insert(0, os.path.dirname(__file__)); from renk import duzelt; from arka_w import der
cv2.setNumThreads(1); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T); FPS = 30; T0, T1 = 79.6, 84.9
W, H = 2304, 1296; F = 3165 * W / 3840; Km = np.array([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.]]); Ki = np.linalg.inv(Km); X = np.load("veri/pano5_R.npy"); L = sorted(glob.glob("klip/s5b/*.jpg"))
k = np.exp(-.5 * (np.arange(-2, 3) / .9) ** 2); k /= k.sum(); X = np.c_[[np.convolve(np.pad(X[:, i], 2, "edge"), k, "valid") for i in range(3)]].T
yum = lambda t: (lambda t: t * t * t * (t * (6 * t - 15) + 10))(max(0., min(1., t)))
def kaynak(t):
    if t < 80.3: return 148.0 + (t - 79.6) * 1.0
    if t < 82.35: u = (t - 80.3) / 2.05; u = u * u * (3 - 2 * u); return 148.7 + (162.0 - 148.7) * u
    return 162.0 + (t - 82.35) * 1.4
def pencere(t):
    """Yalnız robotun üst yarısı ve raf: arka plan sanal olduğu için üstte de boşluk bırakılır, robotun başı kesilmez."""
    u = yum((t - 80.3) / 2.5); s = max(0, min(1, (t - 79.6) / 5.3)); w = 1560 - 90 * s; h = w * 9 / 16; return 1690 + (1330 - 1690) * u, -6 + h / 2 + 10 * s, w
OX, OY = -120, -230; RAF = None                                                   # w5b.png'nin tuvaldeki yeri
def raf():
    global RAF
    r = der(cv2.imread("render/w5b.png"), poz=.82, kon=.26, doy=1.02).astype(np.float32); g = np.random.RandomState(5).normal(0, 1.5, r.shape[:2]).astype(np.float32); RAF = np.clip(cv2.GaussianBlur(r, (0, 0), 1.0) * np.array([1.02, 1.0, .985], np.float32) + cv2.GaussianBlur(g, (0, 0), .7)[..., None] * 1.5, 0, 255)
_on = {}
def robot(i):
    """Robotun rengi (kenarlarda duvar rengi yerine iç renk) ve saydamlığı."""
    f = duzelt(cv2.imread(f"klip/s5bk/{i:04d}.jpg"), 1.05, ondalik=True)[:1130]; m = cv2.imread(f"klip/s5bk/{i:04d}.png", 0)[:1130].astype(np.float32) / 255
    ic = (m > .93).astype(np.float32); ic = cv2.erode(ic, np.ones((3, 3), np.uint8)); w = cv2.GaussianBlur(ic, (0, 0), 1.6); d = cv2.GaussianBlur(f * ic[..., None], (0, 0), 1.6) / np.maximum(w, 1e-3)[..., None]; k = (np.clip(w * 6, 0, 1) * (1 - ic) * .8)[..., None]; f = f * (1 - k) + np.minimum(d, f * 1.05) * k
    ince = ((1 - np.clip(w * 6, 0, 1)) * (m > 0))[..., None]; f = f * (1 - .45 * ince); return f, m
def karele(n):
    t = n / FPS; cx, cy, w = pencere(t); s = w / 1920; h = 1080 * s; x0, y0 = cx - w / 2, cy - h / 2; a, b = kaynak(t), kaynak(t + .7 / FPS); ix = sorted({min(279, max(0, int(round((x - 148.0) * 15)))) for x in np.linspace(a, b, 5)}); C = np.zeros((1080, 1920, 3), np.float32); A = np.zeros((1080, 1920), np.float32)
    M = np.array([[s, 0, x0], [0, s, y0]], np.float32); W = lambda q: cv2.warpAffine(q, M, (1920, 1080), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    for i in ix: f, m = robot(i); C += W(f * m[..., None]); A += W(m)
    C, A = C / len(ix), np.clip(A / len(ix), 0, 1); Mr = np.array([[s, 0, x0 - OX], [0, s, y0 - OY]], np.float32); r = cv2.warpAffine(RAF, Mr, (1920, 1080), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    g = cv2.GaussianBlur(cv2.warpAffine(A, np.float32([[1, 0, 46], [0, 1, 18]]), (1920, 1080), borderMode=cv2.BORDER_REPLICATE), (0, 0), 24); r = r * (1 - .42 * g)[..., None]      # robotun rafa düşen yumuşak gölgesi
    cv2.imwrite(f"arka/s5b/{n:05d}.jpg", np.clip(C + r * (1 - A[..., None]) + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
if __name__ == "__main__":
    os.makedirs("arka/s5b", exist_ok=True); raf(); L_ = list(range(int(round(T0 * FPS)), int(round(T1 * FPS)) + 1)); json.dump(dict(t0=T0, pencere=[pencere(n / FPS) for n in L_], kaynak=[kaynak(n / FPS) for n in L_]), open("veri/s5b.json", "w")); L_ = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else L_
    with ThreadPoolExecutor(5) as ex: list(ex.map(karele, L_))
    print(len(L_))
