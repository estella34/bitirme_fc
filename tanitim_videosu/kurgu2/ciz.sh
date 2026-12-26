#!/bin/zsh
# ciz.sh <parça adları…>: filmi parça parça tam boy çizer (var.nosync/tanitim/v2/film/<ad>.mp4). Parça = ilk ve son kare.
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules"; cd "${0:A:h}"; F=../../var.nosync/tanitim/v2/film
typeset -A P; P=(p01 "0 349" p02 "350 692" p03 "693 1051" p04 "1052 1280" p04b "1281 1448" p05 "1449 1919" p06 "1920 2069" p07 "2070 2411" p08 "2412 2625" p09 "2626 3213" p10 "3214 3585" p11 "3586 4086" p12 "4087 4529")
for a in $@; do node cek.js tam ${=P[$a]} $F/$a.mp4 > $F/$a.log 2>&1; tail -1 $F/$a.log; done
