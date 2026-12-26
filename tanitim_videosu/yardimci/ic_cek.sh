#!/bin/bash
# kabin kaydından gereken parçalar
V="$1"; cd /Users/emreercin/Desktop/bitirme/var.nosync/tanitim
c() { mkdir -p klip/$1; ffmpeg -v error -y -hwaccel videotoolbox -ss $2 -t $3 -i "$V" -vf "fps=$4,$5,format=yuvj420p" -q:v 2 klip/$1/%04d.jpg; echo "$1 $(ls klip/$1 | wc -l)"; }
c kab5 161.5 7 30 "crop=3328:1872:232:0,scale=1920:1080:flags=lanczos" &
c kab7 330.5 8.5 30 "crop=3328:1872:232:0,scale=1920:1080:flags=lanczos" &
wait
c pip1 35.5 72 10 "crop=760:440:1380:1000" &
c pip2 148 23 15 "crop=760:440:1380:1000" &
wait
