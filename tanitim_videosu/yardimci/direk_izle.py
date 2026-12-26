import cv2,numpy as np,json,subprocess
k=json.load(open('calisma/k34.json')); q=json.load(open('calisma/k137.json'))['q']; R=np.array(k['R']); t=np.array(k['t']); F=3165.
def izd(X): Y=R@np.array(X,float)+t; return F*Y[0]/Y[2]+1920,F*Y[1]/Y[2]+1080
W,H=1280,720; b,e,fps=30.,132.,5
p=subprocess.run(['ffmpeg','-v','error','-ss',str(b),'-to',str(e),'-i','proxy/dis_720p30.mp4','-vf',f'fps={fps}','-f','rawvideo','-pix_fmt','gray','-'],capture_output=True).stdout
A=np.frombuffer(p,np.uint8).reshape(-1,H,W); print(len(A))
i0=int((36-b)*fps); x0,x1=700,726; g=A[i0]; T=g[84:124,x0:x1].copy(); cv2.imwrite('kare/sablon.png',cv2.resize(g[60:200,630:760],None,fx=5,fy=5))
ys=[];sk=[]
for i,a in enumerate(A):
    S=cv2.matchTemplate(a[40:560,x0-8:x1+8],T,cv2.TM_CCOEFF_NORMED); _,m,_,l=cv2.minMaxLoc(S); ys.append(l[1]+40+20); sk.append(m)
ys=np.array(ys,float); sk=np.array(sk); T0=b+np.arange(len(ys))/fps
# piksel y → z (kamera kutusu: x≈-0.08,y≈-0.216)
zz=np.linspace(1.5,3.6,2101); yy=np.array([izd((-0.08,-0.216,z))[1]/3 for z in zz]); z=np.interp(ys,yy[::-1],zz[::-1])
for a in range(0,len(ys),10): print(f'{T0[a]:.0f}s y={ys[a]:.0f} z={z[a]:.2f} s={sk[a]:.2f}',end=' | ')
json.dump(dict(t=T0.tolist(),z=z.tolist(),skor=sk.tolist()),open('veri/direk_z.json','w'))
