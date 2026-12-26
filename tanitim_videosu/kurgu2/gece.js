// Gerçek koridor, gece: sabit telefon çekimi (335. sn kalibrasyonu). Koridorun boş karesi yeniden aydınlatılır; robot ve kişi kendi karesinden,
// maskeyle üstüne gelir. Zemin ve duvarların yeri bilindiği için ışık gerçekten koridorun üstüne düşer.
import { THREE, R, gecis, hedef, Dizi, doku, PW, PH, Kamera, kis } from "./motor.js"; import { Robot } from "./robot.js"; import { Raf } from "./raf.js";
export const KON = await (await fetch("/t/v2/veri/konum.json")).json(), KAL = await (await fetch("/t/v2/veri/k335.json")).json();
const V = v => ({ value: v }), Rm = KAL.R, C = [0, 1, 2].map(i => -(Rm[0][i] * KAL.t[0] + Rm[1][i] * KAL.t[1] + Rm[2][i] * KAL.t[2]));
const ORTAK = `uniform vec3 uC; uniform mat3 uRt; uniform vec4 uKr; uniform vec2 uKay; const float F=${KAL.f.toFixed(3)};
vec2 pik(vec2 v){ return (v-.5)*uKr.z+uKr.xy+uKay; }                  // v (0..1, y yukarı) -> kaynak karede (0..1)
vec3 isinY(vec2 p){ return normalize(uRt*vec3((p.x*1920.-960.)/F,((1.-p.y)*1080.-540.)/F,1.)); }
vec3 lin(vec3 c){ return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c)); }
// koridorun yüzeyleri: zemin, sol duvar, kapı girintisi, sağ duvar, direk
float yuzey(vec3 d,out vec3 N){ float s=d.z<-1e-4?-uC.z/d.z:1e4; N=vec3(0.,0.,1.); vec3 n[3]; n[0]=vec3(-.0355,.9994,0.); n[1]=vec3(-.017,.9998,0.); n[2]=vec3(-.068,.9977,0.); float c[3]; c[0]=dot(n[0],vec3(-.46,-4.24,0.)); c[1]=dot(n[1],vec3(-4.0,-5.05,0.)); c[2]=dot(n[2],vec3(-5.24,-4.57,0.)); vec2 a[3]; a[0]=vec2(-3.15,9.); a[1]=vec2(-5.1,-3.15); a[2]=vec2(-40.,-5.1); for(int i=0;i<3;i++){ float m=(c[i]-dot(n[i],uC))/dot(n[i],d); if(m>0.&&m<s){ float x=uC.x+d.x*m; if(x>a[i].x&&x<=a[i].y){ s=m; N=n[i]; } } } return s; }`;
const zem = gecis(ORTAK + `uniform sampler2D uP; uniform vec3 uRob; uniform float uYon; uniform vec3 uAmb,uAy,uAyR,uHal,uTar,uKon; uniform vec4 uTa; uniform float uHalG,uTaraG,uDer,uYerG,uKorG,uYolG,uYolT;
float gau(float x,float s){ return exp(-x*x/(s*s)); }
void main(){ vec2 p=pik(v); vec3 d=isinY(p),N; float s=yuzey(d,N); vec3 X=uC+d*s; vec3 B=lin(texture2D(uP,clamp(p,.001,.999)).rgb); float g=dot(B,vec3(.3,.6,.1)); B=mix(vec3(g),B,.55)*vec3(.94,1.,1.10); if(p.x<0.||p.x>1.||p.y>1.) B=vec3(.35); 
 vec2 r=X.xy-uRob.xy; float c=cos(uYon),q=sin(uYon); vec2 y=vec2(c*r.x+q*r.y,-q*r.x+c*r.y); float m=length(y),an=atan(y.y+.045,y.x-.11); vec3 L=uAmb; 
 L+=uAyR*exp(-dot(X-uAy,X-uAy)/5.5)*(.25+.75*max(dot(N,normalize(vec3(uAy.xy,3.2)-X)),0.));
 // lazerin gördüğü yer aydınlanır: uTa.x = süpürmenin geldiği açı, uTa.y = ışık, uTa.z = kör dilimin yarısı
 float kor=3.14159-uTa.z; float gor=smoothstep(kor+.015,kor-.015,abs(an)); float sup=smoothstep(uTa.x+.02,uTa.x-.02,an); float bas=exp(-max(uTa.x-an,0.)*2.2)*step(an,uTa.x+.02); L+=uTar*gor*sup*(uTa.y+uTaraG*bas)*(1.7/(1.+m*m*.10)); 
 vec3 is=B*L;
 // lazer çizgisi: duvarda .586 m'de nokta nokta
 float nk=smoothstep(.5,.1,abs(fract(an/.0218)-.5)); if(N.z<.5) is+=uTar*gor*sup*(uTaraG>0.?1.:0.)*gau(X.z-.586,.011)*nk*(1.2+7.*bas*uTaraG)*uTa.w;
 // taranan düzlemdeki ince pus
 { float sz=(.586-uC.z)/d.z; if(sz>0.&&sz<s){ vec2 z=(uC+d*sz).xy-uRob.xy; vec2 w=vec2(c*z.x+q*z.y,-q*z.x+c*z.y)-vec2(.11,-.045); float a2=atan(w.y,w.x),l=length(w); float b2=exp(-max(uTa.x-a2,0.)*5.)*step(a2,uTa.x); is+=uTar*smoothstep(kor+.01,kor-.01,abs(a2))*b2*uTaraG*uTa.w*.20/(.35+l); } }
 // derinlik kamerası: önde yere düşen nokta ızgarası
 if(uDer>0.&&N.z>.5){ vec2 k=y-vec2(.10,-.035); float ua=atan(k.y,k.x); float on=smoothstep(.76,.72,abs(ua))*smoothstep(.52,.60,k.x)*smoothstep(uDer*4.4,uDer*4.4-.5,length(k))*exp(-length(k)*.18); vec2 gz=vec2(ua/.030,.424/max(length(k),.05)*62.); vec2 f=fract(gz)-.5; vec2 pw=fwidth(gz); float no=smoothstep(.36,.12,length(f))*smoothstep(1.1,.4,max(pw.x,pw.y)); is+=vec3(.55,.85,1.)*on*(no*.95+.05)*min(uDer*3.,1.); }
 // güvenlik yayı: robotun önünde yerde ışık
 if(uHalG>0.){ float ra=length(y-vec2(.12,0.)),ya=atan(y.y,y.x-.12); float yy=smoothstep(1.12,1.02,abs(ya)); float ic=0.; for(int i=0;i<3;i++){ float r0=.62+float(i)*.17; ic+=gau(ra-r0,.018)*(1.-.26*float(i)); } float ca=N.z>.5?1.:0.; is+=uHal*uHalG*ca*yy*(ic*3.2+.55*exp(-pow((ra-.62)/.42,2.))*B.g*3.); is+=B*uHal*uHalG*(1.1*exp(-m*m/2.6)*ca+.42/(1.+m*m*.55)*(.35+.65*max(dot(N,normalize(vec3(uRob.xy,.4)-X)),0.))); }
 if(uKorG>0.&&N.z>.5){ float e=min(abs(an-kor),abs(an+kor))*m; is+=vec3(1.,.96,.9)*gau(e,.010)*smoothstep(.25,.45,m)*exp(-m*.35)*uKorG*1.6; }
 if(uYolG>0.&&N.z>.5&&y.x>.42){ float ak=fract(y.x*.9-uYolT*.8); float kn=gau(abs(y.y)-.27,.011); float ok=gau(abs(y.y)*.55+fract(y.x*1.8-uYolT*1.6)*.555-.28,.020)*step(abs(y.y),.15); is+=vec3(.80,.94,1.1)*uYolG*smoothstep(uYolG*3.2,uYolG*3.2-1.2,y.x)*smoothstep(.42,.6,y.x)*(kn*(1.0+1.2*exp(-ak*4.))+ok*1.5)*.5; }
 if(uYerG>0.) is+=B*uKon*uYerG*exp(-pow(abs(X.y+1.05)/.75,2.))*step(.2,X.x+1.6)*(N.z>.5?1.:.2);
 gl_FragColor=vec4(is,1.); }`, { uC: V(new THREE.Vector3(...C)), uRt: V(new THREE.Matrix3().set(Rm[0][0], Rm[1][0], Rm[2][0], Rm[0][1], Rm[1][1], Rm[2][1], Rm[0][2], Rm[1][2], Rm[2][2])), uKr: V(new THREE.Vector4(.5, .5, 1, 0)), uKay: V(new THREE.Vector2()), uP: V(null), uRob: V(new THREE.Vector3()), uYon: V(0), uAmb: V(new THREE.Vector3()), uAy: V(new THREE.Vector3()), uAyR: V(new THREE.Vector3()), uHal: V(new THREE.Vector3()), uHalG: V(0), uTar: V(new THREE.Vector3(.80, .92, 1.1)), uTa: V(new THREE.Vector4(-9, 0, .785, 1)), uTaraG: V(0), uDer: V(0), uYerG: V(0), uKorG: V(0), uYolG: V(0), uYolT: V(0), uKon: V(new THREE.Vector3(1, 1, 1)) });
