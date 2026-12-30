#!/bin/zsh
# Sanal deponun dik (1080x1920) kareleri ve robotun saydam maskesi
cd "${0:A:h}/.."; T="${0:A:h}/../../var.nosync/tanitim"; mkdir -p $T/dik/w3b $T/dik/w3bm; T=${T:A}
DIK=1 blender -b --factory-startup -P blender/w3b.py -- BLENDER_EEVEE 32 100 90 171 1 $T/dik/w3b/ > $T/dik/w3b.log 2>&1
DIK=1 MASKE=1 blender -b --factory-startup -P blender/w3b.py -- BLENDER_EEVEE 8 100 90 171 1 $T/dik/w3bm/ > $T/dik/w3bm.log 2>&1
ls $T/dik/w3b $T/dik/w3bm | wc -l; grep -il "error\|Traceback" $T/dik/w3b.log $T/dik/w3bm.log
