// Kokpit ve durma. Gerçek telefon görüntüsü (ışığı ve gölgesi olduğu gibi, yalnız renk düzeltmesi) ile kokpit kaydı TEK saate bağlı: iki görüntü hep aynı anı gösterir.
import { THREE, sahne, SON, gecis, Dizi, PW, PH, or, y3, y5, kis, kar, pen, egri, YU } from "./motor.js"; import { yaz } from "./yazi.js"; import { ekle } from "./ust.js";
const V = v => ({ value: v }), dz = () => { const d = new Dizi(false); d.t.colorSpace = THREE.NoColorSpace; return d; }, FD = dz(), FK = dz(), pad = n => String(n).padStart(4, "0");
const p2 = gecis(`uniform sampler2D d,k; uniform vec2 j,kd,kk; uniform vec4 rd,rk; uniform float hd,hk,ad,ak,led;
vec3 cek(vec3 s){ vec3 l=pow(s,vec3(2.2)); l*=vec3(.93,.985,1.075); float y=dot(l,vec3(.2126,.7152,.0722)); l=mix(vec3(y),l,1.02);      // gerçek görüntü: beyaz ayarı + sinema eğrisi, ışık eklenmez
 float g=smoothstep(.0,.34,y); l*=mix(vec3(.74,.86,1.02),vec3(1.03,1.,.955),g); return l*mix(.55,1.,smoothstep(.0,.20,y))*1.62; }
vec3 kab(vec3 s,vec2 p){ float mx=max(s.r,max(s.g,s.b)),mn=min(s.r,min(s.g,s.b)),e=mx-mn,sa=mx>0.?e/mx:0.; if(mx<.16) sa*=smoothstep(.05,.16,mx); float h=0.; if(e>.02){ h=mx==s.r?mod((s.g-s.b)/e,6.):mx==s.g?(s.b-s.r)/e+2.:(s.r-s.g)/e+4.; h/=6.; }
 float tur=smoothstep(.03,.06,h)*smoothstep(.16,.12,h)*smoothstep(.45,.65,sa); h+=tur*.040; vec3 q=clamp(abs(mod(h*6.+vec3(0.,4.,2.),6.)-3.)-1.,0.,1.); s=mx*mix(vec3(1.),q,sa); vec3 l=pow(s,vec3(2.2));
 float cm=smoothstep(.0,.02,p.y-.485)*smoothstep(.2,.24,p.x)*smoothstep(.8,.76,p.x); float is=smoothstep(.55,.80,sa)*smoothstep(.45,.75,mx)*(1.-cm); return l*mix(.46,.72,cm)+l*is*led*3.2; }
void main(){ vec2 x=vec2(v.x,1.-v.y)*vec2(1920.,1080.); vec3 r=vec3(0.); vec2 a=(x-rd.xy)/rd.zw,b=(x-rk.xy)/rk.zw;
 if(ad>0.&&a.x>=0.&&a.x<=1.&&a.y>=0.&&a.y<=1.){ float w=hd*(rd.z/rd.w)/(16./9.); vec2 p=kd+vec2((a.x-.5)*w,(a.y-.5)*hd)+j*hd; r=cek(texture2D(d,vec2(p.x,1.-p.y)).rgb)*ad; }
 else if(ak>0.&&b.x>=0.&&b.x<=1.&&b.y>=0.&&b.y<=1.){ float w=hk*(rk.z/rk.w)/(16./9.); vec2 p=kk+vec2((b.x-.5)*w,(b.y-.5)*hk)+j*hk; vec2 g=vec2(p.x,1.-p.y); r=kab(texture2D(k,g).rgb,g)*ak; }
 gl_FragColor=vec4(r,1.); }`, { d: V(null), k: V(null), j: V(new THREE.Vector2()), kd: V(new THREE.Vector2(.5, .5)), kk: V(new THREE.Vector2(.5, .5)), rd: V(new THREE.Vector4()), rk: V(new THREE.Vector4()), hd: V(1), hk: V(1), ad: V(0), ak: V(0), led: V(1) });
