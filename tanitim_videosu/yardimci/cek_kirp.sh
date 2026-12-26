#!/bin/bash
# cek_kirp.sh <kaynak> <bas> <sure> <fps> <w:h:x:y> <klasor>
mkdir -p "$6"; ffmpeg -v error -y -hwaccel videotoolbox -ss "$2" -t "$3" -i "$1" -vf "fps=$4,crop=$5,format=yuvj420p" -q:v 2 "$6/%04d.jpg"
