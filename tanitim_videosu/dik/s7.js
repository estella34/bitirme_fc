// Dik sürüm (telefon). Kokpit ve durma: üstte kokpitin tamamı, altta gerçek telefon görüntüsü; ikisi TEK saate bağlı, hep aynı anı gösterir.
import { THREE, sahne, SON, gecis, Dizi, PW, PH, W, H, or, y3, y5, kis, kar, pen, egri, YU } from "/k/motor.js"; import { not, altYer } from "./yazi.js"; import { ekle } from "./ust.js";
const V = v => ({ value: v }), dz = () => { const d = new Dizi(false); d.t.colorSpace = THREE.NoColorSpace; return d; }, FD = dz(), FK = dz(), pad = n => String(n).padStart(4, "0");
const p2 = gecis(`uniform sampler2D d,k; uniform vec2 j,kd,kk; uniform vec4 rd,rk; uniform float hd,hk,ad,ak,led,od;
vec3 cek(vec3 s){ vec3 l=pow(s,vec3(2.2)); l*=vec3(.93,.985,1.075); float y=dot(l,vec3(.2126,.7152,.0722)); l=mix(vec3(y),l,1.02);      // gerçek görüntü: beyaz ayarı + sinema eğrisi, ışık eklenmez
 float g=smoothstep(.0,.34,y); l*=mix(vec3(.74,.86,1.02),vec3(1.03,1.,.955),g); return l*mix(.55,1.,smoothstep(.0,.20,y))*1.62; }
vec3 kab(vec3 s,vec2 p){ float mx=max(s.r,max(s.g,s.b)),mn=min(s.r,min(s.g,s.b)),e=mx-mn,sa=mx>0.?e/mx:0.; if(mx<.16) sa*=smoothstep(.05,.16,mx); float h=0.; if(e>.02){ h=mx==s.r?mod((s.g-s.b)/e,6.):mx==s.g?(s.b-s.r)/e+2.:(s.r-s.g)/e+4.; h/=6.; }
 float tur=smoothstep(.03,.06,h)*smoothstep(.16,.12,h)*smoothstep(.45,.65,sa); h+=tur*.040; vec3 q=clamp(abs(mod(h*6.+vec3(0.,4.,2.),6.)-3.)-1.,0.,1.); s=mx*mix(vec3(1.),q,sa); vec3 l=pow(s,vec3(2.2));
 float cm=smoothstep(.0,.02,p.y-.485)*smoothstep(.2,.24,p.x)*smoothstep(.8,.76,p.x); float is=smoothstep(.55,.80,sa)*smoothstep(.45,.75,mx)*(1.-cm); return l*mix(.46,.72,cm)+l*is*led*3.2; }
void main(){ vec2 x=vec2(v.x,1.-v.y)*vec2(${W}.,${H}.); vec3 r=vec3(0.); vec2 a=(x-rd.xy)/rd.zw,b=(x-rk.xy)/rk.zw;
 if(ad>0.&&a.x>=0.&&a.x<=1.&&a.y>=0.&&a.y<=1.){ float w=hd*(rd.z/rd.w)/od; vec2 p=kd+vec2((a.x-.5)*w,(a.y-.5)*hd)+j*hd; r=cek(texture2D(d,vec2(p.x,1.-p.y)).rgb)*ad; }
 if(ak>0.&&b.x>=0.&&b.x<=1.&&b.y>=0.&&b.y<=1.){ float w=hk*(rk.z/rk.w)/(16./9.); vec2 p=kk+vec2((b.x-.5)*w,(b.y-.5)*hk)+j*hk; vec2 g=vec2(p.x,1.-p.y); r=mix(r,kab(texture2D(k,g).rgb,g),ak); }
 gl_FragColor=vec4(r,1.); }`, { d: V(null), k: V(null), j: V(new THREE.Vector2()), kd: V(new THREE.Vector2(.5, .5)), kk: V(new THREE.Vector2(.5, .5)), rd: V(new THREE.Vector4()), rk: V(new THREE.Vector4()), hd: V(1), hk: V(1), ad: V(0), ak: V(0), led: V(1), od: V(16 / 9) });
