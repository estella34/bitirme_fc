# YTÜ amblemi: 376 piksellik asıl resmi 5 kat büyütür ve altın halkanın dışından tam daire keser → var.nosync/tanitim/veri/ytu_dik.png (merkez ortada, daire kenara değer).
# Resim üç düz renktir (beyaz, altın, lacivert): her pikselin renk payları ayrı ayrı büyütülüp keskinleştirilir, böylece kenarlar bulanmaz, şekil değişmez.
import cv2, numpy as np, pathlib
KOK = pathlib.Path(__file__).resolve().parents[2]; i = cv2.imread(str(KOK / "final_rapor_overleaf/assets/logo.png"))[..., :3].astype(np.float64); K, M, Y = 5, 188.5, 173.45   # M: halkanın merkezi, Y: dış yarıçapı (piksel, asıl resimde)
lac = np.median(i[180:196, 180:196].reshape(-1, 3), 0); R = np.array([[255, 255, 255], [107, 143, 160], lac])
A = np.vstack([R.T, np.full(3, 400.)]); b = np.concatenate([i.reshape(-1, 3).T, np.full((1, i[..., 0].size), 400.)]); p = np.clip(np.linalg.lstsq(A, b, rcond=None)[0].T.reshape(*i.shape[:2], 3), 0, 1)
p = np.clip(cv2.resize(p, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC), 0, 1) ** 5; p /= p.sum(2, keepdims=True); c = p @ R
r = int(np.ceil(Y * K)); m = M * K; n = 2 * r; g = np.float32([[1, 0, r - m], [0, 1, r - m]]); c = cv2.warpAffine(c, g, (n, n), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
y, x = np.mgrid[:n, :n] + .5; a = np.clip(Y * K - np.hypot(x - r, y - r) + .5, 0, 1); cv2.imwrite(str(KOK / "var.nosync/tanitim/veri/ytu_dik.png"), np.dstack([c, a * 255]).round().astype(np.uint8)); print(n, "piksel, lacivert", lac)
