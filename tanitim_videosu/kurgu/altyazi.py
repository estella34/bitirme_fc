"""Altyazı dosyası (SRT): ekrandaki cümlelerle aynı bölünme; en çok 2 satır, 42 karakter, ardışıklar arasında en az 2 kare boşluk."""
import json, sys
s = open("/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/veri/veri.js").read(); V = json.loads(s[s.index("{"):s.rindex("}") + 1]); A = V["alt"]; cik = sys.argv[1]; bic = lambda t: "%02d:%02d:%02d,%03d" % (t // 3600, t % 3600 // 60, t % 60, round(t % 1 * 1000) % 1000); O = []; uyari = 0
for i, a in enumerate(A):
    b, e = a["ac"], a["kap"]
    if i + 1 < len(A): e = min(e, A[i + 1]["ac"] - 2 / 30)
    L = [" ".join(k[0] for k in st) for st in a["s"]]; n = sum(map(len, L)); h = n / (e - b)
    if len(L) > 2 or max(map(len, L)) > 42 or h > 20 or e - b < .9: uyari += 1; print("bak:", round(b, 2), round(e - b, 2), "sn", round(h, 1), "kr/sn", L)
    O.append(f"{i + 1}\n{bic(b)} --> {bic(e)}\n" + "\n".join(L) + "\n")
open(cik, "w").write("\n".join(O)); print(len(O), "altyazı,", uyari, "uyarı")
