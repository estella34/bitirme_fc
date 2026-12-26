#!/bin/bash
# bak.sh <saniyeler,virgülle> <çıktı jpg> [sütun] [en]  : kurgu sayfasından kareler alıp yan yana koyar
export NODE_PATH="$HOME/Desktop/şöbiyet/iskur_system/node_modules"; T=/Users/emreercin/Desktop/bitirme/var.nosync/tanitim; D=$T/kurgu_kare/$(basename $2 .jpg); rm -rf $D
node /Users/emreercin/Desktop/bitirme/tanitim_videosu/kurgu/kare_al.js dene $1 $D
"$HOME/Desktop/şöbiyet/sobiyetech/.venv-demo/bin/python" - $D $T/kare/$2 ${3:-3} ${4:-740} <<'P'
import cv2,glob,sys,numpy as np
D,c,s,w=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); S=[]
for p in sorted(glob.glob(D+'/*.jpg')):
    g=cv2.resize(cv2.imread(p),(w,w*9//16),interpolation=cv2.INTER_AREA); cv2.putText(g,p[-10:-4],(w-118,26),0,.7,(0,0,255),2); S.append(g)
while len(S)%s: S.append(np.zeros_like(S[0]))
cv2.imwrite(c,np.vstack([np.hstack(S[i:i+s]) for i in range(0,len(S),s)]),[cv2.IMWRITE_JPEG_QUALITY,90])
P
