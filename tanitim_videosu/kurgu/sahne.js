// Sahneler: her biri küresel zamana (sn) göre arka planı, artırılmış gerçeklik çizimlerini ve yazıları çizer.
const F = (t, o, n) => kis(Math.round((t - o) * 30), 0, n), G5 = (t, a, b) => d5(kis(Math.round(t * 30), a, b));
const A = {
  w1: t => resim(`arka/w1/${d4(F(t, 0, 510))}.jpg`), w2: t => resim(`arka/w2/${d4(F(t, 16.75, 220))}.jpg`), w3b: t => resim(`arka/w3b/${d4(F(t, 23.2, 171))}.jpg`), s3h: t => resim(`arka/s3h/${G5(t, 864, 995)}.jpg`), s34: t => resim(`arka/s34/${G5(t, 948, 1146)}.jpg`),
  w4n: t => resim(`render/w4n/${d4(F(t, 35.4, 85))}.jpg`), w4k: t => resim(`render/w4k/${d4(F(t, 35.4, 1047))}.jpg`), s5: t => resim(`arka/s5/${G5(t, 2070, 2418)}.jpg`), s5b: t => resim(`arka/s5b/${G5(t, 2388, 2547)}.jpg`),
  s6: t => resim(`arka/s6/${G5(t, 2681, 2948)}.jpg`), s7: t => resim(`arka/s7/${G5(t, 2922, 3180)}.jpg`), w8: t => resim(`render/w8/${d4(F(t, 105.4, 380))}.jpg`), w9: t => resim(`render/w9/${d4(F(t, 117.8, 476))}.jpg`),
  w10: t => { const s = 1 + .06 * y3(or(t, 142.4, 149.2)); resim(`arka/w10/${d4(F(t, 133.6, 270))}.jpg`, 1, [960 - 960 * s, 540 - 540 * s, W * s, H * s]); },
  kab4: t => { const s = 1.0 + .05 * y3(or(t, 84.2, 89.8)); resim(`arka/kab4/${d4(1 + F(t, 84.2, 171))}.jpg`, 1, [960 - 960 * s, 560 - 560 * s, W * s, H * s]); }
};
// ---- geçişler ----
function erit(t, a, b, P, Q) { const u = y3(or(t, a, b)); if (u < 1) P(t); if (u > 0) { x.save(); x.globalAlpha = u; Q(t); x.restore(); } }
function tara(yon, v, a = 1) {   // ışık çizgisi: 'x' dikey çizgi, 'y' yatay çizgi
  if (a <= .003) return; x.save(); x.globalAlpha = a; const g = yon === "x" ? x.createLinearGradient(v - 90, 0, v + 90, 0) : x.createLinearGradient(0, v - 90, 0, v + 90); g.addColorStop(0, "rgba(245,130,32,0)"); g.addColorStop(.5, "rgba(245,130,32,.30)"); g.addColorStop(1, "rgba(245,130,32,0)"); x.fillStyle = g; x.fillRect(0, 0, W, H); x.fillStyle = "#ffb067"; if (yon === "x") x.fillRect(v - 1.5, 0, 3, H); else x.fillRect(0, v - 1.5, W, 3); x.restore();
}
function kirp(rx, ry, rw, rh, f, t) { if (rw <= 0 || rh <= 0) return; x.save(); x.beginPath(); x.rect(rx, ry, rw, rh); x.clip(); f(t); x.restore(); }
// ---- 1: sorun ----
function s1(t) {
  if (t < 2.7 || t > 17.1) return; const L = V.w1[F(t, 0, 510)], g = 1 - or(t, 16.2, 16.8);
  for (const b of L) {
    const no = b[0], z = b[9], yak = 1 - y3(or(z, 9, 15)); if (yak <= .01) continue; const q = [[b[1], b[2]], [b[3], b[4]], [b[5], b[6]], [b[7], b[8]]], h = has(no), t0 = 2.9 + z * .12 + has(no + 9) * .4, p = or(t, t0, t0 + .5), tw = h < .65 ? (h < .17 ? 7.7 + has(no + 5) * 1.0 : 13.45 + has(no + 5) * .8) : 99, w = y3(or(t, tw, tw + .35));
    if (w > 0) cok(q, { d: "#ff7a10", a: .50 * w * g * yak }); kose(q, { r: w > .02 ? karisim(BEY, "#ff8a2a", w) : BEY, w: kar(3.2, 1.6, or(z, 3, 11)), l: .2, g: 1.0, p, a: g * yak * (w > 0 ? 1 : .85) * (1 - .55 * or(t, 9.2, 9.8) * (w > 0 ? 0 : 1)) });
    const X = Math.max(q[3][0], q[0][0]) + 14, Y = Math.max(q[3][1], q[2][1]) + 40; if (z < 5.6 && X > 20 && X < 1840 && Y > 60 && Y < 900 && q[2][0] - q[3][0] > 104) { const a = g * p * (1 - or(z, 4.8, 5.6)) * (1 - or(t, 9.0, 9.5)); if (w > .02) carpi(X, Y - 3, 22, w, "#fff", a); else tik(X, Y - 4, 20, or(t, t0 + .4, t0 + .8), YES, a); yaz(V.w1kod[no], X + 30, Y, { b: 30, w: 600, a: a * or(t, t0 + .3, t0 + .7), g: 9 }); }
  }
  const a1 = pen(t, 9.35, 13.38, .35, .15), a2 = pen(t, 13.42, 16.75, .3, .4); karart("ust", { a: .72 * Math.max(a1, a2), k: 760 });
  if (a1 > 0) { const u = cik(or(t, 9.4, 11.7)), n = Math.round(370000 * u / 10) * 10; yaz(n.toLocaleString("en-US"), 960, 330 + 14 * (1 - cik(or(t, 9.35, 9.9))), { b: 190, w: 800, f: "Archivo", h: "center", a: a1, ara: -5, g: 26 }); yaz("stock records checked in one study", 960, 398, { b: 46, w: 500, h: "center", a: a1 * or(t, 9.7, 10.2), g: 14 }); }
  if (a2 > 0) { const s = 1 + .035 * or(t, 13.42, 16.8) + .10 * (1 - cik(or(t, 13.42, 13.85))); x.save(); x.translate(960, 330); x.scale(s, s); yaz("65%", 0, 0, { b: 300, w: 800, f: "Archivo", h: "center", a: a2, r: "#ff9440", ara: -10, g: 30 }); x.restore(); yaz("did not match the shelf", 960, 412, { b: 52, w: 600, h: "center", a: a2 * or(t, 13.7, 14.2), g: 14 }); yaz("DeHoratius and Raman, Management Science, 2008", 960, 458, { b: 30, w: 500, h: "center", a: a2 * .74 * or(t, 14.0, 14.5), g: 12 }); }
}
// ---- 2: elle sayım ----
const S2T = [18.75, 19.3, 19.85, 20.4, 20.95, 21.5, 22.05, 22.6], S2L = [101, 102, 121, 122, 123, 127, 128, 129];   // etiketler soldan sağa, raf raf
const s2yer = (t, no) => { const f = (t - 16.75) * 30, i = kis(Math.floor(f), 0, 219), a = V.w2[i].find(b => b[0] === no), b = V.w2[i + 1].find(b => b[0] === no); if (!a || !b) return a || b || null; const u = kis(f - i, 0, 1); return a.map((v, j) => j ? kar(v, b[j], u) : v); };
const kare = (X, Y, r) => [[X - r, Y + r * 1.22], [X + r, Y + r * 1.22], [X + r, Y - r * 1.22], [X - r, Y - r * 1.22]];
function s2(t) {
  if (t < 18.4 || t > 23.45) return; const Zm = t > 22.86 ? yakS2(t) : null; let k = 0; while (k + 1 < S2T.length && t >= S2T[k + 1]) k++; const u = y5(or(t, S2T[k], S2T[k] + .26)), g = or(t, 18.5, 18.8);
  for (let i = 0; i < k; i++) { const p = s2yer(t, S2L[i]); if (p) { const r = p[3] * .074, u = or(t, S2T[i + 1] - .12, S2T[i + 1] + .15), q = kare(p[1], p[2], r); cok(q, { d: YES, a: .22 * u * (1 - or(t, 22.84, 22.95)) }); cok(q, { r: YES, w: 3, a: .95 * u * (1 - or(t, 22.84, 22.95)) }); } }
  const b = s2yer(t, S2L[k]), a = k ? s2yer(t, S2L[k - 1]) || b : b; if (!b) return; let X = kar(a[1], b[1], u), Y = kar(a[2], b[2], u), r = kar(a[3], b[3], u) * .082; if (Zm) { X = Zm.X; Y = Zm.Y; r *= Zm.s; } kose(kare(X, Y, r), { w: 4, l: .3, g: 1.12, a: g, p: or(t, 18.5, 18.9) }); yaz(`${k + 1} of ${V.w2say}`, X + r * 1.12 + 18, Y - r * .9 + 18, { b: 40, w: 600, a: g * (1 - or(t, 22.86, 22.98)), g: 14 });
}
function yakS2(t) { const p = s2yer(Math.min(t, 23.6), S2L[S2L.length - 1]), q = V.w3b[0], hx = (q[0][0] + q[1][0]) / 2, hy = (q[0][1] + q[2][1]) / 2, Sm = (q[0][1] - q[2][1]) / (.125 * p[3]), s = Math.exp(Math.log(Sm) * Math.pow(or(t, 22.86, 23.44), 2.1)), u = y3(or(t, 22.86, 23.30)), sin = (o, L) => Math.min(0, Math.max(L - L * s, o)); return { s, X: sin(kar(p[1], hx, u) - p[1] * s, W) + p[1] * s, Y: sin(kar(p[2], hy, u) - p[2] * s, H) + p[2] * s, p }; }   // görüntünün kenarı kadraja girmesin
function yakinS2(t) { const N = t > 22.95 ? 22 : 1; for (let i = 0; i < N; i++) { const z = yakS2(t + (N > 1 ? (i / (N - 1) - .5) * .030 : 0)); resim(`arka/w2/${d4(F(t, 16.75, 220))}.jpg`, 1 / (i + 1), [z.X - z.p[1] * z.s, z.Y - z.p[2] * z.s, W * z.s, H * z.s]); } }   // son etikete çarpma yakınlaşması
// ---- 3: tanışma ----
const MRK = { x: 132, y: 470, b: 158 };
function s3(t) {
  if (t > 23.4 && t < 26.6) { const q = V.w3b[F(t, 23.2, 171)], a = pen(t, 23.42, 26.4, .2, .5), g = y3(or(t, 24.25, 24.5)), h = q[0][1] - q[2][1]; kose(q, { r: karisim(BEY, YES, g), w: kar(3, 7, or(h, 60, 700)), l: .16, g: 1.10, a }); if (g > 0) okundu(Math.max(q[1][0], q[2][0]) + h * .10 + 14, q[2][1] + kar(20, 60, or(h, 80, 700)), "KL-2", or(t, 24.3, 24.8), a, kis(h * .12, 40, 84)); }
  if (t < 28.0 || t > 36.6) return; const a = pen(t, 28.05, 36.45, .4, .5), { x: X, y: Y, b } = MRK, o = { b, w: 800, f: "Archivo", ara: -4, g: 22 }, wD = gen("Depo", b, 800, "Archivo", -4), bir = y5(or(t, 31.85, 32.55)), bos = 74 * (1 - bir); karart("sol", { a: .62 * a, k: 1080 });
  const p1 = cik(or(t, 28.1, 28.6)), p2 = cik(or(t, 30.0, 30.5)); yaz("Depo", X, Y + 22 * (1 - p1), { ...o, a: a * p1 }); yaz("Göz", X + wD + bos + 2, Y + 22 * (1 - p2), { ...o, a: a * p2, r: karisim(BEY, "#ff8f38", y3(or(t, 32.5, 33.0))) });
  const c = 1 - bir; if (c > 0) { const m1 = cik(or(t, 28.85, 29.3)), m2 = cik(or(t, 30.85, 31.3)); cizgi([[X + 6, Y + 38], [X + 6, Y + 74]], { r: TUR, w: 4, p: m1, a: c * a }); yaz("warehouse", X + 24, Y + 78, { b: 58, w: 500, a: c * a * m1, g: 14 }); const X2 = X + wD + bos; cizgi([[X2 + 6, Y + 38], [X2 + 6, Y + 74]], { r: TUR, w: 4, p: m2, a: c * a }); yaz("eye", X2 + 24, Y + 78, { b: 58, w: 500, a: c * a * m2, g: 14 }); }
  yaz("A robot that counts warehouse stock", X + 6, Y + 78, { b: 50, w: 500, a: a * cik(or(t, 33.1, 33.6)), g: 14 });
  const e = pen(t, 30.3, 31.95, .35, .4); if (e > 0) { const z = iz(V.k137, [-.08, -.236, 2.585], yak3(t)); nokta(z[0], z[1], { r: TUR, y: 6, h: 44, a: e, p: or(t, 30.3, 30.7) }); }
}
const yum = u => { u = kis(u, 0, 1); return 6 * u ** 5 - 15 * u ** 4 + 10 * u ** 3; };
function yak3(t) { const d = .075 * yum((t - 28.6) / 6) * (1 - yum((t - 35.4) / .9)), s0 = yum((t - 35.4) / 1.7), s = Math.max(s0, 1 - (1 - d) * (1 - s0)), z = 1 + .6 * s, f = s * 1.6 / z, cx = 1920 + 10 * f, cy = 1080 + 405 * f; return (u, v) => [960 + (2 * u - cx) * z / 2, 540 + (2 * v - cy) * z / 2]; }
function iz(k, P, M) { const R = k.R, a = R[0][0] * P[0] + R[0][1] * P[1] + R[0][2] * P[2] + k.t[0], b = R[1][0] * P[0] + R[1][1] * P[1] + R[1][2] * P[2] + k.t[1], c = R[2][0] * P[0] + R[2][1] * P[1] + R[2][2] * P[2] + k.t[2], u = 960 + k.f * a / c, v = 540 + k.f * b / c; return M ? [...M(u, v), c] : [u, v, c]; }
// ---- 4: robotun içi ----
function iz4(t, p, kay = 1, el = 0) { const i = F(t, 35.4, 1047), P = V.s4P[i], X = p[0] + kay * V.s4X[i], Y = p[1], Z = p[2] + el * V.s4E[i], c = P[8] * X + P[9] * Y + P[10] * Z + P[11]; return [(P[0] * X + P[1] * Y + P[2] * Z + P[3]) / c, (P[4] * X + P[5] * Y + P[6] * Z + P[7]) / c, c]; }
function c4(t, a, b, p, o, el = 0, kay = 1) { const al = pen(t, a, b, .01, .35); if (al <= 0) return; const q = iz4(t, p, kay, el); cagri(q[0], q[1], { ...o, a: al, p: or(t, a, a + .75) }); }
function s4(t) {
  if (t < 37.4 || t > 72.4) return;
  c4(t, 38.25, 43.25, [.110, -.045, .600], { dx: 150, dy: -170, b: "LiDAR", s: "270° view, 30 m range" });
  { const a = pen(t, 44.75, 46.7, .4, .3); if (a > 0) { const q = iz4(t, [-1.10, .05, .02]); yaz("Blind spot", q[0] + 30, q[1] - 6, { b: 74, w: 700, h: "center", a, g: 20 }); yaz("90° behind the mast", q[0] + 30, q[1] + 42, { b: 40, w: 500, h: "center", a: a * or(t, 45.15, 45.5), g: 14 }); } }
  c4(t, 47.35, 50.1, [-.18, .02, .20], { dx: -190, dy: 130, b: "Reverse: slow", s: "0.15 m/s at most", r: BEY });
  c4(t, 51.3, 54.45, [.118, -.035, .424], { dx: 120, dy: -215, b: "Depth camera", s: "sees the floor ahead" });
  { const a = pen(t, 52.6, 55.4, .01, .35); if (a > 0) { const q = iz4(t, [1.28, .10, .13], 0); cagri(q[0], q[1], { dx: -110, dy: -165, b: "Low obstacle", s: "under the laser", a, p: or(t, 52.6, 53.3), rb: "#ffa75e", r: "#ffa75e" }); } }
  c4(t, 56.65, 59.0, [-.10, -.02, .262], { dx: 250, dy: -150, b: "NVIDIA Jetson Orin Nano", s: "mapping, navigation, label reading" });
  if (t > 59.0 && t < 62.4) { const a = pen(t, 59.95, 62.0, .01, .3); [[-.119, "Istanbul", 60.0, -96, 84], [-.033, "our advisor", 60.35, -20, 138], [.106, "YTU founded", 60.7, 60, 84]].forEach(([y, m, t0, kx, ky]) => { const q = iz4(t, [.325, y, .108]), p = or(t, t0, t0 + .5), B = [q[0] + kx, q[1] + ky]; cizgi([[q[0], q[1] + 14], B], { a, p: y3(p), w: 2.5, g: 8 }); yaz(m, B[0], B[1] + 44, { b: 48, w: 600, h: "center", a: a * or(p, .4, 1), g: 16 }); }); }
  c4(t, 62.75, 64.35, [-.08, -.236, 2.018], { dx: -150, dy: 40, b: "Label camera" }, 1);
  c4(t, 64.95, 66.3, [-.136, .12, .640], { dx: 150, dy: -120, b: "Geared motor", s: "winds the drum" });
  if (t > 66.0 && t < 67.4) { const X = .050, Y = .052, i = F(t, 35.4, 1047), P = V.s4P[i], X_ = X + V.s4X[i], v = 430, Z = (v * (P[8] * X_ + P[9] * Y + P[11]) - (P[4] * X_ + P[5] * Y + P[7])) / (P[6] - v * P[10]); c4(t, 66.05, 67.1, [X, Y, Z], { dx: SAG * 170, dy: -70, b: "Rope", s: "pulls the mast up" }); }
  c4(t, 67.4, 68.8, [.050, .058, 1.804], { dx: SAG * 230, dy: -110, b: "Pulley", s: "turns pull into lift" });
}
const SAG = -1;
// yükseklik cetveli: 4. sahnenin sonundan gerçek çekime kesintisiz geçer
function cetvel(t) {
  const a = pen(t, 69.15, 72.15, .35, .45); if (a <= 0) return; const u = y5(or(t, 69.31, 70.2)), i5 = F(t, 69.0, V.s5.kaynak.length - 1), zg = direk(V.s5.kaynak[i5]), zs = 2.018 + V.s4E[F(t, 35.4, 1047)], ys = H * (1 - u);
  const K34 = p => { const c = V.s5.kam[i5]; return iz(V.k34, p, (m, n) => [960 + (2 * m - c[0]) * c[2] / 2, 540 + (2 * n - c[1]) * c[2] / 2]); };
  const ciz = (P, z) => { const n = P([0, 0, 0]), sag = .44, Q = h => { const q = P([-.02, .05, h]); return [q[0] + sag * V.k34.f / 5.2, q[1]]; }, p = cik(or(t, 69.15, 69.8)); cizgi([Q(0), Q(z)], { w: 3, a, p, g: 8 }); for (let h = 0; h <= z + .01; h += .5) { const q = Q(h), L = h % 1 ? 12 : 24; cizgi([q, [q[0] + L, q[1]]], { w: 3, a: a * p, g: 6 }); if (h % 1 === 0 && h && h < 3) yaz(`${h} m`, q[0] + 36, q[1] + 12, { b: 34, w: 500, a: a * p * .85, g: 10 }); } const q = Q(z); cizgi([[q[0] - 74, q[1]], [q[0] + 24, q[1]]], { r: TUR, w: 4, a: a * p, g: 6 }); yaz(`${z.toFixed(1)} m`, q[0] + 38, q[1] + 20, { b: 76, w: 700, a: a * p, r: "#ffa04a", g: 16 }); };
  if (u < 1) kirp(0, 0, W, ys, () => ciz(p => iz4(t, p), zs), t); if (u > 0) kirp(0, ys, W, H - ys, () => ciz(K34, zg), t);
}
function direk(ts) { const T = V.direk.t, Z = V.direk.z; if (ts <= 36.4) return 3.13; let i = 0; while (i < T.length - 2 && T[i + 1] < ts) i++; return kar(Z[i], Z[i + 1], or(ts, T[i], T[i + 1])); }
// ---- 5: rafta okuma ----
const e5 = (t, X, Y) => { const c = V.s5.kam[F(t, 69, V.s5.kam.length - 1)]; return [960 + (X - c[0]) * c[2] / 2, 540 + (Y - c[1]) * c[2] / 2, c[2] / 2]; };
function pencere(t, a, src, kes, kod, p, X = 1290, Y = 612, w = 500, hh = 268, bas = "Label camera") {
  if (a <= .003) return; const s = kar(.94, 1, cik(a)); x.save(); x.globalAlpha = a; x.translate(X + w / 2, Y + hh / 2); x.scale(s, s); x.translate(-w / 2, -hh / 2); x.shadowColor = "rgba(0,0,0,.55)"; x.shadowBlur = 34; x.fillStyle = "#0c0e11"; x.fillRect(0, 0, w, hh); x.shadowBlur = 0; const g = gor(src); if (g.naturalWidth) { x.beginPath(); x.rect(0, 0, w, hh); x.clip(); x.imageSmoothingQuality = "high"; x.filter = "contrast(1.18) brightness(1.06)"; x.drawImage(g, ...kes, 0, 0, w, hh); x.filter = "none"; } x.restore();
  yaz(bas, X, Y - 16, { b: 34, w: 600, a: a * .92, g: 12 }); if (p > 0) okundu(X + w - gen(kod, 46) - 58, Y - 14, kod, p, a, 46);
}
const p1 = ts => `klip/pip1/${d4(kis(Math.round((ts - 35.5) * 10) + 1, 1, 719))}.jpg`, p2 = ts => `klip/pip2/${d4(kis(Math.round((ts - 148) * 15) + 1, 1, 344))}.jpg`;
function isin(L, q, a, r = "#ffb067") { if (a <= .003) return; x.save(); x.globalAlpha = a; for (let i = 0; i < 4; i++) { const g = x.createLinearGradient(L[0], L[1], q[i][0], q[i][1]); g.addColorStop(0, "rgba(255,176,103,.36)"); g.addColorStop(1, "rgba(255,176,103,.07)"); x.fillStyle = g; x.beginPath(); x.moveTo(...L); x.lineTo(...q[i]); x.lineTo(...q[(i + 1) % 4]); x.closePath(); x.fill(); } x.restore(); for (let i = 0; i < 4; i++) cizgi([L, q[i]], { r, w: 1.6, a: a * .75 }); }
function s5(t) {
  if (t > 69.9 && t < 72.1) hiz("Speed ×23", pen(t, 70.15, 71.95, .3, .3)); if (t > 76.15 && t < 77.75) hiz("Speed ×43", pen(t, 76.2, 77.7, .25, .2));
  const oku = (a, b, tg, X, Y, kx, ky, kod, ts) => { const g = pen(t, a, b, .3, .3); if (g <= 0) return; const e = e5(t, X, Y), l = e5(t, kx, ky), r = 27 * e[2], y = y3(or(t, tg, tg + .2)), q = kare(e[0], e[1], r); isin([l[0], l[1]], q, g * .9 * (1 - .4 * y)); kose(q, { r: karisim(BEY, YES, y), w: 4.5, l: .3, g: 1.12, a: g, p: or(t, a, a + .35) }); okundu(e[0] + r * 1.3 + 14, e[1] - r * .6, kod, or(t, tg, tg + .5), g, 54); pencere(t, pen(t, a + .1, b, .35, .3), p1(ts), [204, 160, 246, 132], kod, or(t, tg, tg + .5)); };
  oku(74.05, 76.25, 74.55, 2280, 312, 2158, 318, "KL-2", 35.5 + (t - 72.02)); oku(77.55, 80.2, 78.0, 2283, 653, 2160, 668, "KL-4", 102.0 + (t - 77.62));
}
const e5b = (t, X, Y) => { const c = V.s5b.pencere[F(t, 79.6, V.s5b.pencere.length - 1)], s = 1920 / c[2]; return [960 + (X - c[0]) * s, 540 + (Y - c[1]) * s, s]; };
function s5b(t) {
  if (t < 80.2 || t > 84.7) return; if (t < 82.6) hiz("Speed ×6.5", pen(t, 80.55, 82.4, .3, .3)); const g = pen(t, 82.15, 84.6, .3, .35); if (g > 0) { const e = e5b(t, S5B[0], S5B[1]), r = 21 * e[2], y = y3(or(t, 82.7, 82.9)), q = kare(e[0], e[1], r); kose(q, { r: karisim(BEY, YES, y), w: 4.5, l: .3, g: 1.12, a: g, p: or(t, 82.15, 82.5) }); okundu(e[0] - r * 1.3 - 60 - gen("KL-3", 54), e[1] + 14, "KL-3", or(t, 82.7, 83.2), g, 54); pencere(t, pen(t, 82.25, 84.6, .35, .35), p2(162.0 + (t - 82.35) * 1.4), [236, 168, 240, 129], "KL-3", or(t, 82.7, 83.2)); }
}
const S5B = [1216, 180];
// ---- 5c: kayıt ----
function s5c(t) {
  if (t < 84.5 || t > 89.8) return; const g = pen(t, 84.9, 89.75, .6, .3), s = 1 + .05 * y3(or(t, 84.2, 89.8)), E = (X, Y) => [960 + (X - 960) * s, 560 + (Y - 560) * s]; x.save(); x.fillStyle = `rgba(9,11,14,${.50 * g})`; x.fillRect(0, 0, W, H); x.restore();
  { const a = pen(t, 84.75, 89.7, .4, .3); leke(230, 100, 480, .5 * a); yaz("The operator's screen", 96, 116, { b: 42, w: 600, a, g: 14 }); }
  const O = [["Picture", 86.15, [E(716, 612), E(1034, 612), E(1034, 748), E(716, 748)], 430], ["Place", 86.95, [E(398, 866), E(624, 820), E(594, 682), E(366, 715)], 960], ["Time", 87.75, [E(1430, 38), E(1504, 38), E(1504, 15), E(1430, 15)], 1490]];
  O.forEach(([ad, t0, q, X], i) => { const p = or(t, t0 - .12, t0 + .45), a = g * cik(p); if (a <= 0) return; const Yk = 178 + 18 * (1 - cik(p)), w = 420, h = 236; kose(q, { r: "#ffb067", w: 3, l: .2, g: 1.03, a, p });
    x.save(); x.globalAlpha = a; x.shadowColor = "rgba(0,0,0,.6)"; x.shadowBlur = 36; x.fillStyle = "#101317"; x.fillRect(X - w / 2, Yk, w, h); x.shadowBlur = 0; x.beginPath(); x.rect(X - w / 2, Yk, w, h); x.clip(); x.imageSmoothingQuality = "high";
    if (i === 0) { const im = gor(p1(103.6)); if (im.naturalWidth) { x.filter = "contrast(1.2) brightness(1.15)"; x.drawImage(im, 234, 184, 180, 101, X - w / 2, Yk, w, h); x.filter = "none"; } } else if (i === 1) { const im = gor(p2(150)); if (im.naturalWidth) x.drawImage(im, 262, 100, 270, 152, X - w / 2, Yk, w, h); } x.restore();
    if (i === 2) { const sn = Math.floor(kis(7.9 + (t - 84.2), 8, 13)); yaz(`02:15:${String(sn).padStart(2, "0")}`, X, Yk + h / 2 + 34, { b: 104, w: 600, h: "center", a, g: 0 }); }
    yaz(ad, X - w / 2, Yk + h + 60, { b: 58, w: 600, a, g: 14 }); yaz(["KL-4", "on the map", "to the second"][i], X + w / 2, Yk + h + 58, { b: 38, w: 500, h: "right", a: a * .82, g: 12 }); });
}
// ---- 6: buruşuk etiket ----
function s6(t) {
  if (t < 89.5 || t > 98.2) return; const k = V.s6[String(kis(Math.round(t * 30), 2681, 2948))]; if (t > 93.85 && t < 95.75) hiz("Speed ×2.4", pen(t, 93.95, 95.6, .25, .2));
  const D = [[89.62, 90.1, 91.30], [91.34, 91.65, 92.15], [92.2, 92.5, 93.75], [95.95, 96.38, 97.93]], d = D.find(z => t >= z[0] && t < z[2]); if (!d || !k || !k.q) return; const g = pen(t, d[0], d[2] + .05, .2, d === D[3] ? .2 : .1), y = y3(or(t, d[1], d[1] + .16)), q = k.q, X = Math.max(...q.map(p => p[0])), Y = Math.min(...q.map(p => p[1])), h = Math.max(...q.map(p => p[1])) - Y, son = d === D[3];
  kose(q, { r: karisim(BEY, YES, y), w: 8, l: .17, g: 1.13, a: g, p: or(t, d[0], d[0] + .3) }); if (y > 0) { const b = son ? 116 : 96, k0 = D.indexOf(d), yer = [[1566, 600], [452, 560], [1470, 420], [X + .30 * h + 34, Y + kar(-70, 260, or(h, 300, 520))]][k0]; okundu(yer[0], yer[1], k.kod, or(t, d[1], d[1] + .35), g, b); if (k0 === 2) { const u = 1.19, v = .60, N = i => q[0][i] + u * (q[1][i] - q[0][i]) + v * (q[3][i] - q[0][i]); cagri(N(0), N(1), { dx: 150, dy: 70, b: "Torn label", bb: 56, a: g, p: or(t, 92.62, 93.05), r: "#ffb067" }); } }
}
// ---- 7: insan önüne çıkınca durma ----
const OF = document.createElement("canvas"); OF.width = W; OF.height = H; const ox = OF.getContext("2d");
function iz7(p) { const s = V.s7, R = s.R, a = R[0][0] * p[0] + R[0][1] * p[1] + R[0][2] * p[2] + s.t[0], b = R[1][0] * p[0] + R[1][1] * p[1] + R[1][2] * p[2] + s.t[1], c = R[2][0] * p[0] + R[2][1] * p[1] + R[2][2] * p[2] + s.t[2]; return [s.f * a / c + 960, s.f * b / c + 540, c]; }
const ts7 = t => { const s = V.s7, f = t * 30 - s.n0, i = kis(Math.floor(f), 0, s.ts.length - 2); return [kar(s.ts[i], s.ts[i + 1], kis(f - i, 0, 1)), kar(s.konum[i], s.konum[i + 1], kis(f - i, 0, 1))]; };
function duvaraYaz(s, u0, u1, z0, r) {      // duvar düzlemine yazı; u0–u1: duvar boyunca metre. Saydamlık dışarıda verilir (dilimler üst üste biner)
  const p0 = V.s7.duvar.p, d = V.s7.duvar.d, b = 400, en = gen(s, b, 800, "Archivo", 0), ol = (u1 - u0) / en, hz = ol * b * .72, N = 150; x.save(); x.fillStyle = r; x.font = `800 ${b}px Archivo`;
  for (let i = 0; i < N; i++) { const P = (u, z) => iz7([p0[0] + d[0] * (u0 + u * en * ol), p0[1] + d[1] * (u0 + u * en * ol), z]), A0 = P(i / N, z0), A1 = P((i + 1) / N, z0), B0 = P(i / N, z0 + hz); x.save(); x.transform((A1[0] - A0[0]) / (en / N), (A1[1] - A0[1]) / (en / N), (A0[0] - B0[0]) / (b * .72), (A0[1] - B0[1]) / (b * .72), A0[0], A0[1]); x.beginPath(); x.rect(-4, -b, en / N + 8, b * 1.3); x.clip(); x.fillText(s, -i / N * en, 0); x.restore(); } x.restore();
}
function maskele(mas) { if (!mas.tamam || mas.bozuk) return; ox.save(); ox.globalCompositeOperation = "destination-out"; ox.drawImage(mas, 0, 0, W, H); ox.restore(); }
function s7(t) {
  if (t < 97.8 || t > 105.95) return; const [ts, kx] = ts7(t), g = pen(t, 98.15, 105.5, .6, .4), dur = y3(or(ts, 334.45, 334.60)) * (1 - y3(or(ts, 336.30, 336.55))), n = d5(kis(Math.round(t * 30), 2922, 3180)), mas = gor(`arka/s7m/${n}.png`), ana = x;
  // duvardaki dev yazı: duvarın ışığını alsın diye çarpılarak bindirilir
  const aS = y3(or(ts, 334.48, 334.62)) * (1 - y3(or(ts, 336.15, 336.4))), aG = y3(or(ts, 336.42, 336.62)) * (1 - or(t, 104.7, 105.1));
  if (aS + aG > .003) { ox.clearRect(0, 0, W, H); x = ox; if (aS > aG) duvaraYaz("STOP", .27, 3.18, .70, "#ff3a22"); else duvaraYaz("GO", 1.30, 2.82, .70, "#22b45c"); x = ana; maskele(mas); x.save(); x.globalAlpha = Math.max(aS, aG); x.globalCompositeOperation = "multiply"; x.drawImage(OF, 0, 0); x.restore(); }
  // yerdeki güvenlik alanı ve robotun gözünden pencere: insanın arkasında kalır
  ox.clearRect(0, 0, W, H); x = ox; const fan = (r0, r1, d, a, c) => { const P = [], Q = [], th = 78; for (let i = -th; i <= th; i += 3) { const s = i * Math.PI / 180; P.push(iz7([kx + .33 + r1 * Math.cos(s), (.20 + r1) * Math.sin(s), 0])); Q.push(iz7([kx + .33 + r0 * Math.cos(s), (.20 + r0) * Math.sin(s), 0])); } cok([...P, ...Q.reverse()].map(p => [p[0], p[1]]), { d, a }); cizgi(P.map(p => [p[0], p[1]]), { r: c, w: 5, a: Math.min(1, a * 2.6) }); };
  fan(.25, .9, "#ff9a3d", g * kar(.36, .18, dur), "#ffab5c"); fan(0, .25, KIR, g * kar(.42, .80, dur), "#ff6a52");
  const e = pen(t, 98.5, 105.2, .4, .4); if (e > 0) { const lk = kis(Math.round((ts - 330.7) * 30) + 1, 1, 256); pencere(t, e, `arka/kab7/${d4(lk)}.jpg`, [380, 0, 1160, 580], "", 0, 1318, 100, 520, 260, "What the robot sees"); }
  x = ana; maskele(mas); x.drawImage(OF, 0, 0); hiz("Real time", pen(t, 98.6, 104.4, .4, .3), 1824, 410);
}
// ---- 8: harita ve otonom tur ----
function izM(K, p) { const M = K.M, a = M[0][0] * p[0] + M[0][1] * p[1] + M[0][2] * p[2] + M[0][3], b = M[1][0] * p[0] + M[1][1] * p[1] + M[1][2] * p[2] + M[1][3], c = -(M[2][0] * p[0] + M[2][1] * p[1] + M[2][2] * p[2] + M[2][3]); return [960 + K.f * a / c, 540 - K.f * b / c, c]; }
function bilgi(t, a, b, B, S, o = {}) { const g = pen(t, a, b, .45, .4); if (g <= 0) return; const X = o.x ?? 1824, Y = o.y ?? 170, h = o.h || "right", u = 14 * (1 - cik(or(t, a, a + .5))); leke(h === "right" ? X - 190 : X + 190, Y - 10, 560, .55 * g); yaz(B, X, Y + u, { b: o.b || 104, w: 700, h, a: g, g: 16, r: o.r || BEY }); [].concat(S).forEach((s, i) => yaz(s, X, Y + 50 + 44 * i + u, { b: 40, w: 500, h, a: g * .88 * or(t, a + .25, a + .7), g: 14 })); }
function s8(t) {
  if (t < 105.6 || t > 118.1) return; const i = F(t, 105.4, 380), K = V.w8.K[i], P = V.w8.poz[i];
  bilgi(t, 106.9, 109.1, "77 m", ["mapped in one drive", "with the robot's own LiDAR"]);
  bilgi(t, 109.55, 112.45, "1.7 and 4.2 cm", ["position error, measured", "on the robot"]); bilgi(t, 113.4, 117.5, "30 Nov 2026", ["first tour on its own,", "on the real robot"], { b: 84, x: 96, y: 860 - 88, h: "left" });
  yaz("Animation on the robot's real map", 1824, 984, { b: 30, w: 500, h: "right", a: .72 * pen(t, 106.6, 117.5, .5, .4), g: 12 });
  if (t > 115.4) { const p = V.w8.okunan.p, q = izM(K, p), a = pen(t, 115.75, 117.75, .3, .3); okundu(q[0] - 46, q[1] - 130, "Label read", or(t, 116.0, 116.5), a, 54); }
}
// ---- 9: dijital ikiz ----
function s9(t) {
  if (t < 117.9 || t > 133.8) return; const K = V.w9.K[F(t, 117.8, 476)], y = V.w9.koliler.find(k => k.yanlis);
  if (y) { const a = pen(t, 122.85, 125.0, .01, .35); if (a > 0) { const q = y.on.map(p => izM(K, p)), ux = (q[2][0] + q[3][0]) / 2, uy = (q[2][1] + q[3][1]) / 2; cagri(ux, uy, { dx: 170, dy: -210, b: "Wrong bin", s: "belongs in A01-3-1", bb: 64, sb: 42, a, p: or(t, 122.85, 123.5), rb: "#ffa04a", r: "#ffb067" }); } }
  const s = pen(t, 125.5, 133.45, .4, .3); yaz("Simulation", 1824, 116, { b: 42, w: 600, h: "right", a: s * .9, g: 14 });
  const n1 = Math.round(20 * y3(or(t, 126.3, 128.1))), n2 = Math.round(140 * y3(or(t, 130.0, 131.9)));
  const g1 = pen(t, 126.2, 133.4, .4, .3), g2 = pen(t, 129.9, 133.4, .4, .3); if (g1 > 0) { karart("ust", { a: .5 * g1, k: 420 }); yaz(`${n1} / 20`, 96, 158, { b: 128, w: 700, a: g1, g: 16 }); yaz("tours, no collision", 100, 208, { b: 44, w: 500, a: g1 * .88, g: 14 }); }
  if (g2 > 0) { yaz(`${n2} / 140`, 560, 158, { b: 128, w: 700, a: g2, r: "#ffa04a", g: 16 }); yaz("changed bins found", 564, 208, { b: 44, w: 500, a: g2 * .88, g: 14 }); }
}
// ---- 10: gece ve kapanış ----
function s10(t) {
  if (t < 139.2) return; const g = y3(or(t, 139.3, 140.3)), son = 1 - y3(or(t, 148.4, 149.0)), Y = 440; x.save(); x.fillStyle = `rgba(11,13,17,${.80 * g})`; x.fillRect(0, 0, W, H); x.restore(); const b = 214, o = { b, w: 800, f: "Archivo", ara: -6, g: 0 }, w1 = gen("Depo", b, 800, "Archivo", -6), w2 = gen("Göz", b, 800, "Archivo", -6), X = 960 - (w1 + w2) / 2, p = cik(or(t, 140.3, 140.95)), k = 1.04 - .04 * cik(or(t, 140.3, 141.6)); if (p <= 0) return;
  x.save(); x.translate(960, Y); x.scale(k, k); x.translate(-960, -Y); yaz("Depo", X, Y, { ...o, a: p * son }); yaz("Göz", X + w1, Y, { ...o, a: p * son, r: "#ff8f38" }); x.restore(); yaz("The eye of the warehouse", 960, Y + 92, { b: 66, w: 500, h: "center", a: cik(or(t, 141.35, 141.95)) * son, g: 0 });
  const e = cik(or(t, 143.2, 143.9)) * son, y = 730 + 12 * (1 - cik(or(t, 143.2, 143.9))); if (e <= 0) return; const im = gor("veri/ytu.png"); if (im.naturalWidth) { x.save(); x.globalAlpha = e; x.drawImage(im, 500, y - 62, 150, 150); x.restore(); }
  yaz("Emre Erçin, Ömerhan Sancak", 690, y, { b: 48, w: 600, a: e, g: 0 }); yaz("Advisor: Asst. Prof. Dr. Furkan Çakmak", 690, y + 46, { b: 38, w: 500, a: e * .86, g: 0 }); yaz("Yıldız Technical University, Computer Engineering", 690, y + 88, { b: 38, w: 500, a: e * .86, g: 0 });
}
// ---- hepsi ----
function ciz(t) {
  x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.fillStyle = "#0b0d10"; x.fillRect(0, 0, W, H);
  if (t < 17.1) erit(t, 16.75, 17.1, A.w1, A.w2); else if (t < 22.86) A.w2(t); else if (t < 23.52) { const u = y3(or(t, 23.24, 23.46)); if (u < 1) yakinS2(t); if (u > 0) { x.save(); x.globalAlpha = u; A.w3b(t); x.restore(); } } else if (t < 28.9) erit(t, 28.8, 28.9, A.w3b, A.s3h);
  else if (t < 32.95) { const u = y5(or(t, 31.95, 32.95)); if (u <= 0) A.s3h(t); else { A.s3h(t); kirp(0, 0, W * u, H, A.s34, t); } }
  else if (t < 36.35) A.s34(t); else if (t < 37.75) { const a = H * y5(or(t, 36.35, 37.2)), b = H * y5(or(t, 36.9, 37.75)); A.s34(t); kirp(0, b, W, a - b, A.w4n, t); kirp(0, 0, W, b, A.w4k, t); }
  else if (t < 70.2) { const u = y5(or(t, 69.31, 70.2)); A.w4k(t); if (u > 0) kirp(0, H * (1 - u), W, H * u, A.s5, t); } else if (t < 80.5) erit(t, 80.15, 80.5, A.s5, A.s5b); else if (t < 84.55) erit(t, 84.2, 84.55, A.s5b, A.kab4); else if (t < 89.7) erit(t, 89.4, 89.7, A.kab4, A.s6); else if (t < 98.1) erit(t, 97.75, 98.1, A.s6, A.s7);
  else if (t < 105.85) { A.s7(t); const u = y5(or(t, 105.15, 105.85)); if (u > 0) { const kx = ts7(t)[1], c = iz7([kx + .11, -.045, .59]), R = 1700 * u; x.save(); x.beginPath(); x.arc(c[0], c[1], R, 0, 7); x.clip(); A.w8(t); x.restore(); } }
  else if (t < 118.0) erit(t, 117.65, 118.0, A.w8, A.w9); else if (t < 133.8) erit(t, 133.45, 133.8, A.w9, A.w10); else A.w10(t);
  s1(t); s2(t); s3(t); s4(t); cetvel(t); s5(t); s5b(t); s5c(t); s6(t); s7(t); s8(t); s9(t); s10(t);
  { const u = y5(or(t, 31.95, 32.95)); tara("x", W * u, Math.sin(Math.PI * or(t, 31.95, 32.95))); } { const h = [[36.35, 37.2], [36.9, 37.75]]; for (const [a, b] of h) if (t > a && t < b) tara("y", H * y5(or(t, a, b)), Math.sin(Math.PI * or(t, a, b))); } if (t > 69.31 && t < 70.2) tara("y", H * (1 - y5(or(t, 69.31, 70.2))), Math.sin(Math.PI * or(t, 69.31, 70.2)));
  if (t > 105.15 && t < 105.85) { const kx = ts7(t)[1], c = iz7([kx + .11, -.045, .59]), u = y5(or(t, 105.15, 105.85)); x.save(); x.globalAlpha = 1 - u * .7; x.strokeStyle = "#ffb067"; x.lineWidth = 5; x.shadowColor = TUR; x.shadowBlur = 40; x.beginPath(); x.arc(c[0], c[1], 1700 * u, 0, 7); x.stroke(); x.restore(); }
  bolum(t, 0.4, "01", "The problem", 4.2); bolum(t, 37.9, "02", "The robot"); bolum(t, 72.3, "03", "Reading shelves"); bolum(t, 98.2, "04", "Safety"); bolum(t, 105.9, "05", "Autonomy"); bolum(t, 118.2, "06", "Digital twin");
  altyazi(t); const s = 1 - y3(or(t, 0, .7)), k = y3(or(t, 148.5, 149.0)); if (s > 0) { x.fillStyle = `rgba(11,13,16,${s})`; x.fillRect(0, 0, W, H); } if (k > 0) { x.fillStyle = `rgba(11,13,16,${k})`; x.fillRect(0, 0, W, H); }
}
window.render = async n => { const t = n / 30; for (let i = 0; i < 6; i++) { EKSIK.length = 0; ciz(t); if (!EKSIK.length) break; await Promise.all(EKSIK.map(g => g.soz)); } return t; };
window.hazir = (async () => { const Y = [["Archivo", 800], ["Barlow Condensed", 500], ["Barlow Condensed", 600], ["Barlow Condensed", 700], ["Barlow", 600]]; await Promise.all(Y.flatMap(([f, w]) => ["Aa Çö", "ğışİ"].map(s => document.fonts.load(`${w} 40px "${f}"`, s)))); return true; })();
