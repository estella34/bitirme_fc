"""Robot maskesi, ikinci geçiş: robotun duvara düşürdüğü yumuşak gölge temiz duvara katılır (yerel ışık çarpanı),
kalan fark robottur. klip/s5bk/<no>.jpg (ışığı eşitlenmiş tuval) + veri/duvar5b.png -> klip/s5bk/<no>.png"""
import cv2,numpy as np,glob,sys,warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1); P=cv2.imread('veri/duvar5b.png').astype(np.float32); TH,TW=P.shape[:2]; PB=cv2.GaussianBlur(P,(0,0),.8); yer=np.load('veri/s5b_yer.npy'); N=len(yer)
x=np.arange(N); k=np.polyfit(x[:200],yer[:200],3); yy=np.where(x<205,np.polyval(k,np.minimum(x,205)),np.nan)
yer=np.array([np.mean(yer[max(0,i-6):i+7]) for i in range(N)])
OL=(8,1010)                                        # yalnız kadraja giren yükseklikler
import json; from scipy.spatial.transform import Rotation as Ro
_F=3165*2304/3840; _K=np.array([[_F,0,1152],[0,_F,648],[0,0,1.]]); _X=np.load('veri/pano5_R.npy'); _k=np.exp(-.5*(np.arange(-2,3)/.9)**2); _k/=_k.sum(); _X=np.c_[[np.convolve(np.pad(_X[:,j],2,'edge'),_k,'valid') for j in range(3)]].T
def kenar(i):                                      # telefon karesinin tuvaldeki sınırı (dışı + 6 piksel pay)
    M=np.array([[1,0,60],[0,1,60],[0,0,1.]])@_K@Ro.from_rotvec(_X[i]).as_matrix()@np.linalg.inv(_K); v=np.zeros((1296,2304),np.uint8); v[6:-6,6:-6]=255; return cv2.warpPerspective(v,M,(TW,TH),flags=cv2.INTER_NEAREST)==0
