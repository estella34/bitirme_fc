#!/bin/zsh
# Parçaları ve yamaları kare kare doğru yerine dizer, sesi ekler → cikti/DepoGoz_Promo_EN_v2.mp4 (H.264 High 1080p30, AAC 320k). paketle.sh [x264 ön ayarı]
cd "${0:A:h}"; F=../../var.nosync/tanitim/v2/film; C=../cikti/DepoGoz_Promo_EN_v2.mp4
python3 - $F > $F/dizi.txt <<'PY'
import glob, os, re, sys
F = sys.argv[1]; P = {m[1]: (int(m[2]), int(m[3])) for m in re.finditer(r'(p\w+) "(\d+) (\d+)"', open("ciz.sh").read())}; Y = sorted((tuple(map(int, os.path.basename(p)[:-4].split("-"))), p) for p in glob.glob(F + "/yama/*.mp4")); S = []; n = 0
parca = lambda k: next((a, b, f"{F}/{q}.mp4") for q, (a, b) in P.items() if a <= k <= b)
while n < 4530:
    y = next(((a, b, p) for (a, b), p in Y if a <= n <= b), None)
    if y: e = y[1]; S.append((y[2], n - y[0], e - y[0] + 1)); n = e + 1; continue
    a, b, p = parca(n); e = min([b] + [q[0] - 1 for q, _ in Y if q[0] > n]); S.append((p, n - a, e - a + 1)); n = e + 1
G = sorted({s[0] for s in S}); print(" ".join("-i " + g for g in G)); X = [f"[{G.index(p)}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[c{i}]" for i, (p, a, b) in enumerate(S)]
kul = {}
for p, *_ in S: kul[p] = kul.get(p, 0) + 1
on = []; say = {}
for g in G:
    k = kul[g]; on.append(f"[{G.index(g)}:v]split={k}" + "".join(f"[g{G.index(g)}_{j}]" for j in range(k)) if k > 1 else f"[{G.index(g)}:v]null[g{G.index(g)}_0]")
Z = []
for i, (p, a, b) in enumerate(S): j = say.get(p, 0); say[p] = j + 1; Z.append(f"[g{G.index(p)}_{j}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[c{i}]")
print(";".join(on + Z) + ";" + "".join(f"[c{i}]" for i in range(len(S))) + f"concat=n={len(S)}:v=1[bir];[bir]setpts=N/30/TB,noise=c0s=2:c0f=t,format=yuv420p[v]"); print(len(G)); print(sum(b - a for _, a, b in S), "kare", file=sys.stderr)
PY
G=(${=$(sed -n 1p $F/dizi.txt)}); sed -n 2p $F/dizi.txt > $F/suz.txt; N=$(sed -n 3p $F/dizi.txt)
ffmpeg -v error -y $G -i ../../var.nosync/tanitim/v2/ses/karisim.wav -filter_complex "$(<$F/suz.txt)" -map "[v]" -map "${N}:a" -c:v libx264 -profile:v high -level 4.1 -preset ${1:-slow} -crf 18 -maxrate 18M -bufsize 27M -g 60 -bf 2 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -r 30 -c:a aac -b:a 320k -ar 48000 -movflags +faststart -metadata title="DepoGöz: The eye of the warehouse" -metadata:s:a:0 language=eng -shortest $C
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,profile,width,height,r_frame_rate,nb_frames -of default=nw=1 $C | tr '\n' ' '; echo
