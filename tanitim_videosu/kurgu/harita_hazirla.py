"""Sahne 8 verisi: 27 Kasım'da robotun kendi çıkardığı harita, gerçek izin son ayağı, her duvar hücresinin
lazere ilk göründüğü an ve her kare için lazer menzilleri. Çıktı: veri/w8.npz"""
import cv2, json, numpy as np
K = "/Users/emreercin/Desktop/bitirme/var.nosync/"; D = K + "video/robot/haritalar/20261127-143340/"; T = K + "tanitim/"
m = cv2.imread(D + "harita.pgm", 0)[::-1]; r, ox, oy = .05, -12.0, -16.35; H, W = m.shape; tr = np.array(json.load(open(D + "bilgi.json"))["trail"])[:, :2]; N, FPS = 380, 30
dolu = (m == 0).astype(np.uint8); n, et, st, _ = cv2.connectedComponentsWithStats(dolu, connectivity=8); dolu = (st[et, 4] >= 5) & (dolu > 0); bos = m == 254
# ---- gerçek izin son ayağı: güney koridorundan salonun ortasına ----
i0 = max(range(200, len(tr)), key=lambda i: -tr[i, 1] - (5 if tr[i, 0] > 2 else 0)); L = tr[i0:]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; k = np.r_[True, np.diff(d) > 1e-6]; s = np.arange(0, d[-1], .05); Q = np.c_[np.interp(s, d[k], L[k, 0]), np.interp(s, d[k], L[k, 1])]
g = np.exp(-.5 * (np.arange(-24, 25) / 9) ** 2); g /= g.sum(); P = np.pad(Q, ((24, 24), (0, 0)), "reflect", reflect_type="odd"); Q = np.c_[np.convolve(P[:, 0], g, "valid"), np.convolve(P[:, 1], g, "valid")]; print("son ayak", i0, len(tr), "uzunluk %.1f m" % d[-1], Q[0], Q[-1])
TM, TR0, TR1, TD0, TD1 = 3.9, 5.2, 7.0, 8.55, 10.35      # haritalama sonu, dönüş, rafa sürüş
yb = lambda u: (lambda u: u * u * u * (u * (6 * u - 15) + 10))(np.clip(u, 0, 1))
hiz = np.gradient(Q, axis=0); yon = np.unwrap(np.arctan2(hiz[:, 1], hiz[:, 0])); son = int(np.argmin(np.abs(Q[:, 1] + 3.72)))      # rafın önü
poz = []
for f in range(N + 1):
    t = f / FPS
    if t < TM: u = min(1, (t + .35) / (TM + .35)); i = (1 - (1 - u) ** 1.7) * (len(Q) - 1); x, y = [np.interp(i, np.arange(len(Q)), Q[:, c]) for c in (0, 1)]; a = np.interp(i, np.arange(len(Q)), yon)
    elif t < TD0: x, y = Q[-1]; a = yon[-1] + np.pi * yb((t - TR0) / (TR1 - TR0))
    else: u = yb((t - TD0) / (TD1 - TD0)); i = (len(Q) - 1) + (son - len(Q) + 1) * u; x, y = [np.interp(i, np.arange(len(Q)), Q[:, c]) for c in (0, 1)]; a = np.interp(i, np.arange(len(Q)), yon) + np.pi; a = a + (np.pi * 1.5 - a) * yb((u - .45) / .55)      # durunca rafa paralel
    poz.append((x, y, a))
