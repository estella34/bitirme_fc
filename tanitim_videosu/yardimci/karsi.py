import cv2,numpy as np,sys
r=cv2.imread('render/dene137.png',cv2.IMREAD_UNCHANGED); g=cv2.resize(cv2.imread('kare/etiket/tam137.jpg'),(1920,1080),interpolation=cv2.INTER_AREA)
a=r[...,3:]/255.; ust=(r[...,:3]*a+g*(1-a)).astype(np.uint8); yari=(r[...,:3]*a*.5+g*(1-a*.5)).astype(np.uint8)
def k(im,x,y,w,h,s): return cv2.resize(im[y:y+h,x:x+w],None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC)
x,y,w,h=835,790,320,290
cv2.imwrite('kare/karsi_alt.jpg',np.hstack([k(i,x,y,w,h,2.6) for i in (g,ust,yari)]))
x,y,w,h=900,60,150,400
cv2.imwrite('kare/karsi_ust.jpg',np.hstack([k(i,x,y,w,h,2.4) for i in (g,ust,yari)]))
