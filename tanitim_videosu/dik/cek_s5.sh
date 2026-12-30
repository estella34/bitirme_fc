#!/bin/zsh
# Okuma sahnesi (dik): maske için geniş yatay kırpma (4K'da 1600x1150, sol üst 1400,50) + gösterilecek durağan parçalar (1000x1780, sol üst 1690,0)
F="${1:-$HOME/Downloads/IMG_1528.MOV}"; T="${0:A:h}/../../var.nosync/tanitim"; T=${T:A}; K="crop=1600:1150:1400:50"; Y="crop=1000:1780:1690:0"
c() { mkdir -p $T/dik/$1; ffmpeg -v error -y -ss $2 -i $F -t $3 -vf "$5,tmix=frames=$6,fps=$4,format=yuvj420p" -q:v 2 $T/dik/$1/%04d.jpg; echo "$1 $(ls $T/dik/$1 | wc -l)"; }
c m1 35.5 5 6 $K 4 & c m2a 40 32 2.5 $K 4 & wait
c m2b 72 31 2.5 $K 4 & c m3 101.5 6.8 5 $K 8 & wait
c k1 35.5 2.6 30 $Y 6 & c k3 101.5 7 30 $Y 6 & wait
