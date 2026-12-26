"""Kurgu sayfasının okuyacağı bütün sayıları tek dosyada toplar: var.nosync/tanitim/veri/veri.js (window.V = {...})."""
import json, os, re, numpy as np
K = os.path.dirname(os.path.abspath(__file__)); T = K + "/../../var.nosync/tanitim/"; oku = lambda a: json.load(open(T + "veri/" + a)); Z = oku("zaman.json"); V = dict(sahne=Z["sahne"], s4=Z["s4"])
# ---------- altyazı: sözcükler, rakamla yazım, satırlara bölme ----------
CEV = [("three hundred and seventy thousand", "370,000"), ("sixty-five percent", "65 percent"), ("two hundred and seventy", "270"), ("twenty tours out of twenty", "20 tours out of 20"), ("all hundred and forty", "all 140")]
sade = lambda w: re.sub(r"[^\w\-]", "", w.lower())
VURGU = {"s1a": ["promise"], "s1b": ["65", "percent", "wrong"], "s2": ["ladder", "one", "label"], "s3b": ["DepoGöz"], "s4a": ["270", "degrees"], "s4b": ["blind", "slows"], "s4c": ["depth", "camera"], "s4e": ["one", "computer"], "s4d": ["motor", "rope", "pulley", "three", "metres"], "s5a": ["reads"], "s5c": ["picture", "place", "time"], "s6": ["still", "reads"], "s7": ["stops"], "s8a": ["five", "centimetres"], "s8b": ["own"], "s9a": ["wrong", "box"], "s9b": ["20", "140"], "s10b": ["DepoGöz"]}
def cevir(W):
    i, O = 0, []
    while i < len(W):
        for a, b in CEV:
            A = a.split(); g = [sade(w[0]) for w in W[i:i + len(A)]]
            if g == [sade(x) for x in A]:
                B = b.split(); son = re.search(r"[.,!?]*$", W[i + len(A) - 1][0]).group(); t0, t1 = W[i][1], W[i + len(A) - 1][2]
                for j, x in enumerate(B): O.append([x + (son if j == len(B) - 1 else ""), t0 + (t1 - t0) * j / len(B), t0 + (t1 - t0) * (j + 1) / len(B)])
                i += len(A); break
        else: O.append(W[i]); i += 1
    return O
SINIR = 42
def bol(W):
    """Cümleyi en çok iki satırlık parçalara böler: önce noktalama, sonra uzunluk."""
    P, k = [], []
    uz = lambda L: len(" ".join(w[0] for w in L))
    for i, w in enumerate(W):
        k.append(w); kal = W[i + 1:]
        if not kal: break
        nokta = w[0][-1] in ".!?"; virgul = w[0][-1] in ",:"; sonraki = next((j for j, x in enumerate(kal) if x[0][-1] in ".!?,:"), len(kal) - 1); 
        if nokta or (virgul and uz(k) + 1 + uz(kal[:sonraki + 1]) > 58 and uz(k) > 14): P.append(k); k = []
    if k: P.append(k)
    # çok kısa parçayı komşusuna kat
    i = 0
    while i < len(P):
        if len(P) > 1 and uz(P[i]) < 16 and i + 1 < len(P) and uz(P[i]) + uz(P[i + 1]) + 1 <= 2 * SINIR and P[i + 1][0][1] - P[i][-1][2] < .55: P[i:i + 2] = [P[i] + P[i + 1]]
        else: i += 1
    O = []
    for p in P:
        while uz(p) > 2 * SINIR:
            j = max(range(3, len(p) - 2), key=lambda j: -abs(uz(p[:j]) - uz(p) / 2)); O.append(p[:j]); p = p[j:]
        O.append(p)
    R = []
    for p in O:
        if uz(p) <= SINIR: R.append([p]); continue
        KOT = {"a", "an", "the", "of", "to", "in", "on", "over", "for", "its", "and", "by", "it", "is"}
        j = min(range(1, len(p)), key=lambda j: abs(uz(p[:j]) - uz(p[j:])) + (14 if sade(p[j - 1][0]) in KOT else 0) - (9 if p[j - 1][0][-1] in ",:" else 0) + (60 if max(uz(p[:j]), uz(p[j:])) > SINIR else 0)); R.append([p[:j], p[j:]])
    return R
ALT = []
for k, s in Z["ses"].items():
    vu = {x.lower() for x in VURGU.get(k, [])}
    for p in bol(cevir(s["kelime"])): D = [[[w[0], round(w[1], 3), round(w[2], 3), int(sade(w[0]) in vu or re.sub(r"[^\w]", "", w[0].lower()) in vu)] for w in satir] for satir in p]; ALT.append(dict(id=k, s=D, b=D[0][0][1], e=D[-1][-1][2]))
