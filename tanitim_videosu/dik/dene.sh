#!/bin/zsh
# dene.sh <modüller> <saniyeler> <ad> [sütun] [ölçek] [kat]: dik kareleri dener, tek tabloda gösterir
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules" DIK=1; cd "${0:A:h}/../kurgu2"; D=../../var.nosync/tanitim/dik/dene; mkdir -p $D; K=$(mktemp -d "${TMPDIR:-/tmp}/depogoz-$3.XXXX")
YALNIZ=$1 node cek.js dene $2 $K ${5:-.5} ${6:-.6} 2>&1 | grep -v 'M üçgen' | head -20
n=$(ls $K/*.jpg | wc -l); c=${4:-4}; ffmpeg -y -v error -pattern_type glob -i "$K/*.jpg" -vf "scale=$((1920/c)):-1,tile=${c}x$(( (n+c-1)/c ))" -frames:v 1 -q:v 3 $D/$3.jpg; rm -r $K