def isle(i,yaz=True):
    f=cv2.imread(f'klip/s5bk/{i:04d}.jpg').astype(np.float32); c=yer[i]; x0,x1=int(max(0,c-230)),int(min(TW,c+230)); g=cv2.GaussianBlur(f[:1100,x0:x1],(0,0),.8); p=PB[:1100,x0:x1]; bos=kenar(i)[:1100,x0:x1]
    sh=np.stack([PB[2+dy:1102+dy,x0+dx:x1+dx] if (x0+dx>=0 and x1+dx<=TW) else np.pad(p,0) for dy in (-2,-1,0,1,2) for dx in (-2,-1,0,1,2) if (2+dy)>=0 and PB[2+dy:1102+dy,x0+dx:x1+dx].shape==p.shape]) if False else [np.roll(p,(dy,dx),(0,1)) for dy in (-2,-1,0,1,2) for dx in (-2,-1,0,1,2)]
    G=np.ones_like(p); W=None
    for tur in range(3):                            # yerel ışık çarpanı: duvar olduğu sanılan piksellerden, geniş yumuşatmayla
        d=np.min([np.abs(g-s*G).max(2) for s in sh],0); w=(d<(26,14,10)[tur]).astype(np.float32); w[bos]=0; w=cv2.erode(w,np.ones((5,5)))
        if w.mean()<.05: break
        r=np.log(np.maximum(g,4)/np.maximum(p,4)); s_=(34,22,16)[tur]; W=cv2.GaussianBlur(w,(0,0),s_)+1e-4; G=np.exp(np.dstack([cv2.GaussianBlur(r[...,j]*w,(0,0),s_)/W for j in range(3)]))
    d=np.min([np.abs(g-s*G).max(2) for s in sh],0); d[bos]=0; yum=np.clip((d-7)/9,0,1); m=(d>9.5).astype(np.uint8)
    q=cv2.GaussianBlur(f[:1100,x0:x1],(0,0),1.2)/np.maximum(cv2.GaussianBlur(p,(0,0),1.2),4); o=q.mean(2); o1=cv2.blur(o,(5,5)); ss=np.sqrt(np.maximum(cv2.blur(o*o,(5,5))-o1*o1,0)); duz=((ss<.022)&((q.max(2)-q.min(2))<.075)&(o>.66)&(o<1.22)).astype(np.uint8)   # duvarın kendisi: düz, renksiz fark
    duz=cv2.dilate(cv2.morphologyEx(duz,cv2.MORPH_OPEN,np.ones((5,5),np.uint8)),np.ones((3,3),np.uint8)); m[duz>0]=0; e=m[150:262].copy(); ince=e&~cv2.morphologyEx(e,cv2.MORPH_OPEN,np.ones((5,1),np.uint8)); XX=np.abs(np.arange(x0,x1)-c)>44; e[(ince>0)&XX[None]]=0; m[150:262]=e
    X=np.arange(x0,x1)-c; Y=np.arange(1100); sol=np.where(Y<330,-108,np.where(Y<600,-92,-78)); sag=np.where(Y<560,112,86); B=(X[None]>sol[:,None])&(X[None]<sag[:,None])&~((Y[:,None]<250)&(X[None]>48))&(Y[:,None]>np.interp(i,[2,60,110,150,200],[106,88,72,64,58])); m[~B]=0
    ray=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((37,1),np.uint8)); ray=cv2.morphologyEx(ray,cv2.MORPH_OPEN,np.ones((90,1),np.uint8)); ray=cv2.morphologyEx(ray,cv2.MORPH_CLOSE,np.ones((1,7),np.uint8))
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,3),np.uint8))|ray; n,l,s,_=cv2.connectedComponentsWithStats(m,connectivity=8); K=np.zeros_like(m)
    for j in range(1,n):
        if s[j,4]>500 or (s[j,4]>60 and max(s[j,3],s[j,2])>26): K[l==j]=1
    q=cv2.GaussianBlur(f[:1100,x0:x1],(0,0),.8)/np.maximum(cv2.GaussianBlur(p,(0,0),.8),4); o=q.mean(2); o1=cv2.blur(o,(3,3)); ss=np.sqrt(np.maximum(cv2.blur(o*o,(3,3))-o1*o1,0)); dz=((ss<.030)&((q.max(2)-q.min(2))<.085)&(o>.66)&(o<1.25)).astype(np.uint8); dz=cv2.morphologyEx(dz,cv2.MORPH_OPEN,np.ones((9,4),np.uint8)); n,l,s,_=cv2.connectedComponentsWithStats(dz,connectivity=4)
    for j in range(1,n):                                                       # robotun içinde kalan duvar parçaları (kablo ile ray arası, halka içi)
        if s[j,4]>=70: K[cv2.dilate((l==j).astype(np.uint8),np.ones((3,3),np.uint8))>0]=0
    n,l,s,_=cv2.connectedComponentsWithStats(1-K,connectivity=4)              # içteki küçük delikler (parça üstü) kapanır, büyük boşluklar açık kalır
    for j in range(1,n):
        if s[j,4]<46: K[l==j]=1
    ic=cv2.erode(K,cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))); a=np.maximum(cv2.GaussianBlur(ic.astype(np.float32),(0,0),.8)*1.2,K*yum*(1-ic)*.75); a=np.clip(a,0,1); A=np.zeros((TH,TW),np.uint8); A[:1100,x0:x1]=(a*255).astype(np.uint8)
    if yaz: cv2.imwrite(f'klip/s5bk/{i:04d}.png',A,[cv2.IMWRITE_PNG_COMPRESSION,4])
    return A
if __name__=='__main__':
    L=[int(v) for v in sys.argv[1].split(',')] if len(sys.argv)>1 else list(range(N))
    with ThreadPoolExecutor(5) as ex: R=list(ex.map(isle,L))
    S=[]
    for i,A in list(zip(L,R))[::max(1,len(L)//6)][:6]:
        g=cv2.imread(f'klip/s5bk/{i:04d}.jpg').astype(np.float32); m=A[...,None]/255.; c=int(yer[i]); o=(g*m+np.array((90,40,20))*(1-m)).astype(np.uint8); q=np.zeros((960,400,3),np.uint8); a0,a1=max(0,c-200),min(TW,c+200); q[:, a0-(c-200):a0-(c-200)+a1-a0]=o[0:960,a0:a1]; S.append(q)
    cv2.imwrite('kare/mask5b.jpg',np.hstack(S)); print(len(L))
