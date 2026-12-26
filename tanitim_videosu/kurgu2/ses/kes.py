"""Okumayı satırlara böler. Kesim yeri zaman etiketinden değil, ölçülen sessizlikten gelir: hiçbir satırın başı/sonu yarım kalmaz.
Kullanım: kes.py <no>  ->  v2/ses/satir/<id>.wav + satir.json (süre, kelime zamanları)"""
import json, os, re, sys, wave, numpy as np
from sessiz import sinirlar, zarf, SR, C
no = sys.argv[1]; x, J, ids, R = sinirlar(no); CK = C + "../satir/"; os.makedirs(CK, exist_ok=True); W = [w for w in json.load(open(C + no + ".stt.json"))["words"] if w["type"] == "word"]; M = {l[0]: l for l in json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/metin.json"))["satirlar"]}; D = {}
z = zarf(x, .006); tepe = np.abs(x).max()
for k, i in enumerate(ids):
    b0, b1 = R[k]; s0, s1 = R[k + 1]; on = min(.12, (b1 - b0) * .5); kuy = min(.32, (s1 - s0) * .62); a = b1 - on; e = s0 + kuy; y = x[int(a * SR):int(e * SR)].copy()
    n1, n2 = int(.05 * SR), int(min(.16, kuy * .7) * SR); y[:n1] *= np.linspace(0, 1, n1) ** 2; y[-n2:] *= np.cos(np.linspace(0, np.pi / 2, n2)) ** 2
    ws = [w for w in W if w["start"] > b1 - .15 and w["end"] < s1 + .10 and w["start"] < s0]; k2 = [[w["text"], round(max(on, w["start"] - a), 3), round(w["end"] - a, 3)] for w in ws]
    with wave.open(CK + i + ".wav", "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((np.clip(y / tepe * .8, -1, 1) * 32767).astype("<i2").tobytes())
    uc = lambda q: 20 * np.log10(np.abs(q).max() / tepe + 1e-9); D[i] = dict(sure=round(len(y) / SR, 3), on=round(on, 3), son=round(s0 - a, 3), kelime=k2, metin=M[i][1], yazi=M[i][-1]); print(f"{i:>4} {len(y)/SR:5.2f} sn · ilk 10 ms {uc(y[:480]):6.1f} dB · son 30 ms {uc(y[-1440:]):6.1f} dB · {len(k2)} kelime / {len(M[i][1].split())}")
json.dump(D, open(CK + "satir.json", "w"), ensure_ascii=False)
