#!/bin/bash
# cek_kare.sh <kaynak> <bas> <sure> <fps> <genislik> <klasor>
mkdir -p "$6"; ffmpeg -v error -y -hwaccel videotoolbox -ss "$2" -t "$3" -i "$1" -vf "fps=$4,scale=$5:-2:flags=lanczos,format=yuvj420p" -q:v 2 "$6/%04d.jpg"