poz = np.array(poz); aci = np.radians(np.arange(-135, 135.01, .5)); adim = np.arange(.15, 30, .04); ilk = np.full((H, W), 99., np.float32); yer = np.full((H, W), 99., np.float32); MZ = np.zeros((N + 1, len(aci)), np.float32); VUR = np.full((N + 1, len(aci)), -1, np.int32)
engel = cv2.dilate(dolu.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
for f in range(N + 1):
    x, y, a = poz[f]; lx, ly = x + .11 * np.cos(a) + .045 * np.sin(a), y + .11 * np.sin(a) - .045 * np.cos(a); C = a + aci; X = ((lx + np.outer(np.cos(C), adim) - ox) / r).astype(int); Y = ((ly + np.outer(np.sin(C), adim) - oy) / r).astype(int); ic = (X >= 0) & (X < W) & (Y >= 0) & (Y < H); X, Y = np.clip(X, 0, W - 1), np.clip(Y, 0, H - 1)
    e = engel[Y, X] | ~ic | (~bos[Y, X] & ~engel[Y, X] & (adim > .8)); j = np.where(e.any(1), e.argmax(1), len(adim) - 1); MZ[f] = adim[j]; al = np.arange(len(adim))[None, :] < j[:, None]; t = f / FPS; gec = t + adim[None, :] * .012
    np.minimum.at(yer, (Y[al], X[al]), np.broadcast_to(gec, al.shape)[al]); hy, hx = Y[np.arange(len(C)), j], X[np.arange(len(C)), j]
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): np.minimum.at(ilk, (np.clip(hy + dy, 0, H - 1), np.clip(hx + dx, 0, W - 1)), t + adim[j] * .012)
    VUR[f] = np.where(engel[hy, hx], hy * W + hx, -1)
gor = ilk < 90; print("duvar hücresi", dolu.sum(), "bu ayakta görülen %.0f%%" % (100 * (gor & dolu).sum() / dolu.sum()), "zemin görülen %.0f%%" % (100 * (yer < 90)[bos].mean()))
# bu ayakta görülmeyenler (öteki odalar): önceki ayaklarda haritalandı; en yakın görülen hücreden dalga gibi yayılır
from scipy.ndimage import distance_transform_edt as edt, uniform_filter, minimum_filter
u, ix = edt(~gor, return_indices=True); ilk2 = np.where(gor, ilk, np.minimum(ilk[ix[0], ix[1]] + .25 + u * r * .16, 4.6)); u, ix = edt(~(yer < 90), return_indices=True); yer2 = np.where(yer < 90, yer, np.minimum(yer[ix[0], ix[1]] + .25 + u * r * .16, 4.6)); yer2 = np.where(bos | dolu, yer2, 99)
# 10 cm hücreler
h2, w2 = H // 2, W // 2; dd = dolu[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2); tt = np.where(dd, ilk2[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2), 99).min((1, 3)); hu = dd.any((1, 3)); y, x = np.where(hu); hucre = np.c_[ox + (x + .5) * .1, oy + (y + .5) * .1, tt[y, x]].astype(np.float32); no = np.full((h2, w2), -1); no[y, x] = np.arange(len(y)); v = np.where(VUR >= 0, no[np.clip(VUR // W // 2, 0, h2 - 1), np.clip(VUR % W // 2, 0, w2 - 1)], -1); print("10 cm hücre", len(hucre))
np.savez_compressed(T + "veri/w8.npz", hucre=hucre, yer=cv2.GaussianBlur(yer2.astype(np.float32), (0, 0), .8) * (yer2 < 90) + 99 * (yer2 >= 90), poz=poz, aci=aci[::2], menzil=MZ[:, ::2], vur=v.astype(np.int32), iz=Q, son=son, zaman=np.array([TM, TR0, TR1, TD0, TD1]), koken=np.array([ox, oy, r]), tum_iz=tr)
g = np.full((H, W, 3), 40, np.uint8); g[yer2 < 90] = (90, 90, 90); c = cv2.applyColorMap((np.clip(ilk2 / 4.6, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO); g[dolu] = c[dolu]
for p in Q[::4]: cv2.circle(g, (int((p[0] - ox) / r), int((p[1] - oy) / r)), 1, (0, 140, 255), -1)
cv2.imwrite(T + "kare/w8v.png", cv2.resize(cv2.rotate(g[::-1], cv2.ROTATE_90_CLOCKWISE), None, fx=1.8, fy=1.8, interpolation=cv2.INTER_NEAREST))
