"""Aynı hizalama, yalnız kamera dönmesiyle (elde pan): H = K R K^-1. Zemin de sabit kalır."""
import cv2,numpy as np,glob
from concurrent.futures import ThreadPoolExecutor
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro
cv2.setNumThreads(2); L=sorted(glob.glob('klip/s5b/*.jpg')); W,H=2304,1296; F=3165*W/3840; Km=np.array([[F,0,W/2],[0,F,H/2],[0,0,1.]]); Ki=np.linalg.inv(Km); H0=np.load('veri/pano5_H.npy'); R=170; idx=list(range(0,360,2))
sf=cv2.SIFT_create(2500,contrastThreshold=.014)
def oz(i):
    g=cv2.imread(L[i],0); m=np.full((H,W),255,np.uint8); m[int(H*.80):]=0; m[:, int(W*.45):int(W*.61)]=0; m[int(H*.62):,:int(W*.42)]=0
    return sf.detectAndCompute(cv2.createCLAHE(3,(12,8)).apply(g),m)
with ThreadPoolExecutor(5) as ex: K=dict(zip(idx,ex.map(oz,idx)))
def es(a):
    ka,da=K[a]; kb,db=K[R]; m=cv2.BFMatcher().knnMatch(da,db,k=2); g=[p for p,q in m if p.distance<.8*q.distance]; A=np.float32([ka[p.queryIdx].pt for p in g]); B=np.float32([kb[p.trainIdx].pt for p in g])
    e=np.linalg.norm(cv2.perspectiveTransform(A[None],H0[a])[0]-B,axis=1); s=e<9; A,B=A[s],B[s]; ra=np.c_[A,np.ones(len(A))]@Ki.T
    def f(x): q=(Ro.from_rotvec(x[:3]).apply(ra))@Km.T; return ((q[:,:2]/q[:,2:]-B)/1.5).ravel()
    s=least_squares(f,np.zeros(3),loss='cauchy',x_scale=.01); r=np.linalg.norm(f(s.x).reshape(-1,2)*1.5,axis=1); return s.x,len(A),float(np.median(r)),float(np.percentile(r,85))
with ThreadPoolExecutor(5) as ex: S=list(ex.map(es,idx))
X=np.array([s[0] for s in S]); print('eş',min(s[1] for s in S),'medyan',np.median([s[2] for s in S]).round(2),'en kötü medyan',round(max(s[2] for s in S),2),'p85',round(max(s[3] for s in S),2)); print(np.degrees(X[::15]).round(2).tolist())
A=np.array([np.interp(np.arange(360),idx,X[:,k]) for k in range(3)]).T; np.save('veri/pano5_R.npy',A)
