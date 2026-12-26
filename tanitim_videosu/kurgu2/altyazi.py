"""Yeni filmin .srt dosyası: yazi.js'teki altyazı bölme kuralının aynısı (film içindeki altyazıyla aynı metin ve zaman)."""
import json, os, re
K = os.path.dirname(os.path.abspath(__file__)); Z = json.load(open(K + "/zaman.json")); D = json.load(open(K + "/../../var.nosync/tanitim/v2/ses/satir/satir.json")); P = []
for i, d in D.items():
    y = d["yazi"].split(); assert len(y) == len(d["kelime"]), i; g = []
    for j, w in enumerate(y):
        g.append((w, Z["satir"][i] + d["kelime"][j][1], Z["satir"][i] + d["kelime"][j][2])); uz = len(" ".join(q[0] for q in g))
        if re.search(r"[.?!]$", w) or (w.endswith(",") and uz > 34 and len(y) - j > 4): P.append(g); g = []
    if g: P.append(g)
t = lambda s: f"{int(s // 3600):02d}:{int(s // 60) % 60:02d}:{int(s) % 60:02d},{int(round(s % 1 * 1000)) % 1000:03d}"; L = []
for n, g in enumerate(P):
    b = g[0][1] - .1; e = min(g[-1][2] + .8, P[n + 1][0][1] - .15 if n + 1 < len(P) else 1e9); m = " ".join(q[0] for q in g)
    if len(m) > 46: k = min((abs(len(m[:q.start()]) - len(m) / 2), q.start()) for q in re.finditer(" ", m))[1]; m = m[:k] + "\n" + m[k + 1:]
    L.append(f"{n + 1}\n{t(b)} --> {t(e)}\n{m}\n")
open(K + "/../cikti/DepoGoz_Promo_EN_v2.srt", "w").write("\n".join(L)); print(len(L), "altyazı"); print("\n".join(L[:4]))