const ark = s => `/t/v2/klip/ark/${pad(kis(Math.round((s - 246.5) * 30) + 1, 1, 420))}.jpg`, kabA = s => `/t/v2/arka/kab_ark/${pad(kis(Math.round((s - 246.5) * 30) + 1, 1, 375))}.jpg`, s7b = s => `/t/klip/s7b/${pad(kis(Math.round((s - 331) * 60) + 1, 1, 456))}.jpg`, kabE = s => `/t/arka/kab7/${pad(kis(Math.round((s - 330.5) * 30) + 1, 1, 256))}.jpg`;
const GD = 762, KX = 772, KW = 1148, BH = 646, BY = 150;   // ikili düzen: solda dışarısı, sağda kokpitin tamamı
const ikili = (ad, b, s, sa, dy, ky, U, kam) => sahne({ ad, bas: b, son: s, ornek: 4, enstantane: 0, async kare(t) { await Promise.all([FD.al(dy(sa(t))), FK.al(ky(sa(t)))]); p2.u.d.value = FD.t; p2.u.k.value = FK.t; }, ciz(t, rt, o) { const u = U(t), c = p2.u, w = kar(1920, GD, u), h = kar(1080, BH, u), y = kar(0, BY, u), [fx, fh, px, ph] = kam(t); c.rd.value.set(0, y, w, h); c.rk.value.set(w + 10, BY, KW, BH);
  const hh = kar(fh, ph, u), gw = hh * (w / h) / (16 / 9); c.hd.value = hh; c.kd.value.set(kis(kar(fx, px, u), gw / 2, 1 - gw / 2), 1 - hh / 2 - .004); c.hk.value = .985; c.kk.value.set(.5, .5); c.j.value.set(o.jx / PW, o.jy / PH); const ks = ad === "s7e" ? 1 - y3(or(t, 106.55, 107.1)) : 1; c.ad.value = ks; c.ak.value = u > .001 ? 1 : 0; c.led.value = 1; p2.ciz(rt); SON.parla = .030; SON.kose = kar(.34, .06, u); SON.kon = 1.17; SON.doy = 1.08; SON.tane = .016; } });
export const gercek = (ad, b, s, yol, kam, isik = () => 1) => sahne({ ad, bas: b, son: s, ornek: 3, enstantane: 0, async kare(t) { await FD.al(yol(t)); p2.u.d.value = FD.t; }, ciz(t, rt, o) { const c = p2.u, [x, y, h] = kam(t); c.rd.value.set(0, 0, 1920, 1080); c.hd.value = h; c.kd.value.set(x, y); c.ad.value = isik(t); c.ak.value = 0; c.j.value.set(o.jx / PW, o.jy / PH); p2.ciz(rt); SON.parla = .030; SON.kose = .34; SON.kon = 1.17; SON.doy = 1.08; SON.tane = .016; } });
// açılış: kokpitten bakış, sonra kokpitin tamamı
const c1 = egri([[87.5, [.735, .50]], [88.6, [.72, .53]], [90.4, [.515, .97]], [91.4, [.5, 1.0]]]);
sahne({ ad: "s7a", bas: 87.55, son: 91.3, ornek: 4, enstantane: 0, async kare(t) { await FK.al(kabE(t + 243)); p2.u.k.value = FK.t; }, ciz(t, rt, o) { const c = p2.u, [cy, z] = c1(t); c.ad.value = 0; c.ak.value = y3(or(t, 87.6, 88.7)); c.rd.value.set(-10, -10, 1, 1); c.rk.value.set(0, 0, 1920, 1080); c.hk.value = z; c.kk.value.set(.5, 1 - cy); c.led.value = y3(or(t, 88.6, 89.4)); c.j.value.set(o.jx / PW, o.jy / PH); p2.ciz(rt); SON.parla = .05; SON.kose = .30; SON.kon = 1.05; } });
// arkadaş: kaynak saniyesi = film + 156,6 (kırmızı, "stops" sözünde yanar)
const UA = t => y5(or(t, 91.95, 92.6)) * (1 - y5(or(t, 97.75, 98.35)) * (1 - y5(or(t, 99.3, 99.9))));
const kA = egri([[91.2, [.51, .985, .66, .97]], [93.0, [.52, .975, .64, .965]], [94.5, [.52, .97, .61, .955]], [98, [.52, .965, .61, .94]], [101.1, [.52, .955, .59, .95]]]);
ikili("s7b", 91.3, 101.0, t => t + 156.6, ark, kabA, UA, kA);
// Emre: kaynak saniyesi = film + 231,5
const UE = t => y5(or(t, 101.75, 102.35)) * (1 - y5(or(t, 105.45, 106.05)));
const kE = egri([[101, [.51, .985, .62, .97]], [102.6, [.51, .98, .60, .965]], [103.7, [.50, .975, .50, .96]], [104.8, [.49, .97, .41, .955]], [105.6, [.49, .97, .39, .955]], [107.2, [.49, .96, .39, .955]]]);
ikili("s7e", 101.0, 107.15, t => t + 231.5, s7b, kabE, UE, kE);
ekle(t => { if (t < 91.3 || t > 107.1) return; yaz(YU, "Real footage. Inside and outside, same moment.", 1850, 74, { px: 22, kal: 400, hiza: "right", golge: .7, a: .7 * Math.max(pen(t, 91.8, 100.9, .4), pen(t, 101.3, 106.7, .4)) }); });
