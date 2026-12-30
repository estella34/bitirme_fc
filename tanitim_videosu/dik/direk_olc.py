"""Direğin yüksekliği (m), kaynak saniyesine göre: kamera kutusu dört klipte şablonla izlenir, ölçülü telefon kamerasıyla metreye çevrilir."""
import cv2, numpy as np, glob, json, os
B = os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.join(B, "../../var.nosync/tanitim")); k = json.load(open("v2/veri/k34.json")); R, t, F = np.array(k["R"]), np.array(k["t"]), k["f"] * 2
izd = lambda X: (lambda Y: F * Y[1] / Y[2] + 1080)(R @ np.array(X, float) + t)
S = cv2.imread("dik/m1/0006.jpg", 0)[212:312, 722:768]; T, Y, Q = [], [], []
for d, b, f in (("m1", 35.5, 6), ("m2a", 40, 2.5), ("m2b", 72, 2.5), ("m3", 101.5, 5)):
    for i, p in enumerate(sorted(glob.glob(f"dik/{d}/*.jpg"))): r = cv2.matchTemplate(cv2.imread(p, 0)[150:900, 712:780], S, cv2.TM_CCOEFF_NORMED); _, m, _, l = cv2.minMaxLoc(r); T.append(b + i / f); Y.append(l[1] + 150 + 50 + 50); Q.append(m)
T, Y, Q = map(np.array, (T, Y, Q)); s = np.argsort(T, kind="stable"); T, Y, Q = T[s], Y[s], Q[s]; zz = np.linspace(1.5, 3.6, 2101); yy = np.array([izd((-.08, -.216, z)) for z in zz]); z = np.interp(Y, yy[::-1], zz[::-1]); z = np.array([np.median(z[max(0, i - 2):i + 3]) for i in range(len(z))])
print("en düşük benzerlik", Q.min().round(2)); print([(round(float(a), 1), int(y), round(float(c), 2)) for a, y, c in zip(T, Y, z)][::12]); json.dump(dict(t=T.tolist(), z=z.tolist()), open("dik/direk_z.json", "w"))
