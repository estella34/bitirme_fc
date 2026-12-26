"""Elde çekilmiş sürüş görüntüsünü sabitler: her kare duvara göre hizalanır, tek bir geniş görüntüye oturur."""
import cv2,numpy as np,glob,json
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(2); L=sorted(glob.glob('klip/s5b/*.jpg')); im0=cv2.imread(L[0]); H,W=im0.shape[:2]; print(W,H,len(L)); R=170
sf=cv2.SIFT_create(4000,contrastThreshold=.012)
def oz(i):
    g=cv2.imread(L[i],0); m=np.full((H,W),255,np.uint8); m[int(H*.62):]=0; m[:, int(W*.46):int(W*.60)]=0      # mobilya ve robot dışarıda
    g=cv2.createCLAHE(3,(12,8)).apply(g); return sf.detectAndCompute(g,m)
with ThreadPoolExecutor(4) as ex: K=list(ex.map(oz,range(len(L))))
def es(a,b):
    ka,da=K[a]; kb,db=K[b]; m=cv2.BFMatcher().knnMatch(da,db,k=2); g=[p for p,q in m if p.distance<.75*q.distance]
    A=np.float32([ka[p.queryIdx].pt for p in g]); B=np.float32([kb[p.trainIdx].pt for p in g]); h,s=cv2.findHomography(A,B,cv2.USAC_MAGSAC,2.0,maxIters=8000,confidence=.999)
    e=np.linalg.norm(cv2.perspectiveTransform(A[None],h)[0]-B,axis=1); s=s.ravel()>0; return h/h[2,2],int(s.sum()),float(np.median(e[s]))
with ThreadPoolExecutor(4) as ex: S=list(ex.map(lambda i: es(i,R),range(len(L))))
HH=np.array([s[0] for s in S]); print('en az eş',min(s[1] for s in S),'medyan hata',np.median([s[2] for s in S]).round(2),'en kötü',max(s[2] for s in S)); k=np.array([[0,0],[W,0],[W,H],[0,H]],np.float32)
for i in range(0,len(L),45): print(i,S[i][1],round(S[i][2],2),cv2.perspectiveTransform(k[None],HH[i])[0].round(0).tolist())
np.save('veri/pano5_H.npy',HH)
