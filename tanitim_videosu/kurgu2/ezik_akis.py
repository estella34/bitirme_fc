"""Buruşturma planı (82,75–85,45 sn) kameranın kendi hızında, saniyede ~11 kareydi ve tekliyordu. Ardışık gerçek kareler
arasındaki hareketi hesaplayıp aralarını doldurur; hareketin tutmadığı yerde iki kare birbirine karışır (hareket bulanıklığı gibi). ezik.py'den sonra çalışır."""
import cv2, os, glob, shutil, numpy as np
from concurrent.futures import ThreadPoolExecutor
A, H = ("../../var.nosync/tanitim/" + x for x in (("dik/s6/", "dik/s6_ham/") if os.environ.get("DIK") else ("v2/arka/s6/", "v2/arka/s6_ham/"))); I0, I1 = 71, 150; cv2.setNumThreads(1)
if not os.path.exists(H): shutil.copytree(A, H)
F = {i: cv2.imread(H + f"{i:04d}.jpg") for i in range(I0, I1 + 1)}; k = lambda i: cv2.cvtColor(cv2.resize(F[i], None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
T = [I0] + [i for i in range(I0 + 1, I1 + 1) if np.abs(k(i) - k(i - 1)).mean() > 1.0]; print(len(T), "gerçek kare", T)
B, Y = F[I0].shape[:2]; gx, gy = np.meshgrid(np.arange(Y, dtype=np.float32), np.arange(B, dtype=np.float32))
def akis(a, b):
    s = .5; g = [cv2.cvtColor(cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b)]; g = [cv2.createCLAHE(3, (8, 8)).apply(x) for x in g]
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); d.setFinestScale(1); d.setPatchSize(16); d.setPatchStride(4); f = cv2.medianBlur(d.calc(g[0], g[1], None), 5); return cv2.resize(cv2.GaussianBlur(f, (0, 0), 9), (Y, B)) / s
bur = lambda x, f, t: cv2.remap(x, gx - f[..., 0] * t, gy - f[..., 1] * t, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def ara(n):
    a, b = T[n], T[n + 1]; P, Q = F[a], F[b]; ab, ba = akis(P, Q), akis(Q, P)
    for i in range(a, b):
        t = (i - a) / (b - a)
        if t == 0 or a == I0: cv2.imwrite(A + f"{i:04d}.jpg", P, [1, 96]); continue      # ilk aralık kesmeden hemen sonra: olduğu gibi
        w = t * t * (3 - 2 * t); p, q = bur(P, ab, t).astype(np.float32), bur(Q, ba, 1 - t).astype(np.float32); cv2.imwrite(A + f"{i:04d}.jpg", np.clip(p * (1 - w) + q * w, 0, 255).astype(np.uint8), [1, 96])
with ThreadPoolExecutor(6) as ex: list(ex.map(ara, range(len(T) - 1)))
