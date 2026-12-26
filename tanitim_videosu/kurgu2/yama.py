"""Altyazı geçişleri ve sonradan düzeltilen aralıklar için kare listesi çıkarır → üç eşit yük. yama.py [ek aralık …]"""
import json, re, sys, math
Z = json.load(open("zaman.json"))["satir"]; D = json.load(open("../../var.nosync/tanitim/v2/ses/satir/satir.json")); P = []
for i, d in D.items():
    y = d["yazi"].split(); g = []
    for j, w in enumerate(y):
        g.append((w, Z[i] + d["kelime"][j][1], Z[i] + d["kelime"][j][2])); uz = len(" ".join(q[0] for q in g))
        if re.search(r"[.?!]$", w) or (w.endswith(",") and uz > 34 and len(y) - j > 4): P.append(g); g = []
    if g: P.append(g)
A = [tuple(map(int, x.split("-"))) for x in sys.argv[1:]]
for p, s in zip(P, P[1:]):
    t1, t0 = p[-1][2], s[0][1]; eski = min(t1 + .75, t0 - .16); yeni = min(t1 + .75, max(t1 - .02, t0 - .31))
    if yeni < eski - 1e-6: A.append((math.floor(yeni * 30), math.ceil((eski + .2) * 30) + 1))
A.sort(); B = []
for a, b in A:
    if B and a <= B[-1][1] + 1: B[-1] = (B[-1][0], max(B[-1][1], b))
    else: B.append((a, b))
L = [[], [], []]; Y = [0, 0, 0]
for a, b in sorted(B, key=lambda q: q[0] - q[1]): k = Y.index(min(Y)); L[k].append((a, b)); Y[k] += b - a + 1
print("\n".join(",".join(f"{a}-{b}" for a, b in sorted(l)) for l in L)); print(len(B), "aralık", sum(Y), "kare", file=sys.stderr)