const kare = (kl, b0, n) => s => `/t/${kl}/${pad(kis(Math.round((s - b0) * 30) + 1, 1, n))}.jpg`;
const disE = kare("dik/dis_e", 331.5, 225), disA = kare("dik/dis_a", 246.5, 390), kabE = kare("v2/arka/kab_e", 331.5, 225), kabA = kare("v2/arka/kab_ark", 246.5, 390);
// yerleşim: kokpit üstte tam ende, altyazı iki görüntünün arasındaki boşlukta, dışarısı altta
const KY = 128, KH = 608, DY = 930, DH = H - DY; export const ARAY = 872;
const oku = (t, o, dis, kab, s, kam) => { const c = p2.u, [x, y, h] = kam; c.rd.value.set(0, DY, W, DH); c.hd.value = h; c.kd.value.set(x, y); c.rk.value.set(0, KY, W, KH); c.hk.value = 1; c.kk.value.set(.5, .5); c.led.value = 1; c.j.value.set(o.jx / PW, o.jy / PH); };
const SONU = () => { SON.parla = .030; SON.kose = .05; SON.kon = 1.17; SON.doy = 1.08; SON.tane = .016; };
const ikili = (ad, b, s, sa, dy, ky, kam, isik = () => 1) => sahne({ ad, bas: b, son: s, ornek: 4, enstantane: 0, async kare(t) { await Promise.all([FD.al(dy(sa(t))), FK.al(ky(sa(t)))]); p2.u.d.value = FD.t; p2.u.k.value = FK.t; }, ciz(t, rt, o) { oku(t, o, dy, ky, sa(t), kam(t)); p2.u.ad.value = isik(t) * (ad === "s7b" ? y3(or(t, b, b + .45)) : 1); p2.u.ak.value = isik(t); p2.ciz(rt); SONU(); } });
export const gercek = (ad, b, s, yol, kam, isik = () => 1, oran = 16 / 9) => sahne({ ad, bas: b, son: s, ornek: 3, enstantane: 0, async kare(t) { await FD.al(yol(t)); p2.u.d.value = FD.t; }, ciz(t, rt, o) { const c = p2.u, [x, y, h] = kam(t); c.rd.value.set(0, 0, W, H); c.od.value = oran; c.hd.value = h; c.kd.value.set(x, y); c.ad.value = isik(t); c.ak.value = 0; c.j.value.set(o.jx / PW, o.jy / PH); p2.ciz(rt); c.od.value = 16 / 9; SONU(); SON.kose = .30; } });
export const ARK = 91.3, EMRE = 101.0, BIT = 107.15;   // yatay filmdeki sıra: önce arkadaşı, sonra Emre
// açılış: ön camdan bakış, sonra kokpitin tamamı üstteki yerine yerleşir
const c1 = egri([[87.5, [.735, .50]], [88.6, [.72, .53]], [90.2, [.5, 1.0]], [91.4, [.5, 1.0]]]);
sahne({ ad: "s7a", bas: 87.55, son: ARK, ornek: 4, enstantane: 0, async kare(t) { await FK.al(kabE(332.5 + (t - 87.55) * .3)); p2.u.k.value = FK.t; }, ciz(t, rt, o) { const c = p2.u, [cy, z] = c1(t), u = y5(or(t, 88.5, 90.4)), h = kar(H, KH, u), y = kar(0, kar(KY, KY, 1), u); c.ad.value = 0; c.ak.value = y3(or(t, 87.6, 88.4)); c.rk.value.set(0, y, W, h); const hh = kar(.60, 1, u); c.hk.value = hh; const w = hh * (W / h) / (16 / 9); c.kk.value.set(.5, kar(.305, .5, u)); c.led.value = y3(or(t, 88.6, 89.4)); c.j.value.set(o.jx / PW, o.jy / PH); p2.ciz(rt); SON.parla = .05; SON.kose = kar(.30, .05, u); SON.kon = 1.05; } });
// arkadaşı: kaynak saniyesi = film + 156,6 (kırmızı, "stops" sözünde yanar)
export const kA = egri([[91.2, [.660, .50, 1]], [93.4, [.635, .50, 1]], [97.0, [.618, .50, .985]], [100.0, [.580, .50, .97]], [101.1, [.562, .50, .965]]]);      // robotla kişi birlikte kadrajda kalsın
ikili("s7b", ARK, EMRE, t => t + 156.6, disA, kabA, t => kA(t));
// Emre: kaynak saniyesi = film + 231,5
export const kE = egri([[100.9, [.680, .50, 1]], [102.1, [.660, .50, 1]], [103.3, [.555, .50, 1]], [104.5, [.445, .50, 1]], [105.6, [.440, .50, 1]], [107.2, [.495, .50, .985]]]);
ikili("s7e", EMRE, BIT, t => t + 231.5, disE, kabE, t => kE(t), t => 1 - y3(or(t, 106.6, 107.1)));
altYer(91.3, 107.2, ARAY, 0);
ekle(t => { if (t < 91.3 || t > 107.1) return; not("Real footage. Inside and outside, same moment.", pen(t, 91.8, 106.8, .4), 84); });
