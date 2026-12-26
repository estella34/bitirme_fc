import sys; sys.path.insert(0,'calisma')
from cekim import *
def tablo(c,ad,t0,t1,n,sut,g,cik,uz='mjpeg'):
    a=Akis(c,ad,uz); R=[]
    for t in np.linspace(t0,t1,n):
        f=a.an(t); f=cv2.resize(f,(g,int(g*f.shape[0]/f.shape[1])),interpolation=cv2.INTER_AREA); cv2.putText(f,f'{t:.0f}',(6,20),0,.6,(0,255,255),2); R.append(f)
    while len(R)%sut: R.append(np.zeros_like(R[0]))
    cv2.imwrite(cik,np.vstack([np.hstack(R[i:i+sut]) for i in range(0,len(R),sut)]),[1,85])
tablo('20261226-012327','on_kamera',0,569,64,8,300,'kare/on_012327.jpg')
tablo('20261226-013340','on_kamera',0,125,24,8,300,'kare/on_013340.jpg')
tablo('20261226-013340','cam1',0,125,40,8,300,'kare/cam_013340.jpg')
