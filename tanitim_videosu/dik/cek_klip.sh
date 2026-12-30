#!/bin/zsh
# Telefon çekiminden (IMG_1528.MOV) dik sürümün istediği kareler. Robotun durduğu/yavaş olduğu yerlerde art arda kareler ortalanır: gürültü azalır.
F="${1:-$HOME/Downloads/IMG_1528.MOV}"; T="${0:A:h}/../../var.nosync/tanitim"; T=${T:A}; ff() { ffmpeg -v error -y "$@"; }
mkdir -p $T/dik/{ger,ters,yakin,dis_a,dis_e}
# isim sahnesi: 2:17'deki duran robot, 40 karenin ortalaması, dik pencere 1215x2160
ff -ss 136.7 -i $F -frames:v 1 -vf "crop=1215:2160:1338:0,tmix=frames=36,trim=start_frame=38" -q:v 1 $T/dik/ger/0001.jpg &
# direk: 0:36 -> 1:43 arası, saniyede 10 kare, her biri 6 karenin ortalaması
ff -ss 35.9 -i $F -t 67.6 -vf "crop=1215:2160:1362:0,tmix=frames=6,fps=10" -q:v 2 $T/dik/ters/%04d.jpg &
wait
# etiket okuma: yakın pencere (4K'da 1000x1780), saniyede 5 kare, 10 karenin ortalaması
ff -ss 35.9 -i $F -t 72 -vf "crop=1000:1780:1690:0,tmix=frames=10,fps=5" -q:v 2 $T/dik/yakin/%04d.jpg &
# durma: arkadaşı 246,5-259,5; Emre 331,5-339 (kokpit kareleriyle aynı saat)
ff -ss 246.5 -i $F -t 13 -vf "fps=30,scale=2880:1620:flags=lanczos" -q:v 2 $T/dik/dis_a/%04d.jpg &
ff -ss 331.5 -i $F -t 7.5 -vf "fps=30,scale=2880:1620:flags=lanczos" -q:v 2 $T/dik/dis_e/%04d.jpg &
wait; for d in ger ters yakin dis_a dis_e; do echo $d $(ls $T/dik/$d | wc -l); done
