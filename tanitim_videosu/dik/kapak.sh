#!/bin/zsh
# kapak.sh: dik filmin küçük resmini çizer → cikti/DepoGoz_Reels_Cover.jpg (1080x1920)
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules" DIK=1; cd "${0:A:h}/../kurgu2"; K=$(mktemp -d "${TMPDIR:-/tmp}/depogoz-kapak.XXXX")
YALNIZ=kapak node cek.js dene 0 $K 1 1 | grep -v 'M üçgen'; ffmpeg -v error -y -i $K/*.jpg -pix_fmt yuvj420p -q:v 1 ../cikti/DepoGoz_Reels_Cover.jpg && rm -r $K; ls -la ../cikti/DepoGoz_Reels_Cover.jpg
