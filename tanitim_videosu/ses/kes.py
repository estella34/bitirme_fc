"""Seçilen okumayı satır satır keser. Kullanım: kes.py <okuma no> [satır=başka okuma no ...]
Çıktı: var.nosync/tanitim/ses/<satır>.wav (48 kHz, tek kanal) ve .json (karakter zamanları)."""
import json, os, subprocess, sys
C = os.path.dirname(os.path.abspath(__file__)) + "/../../var.nosync/tanitim/ses/"; ana = sys.argv[1]; ozel = dict(a.split("=") for a in sys.argv[2:])
O = {n: json.load(open(C + f"okuma/{n}.json")) for n in {ana, *ozel.values()}}; L = list(O[ana]["yer"])
for k, p in enumerate(L):
    n = ozel.get(p, ana); J = O[n]; b, e = J["yer"][p]; b0, e0 = J["b"][b], J["e"][e - 1]
    on = max(0, b0 - .10) if k == 0 else max(J["e"][J["yer"][L[k - 1]][1] - 1] + .02, b0 - .10); so = e0 + .45 if k == len(L) - 1 else min(J["b"][J["yer"][L[k + 1]][0]] - .03, e0 + .40)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", C + f"okuma/{n}.mp3", "-af", f"atrim={on}:{so},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={so-on-.07}:d=0.07,aresample=48000:resampler=soxr:precision=28", "-ac", "1", C + p + ".wav"], check=True)
    json.dump(dict(metin=J["metin"][b:e], okuma=n, b=[x - on for x in J["b"][b:e]], e=[x - on for x in J["e"][b:e]]), open(C + p + ".json", "w"), ensure_ascii=False)
