while pgrep -f "calisma/kos12.sh" > /dev/null; do sleep 4; done
cd /Users/emreercin/Desktop/bitirme/tanitim_videosu
blender -b --factory-startup -P blender/w3.py -- BLENDER_EEVEE 32 100 0 165 1 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w3/ > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w3.log 2>&1
blender -b --factory-startup -P blender/w4.py -- BLENDER_EEVEE 24 100 0 85 1 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4n/ nokta > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4n.log 2>&1
blender -b --factory-startup -P blender/w4.py -- BLENDER_EEVEE 24 100 0 2000 1 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4k/ kati > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4k.log 2>&1
