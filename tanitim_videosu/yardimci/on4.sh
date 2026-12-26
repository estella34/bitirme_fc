cd /Users/emreercin/Desktop/bitirme/tanitim_videosu
blender -b --factory-startup -P blender/w4.py -- BLENDER_EEVEE 4 25 0 2000 2 /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4on/ kati > /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4on.log 2>&1
cd /Users/emreercin/Desktop/bitirme/var.nosync/tanitim/render/w4on; ffmpeg -v error -y -framerate 15 -pattern_type glob -i '*.jpg' -c:v libx264 -crf 24 -pix_fmt yuv420p ../w4on.mp4