for a, b in zip(ALT, ALT[1:] + [None]): a["ac"] = round(a["b"] - .10, 3); a["kap"] = round(min(a["e"] + .42, b["b"] - .14 if b else 1e9), 3)
V["alt"] = ALT; V["kelime"] = {k: s["kelime"] for k, s in Z["ses"].items()}
# ---------- w1: öndeki kolilerin ekran dörtgenleri ----------
def izd(M, f, P): X = np.c_[np.asarray(P, float), np.ones(len(P))] @ np.asarray(M).T; z = -X[:, 2]; return np.c_[960 + f * X[:, 0] / z, 540 - f * X[:, 1] / z], z
def dortgen(ad, ilk, son, uzak, sec=lambda k: True, enaz=34):
    d = oku(ad + ".json"); KL = [(i, k) for i, k in enumerate(d["koliler"]) if sec(k)]; ON = np.array([k["on"] for _, k in KL]); O = []
    for i in range(ilk, son + 1):
        q, z = izd(d["M"][i], d["f"], ON.reshape(-1, 3)); q, z = q.reshape(-1, 4, 2), z.reshape(-1, 4); L = []
        for (no, k), a, zz in zip(KL, q, z):
            if zz.min() < 1.1 or zz.max() > uzak: continue
            x0, y0 = a.min(0); x1, y1 = a.max(0); al = .5 * abs(np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1]))
            if x1 < 0 or x0 > 1920 or y1 < 0 or y0 > 1080 or al < enaz ** 2 or (x1 - x0) < 16: continue
            L.append([no, *a.round(1).ravel().tolist(), round(float(zz.mean()), 2)])
        L.sort(key=lambda r: -r[-1]); O.append(L)
    return O, {str(i): k["id"] for i, k in KL}
import collections
w1 = oku("w1.json"); print("w1 raflar", collections.Counter(k["raf"] for k in w1["koliler"]))
V["w1"], V["w1kod"] = dortgen("w1", 0, 510, 17)
w2 = oku("w2.json"); V["w2say"] = len(w2["koliler"]); et = np.array([k["etiket"] for k in w2["koliler"]]); on2 = np.array([k["on"] for k in w2["koliler"]]); V["w2"] = []
for i in range(221): q, z = izd(w2["M"][i], w2["f"], et); V["w2"].append([[int(j), *q[j].round(1).tolist(), round(float(w2["f"] / z[j]), 1), round(float(z[j]), 2)] for j in np.where((z > 1) & (z < 9) & (q[:, 0] > 0) & (q[:, 0] < 1920) & (q[:, 1] > 0) & (q[:, 1] < 1080))[0]])
# ---------- w3b: ters ifşada etiketin ekran köşeleri ----------
w3 = oku("w3b.json"); E, U = np.array(w3["etiket"]), np.array(w3["u"] + [0.]); U /= np.linalg.norm(U); Zz = np.array([0, 0, 1.]); V["w3b"] = [izd(M, w3["f"], [E - .05 * U - .0625 * Zz, E + .05 * U - .0625 * Zz, E + .05 * U + .0625 * Zz, E - .05 * U + .0625 * Zz])[0].round(1).tolist() for M in w3["M"]]
for a, b in (("k34", "k34"), ("k137", "k137")): k = json.load(open(T + f"calisma/{b}.json")); V[a] = dict(R=k["R"], t=k["t"], f=k["f"] / 2)
# ---------- diğerleri ----------
V["s4P"] = [[round(x, 5) for r in P for x in r] for P in oku("s4_kam.json")["P"]]; h = oku("s4_hareket.json"); V["s4X"] = [round(x, 4) for x in h["X"]]; V["s4E"] = [round(x, 4) for x in h["E"]]
s5 = oku("s5.json"); V["s5"] = s5; V["s6"] = {str(x["n"]): x for x in oku("s6.json")}; V["s7"] = oku("s7.json"); V["s5b"] = oku("s5b.json"); dz = oku("direk_z.json"); V["direk"] = dict(t=[round(x, 2) for x in dz["t"]], z=[round(x, 4) for x in dz["z"]])
V["kab7"] = json.load(open(T + "arka/kab7/durum.json"))
for a in ("w8", "w9", "w10"):
    if os.path.exists(T + f"veri/{a}.json"): V[a] = oku(a + ".json")
open(T + "veri/veri.js", "w").write("window.V=" + json.dumps(V, ensure_ascii=False, separators=(",", ":")) + ";"); print("veri.js", os.path.getsize(T + "veri/veri.js") // 1024, "KB")
if __name__ == "__main__":
    for a in ALT: print(f'{a["ac"]:7.2f} {a["kap"]:7.2f} {a["kap"]-a["ac"]:5.2f}  ' + "  /  ".join(" ".join(("*" if w[3] else "") + w[0] for w in s) for s in a["s"]))
