"""İlerleme çekiminde robotun maskesi. Kareler sabit tuvale oturtulur; temiz duvar, robotun uzakta olduğu karelerin
ortancasından çıkar; robot = temiz duvardan fark, raylar dikey kapatmayla doldurulur. Çıktı: klip/s5bk/<no>.jpg (tuval) ve .png (maske)"""
import cv2,numpy as np,glob,json,os,sys,warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ThreadPoolExecutor
from scipy.spatial.transform import Rotation as Ro
cv2.setNumThreads(1); L=sorted(glob.glob('klip/s5b/*.jpg')); W,H=2304,1296; F=3165*W/3840; Km=np.array([[F,0,W/2],[0,F,H/2],[0,0,1.]]); Ki=np.linalg.inv(Km); X=np.load('veri/pano5_R.npy')
k=np.exp(-.5*(np.arange(-2,3)/.9)**2); k/=k.sum(); X=np.c_[[np.convolve(np.pad(X[:,i],2,'edge'),k,'valid') for i in range(3)]].T; TW,TH=2424,1416
def tuval(i):
    M=np.array([[1,0,60],[0,1,60],[0,0,1.]])@Km@Ro.from_rotvec(X[i]).as_matrix()@Ki; g=cv2.imread(L[i]); return cv2.warpPerspective(g,M,(TW,TH),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0)),cv2.warpPerspective(np.full(g.shape[:2],255,np.uint8),M,(TW,TH),flags=cv2.INTER_NEAREST)
N=int(sys.argv[1]) if len(sys.argv)>1 else 280; idx=list(range(0,N))
with ThreadPoolExecutor(6) as ex: G=list(ex.map(tuval,idx))
K=np.stack([g[0][::4,::4] for g in G]).astype(np.float32); V=np.stack([g[1][::4,::4] for g in G])>0
# ışık dengesi: robotun hiç uğramadığı duvar bölgesine göre
ref=lambda q:q[90:180,120:260].reshape(-1,3).mean(0)
kaz=np.array([ref(q) for q in K]); kaz=np.median(kaz,0)/kaz; print('ışık kazancı',kaz.min().round(3),kaz.max().round(3))
K*=kaz[:,None,None,:]; kaba=np.nanmedian(np.where(V[...,None],K,np.nan),0); yer=[]
for q,v in zip(K,V):
    d=np.abs(q-kaba).max(2)*v; s=(d[70:200]>26).sum(0).astype(float); s=np.convolve(s,np.ones(18),'same'); yer.append(4*int(np.argmax(s)))
yer=np.array(yer,float); yer=np.array([np.median(yer[max(0,i-4):i+5]) for i in range(len(yer))]); print('robotun yeri',yer[::20])
P=np.zeros((TH,TW,3),np.float32); xs=np.arange(TW)
for a in range(0,TW,48):          # sütun şeritlerinde, robotun 170 pikselden uzak olduğu karelerin ortancası
    U=[i for i in idx if abs(yer[i]-(a+24))>190] or sorted(idx,key=lambda i:-abs(yer[i]-(a+24)))[:40]; U=[i for i in U if (G[i][1][200:900,a:a+48]>0).mean()>.98] or U; U=U[::max(1,len(U)//31)]; S=np.stack([G[i][0][:,a:a+48].astype(np.float32)*kaz[i] for i in U]); O=np.stack([G[i][1][:,a:a+48] for i in U])>0; S[~O]=np.nan
    P[:,a:a+48]=np.nanmedian(S,0)
P=np.nan_to_num(P); cv2.imwrite('veri/duvar5b.png',np.clip(P,0,255).astype(np.uint8)); PB=cv2.GaussianBlur(P,(0,0),.8); sh=[np.roll(PB,(dy,dx),(0,1)) for dy in (-2,0,2) for dx in (-2,0,2)]
np.save('veri/s5b_yer.npy',yer); np.save('veri/s5b_kaz.npy',kaz)
def isle(i):
    f=G[i][0].astype(np.float32)*kaz[i]; f1=cv2.GaussianBlur(f,(0,0),.8); D=np.min([np.abs(f1-s).max(2) for s in sh],0); D[G[i][1]==0]=0; m=(D>11).astype(np.uint8); x=yer[i]; m[:,:max(0,int(x-150))]=0; m[:,int(x+150):]=0
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((31,3),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,11),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)); n,l,s,_=cv2.connectedComponentsWithStats(m,connectivity=8); k=np.zeros_like(m)
    for j in range(1,n):
        if s[j,4]>220: k[l==j]=255
    a=cv2.GaussianBlur(k,(0,0),.9); cv2.imwrite(f'klip/s5bk/{i:04d}.jpg',np.clip(f,0,255).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,96]); cv2.imwrite(f'klip/s5bk/{i:04d}.png',a,[cv2.IMWRITE_PNG_COMPRESSION,4])
with ThreadPoolExecutor(5) as ex: list(ex.map(isle,idx))
S=[]
for i in (2,60,110,150,200,250):
    i=min(i,N-1); g=cv2.imread(f'klip/s5bk/{i:04d}.jpg').astype(np.float32); m=cv2.imread(f'klip/s5bk/{i:04d}.png',0)[...,None]/255.; x=int(yer[i]); o=(g*m+np.array((90,40,20))*(1-m)).astype(np.uint8); S.append(o[40:1000,max(0,x-200):max(0,x-200)+400])
cv2.imwrite('kare/mask5b.jpg',np.hstack(S)); print(len(idx))
