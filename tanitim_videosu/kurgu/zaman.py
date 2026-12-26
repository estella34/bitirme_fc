"""Seslerin gerçek süresinden zaman çizelgesi üretir: var.nosync/tanitim/veri/zaman.json ve s4.json."""
import json, os
K = os.path.dirname(os.path.abspath(__file__)); T = K + "/../../var.nosync/tanitim/"; M = {x["id"]: x for x in json.load(open(K + "/../ses/metin.json"))["sahneler"]}
# her satırın ilk sözcüğünün başladığı an (sn) ve sahne sınırları
ILK = dict(s1a=1.2, s1b=7.6, s2=17.45, s3a=24.2, s3b=28.2, s4a=37.9, s4b=43.72, s4c=50.7, s4e=56.45, s4d=62.65, s5a=72.37, s5b=80.4, s5c=84.7, s6=90.55, s7=99.05, s8a=106.1, s8b=112.8, s9a=118.6, s9b=125.5, s10a=134.6, s10b=140.4)
SAHNE = dict(s1=0, s2=17.0, s3=23.6, s4=35.4, s5=71.6, s6=89.5, s7=97.9, s8=105.4, s9=117.8, s10=133.6, son=149.0)
BAS = {}
def kelimeler(p):
    a = json.load(open(T + f"ses/{p}.json")); t = a["metin"]; W = []; i = 0; BAS[p] = round(ILK[p] - a["b"][0], 3)
    for w in t.split(" "): j = i + len(w); W.append([w, round(BAS[p] + a["b"][i] , 3), round(BAS[p] + a["e"][j - 1], 3)]); i = j + 1
    return W
s = {}
for p in M: W = kelimeler(p); s[p] = dict(b=W[0][1], e=W[-1][2], dosya_b=BAS[p], kelime=W, metin=M[p]["metin"], yazi=M[p].get("yazi", M[p]["metin"]))
# robot sahnesinin olayları: Blender kareleri bu anlara göre çizildi, değiştirilirse w4 yeniden çizilmeli
S4 = SAHNE["s4"]; ev = dict(B=2.6, C=8.07, D=15.02, E=20.3, F=26.77, G=33.91, son=34.91)
json.dump(ev, open(T + "veri/s4.json", "w")); json.dump(dict(fps=30, sahne=SAHNE, ses=s, s4=ev), open(T + "veri/zaman.json", "w"), ensure_ascii=False)
if __name__ == "__main__":
    print(ev)
    for p in s: print(p, s[p]["b"], "-", s[p]["e"], " ".join(f"{w[0]}@{w[1]:.1f}" for w in s[p]["kelime"]))
