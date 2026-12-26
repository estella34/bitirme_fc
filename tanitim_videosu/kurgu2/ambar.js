// Işıktan ambar: 370.000 ışık = çalışmadaki 370.000 stok kaydı. 40 koridor x 2 yüz x 185 göz x 25 kat.
// Işık, kolinin üstündeki etikettir: okunmuş/bilinen kayıt yanar, yanlış kayıt kızarıp söner. Koliler ve raf karanlıktır.
// uM=0 iken aynı ışıklar bir galaksidir, uM=1 iken raf düzenine oturur. Yer, renk ve durum ekran kartında, numaradan hesaplanır.
import { THREE, PH, doku } from "./motor.js";
export const NA = 40, NB = 185, NL = 25, N = NA * 2 * NB * NL, AP = 5.0, BP = .92, LP = 1.08, Z0 = .30, XK = 1.95;
export const koridorX = a => (a - (NA - 1) / 2) * AP, gozY = b => (b - (NB - 1) / 2) * BP, katZ = l => Z0 + l * LP;   // katZ: kolinin tabanı
export const ORTAK = `
precision highp float; precision highp int;
uniform float uEsik,uKirG,uSon,uM,uT,uLit,uDalga,uDalgaY,uDalgaX,uYanlisK,uYan,uYanY,uYanX,uYanV,uDon,uSis,uAyna,uSal; uniform vec3 uCam; uniform vec2 uJit; uniform int uIdB,uTek; uniform float uTekG;
const int NA=${NA},NB=${NB},NL=${NL}; const float AP=${AP.toFixed(3)},BP=${BP.toFixed(3)},LP=${LP.toFixed(3)},Z0=${Z0.toFixed(3)},XK=${XK.toFixed(3)};
uint hu(uint x){ x^=x>>16; x*=0x7feb352du; x^=x>>15; x*=0x846ca68bu; x^=x>>16; return x; }
float ra(int id,uint k){ return float(hu(hu(uint(id)+1u)+k*2654435761u)&0xffffffu)/16777216.; }
float gs(int id,uint k){ return (ra(id,k)+ra(id,k+1u)+ra(id,k+2u)-1.5)*1.155; }
float y5(float u){ u=clamp(u,0.,1.); return u*u*u*(u*(6.*u-15.)+10.); }
void coz(int id,out int a,out int s,out int b,out int l){ l=id%NL; b=(id/NL)%NB; s=(id/(NL*NB))%2; a=id/(NL*NB*2); }
vec3 rafYeri(int a,int s,int b,int l){ return vec3((float(a)-float(NA-1)*.5)*AP+(s==0?-XK:XK),(float(b)-float(NB-1)*.5)*BP,Z0+float(l)*LP+.31); }
const int TEKID=187301;
// her gözde başka koli: kimi iki göz genişliğinde, kimi küçük, kimi boş. x genişlik, y yükseklik (0 = boş)
vec2 koli(int id,out float kay){ kay=0.; if(id==TEKID) return vec2(.70,.62); int b=(id/NL)%NB; int c=id-(b%2)*NL; if(b!=NB-1&&c!=TEKID&&ra(c,20u)<.24){ if(b%2==1) return vec2(0.); kay=BP*.5; return vec2(1.28+.38*ra(id,21u),.58+.34*ra(id,22u)); }
 float r=ra(id,23u); if(r<.13&&c!=TEKID) return vec2(0.); if(r<.34) return vec2(.40+.16*ra(id,21u),.34+.18*ra(id,22u)); return vec2(.62+.24*ra(id,21u),.46+.46*ra(id,22u)); }
// galaksi: aynı ışıkların bükülmüş hâli; parlak çekirdek, iki kol, ince disk
vec3 gokYeri(int id,vec3 p,out float rho){ float hx=float(NA)*AP*.5,hy=float(NB)*BP*.5; vec2 q=p.xy/vec2(hx,hy); rho=max(abs(q.x),abs(q.y)); rho=sqrt(clamp(rho*rho*.985+.015*ra(id,17u),0.,1.)); float th=atan(q.y,q.x)*1.+(ra(id,1u)-.5)*1.2; float r=(.62*pow(rho,1.75)+.60*pow(rho,7.))*108.; r*=1.+.07*gs(id,20u); float sar=2.15*log(r/5.+.55); float kol=ra(id,2u)<.74?.96:.12; kol*=smoothstep(.10,.42,rho); float ta=th-kol*.5*sin(2.*th)+gs(id,30u)*.17*(1.-rho*.35); ta=-(ta+sar)+uDon; float kal=mix(9.5,1.3,smoothstep(.0,.36,rho)); float zz=gs(id,40u)*kal*(ra(id,3u)<.05?3.:1.); return vec3(r*cos(ta),r*sin(ta),zz+10.); }
vec3 yer(int id,out float rho,out float e){ int a,s,b,l; coz(id,a,s,b,l); vec3 p=rafYeri(a,s,b,l); float ky; vec2 kb=koli(id,ky); p.y+=ky; p.z+=kb.y*.5-.31; if(uM>=1.){ rho=1.; e=1.; return p; } vec3 g=gokYeri(id,p,rho); float gec=.44*rho+.13*ra(id,4u); e=y5((uM*1.57-gec)/1.0); if(e<=0.) return g; if(e>=1.) return p;
 float r0=length(g.xy),r1=length(p.xy),t0=atan(g.y,g.x),t1=atan(p.y,p.x); float d=t0-t1; d=mod(d+3.14159265,6.2831853)-3.14159265; float tr=mix(d,0.,e); float r=mix(r0,r1,e); vec2 kut=vec2(cos(t1+tr),sin(t1+tr))*r; vec2 xy=mix(kut,mix(g.xy,p.xy,e),e*e); return vec3(xy,mix(g.z,p.z,y5(e*1.15-.15))); }
vec3 isi(float k){ return k<.5?mix(vec3(1.,.66,.40),vec3(1.,.94,.86),k*2.):mix(vec3(1.,.94,.86),vec3(.56,.74,1.),k*2.-1.); }
float gur(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); 
#define H2(q) fract(sin(dot(q,vec2(127.1,311.7)))*43758.5453)
 return mix(mix(H2(i),H2(i+vec2(1,0)),f.x),mix(H2(i+vec2(0,1)),H2(i+vec2(1,1)),f.x),f.y); }
// etiketin o andaki ışığı (1 = normal parlaklık)
vec3 durum(int id,vec3 p,float rho,float e){ float par=pow(ra(id,5u),9.)*7.+.38; float k=clamp(.16+rho*1.15+gs(id,50u)*.4,0.,1.); vec3 yil=isi(k)*par*mix(1.5,1.,smoothstep(.1,.5,rho)); if(ra(id,6u)<.010&&rho>.3) yil=vec3(1.,.38,.50)*3.4; vec3 ton=mix(vec3(1.,.90,.77),vec3(.78,.89,1.),ra(id,7u)); float pr=ra(id,15u); vec3 raf=ton*(.30+.95*pr*pr); raf*=mix(1.,.30+1.25*gur(p.yz*vec2(.16,.30)+vec2(uT*.5,p.x*3.7)),uSal); vec3 c=mix(yil*2.,raf,smoothstep(.35,.95,e));
 c*=uLit;
 if(uYan>0.){ float m=length(vec3(p.x-uYanX,p.y-uYanY,(p.z-1.69)*.8)); float d=uYan-((uYanV<0.?-uYanV*log(1.+m/1.1):m/uYanV)+ra(id,10u)*.55); vec3 tam=ton*(.30+.95*pr*pr)*mix(1.,.45+1.0*gur(p.yz*vec2(.16,.30)+vec2(uT*.35,p.x*3.7)),uSal); c=mix(c,tam*(1.+2.2*exp(-max(d,0.)*3.2)),smoothstep(0.,.4,d)); }
 if(uDalga>0.){ bool yan=ra(id,8u)<.65; float d=uDalga-(abs(p.y-uDalgaY)/46.+abs(p.x-uDalgaX)/60.+p.z*.012+ra(id,9u)*.42); if(yan&&d>0.) c=mix(c,mix(vec3(1.,.030,.018)*uKirG,vec3(1.,.03,.02)*uYanlisK,smoothstep(.55,1.7,d)),smoothstep(0.,.05,d)); }
 if(id==uTek) c=max(c,vec3(1.,.97,.92)*uTekG);
 if(uSon<1.) c*=uSon; return c; }
vec3 aynala(vec3 p){ if(uAyna>.5){ p.xy+=uJit*p.z*.55; p.z=-p.z; } return p; }
`;
const FEN = `uniform float uFg,uFa; uniform vec3 uFp,uFd; float isin(vec3 p,vec3 n){ vec3 l=uFp-p; float d=length(l); l/=d; float a=acos(clamp(dot(-l,uFd),-1.,1.)); float ic=smoothstep(uFa,uFa*.62,a)*.55+exp(-pow(a/(uFa*.36),2.))*1.6+smoothstep(uFa*1.02,uFa*.94,a)*smoothstep(uFa*.80,uFa*.94,a)*.25+exp(-a*4.)*.03; return max(dot(n,l),0.)*ic/(d*d); }`;
const kutuGeo = (x, y, z, n) => { const b = new THREE.BoxGeometry(x, y, z), g = new THREE.InstancedBufferGeometry(); g.setAttribute("position", b.attributes.position); g.setAttribute("normal", b.attributes.normal); g.setIndex(b.index); g.instanceCount = n; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5); return g; };
export class Ambar {
  constructor() {
    this.g = new THREE.Group(); const V = v => ({ value: v }); this.u = { uM: V(1), uT: V(0), uLit: V(1), uDalga: V(0), uDalgaY: V(0), uDalgaX: V(0), uYanlisK: V(.012), uYan: V(0), uYanY: V(0), uYanX: V(0), uYanV: V(20), uDon: V(0), uCam: V(new THREE.Vector3()), uSis: V(.012), uJit: V(new THREE.Vector2()), uIdB: V(0), uSal: V(1), uTek: V(-1), uTekG: V(0), uSon: V(1), uKirG: V(.62), uEsik: V(2.6),
      uVP: V(new THREE.Matrix4()), uPx: V(PH), uF: V(2), uOdak: V(60), uAcik: V(0), uYildiz: V(1), uAkis: V(1), uEt: V(null), uKutuGuc: V(1), uUzak: V(95), uEtG: V(5.5), uPus: V(new THREE.Vector3()), uOrt: V(new THREE.Vector3()), uGov: V(.040),
      uFp: V(new THREE.Vector3()), uFd: V(new THREE.Vector3(0, 1, 0)), uFg: V(0), uFa: V(.20), uAyK: V(.30) };
    const M = (vs, fs, ek = {}, u = {}) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { ...this.u, uAyna: { value: 0 }, ...u }, vertexShader: ORTAK + vs, fragmentShader: "precision highp float; precision highp int; out vec4 cik; " + fs, ...ek });
    // --- uzak ışık: akısı korunan nokta ---
    const nv = `uniform mat4 uVP; uniform float uPx,uF,uOdak,uAcik,uYildiz,uAkis,uAyK,uUzak,uEtG; out vec3 vC; out float vB; void main(){ int id=gl_VertexID+uIdB; float rho,e; vec3 p=yer(id,rho,e); vec3 c=durum(id,p,rho,e); int a_,s_,b_,l_; coz(id,a_,s_,b_,l_); if(e>.999) p.x+=(s_==0?.31:-.31); p=aynala(p); vec4 q=uVP*vec4(p,1.); gl_Position=q; float d=max(q.w,.1); float ky; if(koli(id,ky).x<=0.||q.w<.3||dot(c,vec3(1.))<.002||(uAyna>.5&&e<.999)){ gl_Position=vec4(3.,3.,3.,1.); gl_PointSize=1.; vC=vec3(0.); vB=0.; return; }
 float en=.62*uF*uPx*.5/d; float kutu=e>.999?smoothstep(uEsik,uEsik*2.,en)*step(d,uUzak):0.; vec3 g=normalize(uCam-p); float yon=mix(1.,.035+.965*max((s_==0?g.x:-g.x),0.),smoothstep(.8,1.,e)); float ak=mix(uYildiz*(.0013+.0009*ra(id,11u)),.112*uEtG*yon,smoothstep(.3,1.,e))*uF*uF*uPx*uPx*.25; ak/=d*d;
 float coc=uAcik>0.?uAcik*uF*uPx*.5*abs(d-uOdak)/(d*uOdak)*2.:0.; float s=max(1.7,sqrt(ak)*.12); s=clamp(sqrt(s*s+coc*coc),1.7,90.); vB=clamp(coc/6.,0.,1.); gl_PointSize=s; vC=c*ak*uAkis*(1.-kutu)*exp(-d*uSis*smoothstep(.3,1.,e))*(uAyna>.5?uAyK*smoothstep(26.,2.,-p.z):1.)/(s*s*.42); }`;
    const nf = `in vec3 vC; in float vB; void main(){ vec2 q=gl_PointCoord*2.-1.; float r=dot(q,q); if(r>1.) discard; float yum=exp(-r*3.2),disk=smoothstep(1.,.80,r)*(.72+.35*r)*.46; cik=vec4(vC*mix(yum,disk,vB),1.); }`;
    const ek = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation }; const ng = this.ng = new THREE.BufferGeometry(); ng.setDrawRange(0, N); ng.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);
    // --- yakın koli: karanlık kutu, ışıyan etiket ---
    const kv = `uniform mat4 uVP; uniform float uF,uPx,uUzak,uKutuGuc; out vec3 vC,vN,vP,vQ; flat out int vE; flat out float vS,vR,vT; flat out vec2 vB; out float vK,vD; void main(){ int id=gl_InstanceID+uIdB; float rho,e; vec3 p=yer(id,rho,e); float dd=length(p-uCam); float ky; vB=koli(id,ky); if(vB.x<=0.||e<.999||dd>uUzak){ gl_Position=vec4(3.,3.,3.,1.); return; } int a,s,b,l; coz(id,a,s,b,l); vS=s==0?1.:-1.; vR=ra(id,16u); vT=Z0+float(l)*LP;
 vC=durum(id,p,rho,e); vQ=position; vec3 q=position; q.y*=vB.x/.70; q.z*=vB.y/.62; q.y+=(ra(id,12u)-.5)*.05; q.x+=(ra(id,13u)-.5)*.07; vec3 w=p+q; vN=normal; vP=w; w=aynala(w); vec4 k=uVP*vec4(w,1.); gl_Position=k; vE=int(ra(id,14u)*40.); vD=k.w; float en=.62*uF*uPx*.5/max(k.w,.1); vK=smoothstep(uEsik,uEsik*2.,en)*uKutuGuc; if(vK<=0.) gl_Position=vec4(3.,3.,3.,1.); }`;
    const kf = FEN + `uniform sampler2D uEt; uniform float uSis,uAyna,uAyK,uEtG,uGov; uniform vec3 uCam,uPus,uOrt; in vec3 vC,vN,vP,vQ; flat in int vE; flat in float vS,vR,vT; flat in vec2 vB; in float vK,vD;
 void main(){ bool on=vN.x*vS>.5; vec3 g=normalize(uCam-vP); vec2 q=on?vec2(vQ.y*vS/.70,vQ.z/.62):(abs(vN.z)>.5?vec2(vQ.y/.70,vQ.x/.60):vec2(vQ.x/.60,vQ.z/.62)); vec2 k=abs(q)*2.; float kn=max(k.x,k.y); float kenar=smoothstep(1.,.955,kn);
 float bnt=on?q.x*vB.x:(abs(vN.z)>.5?q.x*vB.x:1.); vec3 alb=mix(vec3(1.35,.88,.52),vec3(1.05,.74,.48),fract(vR*7.3))*uGov*(.7+.6*vR)*mix(.70,1.,kenar)*(1.+.25*smoothstep(.036,.030,abs(bnt))); float ink=1.; vec3 is=vec3(0.); vec3 V=uOrt*(.30+.70*max(vN.x*vS,0.)+.55*max(vN.z,0.))*mix(1.,.38,smoothstep(.35,1.04,(vP.z-vT))); float fr=pow(1.-max(dot(g,vN),0.),4.); 
 if(on){ vec2 b=q*vB; vec2 h=vec2(.150,.1875)*min(1.,min(vB.x*2.6,vB.y*2.1)); vec2 e=b/(h*2.)+.5; vec2 dd=max(abs(b)-h,0.); float d=length(dd); if(all(greaterThan(e,vec2(0.)))&&all(lessThan(e,vec2(1.)))){ vec2 hc=vec2(float(vE%8),float(4-vE/8)); vec3 t=textureGrad(uEt,(hc+clamp(e,.012,.988))/vec2(8.,5.),dFdx(e)/vec2(8.,5.),dFdy(e)/vec2(8.,5.)).rgb; ink=smoothstep(.10,.92,t.g); is+=vC*uEtG*mix(.012,1.,ink)*(1.-.16*dot(e-.5,e-.5)*2.); alb=vec3(.78)*mix(.03,1.,ink); } else is+=vC*uEtG*alb*(.040/uGov)*(1.7*exp(-d/.05)+.35*exp(-d/.16)); }
 is+=alb*(V+isin(vP,vN)*uFg*vec3(1.,.965,.90))+uOrt*fr*.10;
 float s=exp(-vD*uSis); is=is*s+uPus*(1.-s)*(uAyna>.5?.5:1.); is*=uAyna>.5?uAyK*smoothstep(14.,.5,vP.z):1.; cik=vec4(is*vK,1.); }`;
    // --- raf iskeleti: siyah, ışığın önünde siluet ---
    const nb = Math.floor(NB / 3) + 1, iv = tip => `uniform mat4 uVP; uniform float uUzak; out vec3 vN,vP; out float vD; void main(){ int id=gl_InstanceID; vec3 p; vec3 q=position; ${tip === "dik" ? `int nb=${nb}; int b=id%nb; int s=(id/nb)%2; int on=(id/(nb*2))%2; int a=id/(nb*4); p=vec3((float(a)-float(NA-1)*.5)*AP+(s==0?-1.:1.)*(on==0?1.59:2.35),(float(b*3)-float(NB)*.5)*BP,0.); q=q*vec3(.09,.09,${(NL * LP + .2).toFixed(2)}); q.z+=${((NL * LP + .2) / 2).toFixed(3)};` : `int l=id%NL; int s=(id/NL)%2; int on=(id/(NL*2))%2; int a=id/(NL*4); p=vec3((float(a)-float(NA-1)*.5)*AP+(s==0?-1.:1.)*(on==0?1.58:2.36),0.,Z0+float(l)*LP-.06); q*=vec3(.05,${(NB * BP).toFixed(2)},.11);`} vec3 w=p+q; if(uM<.999||abs(p.x-uCam.x)>uUzak){ gl_Position=vec4(3.,3.,3.,1.); return; } vN=normal; vP=w; w=aynala(w); vec4 k=uVP*vec4(w,1.); vD=k.w; gl_Position=k; }`;
    const isf = renk => FEN + `uniform float uSis,uAyna,uAyK; uniform vec3 uCam,uPus,uOrt; in vec3 vN,vP; in float vD; void main(){ vec3 g=normalize(uCam-vP); float fr=pow(1.-abs(dot(g,vN)),4.); vec3 c=${renk}*(isin(vP,vN)*uFg+uOrt*(.35+.5*max(vN.z,0.)))+uOrt*fr*.12; float s=exp(-vD*uSis); c=c*s+uPus*(1.-s)*(uAyna>.5?.5:1.); c*=uAyna>.5?uAyK*smoothstep(14.,.5,vP.z):1.; cik=vec4(c,1.); }`;
    // --- zemin: etiketlerden düşen ışık (yansıma zaten altta çizili, bu üstüne eklenir) ---
    const zv = `uniform mat4 uVP; out vec3 vP; out float vD; void main(){ vP=vec3(position.xy*vec2(110.,95.),0.); vec4 k=uVP*vec4(vP,1.); vD=k.w; gl_Position=k; if(uM<.999) gl_Position=vec4(3.,3.,3.,1.); }`;
    const zf = FEN + `uniform float uSis,uDalga; uniform vec3 uPus,uOrt,uCam; in vec3 vP; in float vD; void main(){ float x=mod(vP.x+${(AP * NA / 2).toFixed(2)},${AP.toFixed(2)})-${(AP / 2).toFixed(2)}; float E=0.; for(int l=0;l<5;l++){ float z=${(Z0 + .31).toFixed(2)}+float(l)*${LP.toFixed(2)}; float a=x+1.64,b=1.64-x; E+=z*max(a,0.)/pow(a*a+z*z,2.)+z*max(b,0.)/pow(b*b+z*z,2.); } float ic=step(abs(x),1.6); float cz=smoothstep(.055,.040,abs(abs(x)-1.42)); vec3 c=uOrt*.16*(ic*E*.9+.05)+uOrt*vec3(.30,.20,.03)*cz*.55+vec3(.045)*isin(vP,vec3(0.,0.,1.))*uFg; float s=exp(-vD*uSis); cik=vec4(c*s,1.); }`;
    this.mal = []; for (const ayna of [0, 1]) { const U = { uAyna: { value: ayna } }, yuz = ayna ? THREE.BackSide : THREE.FrontSide;
      const n = new THREE.Points(ng, M(nv, nf, ek, U)), k = new THREE.Mesh(this.kg ||= kutuGeo(.60, .70, .62, N), M(kv, kf, { side: yuz }, U)), dk = new THREE.Mesh(this.dg ||= kutuGeo(1, 1, 1, NA * 4 * nb), M(iv("dik"), isf("vec3(.055,.080,.130)"), { side: yuz }, U)), kr = new THREE.Mesh(this.rg ||= kutuGeo(1, 1, 1, NA * 4 * NL), M(iv("kiris"), isf("vec3(.230,.072,.022)"), { side: yuz }, U)); for (const o of [n, k, dk, kr]) { o.frustumCulled = false; o.userData.ayna = ayna; this.g.add(o); } n.renderOrder = 10; if (!ayna) { this.noktalar = n; this.koliler = k; this.dikme = dk; this.kiris = kr; } }
    this.zemin = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), M(zv, zf, { ...ek })); this.zemin.frustumCulled = false; this.zemin.renderOrder = 5; this.g.add(this.zemin);
  }
  async kur() { this.u.uEt.value = await doku("/t/v2/veri/etiketler.png", true, { minFilter: THREE.LinearMipmapLinearFilter }); }
  // yalnız a0..a1 koridorlarını çiz (koridorun içindeyken gerisi görünmez)
  sinirla(a0 = 0, a1 = NA - 1) { const k = 2 * NB * NL, n = (a1 - a0 + 1) * k; this.u.uIdB.value = a0 * k; this.kg.instanceCount = n; this.ng.setDrawRange(0, n); }
  hazirla(kam, o, puruz = .035) { const u = this.u; u.uVP.value.copy(kam.duz); u.uCam.value.copy(kam.p0); u.uF.value = 1 / Math.tan(kam.fov * Math.PI / 360); u.uJit.value.set((o.a - .5) * puruz * 2, (o.b - .5) * puruz * 5); u.uAcik.value = kam.acik; u.uOdak.value = kam.odak; }
}
