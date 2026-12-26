import sys; sys.path.insert(0,'calisma')
from cekim import *
c='20261226-012327'
o=Akis(c,'on_kamera'); d=Akis(c,'derinlik'); h=Akis(c,'derinlik_ham','png16'); k=Akis(c,'cam1')
print(o.kare(0).shape,d.kare(0).shape,h.kare(0).shape,h.kare(0).dtype,k.kare(0).shape)
R=[]
for t in [100,110,120,126,128,130,132,133,134,135,136,137,138,139,140,142]:
    a=cv2.resize(o.an(t),(480,270)); b=cv2.resize(d.an(t),(480,270))
    r=h.an(t); r=(np.clip(r/4000,0,1)*255).astype(np.uint8); r=cv2.resize(cv2.applyColorMap(255-r,cv2.COLORMAP_INFERNO),(480,270))
    x=np.hstack([a,b,r]); cv2.putText(x,str(t),(8,24),0,.8,(0,255,255),2); R.append(x)
im=np.vstack([np.hstack(R[i:i+2]) for i in range(0,16,2)])
cv2.imwrite('kare/engel_ham.jpg',cv2.resize(im,None,fx=.72,fy=.72,interpolation=cv2.INTER_AREA))
