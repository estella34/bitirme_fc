#!/bin/zsh
# ciz.sh [parça adları…]: dik filmi parça parça tam boy çizer (var.nosync/tanitim/dik/film/<ad>.mp4). Ad verilmezse hepsi. KOL=2 → aynı anda iki parça.
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules" DIK=1; cd "${0:A:h}/../kurgu2"; export F=../../var.nosync/tanitim/dik/film; mkdir -p $F
typeset -A P; P=(p01 "0 349" p02 "350 692" p03 "693 929" p04 "930 1280" p05 "1281 1448" p06 "1449 1707" p07 "1708 2069" p08 "2070 2411" p09 "2412 2625" p10 "2626 2920" p11 "2921 3213" p12 "3214 3585" p13 "3586 4086" p14 "4087 4529")
for a in ${@:-${(ok)P}}; do echo "$a ${P[$a]}"; done | xargs -P ${KOL:-2} -L 1 sh -c 's=$(date +%s); node cek.js tam $1 $2 $F/$0.mp4 > $F/$0.log 2>&1; echo "$0 $(tail -1 $F/$0.log) $(( $(date +%s) - s )) sn"'
