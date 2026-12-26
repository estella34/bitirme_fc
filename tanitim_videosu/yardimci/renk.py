"""Telefon görüntüsü için renk düzeltme: duvarı nötrler, siyahları oturtur. renk.py <girdi klasörü> <çıktı klasörü> [genişlik]"""
import cv2,numpy as np,glob,os,sys
from concurrent.futures import ThreadPoolExecutor
def egri(x,siyah=.035,beyaz=.93,g=.96,s=.16):
    y=np.clip((x-siyah)/(beyaz-siyah),0,1)**g; return np.clip(y+s*(y-.5)*(1-(2*y-1)**2)*1.0,0,1)
WB=np.array([1.075,.985,1.0])         # B,G,R: sarı-yeşil duvarı nötre çeker
def duzelt(im,parlak=1.0):
    f=im.astype(np.float32)/255*WB*parlak; L=f@np.array([.114,.587,.299],np.float32); f=L[...,None]+(f-L[...,None])*1.06
    k=(1-np.clip(L*2.2,0,1))[...,None]; f=f+k*np.array([.012,.004,-.004],np.float32); return (egri(np.clip(f,0,1))*255+.5).astype(np.uint8)
if __name__=='__main__':
    gi,ci=sys.argv[1:3]; w=int(sys.argv[3]) if len(sys.argv)>3 else 0; os.makedirs(ci,exist_ok=True); cv2.setNumThreads(2)
    def is_(p):
        im=cv2.imread(p); im=cv2.resize(im,(w,round(im.shape[0]*w/im.shape[1])),interpolation=cv2.INTER_AREA) if w and w<im.shape[1] else im
        cv2.imwrite(ci+'/'+os.path.basename(p),duzelt(im),[cv2.IMWRITE_JPEG_QUALITY,94])
    with ThreadPoolExecutor(5) as ex: list(ex.map(is_,sorted(glob.glob(gi+'/*.jpg'))))
