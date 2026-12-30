"""Okuma sahnesi (dik): direk aşağıdayken robotun (ray, kamera kutusu, kablo) saydam kesimi. Temiz duvar, direk yukarıdayken çekilen karelerden kurulur.
Çıktı: dik/k3m.png (1000x1780, dik/k3 kareleriyle aynı kırpma)."""
import cv2, numpy as np, glob, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../var.nosync/tanitim/dik"))
oku = lambda d: np.stack([cv2.imread(p) for p in sorted(glob.glob(d + "/*.jpg"))]).astype(np.float32)
A, B, C, D = oku("m1"), oku("m2a"), oku("m2b"), oku("m3"); ref = lambda q: q[600:700, 1100:1500].mean((0, 1)); R0 = ref(np.median(D[4:], 0))
es = lambda S: np.stack([q * (R0 / ref(q)) for q in S]); A, B, C, D = map(es, (A, B, C, D)); hed = np.median(D[4:], 0)
T = np.concatenate([A[::5], B[::3], C[::3]]); P = np.median(T, 0)                      # hareket eden parçalar ortancada kaybolur
P[:500, 520:1000] = np.median(D[4:], 0)[:500, 520:1000]; ust = np.median(A, 0)
P[490:720, 660:860] = ust[490:720, 660:860]                                           # kutunun arkası: direk en yukarıdayken
for y in range(488, 730): l, r = ust[y, 696:702].mean(0), ust[y, 734:740].mean(0); w = np.linspace(0, 1, 32)[:, None]; P[y, 702:734] = l * (1 - w) + r * w      # o sıradaki kablo
# raylar ve makara her zaman orada: arkaları, üstteki temiz duvarın kesiti iki yandan ölçeklenerek doldurulur
G = cv2.GaussianBlur(P, (0, 0), 2); kes = hed[500:532, 540:672].mean(0)
P[486:532, 540:672] = hed[486:532, 540:672]
for y in range(530, 1150):
    if y < 706: l, r = G[y, 534:540].mean(0) / kes[:6].mean(0), G[y, 672:678].mean(0) / kes[-6:].mean(0); w = np.linspace(0, 1, 132)[:, None]; P[y, 540:672] = kes * (l * (1 - w) + r * w); continue
    for x0, x1 in ((578, 612), (624, 660)): l, r = G[y, x0 - 6:x0].mean(0), G[y, x1:x1 + 6].mean(0); w = np.linspace(0, 1, x1 - x0)[:, None]; P[y, x0:x1] = l * (1 - w) + r * w
f = cv2.GaussianBlur(hed, (0, 0), .8); p = cv2.GaussianBlur(P, (0, 0), .8); d = np.min([np.abs(f - np.roll(p, (dy, dx), (0, 1))).max(2) for dy in (-1, 0, 1) for dx in (-1, 0, 1)], 0)
m = (d > 9).astype(np.uint8); m[:, :540] = 0; m[:, 900:] = 0; m[:500] = 0
ray = np.zeros_like(m); ray[575:1150, 578:612] = m[575:1150, 578:612]; ray[575:1150, 624:660] = m[575:1150, 624:660]; ray = cv2.morphologyEx(cv2.morphologyEx(ray, cv2.MORPH_CLOSE, np.ones((61, 5), np.uint8)), cv2.MORPH_OPEN, np.ones((41, 1), np.uint8))
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) | ray; n, l, s, _ = cv2.connectedComponentsWithStats(m); k = np.zeros_like(m)
for i in range(1, n):
    if s[i, 4] > 300 or (s[i, 4] > 60 and s[i, 3] > 25): k[l == i] = 1
n, l, s, _ = cv2.connectedComponentsWithStats(1 - k, connectivity=4)
for i in range(1, n):
    if s[i, 4] < 60: k[l == i] = 1                                                    # içteki küçük delikler kapanır
cv2.line(k, (741, 822), (757, 846), 1, 8); k[688:712, 540:672] &= ray[688:712, 540:672]      # kablo koyu lambanın önünde kopmasın; tavan çıkıntısının çizgisi robota sayılmasın
kal = cv2.dilate(cv2.morphologyEx(k, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))), np.ones((3, 3), np.uint8)); k = np.where(kal > 0, cv2.erode(k, np.ones((3, 3), np.uint8)), k)      # kalın parçalarda duvardan kalan ışıklı kenarı at
a = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 1.0); a = np.clip((a - .30) / .55, 0, 1); a *= np.clip((1062 - np.arange(1150)) / 80, 0, 1)[:, None] ** 1.3; O = np.zeros((1780, 1000), np.float32); O[50:1200, 0:1000] = a[:, 290:1290]
cv2.imwrite("k3m.png", (O * 255).astype(np.uint8)); cv2.imwrite("dene/duvar.jpg", np.hstack([P[:, 430:1000], hed[:, 430:1000], np.repeat((a[:, 430:1000, None] * 255), 3, 2), hed[:, 430:1000] * a[:, 430:1000, None] * 2 + np.array([90, 40, 20]) * (1 - a[:, 430:1000, None])]).clip(0, 255).astype(np.uint8))
