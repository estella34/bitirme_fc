import cv2,numpy as np,glob
from scipy.spatial.transform import Rotation as Ro
W,H=2304,1296; F=3165*W/3840; Km=np.array([[F,0,W/2],[0,F,H/2],[0,0,1.]]); Ki=np.linalg.inv(Km); X=np.load('veri/pano5_R.npy'); L=sorted(glob.glob('klip/s5b/*.jpg'))
OX,OY,CW,CH=60,60,2880,1440; T=np.array([[1,0,OX],[0,1,OY],[0,0,1.]])
def Hi(i): return T@Km@Ro.from_rotvec(X[i]).as_matrix()@Ki
A=[]
for i in list(range(0,130,7))+list(range(140,360,24)):
    w=cv2.warpPerspective(cv2.imread(L[i]),Hi(i),(CW,CH),flags=cv2.INTER_LINEAR,borderValue=(1,0,1)); m=(w==np.array([1,0,1])).all(2); w=w.astype(np.float32); w[m]=np.nan; A.append(w[::2,::2])
A=np.array(A); P=np.nanmedian(A,0); P=np.nan_to_num(P); print(A.shape); cv2.imwrite('veri/pano5_kaba.jpg',P)
S=[]
for i in (0,30,60,90,150,240): S.append(cv2.resize(cv2.warpPerspective(cv2.imread(L[i]),Hi(i),(CW,CH)),(960,480)))
cv2.imwrite('kare/pano5.jpg',np.vstack([np.hstack(S[:2]),np.hstack(S[2:4]),np.hstack(S[4:])]))
