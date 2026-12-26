#!/bin/bash
# son_denetim.sh <mp4> : süre, biçim, siyah/donuk kare, ses yüksekliği ve saniyede bir kare özet sayfaları (yarım saniye kaydırılmış)
T=/Users/emreercin/Desktop/bitirme/var.nosync/tanitim; F="$1"
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,profile,level,width,height,r_frame_rate,avg_frame_rate,pix_fmt,color_space,color_range,sample_rate,channels -of default=nw=1 "$F" | tr '\n' ' '; echo
ffmpeg -hide_banner -nostats -i "$F" -vf "blackdetect=d=0.05:pix_th=0.08,freezedetect=n=0.0008:d=0.4" -an -f null - 2>&1 | grep -E "black_start|freeze_" | head -20
ffmpeg -hide_banner -nostats -i "$F" -vn -af ebur128=peak=true -f null - 2>&1 | tail -14 | grep -E "I:|LRA:|Peak:" | tr '\n' ' '; echo
rm -f $T/kare/son_*.jpg; ffmpeg -v error -y -ss 0.5 -i "$F" -vf "fps=1,scale=600:338:flags=area,drawtext=text='%{eif\:n\:d}.5':x=8:y=6:fontsize=30:fontcolor=red,tile=4x7" -q:v 3 $T/kare/son_%d.jpg 2>&1 | head -3; ls $T/kare/son_*.jpg
