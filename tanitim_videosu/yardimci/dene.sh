#!/bin/bash
# dene.sh <w dosyası> <kareler> <son kare> <çıktı jpg> [yüzde] [örnek] [sütun]  : tek tek deneme kareleri çizip yan yana koyar
cd /Users/emreercin/Desktop/bitirme/tanitim_videosu; T=/Users/emreercin/Desktop/bitirme/var.nosync/tanitim; D=$T/render/t/$1; mkdir -p $D; rm -f $D/*.jpg
KARELER=$2 blender -b --factory-startup -P blender/$1.py -- BLENDER_EEVEE ${6:-12} ${5:-50} 0 $3 1 $D/ 2>&1 | grep -v "Shadow buffer" | grep -i "error\|Trace\|  File\|Line \|okunan"
ffmpeg -v error -y -framerate 1 -pattern_type glob -i "$D/*.jpg" -vf "scale=800:-1,tile=${7:-3x4}:padding=4" -frames:v 1 $T/kare/$4; ls $D | wc -l
