#!/bin/bash
# Filmin tamamı: kareler 5 parçada alınır, birleştirilir, sesle paketlenir.  render.sh <ad> [ilk kare] [son kare]
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules"; K=/Users/emreercin/Desktop/bitirme/tanitim_videosu; T=/Users/emreercin/Desktop/bitirme/var.nosync/tanitim; D=$T/film/$1; A=${2:-0}; B=${3:-4469}; P=5; mkdir -p $D; rm -f $D/p*.mp4 $D/liste.txt; n=$(( (B - A + P) / P )); is=()
for i in $(seq 0 $((P - 1))); do a=$((A + i * n)); b=$((a + n - 1)); [ $b -gt $B ] && b=$B; node $K/kurgu/kare_al.js tam $a $b $D/p$i.mp4 > $D/p$i.log 2>&1 & is+=($!); echo "file 'p$i.mp4'" >> $D/liste.txt; done
for p in "${is[@]}"; do wait $p || echo "parça hatası $p"; done
ffmpeg -v error -y -f concat -safe 0 -i $D/liste.txt -c copy $D/goruntu.mp4 && ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets,duration -of csv=p=0 $D/goruntu.mp4; grep -h "HATA\|sayfa:" $D/p*.log | sort | uniq -c | head; echo tamam
