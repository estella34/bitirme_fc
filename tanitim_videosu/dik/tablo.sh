#!/bin/zsh
# tablo.sh <video> <ad> <sütun> <kare genişliği> <kırpma ya da -> <saniyeler (boşlukla)>: seçilen anları numaralı tabloya dizer
D="${0:A:h}/../../var.nosync/tanitim/dik/dene"; F=$1; A=$2; C=$3; G=$4; K=$5; shift 5; T=$(mktemp -d); i=0; kr=""; [ "$K" != "-" ] && kr="crop=$K,"
for s in $@; do i=$((i+1)); while [ $(jobs -r | wc -l) -ge 6 ]; do sleep .05; done; ffmpeg -v error -y -ss $s -i "$F" -frames:v 1 -vf "${kr}scale=$G:-2,drawtext=text=$s:x=8:y=8:fontsize=$((G/13)):fontcolor=yellow:box=1:boxcolor=black" -q:v 3 $T/$(printf %04d $i).jpg & done; wait
ffmpeg -y -v error -pattern_type glob -i "$T/*.jpg" -vf "tile=${C}x$(( (i+C-1)/C ))" -frames:v 1 -q:v 3 $D/$A.jpg; rm -r $T
