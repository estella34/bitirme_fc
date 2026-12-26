#!/bin/bash
# Görüntü + ses → teslim dosyası: H.264 High 1080p30, bt709, AAC 320k, hafif gren (bantlaşmayı da önler).  paketle.sh <film klasörü adı> <çıktı mp4>
T=/Users/emreercin/Desktop/bitirme/var.nosync/tanitim
ffmpeg -v error -y -i $T/film/$1/goruntu.mp4 -i $T/ses/karisim.wav -map 0:v -map 1:a -vf "noise=c0s=2:c0f=t,format=yuv420p" -c:v libx264 -profile:v high -level 4.1 -preset slow -crf 19 -maxrate 16M -bufsize 24M -g 60 -bf 2 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -r 30 -c:a aac -b:a 320k -ar 48000 -movflags +faststart -metadata title="DepoGöz: The eye of the warehouse" -metadata language=eng -shortest "$2"
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,profile,width,height,r_frame_rate,pix_fmt,color_space,sample_rate,channels -of default=nw=1 "$2" | tr '\n' ' '; echo
