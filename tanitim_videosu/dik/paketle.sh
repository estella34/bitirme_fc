#!/bin/zsh
# paketle.sh [x264 ön ayarı]: çizilen parçaları (ve varsa film/yama/<ilk>-<son>.mp4 yamalarını) dizer, sesi yatay filmden aynen alır → cikti/DepoGoz_Reels_EN.mp4 (1080x1920, 30 kare/sn)
cd "${0:A:h}"; C=../cikti/DepoGoz_Reels_EN.mp4; python3 paketle.py ../../var.nosync/tanitim/dik/film ../cikti/DepoGoz_Promo_EN_v2.mp4 $C ${1:-slow} ${CRF:-18} || exit 1
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,profile,width,height,r_frame_rate,nb_frames -of default=nw=1 $C | tr '\n' ' '; echo
