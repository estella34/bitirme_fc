// Çizim motoru: her film karesi N kez, hepsi biraz farklı (piksel içi kayma, mercek içi kayma, zaman, ışık yeri) çizilip ortalanır.
// Kenar yumuşatma, alan derinliği, hareket bulanıklığı ve yumuşak gölge aynı yoldan gelir; ekran kartında çalışır.
import * as THREE from "three";
export { THREE };
const Q = new URLSearchParams(location.search);
export const DIK = Q.has("dik"), W = DIK ? 1080 : 1920, H = DIK ? 1920 : 1080, FPS = 30;   // dik: telefon (reels) sürümü, sahneleri tanitim_videosu/dik/
export const OL = +(Q.get("olcek") || 1), N_KAT = +(Q.get("kat") || 1);
export const PW = Math.round(W * OL), PH = Math.round(H * OL);
const tuval = document.getElementById("c"); tuval.width = PW; tuval.height = PH;
export const R = new THREE.WebGLRenderer({ canvas: tuval, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance", stencil: false });
R.setPixelRatio(1); R.setSize(PW, PH, false); R.outputColorSpace = THREE.LinearSRGBColorSpace; R.toneMapping = THREE.NoToneMapping; R.autoClear = false; R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap; R.info.autoReset = false;
export const gl = R.getContext();
// ---------- küçük matematik ----------
export const kis = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), or = (t, a, b) => kis((t - a) / (b - a)), kar = (a, b, u) => a + (b - a) * u;
export const y5 = u => (u = kis(u), u * u * u * (u * (6 * u - 15) + 10)), y3 = u => (u = kis(u), u * u * (3 - 2 * u)), cik = u => 1 - Math.pow(1 - kis(u), 3), cik5 = u => 1 - Math.pow(1 - kis(u), 5), gir = u => Math.pow(kis(u), 3), ust = u => (u = kis(u), u >= 1 ? 1 : 1 - Math.pow(2, -10 * u));
export const pen = (t, a, b, g = .4, c = g) => y3(or(t, a, a + g)) * (1 - y3(or(t, b - c, b)));
export function rnd(t) { return () => { t |= 0; t = t + 0x6D2B79F5 | 0; let r = Math.imul(t ^ t >>> 15, 1 | t); r = r + Math.imul(r ^ r >>> 7, 61 | r) ^ r; return ((r ^ r >>> 14) >>> 0) / 4294967296; }; }
const hal = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
// anahtar kareli eğri: [[t, [değerler]], ...]; Catmull-Rom (düzensiz aralık), uçlarda durur
export function egri(K) { const n = K.length, T = K.map(k => k[0]), V = K.map(k => Array.isArray(k[1]) ? k[1] : [k[1]]), m = j => V[0].map((_, c) => j <= 0 || j >= n - 1 ? 0 : (V[j + 1][c] - V[j - 1][c]) / (T[j + 1] - T[j - 1])); return t => { if (t <= T[0]) return V[0].slice(); if (t >= T[n - 1]) return V[n - 1].slice(); let i = 0; while (T[i + 1] < t) i++; const h = T[i + 1] - T[i], u = (t - T[i]) / h, a = m(i), b = m(i + 1), u2 = u * u, u3 = u2 * u; return V[0].map((_, c) => V[i][c] * (2 * u3 - 3 * u2 + 1) + a[c] * h * (u3 - 2 * u2 + u) + V[i + 1][c] * (-2 * u3 + 3 * u2) + b[c] * h * (u3 - u2)); }; }
// ---------- dokular ----------
const dy = new THREE.TextureLoader(); const DOKU = {};
export const doku = (yol, renk = true, o = {}) => DOKU[yol] || (DOKU[yol] = new Promise((ok, ret) => dy.load(yol, t => { t.colorSpace = renk ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 16; Object.assign(t, o); t.needsUpdate = true; ok(t); }, undefined, () => ret(new Error("doku yok " + yol)))));
// sıralı kareler (film karesi başına bir resim): yüklenince aynı dokuya yazılır
export class Dizi {
  constructor(renk = true) { this.t = new THREE.Texture(); this.t.colorSpace = renk ? THREE.SRGBColorSpace : THREE.NoColorSpace; this.t.minFilter = THREE.LinearMipmapLinearFilter; this.t.generateMipmaps = true; this.t.anisotropy = 8; this.yol = null; }
  async al(yol) { if (yol === this.yol) return this.t; const r = await fetch(yol); if (!r.ok) throw new Error("kare yok " + yol); const b = await createImageBitmap(await r.blob(), { imageOrientation: "flipY", colorSpaceConversion: "none", premultiplyAlpha: "none" }); if (this.t.image && this.t.image.close) this.t.image.close(); if (this.t.image && (this.t.image.width !== b.width || this.t.image.height !== b.height)) this.t.dispose(); this.t.image = b; this.t.flipY = false; this.t.needsUpdate = true; this.yol = yol; return this.t; }
}
// ---------- tam ekran geçiş ----------
const ortK = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), ucg = new THREE.BufferGeometry(); ucg.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)); ucg.setAttribute("uv", new THREE.BufferAttribute(new Float32Array([0, 0, 2, 0, 0, 2]), 2));
export const VS = `varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }`;
export function gecis(fs, uni = {}, ek = {}) { const m = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: "precision highp float; varying vec2 v;\n" + fs, uniforms: uni, depthTest: false, depthWrite: false, ...ek }), s = new THREE.Scene(), o = new THREE.Mesh(ucg, m); o.frustumCulled = false; s.add(o); return { m, u: uni, ciz(rt) { R.setRenderTarget(rt); R.render(s, ortK); } }; }
export const hedef = (w, h, tip = THREE.HalfFloatType, d = false, o = {}) => new THREE.WebGLRenderTarget(w, h, { type: tip, format: THREE.RGBAFormat, depthBuffer: d, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, colorSpace: THREE.LinearSRGBColorSpace, generateMipmaps: false, ...o });
const tek = hedef(PW, PH, THREE.HalfFloatType, true), top_ = hedef(PW, PH, THREE.FloatType), top2 = hedef(PW, PH, THREE.FloatType);
const ekle = gecis(`uniform sampler2D a; uniform float k; void main(){ vec4 c=texture2D(a,v); gl_FragColor=vec4(min(c.rgb,vec3(3e3))*k,k); }`, { a: { value: null }, k: { value: 1 } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, transparent: true });
// ---------- parlama (küçült / büyüt zinciri) ----------
const KAT = 7, KU = [], BU = []; for (let i = 0, w = PW >> 1, h = PH >> 1; i < KAT; i++, w = Math.max(2, w >> 1), h = Math.max(2, h >> 1)) { KU.push(hedef(w, h)); BU.push(hedef(w, h)); }
const kuc = gecis(`uniform sampler2D a; uniform vec2 p; uniform float ilk; vec3 s(float x,float y){ return texture2D(a,v+p*vec2(x,y)).rgb; } float kw(vec3 c){ return 1./(1.+max(c.r,max(c.g,c.b))); }
void main(){ vec3 A=s(-2.,2.),B=s(0.,2.),C=s(2.,2.),D=s(-2.,0.),E=s(0.,0.),F=s(2.,0.),G=s(-2.,-2.),H=s(0.,-2.),I=s(2.,-2.),J=s(-1.,1.),K=s(1.,1.),L=s(-1.,-1.),M=s(1.,-1.);
 vec3 g0=(J+K+L+M)*.25,g1=(A+B+D+E)*.25,g2=(B+C+E+F)*.25,g3=(D+E+G+H)*.25,g4=(E+F+H+I)*.25; vec3 c;
 if(ilk>.5){ float w0=.5*kw(g0),w1=.125*kw(g1),w2=.125*kw(g2),w3=.125*kw(g3),w4=.125*kw(g4); c=(g0*w0+g1*w1+g2*w2+g3*w3+g4*w4)/(w0+w1+w2+w3+w4); } else c=g0*.5+(g1+g2+g3+g4)*.125; gl_FragColor=vec4(max(c,0.),1.); }`, { a: { value: null }, p: { value: new THREE.Vector2() }, ilk: { value: 0 } });
