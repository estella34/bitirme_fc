"""Sanal depo karelerine (w1, w2, w3, w10) son renk: hafif koyu, sıcak, kontrastlı. Çıktı: arka/<ad>/<kare>.jpg"""
import cv2, os, sys, glob, numpy as np
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T)
def der(im, poz=.96, kon=.30, doy=1.22):
    f = im.astype(np.float32) / 255; L = f @ np.array([.114, .587, .299], np.float32); d = (doy + .35 * np.clip((L - .55) / .35, 0, 1))[..., None]; f = L[..., None] + (f - L[..., None]) * d; f *= poz
    x = np.clip(f, 0, 1); y = x + kon * (x - .42) * (1 - (2 * x - 1) ** 2) * .9; L2 = np.clip(y, 0, 1) @ np.array([.114, .587, .299], np.float32); g = (1 - np.clip(L2 * 3, 0, 1))[..., None]; y = y + g * np.array([.018, .004, -.006], np.float32); return (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)
def yap(p):
    d = p.replace("render/", "arka/")
    if not os.path.exists(d): cv2.imwrite(d, der(cv2.imread(p)), [cv2.IMWRITE_JPEG_QUALITY, 95])
if __name__ == "__main__":
    for a in sys.argv[1:]:
        os.makedirs(f"arka/{a}", exist_ok=True); L = sorted(glob.glob(f"render/{a}/*.jpg"))
        with ThreadPoolExecutor(4) as ex: list(ex.map(yap, L))
        print(a, len(L), flush=True)
