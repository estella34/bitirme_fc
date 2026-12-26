"""Sahne 9: dijital ikiz. Simülasyondaki depo (6 raf, 72 göz), robotun oradaki gerçek 20 tur izi ve değiştirilen 140 göz.
Önce koridorda koliler yerine düşer, biri yanlış çıkar; sonra kamera yükselir, turlar ve bulunan gözler görünür."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import robot as rb, numpy as np, glob, random
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; FPS = 30; N = 476; kr = lambda t: int(round(t * FPS))
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); rnd = random.Random(4)
ZEM = (.0165, .0185, .0230); w = dunya(sc, ZEM, 1.0); n, l = w.node_tree.nodes, w.node_tree.links; bg = n["Background"]; lp = n.new("ShaderNodeLightPath"); b2 = n.new("ShaderNodeBackground"); b2.inputs[0].default_value = (.30, .33, .38, 1); b2.inputs[1].default_value = .55; mi = n.new("ShaderNodeMixShader"); l.new(lp.outputs["Is Camera Ray"], mi.inputs[0]); l.new(b2.outputs[0], mi.inputs[1]); l.new(bg.outputs[0], mi.inputs[2]); l.new(mi.outputs[0], n["World Output"].inputs[0])
# zemin: 1 m ızgara, uzakta zemin rengine karışır
zm = bpy.data.materials.new("zem"); zm.use_nodes = True; n, l = zm.node_tree.nodes, zm.node_tree.links; pb = n["Principled BSDF"]; pb.inputs["Base Color"].default_value = (.034, .037, .043, 1); pb.inputs["Roughness"].default_value = .42; pb.inputs["Specular IOR Level"].default_value = .3; ge = n.new("ShaderNodeNewGeometry"); sp = n.new("ShaderNodeSeparateXYZ"); l.new(ge.outputs["Position"], sp.inputs[0])
def mt(op, a, b=None):
    m = n.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: l.new(v, m.inputs[i])
    return m.outputs[0]
cz = lambda k: mt("LESS_THAN", mt("ABSOLUTE", mt("SUBTRACT", mt("FRACT", mt("ADD", k, 100.5)), .5)), .007); g1 = mt("MAXIMUM", cz(sp.outputs[0]), cz(sp.outputs[1])); vd = n.new("ShaderNodeVectorMath"); vd.operation = "DISTANCE"; vd.inputs[1].default_value = (12, 7.5, 0); l.new(ge.outputs["Position"], vd.inputs[0])
so = n.new("ShaderNodeMapRange"); so.interpolation_type = "SMOOTHSTEP"; so.inputs[1].default_value = 9; so.inputs[2].default_value = 19; l.new(vd.outputs["Value"], so.inputs[0]); em = n.new("ShaderNodeEmission"); em.inputs[0].default_value = (.42, .46, .52, 1); l.new(mt("MULTIPLY", g1, .13), em.inputs[1]); ad1 = n.new("ShaderNodeAddShader"); l.new(pb.outputs[0], ad1.inputs[0]); l.new(em.outputs[0], ad1.inputs[1]); bge = n.new("ShaderNodeEmission"); bge.inputs[0].default_value = (*ZEM, 1); mx = n.new("ShaderNodeMixShader"); l.new(so.outputs[0], mx.inputs[0]); l.new(ad1.outputs[0], mx.inputs[1]); l.new(bge.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], n["Material Output"].inputs[0])
me = bpy.data.meshes.new("zemin"); me.from_pydata([(-60, -60, 0), (90, -60, 0), (90, 80, 0), (-60, 80, 0)], [], [(0, 1, 2, 3)]); me.materials.append(zm); sc.collection.objects.link(bpy.data.objects.new("zemin", me))
def mal(ad, puruz=.55, isik=0.0, saydam=False, metal=0):   # renk nesneden gelir (anahtar karelenebilir)
    m = bpy.data.materials.new(ad); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; oi = n.new("ShaderNodeObjectInfo"); b = n["Principled BSDF"]
    if isik:
        n.remove(b); e = n.new("ShaderNodeEmission"); e.inputs[1].default_value = isik; l.new(oi.outputs["Color"], e.inputs[0]); s = e.outputs[0]
        if saydam: t = n.new("ShaderNodeBsdfTransparent"); x = n.new("ShaderNodeMixShader"); l.new(oi.outputs["Alpha"], x.inputs[0]); l.new(t.outputs[0], x.inputs[1]); l.new(s, x.inputs[2]); s = x.outputs[0]; m.surface_render_method = "BLENDED"; m.show_transparent_back = True; m.use_transparent_shadow = True
        l.new(s, n["Material Output"].inputs[0])
    else:
        l.new(oi.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = puruz; b.inputs["Metallic"].default_value = metal
        if saydam: l.new(oi.outputs["Alpha"], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    return m
KIL, MET, ISI, CAM = mal("kil", .62, saydam=True), mal("metal", .45, metal=.2), mal("isi", isik=1.0), mal("cam", isik=1.0, saydam=True)
import bmesh
def kutu(ad, b, m, pah=0.0, taban=False):
    me = bpy.data.meshes.new(ad); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=b, verts=bm.verts)
    if taban: bmesh.ops.translate(bm, vec=(0, 0, b[2] / 2), verts=bm.verts)
    if pah: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=pah, segments=2, affect="EDGES", profile=.6)
    bm.to_mesh(me); bm.free(); me.materials.append(m); return me
def koy(ad, me, p, renk, golge=True, rz=0): o = bpy.data.objects.new(ad, me); sc.collection.objects.link(o); o.location = p; o.rotation_euler[2] = rz; o.color = renk; o.visible_shadow = golge; return o
BEJ, GRI, TUR, YES = (.50, .435, .355, 1), (.22, .24, .27, 1), (1.0, .215, .018, 1), (.10, .85, .32, 1)
# ---------- raflar ----------
RAF = {"A01": (4.0, 9.6, 1), "A02": (9.6, 9.6, 1), "A03": (15.2, 9.6, 1), "B01": (8.8, 5.4, -1), "B02": (14.4, 5.4, -1), "B03": (20.0, 5.4, -1)}
dik, kir, tab = kutu("dik", (.05, .05, 1.62), MET, taban=True), kutu("kir", (4.8, .035, .055), MET), kutu("tab", (4.76, .76, .015), MET)
for x0, y0, s in RAF.values():
    for i in range(3):
        for dy in (.03, .77): koy("dik", dik, (x0 + s * 2.4 * i, y0 + s * dy, 0), (.16, .19, .25, 1))
    for k in range(3):
        z = .06 + .5 * k
        for dy in (.02, .78): koy("kir", kir, (x0 + s * 2.4, y0 + s * dy, z), (.80, .175, .02, 1) if False else (.30, .33, .37, 1))
        koy("tab", tab, (x0 + s * 2.4, y0 + s * .4, z + .02), (.13, .14, .16, 1))
def goz(kod): r, k, p = kod.split("-"); x0, y0, s = RAF[r]; return x0 + s * (int(p) - .5) * 1.2, y0, s, int(k)
import sqlite3
db = sqlite3.connect("file:/Users/emreercin/Desktop/bitirme/var.nosync/sim/envanter.db?mode=ro", uri=True); BEK = {k: [x for x in (v or "").split(",") if x] for k, v in db.execute("select l.code, group_concat(e.code) from locations l left join expected_items e on e.location_id=l.id group by l.id")}
TURLAR = [json.load(open(p)) for p in sorted(glob.glob(T + "veri/tur/*.json"))]; print("tur", len(TURLAR), "göz", len(BEK))
# ---------- robotun koridor geçişi ----------
XA, XB, T0, T1 = 13.1, 4.35, .0, 5.9
def xr(t): u = max(0, min(1, (t - T0) / (T1 - T0))); return XA + (XB - XA) * (u * .55 + .45 * (u * u * (3 - 2 * u)))
def tx(x): return next((t / 100 for t in range(0, 700) if xr(t / 100) <= x), 0)
YANLIS = "A01-1-2"; YK = "KL-100270"   # 4. turun gerçek senaryosu: asıl yeri A01-3-1
kme = {b: kutu(f"k{b}", {1: (.60, .50, .37), 2: (.47, .50, .35), 3: (.335, .48, .33)}[b], KIL, .008, True) for b in (1, 2, 3)}
hay = kutu("hay", (.0, .0, .0), CAM) if False else None
etk = []
import depo as dp
for i in range(1, 41): etk.append(dp.duz(f"et{i}", [(-.055, 0, -.069), (.055, 0, -.069), (.055, 0, .069), (-.055, 0, .069)], dp.resimli(f"etm{i}", T + f"veri/etiket_KL-{i}.png")))
tel = bpy.data.meshes.new("tel"); V, F = [], []       # boş göz çerçevesi (henüz okunmadı)
for a, b in (((-.56, 0), (.56, 0)), ((.56, 0), (.56, .40)), ((.56, .40), (-.56, .40)), ((-.56, .40), (-.56, 0))):
    d = Vector((b[0] - a[0], b[1] - a[1])).normalized() * .005; nn = Vector((-d.y, d.x)); q = len(V); V += [(a[0] - nn.x, 0, a[1] - nn.y), (b[0] - nn.x, 0, b[1] - nn.y), (b[0] + nn.x, 0, b[1] + nn.y), (a[0] + nn.x, 0, a[1] + nn.y)]; F.append((q, q + 1, q + 2, q + 3))
tel.from_pydata(V, [], F); tel.materials.append(CAM); KOL = []
for kod, L in BEK.items():
    if kod.count("-") != 2 or kod.split("-")[0] not in RAF: continue
    x, y0, s, k = goz(kod); z = .06 + .5 * (k - 1) + .03; rz = 0 if s > 0 else math.pi; n_ = min(len(L), 3); yan = kod == YANLIS
    if yan: L, n_ = ["KL-100041", YK], 2
    once = s < 0 or x > XA - .2; tl = 0 if once else tx(x) + (3 - k) * .07 + .05
    if not once:
        o = koy("tel", tel, (x, y0 - s * .012, z), (.30, .34, .40, .55), False, rz); o.keyframe_insert("color", frame=max(0, kr(tl) - 1)); o.color = (.30, .34, .40, 0); o.keyframe_insert("color", frame=kr(tl) + 5)
    for j in range(n_):
        dx = {1: (0,), 2: (-.29, .29), 3: (-.385, 0, .385)}[n_][j] * s; pr = rnd.uniform(.80, 1.12); e = tuple(c * pr for c in BEJ[:3]) + (1,); bu = yan and L[j] == YK; renk = TUR if bu else e
        P = (x + dx + rnd.uniform(-.015, .015), y0 + s * ((.27 if s > 0 else .49) + rnd.uniform(0, .03)), z); o = koy("koli", kme[n_], P, renk, True, rz + rnd.gauss(0, .012)); h = {1: .37, 2: .35, 3: .33}[n_]
        t = koy("etiket", etk[rnd.randrange(40)], (0, -{1: .25, 2: .25, 3: .24}[n_] - .002, h * .52), (1, 1, 1, 1), False); t.parent = o
        KOL.append(dict(kod=L[j], goz=kod, yanlis=bu, t=tl, on=[[P[0] + s * a, P[1] - s * .252, P[2] + c] for a, c in ((-.23, 0), (.23, 0), (.23, h), (-.23, h))]))
        if not once:
            tt = tl + j * .05; f = kr(tt)
            for q, dz, al, ol in ((f - 1, .34, 0, .92), (f, .34, 0, .92), (f + 3, .20, .7, .97), (f + 9, 0, 1, 1)):
                o.location.z = P[2] + dz; o.color = (*renk[:3], al); o.scale = (ol,) * 3; o.keyframe_insert("location", index=2, frame=q); o.keyframe_insert("color", frame=q); o.keyframe_insert("scale", frame=q)
            for q, sc_ in ((f + 1, .001), (f + 7, 1)): t.scale = (sc_,) * 3; t.keyframe_insert("scale", frame=q)
# ---------- robot, okuma huzmesi ----------
K = rb.robot_kur(sc.collection); K.kayan.location.z = .06; rb.tele_kablo(K, .06); K.kok.rotation_euler[2] = math.pi; YR = 8.62
A = (-.08, -.25, 2.078); B_ = [(-.60, -.968, .05), (.60, -.968, .05), (.60, -.968, 1.56), (-.60, -.968, 1.56)]; hz = bpy.data.meshes.new("huzme"); hz.from_pydata(B_, [], [(0, 1, 2, 3)]); hz.materials.append(CAM); H = koy("huzme", hz, (0, 0, 0), (1, .34, .05, .10), False); H.parent = K.kok
hl = bpy.data.meshes.new("isin"); V, F = [], []
for q_ in B_:
    a, b = Vector(A), Vector(q_); d_ = (b - a).normalized()
    for yn in (Vector((1, 0, 0)), Vector((0, 0, 1))): nn = (yn - d_ * yn.dot(d_)).normalized() * .0035; r_ = len(V); V += [tuple(a - nn), tuple(b - nn), tuple(b + nn), tuple(a + nn)]; F.append((r_, r_ + 1, r_ + 2, r_ + 3))
hl.from_pydata(V, [], F); hl.materials.append(CAM); HL = koy("isin", hl, (0, 0, 0), (1, .40, .10, .50), False); HL.parent = K.kok
hc = bpy.data.meshes.new("cerceve"); V, F = [], []
for (a, b) in zip(B_, B_[1:] + B_[:1]):
    a, b = Vector(a), Vector(b); d = (b - a).normalized() * .009; nn = Vector((-d.z, 0, d.x)); q = len(V); V += [tuple(a - nn), tuple(b - nn), tuple(b + nn), tuple(a + nn)]; F.append((q, q + 1, q + 2, q + 3))
hc.from_pydata(V, [], F); hc.materials.append(CAM); HC = koy("cerceve", hc, (0, 0, 0), (1, .34, .05, .9), False); HC.parent = K.kok
# ---------- 20 turun izi ----------
TB, TS = 8.55, 12.0; iz0 = np.array(TURLAR[0]["iz"])[:, 1:3]
def duzle(P):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; s = np.arange(0, d[-1], .10); s = s[np.r_[True, np.diff(s) > 0]]; m = np.r_[True, np.diff(d) > 1e-6]; Q = np.c_[np.interp(s, d[m], P[m, 0]), np.interp(s, d[m], P[m, 1])]; k = np.exp(-.5 * (np.arange(-9, 10) / 3.4) ** 2); k /= k.sum(); R = np.pad(Q, ((9, 9), (0, 0)), "edge"); return np.c_[np.convolve(R[:, 0], k, "valid"), np.convolve(R[:, 1], k, "valid")]
for i, tr in enumerate(TURLAR):
    Q = duzle(np.array(tr["iz"])[:, 1:3]); tg = np.gradient(Q, axis=0); tg = np.c_[np.convolve(np.pad(tg[:, 0], 12, "edge"), np.ones(25) / 25, "valid"), np.convolve(np.pad(tg[:, 1], 12, "edge"), np.ones(25) / 25, "valid")]; tg /= np.linalg.norm(tg, axis=1)[:, None] + 1e-9; of = (i - 9.5) * .042; Q = Q + np.c_[-tg[:, 1], tg[:, 0]] * of
    c = bpy.data.curves.new(f"iz{i}", "CURVE"); c.dimensions = "3D"; c.bevel_depth = .0085; c.bevel_resolution = 1; s_ = c.splines.new("POLY"); s_.points.add(len(Q) - 1); s_.points.foreach_set("co", np.c_[Q, np.full(len(Q), .03 + i * .0012), np.ones(len(Q))].astype(np.float32).ravel()); c.materials.append(ISI); o = bpy.data.objects.new(f"iz{i}", c); sc.collection.objects.link(o); o.visible_shadow = False; p = .72 + .28 * ((i * 7) % 20) / 20; o.color = (1.0 * p, .80 * p, .58 * p, 1)
    a = TB + i * .085; b = a + 1.75; c.bevel_factor_mapping_end = "SPLINE"
    for f, v in ((0, 0), (kr(a), 0), (kr(b), 1)): c.bevel_factor_end = v; c.keyframe_insert("bevel_factor_end", frame=f)
    o.hide_render = True; o.keyframe_insert("hide_render", frame=0); o.hide_render = False; o.keyframe_insert("hide_render", frame=kr(a))
# ---------- bulunan 140 göz ----------
say, pul = {}, kutu("pul", (.54, .20, .125), KIL, .012); top = sum(len(t["anomali"]) for t in TURLAR); g_ = 0; TC0, TC1 = 12.45, 14.15; print("değişen göz", top)
for i, tr in enumerate(TURLAR):
    for kod in tr["anomali"]:
        x, y0, s, k = goz(kod); m = say.get(kod, 0); say[kod] = m + 1; P = (x, y0 + s * (.16 + (k - 1) * .24), 1.72 + m * .150); o = koy("pul", pul, P, TUR); t = TC0 + (TC1 - TC0) * g_ / max(1, top - 1); g_ += 1; f = kr(t)
        for q, v, dz in ((0, .001, .5), (f, .001, .5), (f + 7, 1, 0)): o.scale = (v,) * 3; o.location.z = P[2] + dz; o.keyframe_insert("scale", frame=q); o.keyframe_insert("location", index=2, frame=q)
# ---------- ışık ----------
G_ = [alan(sc, (9.5, 5.6, 3.6), (7.5, 9.8, .6), 2.4, 260, (1, .97, .93)), alan(sc, (3.0, 6.4, 2.8), (6.5, 9.8, .8), 1.6, 130, (.80, .89, 1)), alan(sc, (14, 7.2, 3.0), (10, 9.8, .8), 1.6, 110, (1, .93, .86))]
U_ = [alan(sc, (12, 2, 13), (12, 7.5, 0), 9, 1500, (1, .97, .94)), alan(sc, (1, 12, 9), (12, 7.5, 0), 5, 600, (.80, .89, 1))]
for o in U_:
    v = o.data.energy
    for t, c_ in ((0, .10), (6.8, .10), (9.2, 1)): o.data.energy = v * c_; o.data.keyframe_insert("energy", frame=kr(t))
for o in G_:
    v = o.data.energy
    for t, c_ in ((0, 1), (7.0, 1), (9.2, .15)): o.data.energy = v * c_; o.data.keyframe_insert("energy", frame=kr(t))
# ---------- hareket ----------
kod_x, ky0, _, kk = goz(YANLIS); HB = Vector((kod_x + .29, 9.6, .06 + .5 * (kk - 1) + .20))
robot_iz = duzle(iz0); L_ = len(robot_iz)
def sar(t): return max(0, min(1, t))
def poz(t):
    x = xr(t); p1 = Vector((x - 1.25 - .5 * sar(t / 5), 5.95 + .25 * sar(t / 5), 1.55)); h1 = Vector((x - .75, 9.35, .92)); l1 = 25
    p2 = HB + Vector((-.95, -2.05, .42)); h2 = HB + Vector((-.10, 0, .10)); p3 = p2 + Vector((.28, .22, -.03)); a = yumusak((t - 3.9) / 1.9); d = sar((t - 5.0) / 2.6); p2 = p2.lerp(p3, d); p, h, L = p1.lerp(p2, a), h1.lerp(h2, a), l1 + (34 - l1) * a
    b = yumusak((t - 6.55) / 2.75)
    if b > 0:
        az = math.radians(-90 + 5.5 * sar((t - 8.5) / 7.4) * 1.0 - 3); r = 18.4 - 1.0 * sar((t - 9) / 6.8); el = math.radians(47); m = Vector((11.35, 6.75, .35)); p4 = m + Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * r; q = (1 - b); ara = Vector((6.6, 2.5, 6.5))
        p = p * (q * q) + ara * (2 * q * b) + p4 * (b * b); h = h.lerp(m, yumusak(b)); L = L + (31 - L) * b
    return p, h, L
c = bpy.data.cameras.new("k"); k = bpy.data.objects.new("k", c); sc.collection.objects.link(k); sc.camera = k; c.sensor_width = 36; c.clip_start = .05; c.clip_end = 200; KK = []; onc = 0
for f in range(0, N + 1):
    t = f / FPS; p, h, L = poz(t); bak(k, p, h, f); c.lens = L; c.keyframe_insert("lens", frame=f); M = k.matrix_basis.inverted() if False else Matrix.LocRotScale(k.location, k.rotation_euler, None).inverted(); KK.append(dict(f=L / 36 * 1920, M=[list(r) for r in M]))
    if t < 7.6: x, y, a = xr(t), YR, math.pi
    else:
        u = sar((t - TB) / 3.55); i = min(L_ - 1, int(u * (L_ - 1))); x, y = robot_iz[i]; j = min(L_ - 1, i + 3); dx, dy = robot_iz[j] - robot_iz[max(0, j - 6)]; a = math.atan2(dy, dx) if abs(dx) + abs(dy) > 1e-3 else onc
        if u <= 0: a = 0
    while a - onc > math.pi: a -= 2 * math.pi
    while a - onc < -math.pi: a += 2 * math.pi
    onc = a; K.kok.location = (x, y, 0); K.kok.rotation_euler[2] = a; K.kok.keyframe_insert("location", frame=f); K.kok.keyframe_insert("rotation_euler", index=2, frame=f)
    for w_ in K.tekerler: w_.rotation_euler = (0, -x / rb.R_T, 0); w_.keyframe_insert("rotation_euler", index=1, frame=f)
for o, v in ((H, .10), (HC, .9), (HL, .5)):
    for t, a in ((0, v), (5.55, v), (5.9, 0)): o.color = (1, .34, .05, a); o.keyframe_insert("color", frame=kr(t))
if i0 == 0: json.dump(dict(W=1920, H=1080, K=KK, koliler=KOL, tur_b=[TB + i * .085 for i in range(20)], tur_e=[TB + i * .085 + 1.75 for i in range(20)], pul=[TC0, TC1, top]), open(T + "veri/w9.json", "w"))
kl = os.environ.get("KARELER")
if kl:
    for f in map(int, kl.split(",")): ciz(sc, f, f, 1, cik)
else: ciz(sc, i0, min(i1, N), ad, cik)
