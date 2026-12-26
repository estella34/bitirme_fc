// Ortak çizim araçları: zaman eğrileri, yazı, köşe çerçevesi, öncü çizgili etiket, altyazı, bölüm adı.
const W = 1920, H = 1080, tuval = document.getElementById("c"), ANA = tuval.getContext("2d", { alpha: false }); let x = ANA;
const TUR = "#f58220", BEY = "#f5f2ec", YES = "#5bdc86", KIR = "#ff4a32", KOY = "#101317";
const kis = (v, a, b) => v < a ? a : v > b ? b : v, or = (t, a, b) => kis((t - a) / (b - a), 0, 1), kar = (a, b, u) => a + (b - a) * u;
const y3 = u => u * u * (3 - 2 * u), y5 = u => u * u * u * (u * (6 * u - 15) + 10), cik = u => 1 - Math.pow(1 - u, 3), geri = u => { const s = 1.4; u -= 1; return u * u * ((s + 1) * u + s) + 1; };
const pen = (t, a, b, g = .3, k = .3) => t <= a || t >= b ? 0 : cik(or(t, a, a + g)) * (1 - y3(or(t, b - k, b)));
const has = i => { const v = Math.sin(i * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
function yaz(s, X, Y, o = {}) {
  const { b = 36, w = 600, f = "Barlow Condensed", r = BEY, a = 1, h = "left", ara = 0, g = 10 } = o; if (a <= .003) return 0; x.save(); x.globalAlpha *= a; x.font = `${w} ${b}px "${f}"`; x.letterSpacing = ara + "px"; if (o.en) x.fontStretch = o.en;
  x.textAlign = h; x.textBaseline = "alphabetic"; x.fillStyle = r; if (g) { x.shadowColor = "rgba(6,8,11,.80)"; x.shadowBlur = g; } x.fillText(s, X, Y); if (g > 12) x.fillText(s, X, Y); const m = x.measureText(s).width; x.restore(); return m;
}
function gen(s, b, w = 600, f = "Barlow Condensed", ara = 0, en) { x.save(); x.font = `${w} ${b}px "${f}"`; x.letterSpacing = ara + "px"; if (en) x.fontStretch = en; const m = x.measureText(s).width; x.restore(); return m; }
function cizgi(P, o = {}) {      // P: noktalar, p: çizilme oranı
  const { r = BEY, w = 2, a = 1, p = 1, g = 0, uc = "butt" } = o; if (a <= .003 || p <= 0) return; let L = 0; const D = []; for (let i = 1; i < P.length; i++) { const d = Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); D.push(d); L += d; }
  let k = L * p; x.save(); x.globalAlpha *= a; x.strokeStyle = r; x.lineWidth = w; x.lineCap = uc; x.lineJoin = "round"; if (g) { x.shadowColor = "rgba(6,8,11,.7)"; x.shadowBlur = g; } x.beginPath(); x.moveTo(...P[0]);
  for (let i = 0; i < D.length && k > 0; i++) { const u = Math.min(1, k / D[i]); x.lineTo(kar(P[i][0], P[i + 1][0], u), kar(P[i][1], P[i + 1][1], u)); k -= D[i]; } x.stroke(); x.restore();
}
function nokta(X, Y, o = {}) { const { r = BEY, y = 5, h = 15, a = 1, p = 1 } = o; if (a <= .003 || p <= 0) return; x.save(); x.globalAlpha *= a; x.shadowColor = "rgba(6,8,11,.6)"; x.shadowBlur = 8; x.fillStyle = r; x.beginPath(); x.arc(X, Y, y * cik(p), 0, 7); x.fill(); x.strokeStyle = r; x.lineWidth = 2; x.globalAlpha *= .7; x.beginPath(); x.arc(X, Y, kar(h * 2.4, h, cik(p)), 0, 7); x.stroke(); x.restore(); }
// öncü çizgili etiket: (X,Y) nokta, dx,dy dirsek, b başlık, s açıklama, p 0..1, a saydamlık
function cagri(X, Y, o) {
  const { dx, dy, b, s, p = 1, a = 1, uz = 44, r = BEY, bb = 44, sb = 33, rb = BEY } = o; if (p <= 0 || a <= .003) return; const y = dx >= 0 ? 1 : -1, ex = X + dx, ey = Y + dy; nokta(X, Y, { r, a, p: or(p, 0, .4) }); const q = Math.hypot(dx, dy), b0 = [X + dx / q * 15, Y + dy / q * 15];
  cizgi([b0, [ex, ey], [ex + y * uz, ey]], { r, a, p: y3(or(p, .15, .7)), g: 8 }); const q2 = cik(or(p, .5, 1)), tx = ex + y * (uz + 16) + y * 10 * (1 - q2), h = y > 0 ? "left" : "right"; yaz(b, tx, ey + (s ? 4 : 15), { b: bb, w: 600, h, a: a * q2, r: rb, g: 14 }); if (s) yaz(s, tx, ey + 4 + sb + 7, { b: sb, w: 500, h, a: a * q2 * .86, g: 14 });
}
function kose(q, o = {}) {       // dörtgenin köşelerine açı işaretleri
  const { r = BEY, w = 3, l = .24, g = 1.16, a = 1, p = 1 } = o; if (a <= .003 || p <= 0) return; const cx = (q[0][0] + q[1][0] + q[2][0] + q[3][0]) / 4, cy = (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4, k = g * kar(1.35, 1, cik(p)), Q = q.map(([u, v]) => [cx + (u - cx) * k, cy + (v - cy) * k]);
  x.save(); x.globalAlpha *= a * cik(p); x.strokeStyle = r; x.lineWidth = w; x.lineCap = "round"; x.lineJoin = "round"; x.shadowColor = "rgba(6,8,11,.55)"; x.shadowBlur = 8; for (let i = 0; i < 4; i++) { const P = Q[i], N = Q[(i + 1) % 4], O = Q[(i + 3) % 4]; x.beginPath(); x.moveTo(kar(P[0], O[0], l), kar(P[1], O[1], l)); x.lineTo(...P); x.lineTo(kar(P[0], N[0], l), kar(P[1], N[1], l)); x.stroke(); } x.restore();
}
function cok(q, o = {}) { const { d, r, w = 2, a = 1 } = o; if (a <= .003) return; x.save(); x.globalAlpha *= a; x.beginPath(); q.forEach((p, i) => i ? x.lineTo(...p) : x.moveTo(...p)); x.closePath(); if (d) { x.fillStyle = d; x.fill(); } if (r) { x.strokeStyle = r; x.lineWidth = w; x.lineJoin = "round"; x.stroke(); } x.restore(); }
function tik(X, Y, s, p, r = YES, a = 1, w) { if (p <= 0) return; cizgi([[X, Y - s * .32], [X + s * .32, Y], [X + s * .92, Y - s * .72]], { r, w: w || s * .15, p: y3(kis(p, 0, 1)), a, g: 8, uc: "round" }); }
function carpi(X, Y, s, p, r = TUR, a = 1) { if (p <= 0) return; cizgi([[X, Y - s * .7], [X + s * .7, Y]], { r, w: s * .15, p: or(p, 0, .5), a, uc: "round", g: 8 }); cizgi([[X + s * .7, Y - s * .7], [X, Y]], { r, w: s * .15, p: or(p, .5, 1), a, uc: "round", g: 8 }); }
function okundu(X, Y, kod, p, a = 1, b = 46) { if (p <= 0) return; tik(X, Y - 2, b * .8, or(p, 0, .6), YES, a); yaz(kod, X + b * .98 + 6 * (1 - cik(p)), Y, { b, w: 600, a: a * cik(or(p, .2, .9)), g: 14 }); }
function karart(yon, o = {}) { const { a = .7, k = 900 } = o; if (a <= .003) return; let g; if (yon === "sol") g = x.createLinearGradient(0, 0, k, 0); else if (yon === "sag") g = x.createLinearGradient(W, 0, W - k, 0); else if (yon === "alt") g = x.createLinearGradient(0, H, 0, H - k); else g = x.createLinearGradient(0, 0, 0, k); for (let i = 0; i <= 8; i++) { const u = i / 8; g.addColorStop(u, `rgba(9,11,14,${a * (1 - y3(u))})`); } x.fillStyle = g; x.fillRect(0, 0, W, H); }
function leke(X, Y, R, a) { if (a <= .003) return; const g = x.createRadialGradient(X, Y, 0, X, Y, R); for (let i = 0; i <= 8; i++) { const u = i / 8; g.addColorStop(u, `rgba(9,11,14,${a * (1 - y3(u))})`); } x.fillStyle = g; x.fillRect(X - R, Y - R, 2 * R, 2 * R); }
function bolum(t, t0, no, ad, sure = 3.6) { const a = pen(t, t0 + .2, t0 + .2 + sure, .5, .5); if (a <= 0) return; const u = cik(or(t, t0 + .2, t0 + .9)); leke(230, 96, 520, .74 * a); yaz(no, 96, 116, { b: 42, w: 700, r: TUR, a, ara: 1, g: 14 }); yaz(ad, 96 + 54 + 14 * (1 - u), 116, { b: 42, w: 600, a: a * u, g: 14 }); }
function hiz(s, a, X = 1824, Y = 116) { yaz(s, X, Y, { b: 38, w: 600, h: "right", a: a * .9, g: 14 }); }
// ---- altyazı ----
const GIZLI = new Set(["s3b", "s10b"]);      // bu satırlar ekranda büyük yazıyla zaten var
function altyazi(t) {
  let g = 0; for (const A of V.alt) if (!GIZLI.has(A.id)) g = Math.max(g, or(t, A.ac - .35, A.ac + .1) * (1 - or(t, A.kap - .05, A.kap + .4))); karart("alt", { a: .66 * g, k: 380 });
  const A = V.alt.find(A => t >= A.ac && t < A.kap); if (!A || GIZLI.has(A.id)) return; const a = cik(or(t, A.ac, A.ac + .2)) * (1 - or(t, A.kap - .1, A.kap)), B = 50, S = 62, yk = 8 * (1 - cik(or(t, A.ac, A.ac + .25)));
  A.s.forEach((L, i) => { const y = 984 - (A.s.length - 1 - i) * S + yk; x.save(); x.font = `600 ${B}px Barlow`; x.textBaseline = "alphabetic"; const bos = x.measureText(" ").width, en = L.map(w => x.measureText(w[0]).width); let X = 960 - (en.reduce((p, q) => p + q, 0) + bos * (L.length - 1)) / 2; L.forEach((w, j) => { const u = y3(or(t, w[1] - .08, w[1] + .10)); x.globalAlpha = a * kar(.46, 1, u); x.shadowColor = "rgba(5,7,10,.9)"; x.shadowBlur = 12; x.fillStyle = w[3] && u > .02 ? karisim(BEY, "#ff9a3d", u) : BEY; x.fillText(w[0], X, y); X += en[j] + bos; }); x.restore(); });
}
function karisim(a, b, u) { const h = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)), A = h(a), B = h(b); return `rgb(${A.map((v, i) => Math.round(kar(v, B[i], u))).join(",")})`; }
// ---- görüntü yükleme ----
const Y_ = "../../var.nosync/tanitim/", d4 = i => String(i).padStart(4, "0"), d5 = i => String(i).padStart(5, "0"), BEL = new Map(), EKSIK = [];
function gor(s) { let g = BEL.get(s); if (!g) { g = new Image(); g.src = Y_ + s; g.soz = g.decode().then(() => { g.tamam = 1; }, () => { console.error("yok " + s); g.tamam = g.bozuk = 1; }); BEL.set(s, g); if (BEL.size > 60) BEL.delete(BEL.keys().next().value); } if (!g.tamam) EKSIK.push(g); return g; }
function resim(s, a = 1, o) { const g = gor(s); if (g.bozuk || !g.tamam) return; x.save(); x.globalAlpha *= a; x.imageSmoothingQuality = "high"; if (o) x.drawImage(g, ...o); else x.drawImage(g, 0, 0, W, H); x.restore(); }
