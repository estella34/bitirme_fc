while pgrep -f "calisma/kos34.sh" > /dev/null; do sleep 4; done
cd /Users/emreercin/Desktop/bitirme/tanitim_videosu
blender -b --factory-startup -P blender/w10.py -- BLENDER_EEVEE 32 100 0 270 1 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w10/ > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w10.log 2>&1
blender -b --factory-startup -P blender/w9.py -- BLENDER_EEVEE 28 100 0 476 1 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w9/ > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w9.log 2>&1