const oz = gecis(ORTAK + `uniform sampler2D uF,uM,uS; uniform vec3 uRI,uKI,uHal,uRob; uniform float uHalG,uFoot,uKenar,uMV; 
void main(){ vec2 p=pik(v); if(p.x<0.||p.x>1.||p.y<0.||p.y>1.) discard; vec3 f=lin(texture2D(uF,p).rgb); vec2 m=mix(vec2(0.),texture2D(uM,p).rg,uMV); vec4 S=texture2D(uS,v); float ks=m.r; float g8=0.; vec2 px=vec2(5./1920.,5./1080.); for(int i=0;i<8;i++){ float a=float(i)*.785; g8=max(g8,texture2D(uM,p+px*vec2(cos(a),sin(a))).g); } float sg=S.a; for(int i=0;i<12;i++){ float a=float(i)*.5236,r=i%2==0?5.:10.; sg=max(sg,texture2D(uS,v+vec2(cos(a)/1920.,sin(a)/1080.)*r/uKr.z).a); } float rb=max(m.g*sg,S.a*.92)*(1.-ks);
 float g=dot(f,vec3(.3,.6,.1)); vec3 fk=mix(vec3(g),f,.80); float yk=p.y; 
 vec3 nr=S.a>.5?S.rgb*2.-1.:vec3(0.,0.,1.); vec3 rl=uRI*(.34+.80*max(dot(nr,normalize(vec3(.3,.5,.9))),0.)); rl+=uHal*uHalG*(.10+.95*max(dot(nr,normalize(vec3(.9,0.,-.35))),0.)+.25*exp(-max(yk-.35,0.)*3.)); 
 float yer=exp(-max(p.y-uFoot,0.)*3.4); vec3 kl=uKI*(.30+.70*smoothstep(1.02,.35,p.y)); kl+=uHal*uHalG*(1.25*yer+.05); 
 // kişinin kenarında ince ışık
 float e1=texture2D(uM,p+vec2(.0035,0.)).r,e2=texture2D(uM,p-vec2(.0035,0.)).r,e3=texture2D(uM,p+vec2(0.,.006)).r; float kn=ks*clamp((1.-e1)+(1.-e2)+(1.-e3)*.7,0.,1.); 
 vec3 is=f*rl*rb+(fk*kl+uKenar*kn*uHal*uHalG*.12*yer)*ks; float a=max(rb,ks); gl_FragColor=vec4(is,a); }`, { uC: zem.u.uC, uRt: zem.u.uRt, uKr: zem.u.uKr, uKay: zem.u.uKay, uF: V(null), uM: V(null), uS: V(null), uRI: V(new THREE.Vector3(.6, .62, .66)), uKI: V(new THREE.Vector3(.5, .52, .56)), uHal: zem.u.uHal, uHalG: zem.u.uHalG, uRob: zem.u.uRob, uFoot: V(.05), uKenar: V(1), uMV: V(1) }, { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
export const G = { z: zem.u, o: oz.u, rb: new Robot(), raf: new Raf({ sutun: 9, goz: .47, katlar: [.10, .60, 1.10, 1.60, 2.10, 2.60], derin: .5, toh: 11, bos: 0, boy: s => [.40, .37], et: .74, arka: 1 }), F: new Dizi(), M: new Dizi(false) };
const Srb = new THREE.Scene(), Srf = new THREE.Scene(), sil = hedef(PW, PH, THREE.HalfFloatType, true), nmal = new THREE.MeshNormalMaterial(); Srb.add(G.rb.g); Srb.overrideMaterial = new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: "varying vec3 n; void main(){ n=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*viewMatrix*modelMatrix*vec4(position,1.); }", fragmentShader: "varying vec3 n; void main(){ gl_FragColor=vec4(normalize(n)*.5+.5,1.); }" });
// raf, robotun sağında (−y), ön yüzü robota bakar; masa ve sandalyenin yerini örter
G.raf.g.position.set(.74, -1.20, 0); Srf.add(G.raf.g); const Say = new THREE.Scene(), gA = new THREE.Group(); gA.add(G.raf.oA); gA.position.copy(G.raf.g.position); gA.scale.z = -1; Say.add(gA); G.raf.mA.side = THREE.BackSide; G.raf.mA.transparent = true; G.raf.mA.blending = THREE.AdditiveBlending; G.raf.mA.depthWrite = true;
export const K = new Kamera();
export async function geceKur() { await Promise.all([G.rb.kur(), G.raf.kur(), doku("/t/v2/veri/koridor.jpg").then(t => { t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true; zem.u.uP.value = t; })]); G.F.t.colorSpace = THREE.NoColorSpace; }
export const konum = (kl, i) => { const D = KON[kl], a = Math.max(0, Math.min(D.length - 1, i)), j = Math.floor(a), k = Math.min(D.length - 1, j + 1); return [0, 1, 2].map(q => D[j][q] + (D[k][q] - D[j][q]) * (a - j)); };
export async function kareAl(kl, i, yolu = `v2/klip/${kl}`) { const n = String(i + 1).padStart(4, "0"); await Promise.all([G.F.al(`/t/${yolu}/${n}.jpg`), G.M.al(`/t/v2/maske/${kl}/${n}.jpg`)]); oz.u.uF.value = G.F.t; oz.u.uM.value = G.M.t; }
// kr: [merkez x, merkez y (0..1, y yukarı), genişlik oranı]; ps: [x, yön, y]
export function geceCiz(rt, o, kr, ps, { raf = true, robot = true, ozne = true } = {}) { const z = zem.u; z.uKr.value.set(kr[0], kr[1], kr[2], 0); z.uKay.value.set(o.jx / PW * kr[2], o.jy / PH * kr[2]); z.uRob.value.set(ps[0] + 0, ps[2], 0); z.uYon.value = ps[1]; G.rb.g.position.set(ps[0], ps[2], 0); G.rb.g.rotation.z = ps[1]; G.rb.direk(G.e ?? 0);
  K.cvKoy(Rm, KAL.t, KAL.f, 1 / kr[2], kr[0] * 1920, (1 - kr[1]) * 1080); K.acik = 0; K.hazirla(o); zem.ciz(rt); const u = G.raf.u; if (raf) { u.uKam.value.copy(K.p0); const ac = R.autoClear; R.setRenderTarget(rt); R.clearDepth(); R.render(Say, K); R.clearDepth(); R.render(Srf, K); R.autoClear = ac; }
  if (ozne) { R.setRenderTarget(sil); R.setClearColor(0, 0); R.clear(true, true, false); if (robot) R.render(Srb, K); oz.u.uS.value = sil.texture; oz.ciz(rt); } K.birak(); }