const buy = gecis(`uniform sampler2D a,b; uniform vec2 p; uniform float g,e; vec3 s(float x,float y){ return texture2D(a,v+p*vec2(x,y)).rgb; }
void main(){ vec3 c=s(0.,0.)*4.+(s(-1.,0.)+s(1.,0.)+s(0.,1.)+s(0.,-1.))*2.+s(-1.,-1.)+s(1.,-1.)+s(-1.,1.)+s(1.,1.); gl_FragColor=vec4(texture2D(b,v).rgb*e+c/16.*g,1.); }`, { a: { value: null }, b: { value: null }, p: { value: new THREE.Vector2() }, g: { value: 1 }, e: { value: 1 } });
function parla(kaynak, yay) {
  let a = kaynak.texture, w = PW, h = PH; for (let i = 0; i < KAT; i++) { kuc.u.a.value = a; kuc.u.p.value.set(1 / w, 1 / h); kuc.u.ilk.value = i ? 0 : 1; kuc.ciz(KU[i]); a = KU[i].texture; w = KU[i].width; h = KU[i].height; }
  let u = KU[KAT - 1]; for (let i = KAT - 2; i >= 0; i--) { buy.u.a.value = u.texture; buy.u.b.value = KU[i].texture; buy.u.p.value.set(1 / u.width, 1 / u.height); buy.u.g.value = yay; buy.u.e.value = 1; buy.ciz(BU[i]); u = BU[i]; }
  return u.texture;
}
// ---------- 2B yazı katmanları ----------
export const mk2 = () => { const c = document.createElement("canvas"); c.width = PW; c.height = PH; const x = c.getContext("2d"), t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; t.premultiplyAlpha = true; return { c, x, t, sil() { x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = "source-over"; x.filter = "none"; x.clearRect(0, 0, PW, PH); x.setTransform(OL, 0, 0, OL, 0, 0); this.dolu = false; } }; };
export const YI = mk2(), YU = mk2();     // YI: ışıyan yazı (parlamadan önce, sahneyle birlikte ton eğrisinden geçer) · YU: üst yazı (altyazı, temiz)
// ---------- son geçiş ----------
export const SON = { poz: 1, parla: .055, yay: 1, tane: .020, kose: .28, renk: 0, koy: 0, siyah: 0, doy: 1.0, kon: 1.0, sicak: 0 };
const son = gecis(`uniform sampler2D a,b,yi,yu; uniform float poz,pk,tane,kose,renk,siyah,doy,kon,sicak,yg; uniform vec2 px; uniform vec3 tn;
float h13(vec3 p){ p=fract(p*.1031); p+=dot(p,p.zyx+31.32); return fract((p.x+p.y)*p.z); }
vec3 agx(vec3 c){ const mat3 M=mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
 const float mn=-12.47393,mx=4.026069; c=M*max(c,vec3(1e-10)); c=clamp((log2(c)-mn)/(mx-mn),0.,1.); vec3 x2=c*c,x4=x2*x2; return 15.5*x4*x2-40.14*x4*c+31.96*x4-6.868*x2*c+.4298*x2+.1191*c-.00232; }
vec3 agxE(vec3 c){ const mat3 M=mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116); return M*c; }
vec3 look(vec3 c,float k,float s){ c=pow(max(c,0.),vec3(k)); float l=dot(c,vec3(.2126,.7152,.0722)); return l+(c-l)*s; }
void main(){ vec2 d=v-.5; float r2=dot(d,d); vec3 c; if(renk>0.){ vec2 k=d*r2*renk; c=vec3(texture2D(a,v+k).r,texture2D(a,v).g,texture2D(a,v-k).b); } else c=texture2D(a,v).rgb;
 c=mix(c,texture2D(b,v).rgb,pk); vec4 y=texture2D(yi,v); 
 c*=poz*(1.-kose*smoothstep(.08,.62,r2)); c*=mix(vec3(1.),vec3(1.06,1.,.93),sicak); c=agx(c); c=look(c,1.22*kon,1.14*doy); c=agxE(c); c=pow(max(c,0.),vec3(2.2)); c=mix(c*12.92,1.055*pow(max(c,vec3(1e-6)),vec3(1./2.4))-.055,step(.0031308,c));
 c=c*(1.-siyah); vec4 u=texture2D(yu,v); c=c*(1.-u.a)+u.rgb;
 float g=h13(vec3(gl_FragCoord.xy,tn.x))+h13(vec3(gl_FragCoord.yx+17.3,tn.y))-1.; float l=dot(c,vec3(.3,.6,.1)); c+=g*tane*(.30+.70*sqrt(max(l,0.)))*(1.-.6*l); gl_FragColor=vec4(clamp(c,0.,1.),1.); }`,
  { a: { value: null }, b: { value: null }, yi: { value: YI.t }, yu: { value: YU.t }, poz: { value: 1 }, pk: { value: 0 }, tane: { value: 0 }, kose: { value: 0 }, renk: { value: 0 }, siyah: { value: 0 }, doy: { value: 1 }, kon: { value: 1 }, sicak: { value: 0 }, yg: { value: 1 }, px: { value: new THREE.Vector2(1 / PW, 1 / PH) }, tn: { value: new THREE.Vector3() } });
