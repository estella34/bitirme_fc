"""Sahne 3 sonu ve 4 başı. Sanal depodaki robot (w3 son karesi) aynı pozda gerçek robota dönüşür (a137, gürültüsüz ortanca kare),
sonra kamera yaklaşır. Yakınlaşma Blender'daki w4 kamerasıyla aynı formüldür. Soldaki masa ve sandalye karartılır (başlık yeri).
Çıktı: arka/s3h (tutulan sanal kare), arka/s34 (gerçek)"""
import cv2, os, sys, json, numpy as np
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T); S4 = 35.4
def yum(x): x = min(1, max(0, x)); return 6 * x ** 5 - 15 * x ** 4 + 10 * x ** 3
def yak(t): d = .075 * yum((t - 28.6) / 6.0) * (1 - yum((t - S4) / .9)); s = yum((t - S4) / 1.7); return max(s, 1 - (1 - d) * (1 - s))
def matris(t, k):      # k: 4K piksel / görüntü pikseli
    s = yak(t); z = 1 + .6 * s; f = s * 1.6 / z; cx, cy = 1920 + 10 * f, 1080 + 405 * f; return np.array([[k * z / 2, 0, (1920 - cx * z) / 2], [0, k * z / 2, (1080 - cy * z) / 2]]), z
if __name__ == "__main__":
    for d in ("arka/s3h", "arka/s34"): os.makedirs(d, exist_ok=True); [os.remove(d + "/" + f) for f in os.listdir(d)]
    g = cv2.imread("veri/gercek137.png").astype(np.float32); H, W = g.shape[:2]; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); xx *= 1920 / W; yy *= 1080 / H
    u = np.clip((xx - 40) / 900, 0, 1); u = u * u * (3 - 2 * u); v = 1 - .30 * np.clip(((xx - 1040) / 1000) ** 2 + ((yy - 600) / 760) ** 2, 0, 1.2); alt = np.clip((yy - 640) / 260, 0, 1) * np.clip((420 - xx) / 160, 0, 1); g *= ((.13 + .87 * u) * v * (1 - .72 * alt))[..., None]; g = np.clip(g * 1.06, 0, 255).astype(np.uint8)
    son = cv2.imread("arka/w3/0165.jpg"); rs = np.random.RandomState(5); tane = [cv2.GaussianBlur(rs.normal(0, 1, (1080, 1920)).astype(np.float32), (0, 0), .8) * 2.6 for _ in range(8)]
    def yap(n):
        t = n / 30
        if t < 33.2 and t >= 28.8: M, z = matris(t, 2); cv2.imwrite(f"arka/s3h/{n:05d}.jpg", cv2.warpAffine(son, M, (1920, 1080), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), [cv2.IMWRITE_JPEG_QUALITY, 95])
        if t >= 31.6: M, z = matris(t, 3840 / W); b = cv2.GaussianBlur(g, (0, 0), .55 / M[0, 0]) if M[0, 0] < .95 else g; o = cv2.warpAffine(b, M, (1920, 1080), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) + tane[n % 8][..., None]; cv2.imwrite(f"arka/s34/{n:05d}.jpg", np.clip(o, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
    with ThreadPoolExecutor(5) as ex: list(ex.map(yap, range(int(28.8 * 30), int(38.2 * 30) + 1)))
    S = []
    for t in (29.5, 32.0, 32.0, 35.4, 36.0, 36.6): d = "s3h" if len(S) < 2 else "s34"; a = cv2.imread(f"arka/{d}/{int(round(t*30)):05d}.jpg"); cv2.putText(a, f"{t}", (20, 70), 0, 2, (0, 0, 255), 4); S.append(cv2.resize(a, (960, 540), interpolation=cv2.INTER_AREA))
    cv2.imwrite("kare/s34t.jpg", np.vstack([np.hstack(S[i:i + 2]) for i in range(0, 6, 2)]))
