import numpy as np,cv2,json,sys
from scipy.optimize import least_squares
W,H=3840,2160
F0=float(sys.argv[1]) if len(sys.argv)>1 else 3.2
P=dict(zb=0.25,zt=0.53,px=0.33,pz=0.13,mx=-0.05,ry=0.0,rz=0.60,L=1.4,d1=0.08,d2=-0.08,yl=0.17,yr=-0.17,hy=0.255,rj=0.055,pw=0.20,ph=0.037,wb=0.175)
S=dict(zb=.03,zt=.03,px=.08,pz=.04,mx=.1,ry=.04,rz=.05,L=.3,d1=.05,d2=.05,yl=.04,yr=.04,hy=.02,rj=.02,pw=.01,ph=.008,wb=.008)
names=list(P)
sc=lambda q,x,y,z:(q['mx']-x/1000,q['ry']-y/1000,q['rz']+z/1000)   # SCAD (mm) → robot
obs=[
 ('tek_on',(1987,2101),lambda q:(q['wb'],q['hy'],0.09),2),
 ('tek_ark',(2183,2050),lambda q:(-q['wb'],q['hy'],0.09),2),
 ('jant_a_u',(2191,2003),lambda q:(-q['wb'],q['hy'],0.09+q['rj']),.7),
 ('jant_a_a',(2191,2104),lambda q:(-q['wb'],q['hy'],0.09-q['rj']),.7),
 ('jant_o_u',(1994,2050),lambda q:(q['wb'],q['hy'],0.09+q['rj']),.7),
 ('jant_o_a',(1986,2158),lambda q:(q['wb'],q['hy'],0.09-q['rj']),.7),
 ('pl_TL',(1714,1975),lambda q:(q['px'],-q['pw'],q['pz']+q['ph']),1.5),
 ('pl_TR',(1878,2051),lambda q:(q['px'],q['pw'],q['pz']+q['ph']),1.5),
 ('pl_BL',(1715,2034),lambda q:(q['px'],-q['pw'],q['pz']-q['ph']),1),
 ('pl_BR',(1875,2109),lambda q:(q['px'],q['pw'],q['pz']-q['ph']),1),
 ('dik_OL_a',(2013,1970),lambda q:(q['d1'],q['yl'],q['zb']),1),
 ('dik_OL_u',(2014,1768),lambda q:(q['d1'],q['yl'],q['zt']),1),
 ('dik_OR_a',(1890,1918),lambda q:(q['d1'],q['yr'],q['zb']),1),
 ('dik_AL_a',(2092,1948),lambda q:(q['d2'],q['yl'],q['zb']),1),
 ('dik_AL_u',(2091,1758),lambda q:(q['d2'],q['yl'],q['zt']),1),
 ('tb_o_dis',(1997,1714.6),lambda q:sc(q,-100,-125,0),1.5),
 ('tb_o_ic',(1942,1700.8),lambda q:sc(q,-100,-17.5,0),1),
 ('tb_a_dis',(2106,1692),lambda q:sc(q,100,-125,0),1.5),
 ('ray_o_u',(1927,800),lambda q:sc(q,-82.5,0,q['L']*1000),1.5),
 ('ray_a_u',(2020,802),lambda q:sc(q,82.5,0,q['L']*1000),1.5),
]
def proj(X,f,rv,tv):
    R,_=cv2.Rodrigues(np.array(rv)); Y=(R@np.array(X,float).T).T+tv
    return np.stack([f*Y[:,0]/Y[:,2]+W/2,f*Y[:,1]/Y[:,2]+H/2],1)
def res(v,ay=False):
    f=v[0]*1000; q=dict(zip(names,v[7:]))
    p=proj([o[2](q) for o in obs],f,v[1:4],v[4:7]); r=(p-np.array([o[1] for o in obs]))
    if ay: return p,r,q
    w=np.array([o[3] for o in obs])[:,None]
    return np.concatenate([(r*w/2).ravel(),[(q[k]-P[k])/S[k] for k in names],[(v[0]-F0)/.05]])
if __name__=='__main__':
    best=None
    k=json.load(open('calisma/kalib137.json'))
    for v0 in [np.r_[k['f']/1000,k['rv'],k['tv'],[P[n] for n in names]]]:
        s=least_squares(res,v0,loss='soft_l1',f_scale=3,max_nfev=2000); best=s
    v=best.x; p,r,q=res(v,True); print('maliyet',best.cost.round(2),'f',round(v[0]*1000),{k:round(float(a),3) for k,a in q.items()})
    for o,a,b in zip(obs,p,r): print(f'{o[0]:9s} {b.round(1)}')
    R=cv2.Rodrigues(v[1:4])[0]; C=-R.T@v[4:7]; print('kamera',C.round(3))
    fw=R[2]; print('eğim',np.degrees(np.arcsin(fw[2])).round(2))
    json.dump(dict(f=v[0]*1000,rv=list(v[1:4]),tv=list(v[4:7]),q={k:float(a) for k,a in q.items()},C=list(C)),open('calisma/kalib137.json','w'))
    for px,xs in (((1922,247),-50),((1985,252),50)):
        zs=np.linspace(1500,4500,3001); X=[sc(q,xs,0,z) for z in zs]; pp=proj(X,v[0]*1000,v[1:4],v[4:7]); i=np.argmin(abs(pp[:,1]-px[1])); print('20lik tepe z (yerden)',round(X[i][2],3),pp[i].round(0),px)