const yaz_ekle = gecis(`uniform sampler2D a; uniform float g; void main(){ vec4 c=texture2D(a,v); c.rgb=pow(max(c.rgb/max(c.a,1e-4),0.),vec3(2.2))*c.a*c.a; gl_FragColor=vec4(c.rgb*g,c.a); }`, { a: { value: YI.t }, g: { value: 1 } }, { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
// ---------- örnekleme ----------
export const ORN = { n: 1, i: 0, u: 0, jx: 0, jy: 0, lx: 0, ly: 0, a: 0, b: 0 };   // sahneler bu örneğin rastgele sayılarını buradan alır
export class Kamera extends THREE.PerspectiveCamera {
  constructor(fov = 35) { super(fov, W / H, .05, 2000); this.odak = 5; this.acik = 0; this.duz = new THREE.Matrix4(); this.p0 = new THREE.Vector3(); this.q0 = new THREE.Quaternion(); this.kayX = 0; this.kayY = 0; this.cv = null; }
  mm(f) { this.fov = 2 * Math.atan((DIK ? 36 : 36 / (W / H)) / 2 / f) * 180 / Math.PI; return this; }   // dik sürümde 36 mm karenin yüksekliğidir
  bak(p, h, yat = 0) { this.up.set(0, 0, 1); this.position.set(...p); this.lookAt(...h); if (yat) this.rotateZ(yat); return this; }
  // OpenCV kamerası (R, t, f piksel; 1920 genişlik için)
  cvKoy(Rm, t, f, z = 1, cx = 960, cy = 540) { const M = new THREE.Matrix4().set(Rm[0][0], Rm[0][1], Rm[0][2], t[0], -Rm[1][0], -Rm[1][1], -Rm[1][2], -t[1], -Rm[2][0], -Rm[2][1], -Rm[2][2], -t[2], 0, 0, 0, 1); M.invert().decompose(this.position, this.quaternion, this.scale); this.fov = 2 * Math.atan(H / 2 / (f * z)) * 180 / Math.PI; this.kayX = (960 - cx) * z / (W / 2); this.kayY = -(540 - cy) * z / (H / 2); return this; }
  hazirla(s) { // s: örnek
    this.aspect = W / H; this.updateProjectionMatrix(); const e = this.projectionMatrix.elements, p00 = e[0], p11 = e[5]; e[8] += -this.kayX + s.jx * 2 / PW; e[9] += -this.kayY + s.jy * 2 / PH; this.updateMatrixWorld(true); this.duz.multiplyMatrices(this.projectionMatrix, this.matrixWorldInverse);
    this.p0.copy(this.position); if (this.acik > 0) { const dx = s.lx * this.acik, dy = s.ly * this.acik; this.translateX(dx); this.translateY(dy); e[8] += -p00 * dx / this.odak; e[9] += -p11 * dy / this.odak; this.updateMatrixWorld(true); } this.projectionMatrixInverse.copy(this.projectionMatrix).invert();
  }
  birak() { this.position.copy(this.p0); }
}
const SAHNE = []; export const sahne = s => { SAHNE.push(s); return s; };
export const ZAMAN = {}; let hazirlar = new Map();
export async function kur(s) { if (!hazirlar.has(s)) hazirlar.set(s, Promise.resolve(s.kur ? s.kur() : 0)); return hazirlar.get(s); }
const sil = (rt, r = 0, g = 0, b = 0, a = 0) => { R.setRenderTarget(rt); R.setClearColor(new THREE.Color().setRGB(r, g, b), a); R.clear(true, true, false); };
async function sahneCiz(s, t, hedefRT) {   // bir sahneyi ortalayarak hedefe yazar
  const n = Math.max(1, Math.round((s.ornek || 8) * N_KAT)); const e0 = s.enstantane ?? .5; if (s.kare) await s.kare(t); sil(hedefRT);
  for (let i = 0; i < n; i++) {
    const o = ORN, k = i + 1; o.n = n; o.i = i; o.u = (i + .5) / n; o.jx = n > 1 ? hal(k, 2) - .5 : 0; o.jy = n > 1 ? hal(k, 3) - .5 : 0; if (n > 1) { const f = .85; o.jx *= 1.25 * f; o.jy *= 1.25 * f; } o.a = hal(k, 5); o.b = hal(k, 7); const r = Math.sqrt((i + .5) / n), th = i * 2.399963; o.lx = n > 1 ? r * Math.cos(th) : 0; o.ly = n > 1 ? r * Math.sin(th) : 0;
    sil(tek, 0, 0, 0, 1); s.ciz(t + (n > 1 ? (((i * 7919) % n) + .5) / n * e0 / FPS : 0), tek, o); ekle.u.a.value = tek.texture; ekle.u.k.value = 1 / n; ekle.ciz(hedefRT);
  }
}
const karis = gecis(`uniform sampler2D a; uniform float k; void main(){ gl_FragColor=vec4(texture2D(a,v).rgb,k); }`, { a: { value: null }, k: { value: 1 } }, { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
let ustCiz = null; export const ustYazi = f => { ustCiz = f; };
const SON0 = { ...SON };
export async function render(n) {
  const t = n / FPS; Object.assign(SON, SON0); YI.sil(); YU.sil(); R.info.reset(); const L = SAHNE.filter(s => t >= s.bas - 1e-6 && t < s.son - 1e-6); if (!L.length) sil(top_);
  for (let j = 0; j < L.length; j++) { const s = L[j]; await kur(s); if (!j) await sahneCiz(s, t, top_); else { await sahneCiz(s, t, top2); karis.u.a.value = top2.texture; karis.u.k.value = s.gir ? kis(s.gir(t)) : 1; karis.ciz(top_); } }
  if (ustCiz) ustCiz(t);
  if (YI.dolu) { YI.t.needsUpdate = true; yaz_ekle.u.g.value = SON.yaziIsik ?? 1.6; yaz_ekle.ciz(top_); }
  YU.t.needsUpdate = true; const p = SON.parla > 0 ? parla(top_, SON.yay) : null, u = son.u; u.a.value = top_.texture; u.b.value = p; u.poz.value = SON.poz; u.pk.value = p ? SON.parla : 0; u.tane.value = SON.tane; u.kose.value = SON.kose; u.renk.value = SON.renk; u.siyah.value = SON.siyah; u.doy.value = SON.doy; u.kon.value = SON.kon; u.sicak.value = SON.sicak; u.tn.value.set((n * 7.31) % 97, (n * 3.17) % 89, 0); son.ciz(null); return R.info.render.triangles;
}
const tampon = new Uint8Array(PW * PH * 4);
export async function gonder(yol) { gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, PW, PH, gl.RGBA, gl.UNSIGNED_BYTE, tampon); const r = await fetch(yol, { method: "POST", body: tampon }); if (!r.ok) throw new Error("gönderilemedi " + r.status); }
