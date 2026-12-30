// Dik sürümün üst yazıları
import { ustYazi, YI, YU, W, H, or, y3, cik5 } from "/k/motor.js"; import { altyazi, yaz, soz } from "./yazi.js";
export const YAZI = []; export const ekle = f => YAZI.push(f);
ekle(t => { const a = soz("1d", "65%"); if (t < a - .1 || t > 16.4) return; const u = cik5(or(t, a, a + .55)), c = 1 - y3(or(t, 15.6, 16.2)), v = y3(or(t, a + 1.0, a + 1.5)); yaz(YI, "65%", W / 2, 900 + (1 - u) * 40, { px: 440, kal: 600, ara: -.06, hiza: "center", a: u * c, bul: (1 - u) * 26 + (1 - c) * 18 }); yaz(YU, "DeHoratius & Raman, Management Science, 2008", W / 2, 1012 + (1 - v) * 10, { px: 34, kal: 500, ara: -.012, hiza: "center", a: v * c * .95, golge: 1 }); });
ustYazi(t => { for (const f of YAZI) f(t); altyazi(t); });
