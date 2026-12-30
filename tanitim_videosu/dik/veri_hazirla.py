"""Dik sürümün ihtiyaç duyduğu ara veriler (var.nosync/tanitim altında; git'e girmez).
Önce: blender/dokular.py (etiket ve plaka resimleri), kurgu/harita_hazirla.py (27 Kasım haritası -> veri/w8.npz),
20 simülasyon turunun izi (dik/test_iz.py -> veri/tur/*.json), blender/disa_glb.py (robot modeli)."""
import glob, json, os, cv2, numpy as np
T = os.path.dirname(os.path.abspath(__file__)) + "/../../var.nosync/tanitim/"; z = np.load(T + "veri/w8.npz"); f = lambda a, n=3: [round(float(v), n) for v in np.asarray(a).ravel()]
# --- etiketler tek dokuda ---
A = np.zeros((5 * 320, 8 * 256, 3), np.uint8)
for i in range(40): A[(i // 8) * 320:(i // 8) * 320 + 320, (i % 8) * 256:(i % 8) * 256 + 256] = cv2.resize(cv2.imread(T + f"veri/etiket_KL-{i + 1}.png"), (256, 320), interpolation=cv2.INTER_AREA)
cv2.imwrite(T + "v2/veri/etiketler.png", A)
# --- harita, robotun yolu, lazer menzilleri ---
json.dump(dict(hucre=f(z["hucre"]), poz=f(z["poz"], 4), aci=f(z["aci"], 4), iz=f(z["iz"]), son=int(z["son"]), koken=f(z["koken"]), yer=list(z["yer"].shape)), open(T + "v2/veri/w8.json", "w")); z["menzil"].astype(np.float32).tofile(T + "v2/veri/w8_menzil.bin"); y = z["yer"]
cv2.imwrite(T + "v2/veri/w8_yer.png", np.where(y < 50, np.clip(y * 50, 0, 250), 255).astype(np.uint8)[::-1])
# --- 20 turun izi ve değiştirilen 140 göz ---
def duzle(P):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; m = np.r_[True, np.diff(d) > 1e-6]; s = np.arange(0, d[-1], .12); Q = np.c_[np.interp(s, d[m], P[m, 0]), np.interp(s, d[m], P[m, 1])]; k = np.exp(-.5 * (np.arange(-9, 10) / 3.) ** 2); k /= k.sum(); R = np.pad(Q, ((9, 9), (0, 0)), "edge"); return np.c_[np.convolve(R[:, 0], k, "valid"), np.convolve(R[:, 1], k, "valid")]
TU, AN, c, bul, yan = [], [], 0, 0, 0
for i, p in enumerate(sorted(glob.glob(T + "veri/tur/*.json"))):
    d = json.load(open(p)); s = d["sonuc"]["scenario"]; c += d["carpisma"]; bul += s["detected"]; yan += s["false_alarms"]; Q = duzle(np.array(d["iz"])[:, 1:3]); t = np.gradient(Q, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9; Q = Q + np.c_[-t[:, 1], t[:, 0]] * ((i - 9.5) * .034); TU.append(f(Q)); AN.append(d["anomali"])
json.dump(dict(tur=TU, anomali=AN), open(T + "v2/veri/tur.json", "w")); print("tur", len(TU), "çarpışma", c, "değiştirilen göz", sum(map(len, AN)), "bulunan", bul, "yanlış alarm", yan)
# --- lazer taraması: robotun 26 Aralık kaydındaki gerçek ölçüm (379. tarama) ---
L = [r["lidar"] for r in map(json.loads, open(T + "../video/20261226-012327/veri.jsonl")) if r.get("lidar")]; q = np.array(L[379], float).reshape(-1, 2); ac, r = np.degrees(np.arctan2(q[:, 1], q[:, 0])), np.hypot(q[:, 0], q[:, 1]); s = (r > .5) & (r < 6.5); q, ac, r = q[s], ac[s], r[s]; o = np.argsort(ac); q, ac, r = q[o], ac[o], r[o]; fr = (ac + 135) / 270; RM = 3.2
json.dump(dict(q=f(q), a=f(fr, 4), R=RM, r=[round(min(RM, float(np.median(r[np.abs(fr - i / 540) < .006])) if (np.abs(fr - i / 540) < .006).any() else RM), 3) for i in range(541)]), open(T + "v2/veri/lazer.json", "w")); print("lazer noktası", len(q))
