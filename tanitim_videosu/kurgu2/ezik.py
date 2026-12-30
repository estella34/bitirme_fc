"""Ezik etiket: aynı etiket önce düz gösterilir ve okunur, buruşturulur, yine gösterilir ve yine okunur (kullanıcının istediği akış). Kaynak: robotun etiket kamerasının ham kaydı (11,4 kare/sn).
Kamera ters takılı olduğu için kare 180 derece çevrilir. El ve etiket Vision maskesiyle ayrılır; ters tutulmuş etiketler
düz görünsün diye yalnız ön plan döndürülür ve aynı kameranın boş koridor görüntüsünün önüne konur. Kareler arası hareket
QR köşelerinden ara değerle yumuşatılır. Çıktı: arka/s6/<kare>.jpg, veri/s6.json"""
import cv2, json, sys, os, subprocess, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import gaussian_filter1d
T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; sys.path.insert(0, T + "calisma"); from cam_kareler import *
cv2.setNumThreads(1); W, H = 1152, 864; A = T + "klip/s6d/"; B = T + "klip/s6dm/"
# videoda baş, son, kaynakta baş, son, ön planın dönüşü (180 = etiket ters tutulmuştu), kırpma üst kenarı, kod
P = [(80.45, 82.75, 29.88, 30.76, 180, (64, 4), "KL-2"), (82.75, 85.45, 95.95, 99.2, 0, (100, 84), "KL-2"), (85.45, 87.55, 101.3, 104.02, 0, (84, 56), "KL-2")]
# DIK=1: telefon (1080x1920) sürümü. Ham karenin tam boyu kullanılır, etiketin ortası izlenir, kollar karenin altında karanlığa karışır.
DIK = bool(os.environ.get("DIK")); EW, EH, CK = (1080, 1920, T + "dik/s6/") if DIK else (1920, 1080, T + "v2/arka/s6/")
if DIK: P[0] = (80.45, 82.75, 29.98, 30.03, 180, (64, 4), "KL-2")      # etiketin bütünüyle göründüğü an
det = cv2.QRCodeDetector()
def koseler(g):
    b = cv2.cvtColor(g, cv2.COLOR_BGR2GRAY); iyi = []
    for k in (1.0, .7, .5, 1.4):
        ok, p = det.detect(cv2.resize(b, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k != 1 else b)
        if not ok or p is None: continue
        q = p.reshape(-1, 2) / k; e = np.linalg.norm(q - np.roll(q, -1, 0), axis=1); a = cv2.contourArea(q.astype(np.float32))
        if e.min() < 20: continue
        if a > 9000 and e.max() / e.min() < 1.4 and a / (e.mean() ** 2) > .88: iyi.append(q)
    return iyi[0] if iyi else None
def dizle(q, onc):
    Z = [np.roll(q, i, 0) for i in range(4)] + [np.roll(q[::-1], i, 0) for i in range(4)]; return min(Z, key=lambda x: np.abs(x - onc).sum())
def benzer(a, b): M, _ = cv2.estimateAffinePartial2D(a.astype(np.float32), b.astype(np.float32), method=cv2.LMEDS); return M if M is not None else np.eye(2, 3)
if __name__ == "__main__":
    os.makedirs(CK, exist_ok=True); os.makedirs(T + "v2/maske/s6", exist_ok=True)
    I = sorted({i for p in P for i in range(an(p[2]) - 1, an(p[3]) + 2)}); G = {i: kare(i)[::-1, ::-1].copy() for i in I}
    M = {i: cv2.resize(cv2.imread(B + f"{i:05d}.png", 0), (W, H)).astype(np.float32) / 255 for i in I if os.path.exists(B + f"{i:05d}.png")}; print("kare", len(I), "maske", len(M))
    bos = np.median(np.stack([kare(i)[::-1, ::-1] for i in range(an(45.2), an(49.0), 3)]), 0).astype(np.float32); bul = cv2.GaussianBlur(bos, (0, 0), 3.4)
    with ThreadPoolExecutor(6) as ex: K = dict(zip(I, ex.map(lambda i: cv2.QRCodeDetector() and koseler(G[i]), I)))
    # yırtık etiket: maskeye giren duvarı ve yırtığın içini, boş koridorla karşılaştırıp çıkar
    def kirp(i):
        g, m = G[i].astype(np.float32), M[i]; dis = (cv2.dilate(m, np.ones((9, 9))) < .02).astype(np.float32); o = np.clip((bos.mean(2) + 4) / (g.mean(2) + 4), .4, 2.5)
        pd = cv2.GaussianBlur(dis, (0, 0), 60); yer = np.where(pd > .02, cv2.GaussianBlur(o * dis, (0, 0), 60) / np.maximum(pd, 1e-3), 1.0)[..., None]
        D = np.abs(cv2.GaussianBlur(g * yer, (0, 0), 1.6) - cv2.GaussianBlur(bos, (0, 0), 1.6)).max(2); q = K[i]; ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        a, b = q[1] - q[0], q[3] - q[0]; dt = a[0] * b[1] - a[1] * b[0]; u = ((xs - q[0][0]) * b[1] - (ys - q[0][1]) * b[0]) / dt; v = (a[0] * (ys - q[0][1]) - a[1] * (xs - q[0][0])) / dt
        uv = lambda L: np.array([q[0] + x * a + y * b for x, y in L], np.float32)
        def dolgu(L): z = np.zeros((H, W), np.uint8); cv2.fillPoly(z, [np.round(uv(L) * 16).astype(np.int32)], 1, lineType=8, shift=4); return z
        E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
        sol = ((u < -.45) & (ys > 474) & (D < 20) & (m > .02)).astype(np.uint8); sol = cv2.dilate(cv2.morphologyEx(np.maximum(sol, (m < .1).astype(np.uint8) * (u < .3) * (ys > 470)), cv2.MORPH_CLOSE, E(7)), E(13)) * (u < -.35) * (ys > 470)      # soldaki beyaz duvar
        yir = dolgu([(1.0, .425), (1.11, .485), (1.21, .575), (1.29, .635), (1.45, .655), (1.45, .885), (1.32, .87), (1.22, .81), (1.14, .73), (1.07, .60), (1.0, .465)]) * (D < 26); yir = cv2.dilate(cv2.morphologyEx(cv2.morphologyEx(yir, cv2.MORPH_CLOSE, E(17)), cv2.MORPH_OPEN, E(5)), E(3))
        sag = dolgu([(1.50, -.2), (1.40, .1), (1.366, .27), (1.362, .4), (1.366, .6), (1.366, 1.6), (3, 1.6), (3, -.2)])
        kal = ((m > .5) & (sol == 0) & (yir == 0) & (sag == 0)).astype(np.uint8); kal = cv2.morphologyEx(kal, cv2.MORPH_OPEN, E(9)); n_, et, st, _ = cv2.connectedComponentsWithStats(kal); kal = (np.isin(et, [j for j in range(1, n_) if st[j, 4] > 4000])).astype(np.float32)
        return np.minimum(m, cv2.GaussianBlur(kal, (0, 0), .8))
    def kirp2(i):     # maskenin arka plana taşan parçaları: etiketin sınırı dışında kalan ve ten renginde olmayan yerler
        m, q = M[i], K[i]; g = cv2.GaussianBlur(G[i], (0, 0), 2.5).astype(np.float32); ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); a, b = q[1] - q[0], q[3] - q[0]; dt = a[0] * b[1] - a[1] * b[0]
        u, v = ((xs - q[0][0]) * b[1] - (ys - q[0][1]) * b[0]) / dt, (a[0] * (ys - q[0][1]) - a[1] * (xs - q[0][0])) / dt; disari = (u < -.47) | (u > 1.35) | (v < -.60) | (v > 1.36) | ((TT[i] > 103.45) & (((u > 1.32) & (v > .5)) | ((u < -.42) & (v > -.2) & (v < .9)))); E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
        kal = cv2.morphologyEx(((m > .5) & ~(disari & (g[..., 2] - g[..., 0] < 12))).astype(np.uint8), cv2.MORPH_OPEN, E(13)); n_, et, st, _ = cv2.connectedComponentsWithStats(kal); return np.minimum(m, cv2.GaussianBlur(np.isin(et, [j for j in range(1, n_) if st[j, 4] > 6000]).astype(np.float32), (0, 0), .8))
    # renk: ön plan karesinin arka planı, boş koridorla aynı aydınlığa getirilir
    def kazanc(i): m = M[i] < .02; m[:, ::7] &= True; f = G[i].astype(np.float32); return np.array([np.median(bos[..., c][m]) / max(1, np.median(f[..., c][m])) for c in range(3)], np.float32)
    PAR = []
    for p in P:       # parça içinde köşe dizilişi tutarlı olsun, dönüş uygulansın, yörünge yumuşasın
        J = [i for i in range(an(p[2]) - 1, an(p[3]) + 2)]; onc = None
        for i in J:
            if K[i] is not None:
                if p[4] == 180 and not isinstance(K[i], tuple): K[i] = np.array([W, H]) - K[i]
                if onc is None: s = K[i].sum(1); d = K[i][:, 0] - K[i][:, 1]; K[i] = K[i][[int(np.argmin(s)), int(np.argmax(d)), int(np.argmax(s)), int(np.argmin(d))]]
                else: K[i] = dizle(K[i], onc)
                onc = K[i]
        print(p[6], p[2], "köşe", sum(K[i] is not None for i in J), "/", len(J), "taraf", [round(float(np.linalg.norm(K[i][0] - K[i][1]))) for i in J if K[i] is not None][:12])
        def ak(k, i):      # k karesindeki köşeleri i karesine taşı
            don = (lambda q: np.array([W, H]) - q) if p[4] == 180 else (lambda q: q); g0, g1 = (cv2.cvtColor(G[x], cv2.COLOR_BGR2GRAY) for x in (k, i)); mk = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(mk, don(K[k]).astype(np.int32), 255)
            c = cv2.goodFeaturesToTrack(g0, 160, .02, 6, mask=mk)
            if c is None: return None
            c1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, c, None, winSize=(41, 41), maxLevel=4); st = st.ravel() > 0
            if st.sum() < 20: return None
            X, ic = cv2.estimateAffinePartial2D(c[st], c1[st], method=cv2.RANSAC, ransacReprojThreshold=4)
            return None if X is None or ic.mean() < .5 or not .7 < np.hypot(X[0, 0], X[1, 0]) < 1.4 else don(don(K[k]) @ X[:, :2].T + X[:, 2])
        for yon in (J, J[::-1]):
            for k, i in zip(yon, yon[1:]):
                if K[i] is None and K[k] is not None: K[i] = ak(k, i)
        def parlak(i): q = np.clip((np.array([W, H]) - K[i]) if p[4] == 180 else K[i], 0, (W, H)).astype(int); (x0, y0), (x1, y1) = q.min(0), q.max(0); return np.percentile(cv2.cvtColor(G[i], cv2.COLOR_BGR2GRAY)[y0:y1, x0:x1], 82)
        par = [parlak(i) for i in J if K[i] is not None]
        PAR.append(float(np.median(par)) if par else None); print("   tamamlanınca", sum(K[i] is not None for i in J), "kağıt parlaklığı", PAR[-1])
    PAR = [x or PAR[-1] for x in PAR]
    for i in range(an(103.1), an(P[-1][3]) + 2):
        if i in M and K[i] is not None: M[i] = kirp2(i)
    if DIK:           # dikte karenin alt yarısı da görünür: maskeye karışan koridor (duvar, zemin) boş koridorla karşılaştırılıp atılır
        bb = cv2.GaussianBlur(bos, (0, 0), 1.5); ys, xs = np.mgrid[0:H, 0:W].astype(np.float32); E3 = np.ones((3, 3), np.uint8)
        for i in [i for p in P[1:] for i in range(an(p[2]) - 1, an(p[3]) + 2) if i in M]:
            D3 = np.abs(cv2.GaussianBlur(G[i], (0, 0), 1.5).astype(np.float32) * kazanc(i) - bb).max(2)
            if K[i] is not None: q = K[i]; a, b = q[1] - q[0], q[3] - q[0]; dt = a[0] * b[1] - a[1] * b[0]; u, v = ((xs - q[0][0]) * b[1] - (ys - q[0][1]) * b[0]) / dt, (a[0] * (ys - q[0][1]) - a[1] * (xs - q[0][0])) / dt; at = (TT[i] > 103.1) & (((u > .30) & (v > 1.38)) | ((u > -.06) & (v > 1.56))) | (TT[i] > 102.7) & (u > .30) & (u < 1.42) & (v > 1.38) | (TT[i] > 103.45) & (((v > 1.59) & (u > -.60)) | ((u > 1.13) & (u < 1.5) & (v > .5) & (v < 1.4) & (cv2.GaussianBlur(G[i], (0, 0), 1.2).mean(2) < .82 * PAR[-1])))      # tek elle tutulurken etiketin altı ve sağındaki kapı şeridi
            else: at = (TT[i] > 98.05) & (D3 < 50) & (bb.mean(2) > 125) & ((xs < 400) | ((xs < 470) & (ys > 560)))           # parmak aralarında kalan parlak duvar
            at = cv2.morphologyEx((at & (M[i] > .02)).astype(np.uint8), cv2.MORPH_OPEN, E3); n_, et, st, _ = cv2.connectedComponentsWithStats(at); at = cv2.dilate(np.isin(et, [j for j in range(1, n_) if st[j, 4] > 45]).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
            kal = cv2.morphologyEx(((M[i] > .5) & (at == 0)).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))); n_, et, st, _ = cv2.connectedComponentsWithStats(kal); kal = np.isin(et, [j for j in range(1, n_) if st[j, 4] > 3000]).astype(np.float32); M[i] = np.where(cv2.dilate(at, np.ones((15, 15), np.uint8)) > 0, np.minimum(M[i], cv2.GaussianBlur(kal, (0, 0), 1.0)), M[i] * (cv2.dilate(kal, np.ones((9, 9), np.uint8)) > 0))
    def kenar(k):     # kenardaki arka plan rengini (beyaz duvar) içerideki kâğıt ve ten rengiyle değiştir
        g = G[k].astype(np.float32); ic = cv2.erode((M[k] > .5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))).astype(np.float32); a = cv2.GaussianBlur(ic, (0, 0), 3.2)[..., None]
        yay = cv2.GaussianBlur(g * ic[..., None], (0, 0), 3.2) / np.maximum(a, 1e-3); w = cv2.GaussianBlur(ic, (0, 0), 1.0)[..., None]; return np.where(a > .01, g * w + yay * (1 - w), g).astype(np.float32)
    def yer(n):
        t = n / 30; pi = next((j for j, x in enumerate(P) if x[0] <= t < x[1]), len(P) - 1); a, b, s0, s1 = P[pi][:4]; w = (t - a) / (b - a); ts = s0 + w * (s1 - s0)
        i = int(np.clip(np.searchsorted(TT, ts) - 1, an(s0), an(s1) + 1)); j = min(i + 1, an(s1) + 1); return pi, w, ts, i, j, float(np.clip((ts - TT[i]) / max(1e-3, TT[j] - TT[i]), 0, 1))
    def hedef(n):     # etiketin köşeleri bu karede nerede olmalı (iki kaynak karenin arası)
        pi, w, ts, i, j, u = yer(n); s0, s1 = P[pi][2:4]; yum = lambda k: np.mean([K[x] for x in range(k - 1, k + 2) if x in K and K[x] is not None], 0) if K.get(k) is not None and p_ic(k, s0, s1) else None
        qi, qj = yum(i), yum(j); return qi * (1 - u) + qj * u if qi is not None and qj is not None else K[i] if K.get(i) is not None and u < .5 else None
    p_ic = lambda k, s0, s1: an(s0) - 1 <= k <= an(s1) + 1; KR = range(int(round(P[0][0] * 30)), int(round(P[-1][1] * 30)) + 1); HD = {n: hedef(n) for n in KR}; n = KR[0]
    while n <= KR[-1]:      # kamera saniyede 11 kare aldığı için hareket kesik kesik: köşe yolunu zamanda yumuşat
        m = n
        while m <= KR[-1] and HD[m] is not None and HD[n] is not None and yer(m)[0] == yer(n)[0]: m += 1
        if m - n > 6:
            for k, q in zip(range(n, m), gaussian_filter1d(np.stack([HD[k] for k in range(n, m)]), 3.0, axis=0, mode="nearest")): HD[k] = q
        n = max(m, n + 1)
    DC = {}
    if DIK:
        sm = lambda x: x * x * (3 - 2 * x); ust_ = np.clip((np.arange(H) + 2) / 26, 0, 1)[:, None]; alt = np.clip((H - np.arange(H)) / 190, 0, 1)[:, None] ** 1.5 * ust_
        for x in range(3):
            N = [n for n in KR if yer(n)[0] == x]; m = [None if HD[n] is None else HD[n].mean(0) for n in N]; var = [i for i, v in enumerate(m) if v is not None]
            yol = np.stack([np.interp(np.arange(len(N)), var, [m[i][k] for i in var]) for k in (0, 1)], 1) if var else np.tile([500., H], (len(N), 1))
            yol = gaussian_filter1d(yol, 11, axis=0, mode="nearest") if var else yol
            for n, o in zip(N, yol): w = yer(n)[1]; DC[n] = ((1.30 * (1 + .03 * w), *o, 880) if x == 0 else (1.22 * (1 + .035 * w), *o, 1500) if x == 1 else (1.25 + .25 * sm(w), *o, 1000 - 120 * sm(w)))
    def yap(n):
        pi, w, ts, i, j, u = yer(n); don, ust, kod = P[pi][4:]
        z = 1.0 + .035 * w; S = 1920 / W * z; us = ust[0] + (ust[1] - ust[0]) * (w * w * (3 - 2 * w)); ox, oy = W / 2, us + 324; C = np.array([[S, 0, 960 - S * ox], [0, S, 540 - S * oy], [0, 0, 1]])   # kaynak -> ekran
        if DIK: S, ox, oy, cy = DC[n]; C = np.array([[S, 0, 540 - S * ox], [0, S, cy - S * oy], [0, 0, 1]])
        D = np.array([[-1, 0, W], [0, -1, H], [0, 0, 1.0]]) if don == 180 else np.eye(3)
        top, agir = np.zeros((EH, EW, 3), np.float32), np.zeros((EH, EW, 1), np.float32)
        q = HD[n]; k = i if u < .5 else j; k = k if q is None or K.get(k) is not None else (i if K.get(i) is not None else j); L = [(k, 1.0, None if q is None else benzer(K[k], q))]
        for k, ag, X in L:
            if k not in M or ag < .02: continue
            F = C @ (np.vstack([X, [0, 0, 1]]) if X is not None else np.eye(3)) @ D; f = kenar(k) * (212 / PAR[pi]); f = f + .9 * (f - cv2.GaussianBlur(f, (0, 0), 1.3)); m = np.clip((cv2.GaussianBlur(M[k], (0, 0), 1.1) - .32) / .5, 0, 1)
            if DIK: m = m * (ust_[::-1] if don == 180 else alt)
            f = cv2.warpAffine(f, F[:2], (EW, EH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); m = cv2.warpAffine(m, F[:2], (EW, EH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT if DIK else cv2.BORDER_REPLICATE)[..., None]; top += f * m * ag; agir += m * ag
        f = top / 255 * np.array([.975, .99, 1.025], np.float32) * 1.08; x = np.clip(f, 0, 1)
        cv2.imwrite(CK + f"{n - KR[0] + 1:04d}.jpg", (x * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not DIK: cv2.imwrite(T + f"v2/maske/s6/{n - KR[0] + 1:04d}.jpg", (np.clip(agir[..., 0], 0, 1) * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        return dict(n=n, q=None if q is None else (q @ C[:2, :2].T + C[:2, 2]).round(1).tolist(), kod=kod, p=pi, ts=round(ts, 3))
    with ThreadPoolExecutor(5) as ex: V = list(ex.map(yap, KR))
    json.dump(V, open(T + ("dik/s6.json" if DIK else "v2/veri/s6.json"), "w")); print("köşesi olan", sum(1 for v in V if v["q"]), "/", len(V))
