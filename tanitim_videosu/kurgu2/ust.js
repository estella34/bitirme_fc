// Bütün ekran yazıları
import { ustYazi, YI, YU, W, H, or, y3, y5, cik, cik5, pen, kis, SON, kar } from "./motor.js"; import { altyazi, yaz, baslik, soz, bas, son, en } from "./yazi.js";
export const YAZI = []; export const ekle = f => YAZI.push(f);
ekle(t => { const a = soz("1d", "65%"); if (t < a - .1 || t > 16.4) return; const u = cik5(or(t, a, a + .55)), c = 1 - y3(or(t, 15.6, 16.2)); yaz(YI, "65%", W / 2, 640 + (1 - u) * 40, { px: 430, kal: 600, ara: -.055, hiza: "center", a: u * c, bul: (1 - u) * 26 + (1 - c) * 18 }); yaz(YU, "DeHoratius & Raman, Management Science, 2008", W / 2, 1040, { px: 20, kal: 400, ara: 0, hiza: "center", a: y3(or(t, a + 1.2, a + 1.7)) * c * .5 }); });
ustYazi(t => { for (const f of YAZI) f(t); altyazi(t); });
