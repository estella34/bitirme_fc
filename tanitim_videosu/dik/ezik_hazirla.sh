#!/bin/zsh
# Buruşuk etiket: ham kamera kaydından kareler + el/etiket maskesi (Vision), sonra kurgu2/ezik.py ve ezik_akis.py
B="${0:A:h}/.."; B=${B:A}; T="$B/../var.nosync/tanitim"; T=${T:A}; PY="$HOME/Desktop/şöbiyet/sobiyetech/.venv-demo/bin/python"; mkdir -p $T/calisma $T/klip/s6d; cp $B/yardimci/cam_kareler.py $T/calisma/
[ -x $T/calisma/on_plan ] || swiftc -O $B/yardimci/on_plan.swift -o $T/calisma/on_plan 2>/dev/null
cd $T/calisma; "$PY" - <<'P'
import cv2; from cam_kareler import *
for a, b in ((29.88, 30.76), (95.95, 99.2), (101.3, 104.02)):
    for i in range(an(a) - 1, an(b) + 2): cv2.imwrite(f"../klip/s6d/{i:05d}.jpg", kare(i)[::-1, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 97])
P
$T/calisma/on_plan $T/klip/s6d $T/klip/s6dm > $T/dik/on_plan.log; ls $T/klip/s6d $T/klip/s6dm | wc -l
cd $B/kurgu2; "$PY" ezik.py; "$PY" ezik_akis.py; ls $T/v2/arka/s6 | wc -l
