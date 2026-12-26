import cv2, sys, json, numpy as np
sys.path.insert(0,'calisma'); sys.path.insert(0,'../../tanitim_videosu/kurgu'); from cam_kareler import *
A='klip/s6d/'; S=[]
sys.argv=['x']; import importlib.util as iu
sp=iu.spec_from_file_location('a6','../../tanitim_videosu/kurgu/arka_s6.py'); a6=iu.module_from_spec(sp); sp.loader.exec_module(a6)
bos=np.load('calisma/s6_bos.npy')
for i in (705,707,709,711,713,714):
    g=cv2.imread(A+f'{i:05d}.jpg'); q=a6.koseler(g)
    if q is None: print(i,'yok'); continue
    s=q.sum(1); d=q[:,0]-q[:,1]; q=q[[int(np.argmin(s)),int(np.argmax(d)),int(np.argmax(s)),int(np.argmin(d))]]
    # u: .7..1.5 , v: 0..1.1  -> 640x880
    f=lambda u,v:(q[0]+u*(q[1]-q[0])+v*(q[3]-q[0]))
    src=np.float32([f(.7,0),f(1.5,0),f(.7,1.1)]); X=cv2.getAffineTransform(src,np.float32([[0,0],[640,0],[0,880]]))
    w=cv2.warpAffine(g,X,(640,880),flags=cv2.INTER_CUBIC); w=np.clip(w.astype(np.float32)*1.25,0,255).astype(np.uint8)
    for k in range(9): cv2.line(w,(k*80,0),(k*80,880),(0,120,255),1); cv2.putText(w,f'{.7+k*.1:.1f}',(k*80+2,14),0,.45,(0,0,255),1)
    for k in range(12): cv2.line(w,(0,k*80),(640,k*80),(0,120,255),1); cv2.putText(w,f'{k*.1:.1f}',(2,k*80+14),0,.45,(255,0,0),1)
    cv2.putText(w,str(i),(480,860),0,1.1,(0,0,255),2); S.append(w)
while len(S)%3: S.append(np.zeros_like(S[0]))
cv2.imwrite('kare/s6_yirtik.jpg',np.vstack([np.hstack(S[j:j+3]) for j in range(0,len(S),3)]))
