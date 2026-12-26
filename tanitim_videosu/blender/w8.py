"""Sahne 8: gerçek harita, tek plan. Robot gerçek izin son ayağında ilerler, lazer çarptıkça duvarlar yükselir;
kamera robotun çevresinde döner (konum bulma), rota çizilir, rafa gidilir ve etiket okunur."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import robot as rb, depo as dp, numpy as np, random, bmesh
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; FPS = 30; N = 380; rnd = random.Random(3)
D = np.load(T + "veri/w8.npz"); HU, YER, POZ, ACI, MZ, VUR, IZ, SON, (TM, TR0, TR1, TD0, TD1), (OX, OY, RZ) = [D[k] for k in ("hucre", "yer", "poz", "aci", "menzil", "vur", "iz", "son", "zaman", "koken")]
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); ZEM = (.0165, .0185, .0230); TUR = (1.0, .215, .018)
w = dunya(sc, ZEM, 1.0); n, l = w.node_tree.nodes, w.node_tree.links; bg = n["Background"]; lp = n.new("ShaderNodeLightPath"); b2 = n.new("ShaderNodeBackground"); b2.inputs[0].default_value = (.30, .33, .38, 1); b2.inputs[1].default_value = .6; mi = n.new("ShaderNodeMixShader"); l.new(lp.outputs["Is Camera Ray"], mi.inputs[0]); l.new(b2.outputs[0], mi.inputs[1]); l.new(bg.outputs[0], mi.inputs[2]); l.new(mi.outputs[0], n["World Output"].inputs[0])
class Dg:
    def __init__(s, m): m.use_nodes = True; s.n, s.l = m.node_tree.nodes, m.node_tree.links
    def f(s, op, a, b=None, c=None):
        m = s.n.new("ShaderNodeMath"); m.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = float(v)
            else: s.l.new(v, m.inputs[i])
        return m.outputs[0]
# ---------- zemin: görülen boş alan aydınlanır ----------
zm = bpy.data.materials.new("zem"); g = Dg(zm); pb = g.n["Principled BSDF"]; pb.inputs["Roughness"].default_value = .62; pb.inputs["Specular IOR Level"].default_value = .12
im = bpy.data.images.new("yer", YER.shape[1], YER.shape[0], float_buffer=True, is_data=True); px = np.ones((*YER.shape, 4), np.float32); px[..., :3] = np.minimum(YER, 50)[..., None]; im.pixels.foreach_set(px.ravel()); im.pack()
ge = g.n.new("ShaderNodeNewGeometry"); sp = g.n.new("ShaderNodeSeparateXYZ"); g.l.new(ge.outputs["Position"], sp.inputs[0]); co = g.n.new("ShaderNodeCombineXYZ"); g.l.new(g.f("DIVIDE", g.f("SUBTRACT", sp.outputs[0], OX), RZ * YER.shape[1]), co.inputs[0]); g.l.new(g.f("DIVIDE", g.f("SUBTRACT", sp.outputs[1], OY), RZ * YER.shape[0]), co.inputs[1])
tx = g.n.new("ShaderNodeTexImage"); tx.image = im; tx.interpolation = "Linear"; tx.extension = "CLIP"; g.l.new(co.outputs[0], tx.inputs[0]); ZA = g.n.new("ShaderNodeValue"); al = tx.outputs["Alpha"]; t0 = g.f("ADD", tx.outputs["Color"], g.f("MULTIPLY", g.f("SUBTRACT", 1, al), 90)); yas = g.f("SUBTRACT", ZA.outputs[0], t0)
ac = g.f("MINIMUM", g.f("MAXIMUM", g.f("DIVIDE", yas, .30), 0), 1); on_ = g.f("MULTIPLY", ac, g.f("EXPONENT", g.f("MULTIPLY", g.f("MAXIMUM", yas, 0), -4.5)))
cz = lambda k, a, e: g.f("LESS_THAN", g.f("ABSOLUTE", g.f("SUBTRACT", g.f("FRACT", g.f("ADD", g.f("DIVIDE", k, a), 100.5)), .5)), e / a / 2); iz_ = g.f("MAXIMUM", cz(sp.outputs[0], 1, .014), cz(sp.outputs[1], 1, .014))
vd = g.n.new("ShaderNodeVectorMath"); vd.operation = "DISTANCE"; vd.inputs[1].default_value = (2.5, 3, 0); g.l.new(ge.outputs["Position"], vd.inputs[0]); so = g.n.new("ShaderNodeMapRange"); so.interpolation_type = "SMOOTHSTEP"; so.inputs[1].default_value = 10; so.inputs[2].default_value = 25; g.l.new(vd.outputs["Value"], so.inputs[0]); ys = g.f("SUBTRACT", 1, so.outputs[0])
mc = g.n.new("ShaderNodeMix"); mc.data_type = "RGBA"; mc.inputs["A"].default_value = (.030, .032, .037, 1); mc.inputs["B"].default_value = (.062, .067, .077, 1); g.l.new(ac, mc.inputs[0]); g.l.new(mc.outputs["Result"], pb.inputs["Base Color"])
em = g.n.new("ShaderNodeEmission"); em.inputs[0].default_value = (.42, .46, .52, 1); g.l.new(g.f("MULTIPLY", iz_, g.f("MULTIPLY_ADD", ac, .10, .06)), em.inputs[1]); e2 = g.n.new("ShaderNodeEmission"); e2.inputs[0].default_value = (1, .26, .03, 1); g.l.new(g.f("MULTIPLY", on_, .16), e2.inputs[1]); a1, a2 = g.n.new("ShaderNodeAddShader"), g.n.new("ShaderNodeAddShader"); g.l.new(pb.outputs[0], a1.inputs[0]); g.l.new(em.outputs[0], a1.inputs[1]); g.l.new(a1.outputs[0], a2.inputs[0]); g.l.new(e2.outputs[0], a2.inputs[1])
bge = g.n.new("ShaderNodeEmission"); bge.inputs[0].default_value = (*ZEM, 1); mx = g.n.new("ShaderNodeMixShader"); g.l.new(so.outputs[0], mx.inputs[0]); g.l.new(a2.outputs[0], mx.inputs[1]); g.l.new(bge.outputs[0], mx.inputs[2]); g.l.new(mx.outputs[0], g.n["Material Output"].inputs[0])
me = bpy.data.meshes.new("zemin"); me.from_pydata([(-80, -80, 0), (80, -80, 0), (80, 90, 0), (-80, 90, 0)], [], [(0, 1, 2, 3)]); me.materials.append(zm); sc.collection.objects.link(bpy.data.objects.new("zemin", me))
# ---------- duvarlar: 10 cm'lik sütunlar ----------
uz = np.hypot(HU[:, 0] - 2.5, HU[:, 1] - 3) < 24; HU = HU[uz]; esl = np.full(len(uz) + 1, -1); esl[np.where(uz)[0]] = np.arange(uz.sum()); VUR = esl[VUR]; M_ = len(HU); hb = .052; HK = .62
kb = np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], np.float32); VT = np.zeros((M_, 8, 3), np.float32); VT[..., :2] = HU[:, None, :2] + kb[None, :, :2] * hb; F = np.array([(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
dm = bpy.data.meshes.new("duvar"); dm.from_pydata(VT.reshape(-1, 3).tolist(), [], (F[None] + np.arange(M_)[:, None, None] * 8).reshape(-1, 4).tolist()); gl = dm.attributes.new("g", "FLOAT", "POINT"); wm = bpy.data.materials.new("duvar"); q = Dg(wm); b = q.n["Principled BSDF"]; b.inputs["Base Color"].default_value = (.235, .245, .265, 1); b.inputs["Roughness"].default_value = .60; at = q.n.new("ShaderNodeAttribute"); at.attribute_name = "g"; b.inputs["Emission Color"].default_value = (1, .17, .008, 1); q.l.new(at.outputs["Fac"], b.inputs["Emission Strength"]); dm.materials.append(wm); do = bpy.data.objects.new("duvar", dm); sc.collection.objects.link(do)
def duvar(t, f):
    u = np.clip((t - HU[:, 2]) / .42, 0, 1); h = HK * (1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2) * (u > 0); VT[:, 4:, 2] = np.where(u > 0, np.maximum(h, .001), -.30)[:, None]; VT[:, :4, 2] = np.where(u > 0, 0, -.35)[:, None]; dm.vertices.foreach_set("co", VT.ravel()); s = np.where(u > 0, 1.5 * np.exp(-np.maximum(t - HU[:, 2], 0) / .38), 0)
    if t < TD1 + .5:
        v = VUR[min(f, N)]; v = v[v >= 0]; k = .34 if t < TM else .16; s[v] = np.maximum(s[v], k)
    gl.data.foreach_set("value", np.repeat(s, 8).astype(np.float32) * np.tile([.25] * 4 + [1] * 4, M_)); dm.update()
# ---------- ışıyan malzeme, şeritler ----------
def isik(ad, renk, guc):
    m = bpy.data.materials.new(ad); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.remove(n["Principled BSDF"]); m.surface_render_method = "BLENDED"; m.show_transparent_back = True; m.use_transparent_shadow = True
    e = n.new("ShaderNodeEmission"); e.inputs[0].default_value = (*renk, 1); e.inputs[1].default_value = guc; t = n.new("ShaderNodeBsdfTransparent"); x = n.new("ShaderNodeMixShader"); a = n.new("ShaderNodeAttribute"); a.attribute_name = "a"; l.new(a.outputs["Fac"], x.inputs[0]); l.new(t.outputs[0], x.inputs[1]); l.new(e.outputs[0], x.inputs[2]); l.new(x.outputs[0], n["Material Output"].inputs[0]); return m
class Ag:
    """Köşeleri ve saydamlığı her karede yenilenen örgü."""
    def __init__(s, ad, nv, F, m, ust=None):
        s.me = bpy.data.meshes.new(ad); s.me.from_pydata([(0, 0, -5)] * nv, [], F); s.a = s.me.attributes.new("a", "FLOAT", "POINT"); s.me.materials.append(m); s.o = bpy.data.objects.new(ad, s.me); sc.collection.objects.link(s.o); s.o.visible_shadow = False; s.o.parent = ust
    def koy(s, V, A): s.me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel()); s.a.data.foreach_set("value", np.asarray(A, np.float32).ravel()); s.me.update()
serit = lambda n_: [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n_ - 1)]
def yan(P, g): d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; nn = np.c_[-d[:, 1], d[:, 0]]; return P + nn * g, P - nn * g
LZ = isik("lazer", (1, .22, .02), 1.6); TZ = isik("iz", (1, .30, .04), 1.7); RT = isik("rota", (.96, .93, .88), 2.2); NA, NR = MZ.shape[1], 9; fan = Ag("fan", NA * (NR + 1), [(i * (NR + 1) + j, i * (NR + 1) + j + 1, (i + 1) * (NR + 1) + j + 1, (i + 1) * (NR + 1) + j) for i in range(NA - 1) for j in range(NR)], LZ); ni = len(IZ); izs = Ag("iz", ni * 2, serit(ni), TZ); RO = IZ[SON:][::-1]; nr = len(RO); rot = Ag("rota", nr * 2, serit(nr), RT)
s_iz = np.arange(ni) * .05; s_ro = np.arange(nr) * .05
def seritler(t, f):
    x, y, a = POZ[min(f, N)]; i = int(np.argmin(np.hypot(*(IZ - (x, y)).T))) if t < TM else ni - 1; L, R = yan(IZ, .035); V = np.zeros((ni * 2, 3)); V[0::2, :2], V[1::2, :2] = L, R; V[:, 2] = .012; A = np.where(np.arange(ni) <= i, .95, 0) * (1 - .75 * yumusak((t - 6.6) / .9)) * np.clip((np.arange(ni) + 1) / 30, .0, 1); izs.koy(V, np.repeat(A, 2))
    u = yumusak((t - 7.45) / 1.15) * s_ro[-1]; k = int(np.argmin(np.hypot(*(RO - (x, y)).T))) if t > TD0 else 0; L, R = yan(RO, .045); V = np.zeros((nr * 2, 3)); V[0::2, :2], V[1::2, :2] = L, R; V[:, 2] = .016; kes = ((s_ro / .28) % 1) < .58; A = (s_ro <= u) * (s_ro >= s_ro[k]) * kes * .95 * (1 - yumusak((t - TD1) / .5)); A = A + (s_ro <= u) * np.exp(-((s_ro - u) / .35) ** 2) * (u < s_ro[-1] - .05) * .5; rot.koy(V, np.repeat(np.clip(A, 0, 1), 2))
def lazer(t, f):
    x, y, a = POZ[min(f, N)]; lx, ly = x + .11 * math.cos(a) + .045 * math.sin(a), y + .11 * math.sin(a) - .045 * math.cos(a); C = a + ACI; r = np.minimum(MZ[min(f, N)], 9.5); k = np.linspace(0, 1, NR + 1)[None]; rr = .10 + (r[:, None] - .10) * k; V = np.stack([lx + np.cos(C)[:, None] * rr, ly + np.sin(C)[:, None] * rr, np.full(rr.shape, .586)], -1); g_ = 1.0 if t < TM - .2 else 1 - .45 * yumusak((t - TM + .2) / .8); g_ *= 1 - .8 * yumusak((t - TD1) / .6)
    A = (.17 * (np.arange(NA) % 5 == 0)[:, None] + .055) * np.clip(1.08 - rr / 9.5, 0, 1) * g_; fan.koy(V, A)
# ---------- konum bulma: dağınık tahminler tek çerçevede toplanır ----------
NP = 46; RS = np.random.RandomState(5); dag = np.c_[RS.normal(0, 1, NP), RS.normal(0, 1, NP), RS.normal(0, .42, NP)]; dag[0] = 0; CZ = [(.37, .31), (-.37, .31), (-.37, -.31), (.37, -.31)]; VF = []; [VF.extend([(p * 16 + e * 4 + 0, p * 16 + e * 4 + 1, p * 16 + e * 4 + 2, p * 16 + e * 4 + 3) for e in range(4)]) for p in range(NP)]; par = Ag("tahmin", NP * 16, VF, isik("tahmin", (1, .30, .04), 2.0))
def tahmin(t, f):
    x, y, a = POZ[min(f, N)]; ac_ = yumusak((t - 3.45) / .5); sg = 1.25 * max(0.0, 1 - yumusak((t - 3.85) / 1.25)) ** 1.3 + .012; sn_ = 1 - yumusak((t - 6.7) / .5); V, A = [], []
    for p in range(NP):
        px_, py_, pa = x + dag[p, 0] * sg, y + dag[p, 1] * sg, a + dag[p, 2] * min(1, sg); c_, s_ = math.cos(pa), math.sin(pa); q_ = [(px_ + u * c_ - v * s_, py_ + u * s_ + v * c_) for u, v in CZ]; kl = .011 if p else .016
        for e in range(4):
            u_, v_ = np.array(q_[e]), np.array(q_[(e + 1) % 4]); d_ = (v_ - u_) / np.linalg.norm(v_ - u_) * kl; m_ = np.array([-d_[1], d_[0]]); V += [(*(u_ - d_ - m_), .02), (*(v_ + d_ - m_), .02), (*(v_ + d_ + m_), .02), (*(u_ - d_ + m_), .02)]
        A += [(.95 if p == 0 else .42 * min(1, .12 + sg)) * ac_ * sn_] * 16
    par.koy(V, A)
# ---------- raf (haritaya yerleştirilir) ----------
def mal(ad, puruz=.55, metal=0): m = bpy.data.materials.new(ad); q = Dg(m); oi = q.n.new("ShaderNodeObjectInfo"); b = q.n["Principled BSDF"]; q.l.new(oi.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = puruz; b.inputs["Metallic"].default_value = metal; return m
KIL, MET = mal("kil", .62), mal("met", .45, .2)
def kutu(ad, b, m, pah=0.0):
    me = bpy.data.meshes.new(ad); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=b, verts=bm.verts); bmesh.ops.translate(bm, vec=(0, 0, b[2] / 2), verts=bm.verts)
    if pah: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=pah, segments=2, affect="EDGES", profile=.6)
    bm.to_mesh(me); bm.free(); me.materials.append(m); return me
RK = bpy.data.objects.new("raf", None); sc.collection.objects.link(RK); YB = -5.55; RK.location = (.86, YB, 0); RK.rotation_euler[2] = math.pi / 2; PAR = []     # raf yerel: x boyunca uzanır, önü -y (dünyada +x)
def koy(me, p, renk, rz=0, sira=0.0): o = bpy.data.objects.new(me.name, me); sc.collection.objects.link(o); o.parent = RK; o.location = p; o.rotation_euler[2] = rz; o.color = (*renk, 1); PAR.append((o, p, sira)); return o
dik, kir, tab = kutu("dik", (.05, .05, 1.95), MET), kutu("kir", (3.6, .035, .06), MET), kutu("tab", (3.56, .70, .015), MET)
for i in range(4):
    for dy in (.03, .71): koy(dik, (1.2 * i, dy, 0), (.030, .055, .105), 0, .0 + .05 * i)
KT = (.10, .72, 1.34)
for k, z in enumerate(KT):
    for dy in (.02, .72): koy(kir, (1.8, dy, z - .06), (.80, .175, .02), 0, .22 + .08 * k)
    koy(tab, (1.8, .37, z - .012), (.13, .14, .16), 0, .25 + .08 * k)
etk = [dp.duz(f"et{i}", [(-.062, 0, -.078), (.062, 0, -.078), (.062, 0, .078), (-.062, 0, .078)], dp.resimli(f"etm{i}", T + f"veri/etiket_KL-{i}.png")) for i in range(1, 41)]; km = [kutu(f"k{i}", b, KIL, .008) for i, b in enumerate(((.46, .46, .36), (.40, .44, .42), (.34, .44, .30)))]; KOL = []
for k, z in enumerate(KT):
    x = .14
    while x < 3.42:
        i = rnd.choice((0, 1, 1, 2, 0)); b = ((.46, .46, .36), (.40, .44, .42), (.34, .44, .30))[i]
        if x + b[0] > 3.52: break
        pr = rnd.uniform(.84, 1.10); P = (x + b[0] / 2, .30 + rnd.uniform(0, .03), z + .004); o = koy(km[i], P, tuple(c * pr for c in (.40, .325, .245)), rnd.gauss(0, .015), .50 + .10 * k + x * .06); no = rnd.randrange(40); e = bpy.data.objects.new("etiket", etk[no]); sc.collection.objects.link(e); e.parent = o; e.location = (rnd.uniform(-.06, .06), -b[1] / 2 - .002, b[2] * .52); e.visible_shadow = False
        KOL.append(dict(no=no + 1, kat=k, x=P[0] + e.location[0], y=P[1] + e.location[1], z=P[2] + e.location[2], b=b)); x += b[0] + rnd.uniform(.03, .11)
def raf(t):
    for o, p, s in PAR: u = max(0, min(1, (t - 6.95 - s * 1.05) / .42)); o.hide_render = u <= 0; o.location.z = p[2] + (1 - (1 - (1 - u) ** 3)) * .55; v = .001 + .999 * min(1, u * 1.6); o.scale = (v, v, v)
    for o in sc.objects:
        if o.name.startswith("etiket"): o.hide_render = o.parent.hide_render
# ---------- robot ve okuma ----------
K = rb.robot_kur(sc.collection); K.kayan.location.z = .02; rb.tele_kablo(K, .02); XR, YR = IZ[SON]; hed = min((k for k in KOL if k["kat"] == 2), key=lambda k: abs(YB + k["x"] - (YR - .02))); HD = Vector((.86 - hed["y"], YB + hed["x"], hed["z"])); print("okunan", hed["no"], HD, "robot", XR, YR)
huz = Ag("huzme", 4 + 16 + 16, [(0, 1, 2, 3)] + [(4 + 4 * i, 5 + 4 * i, 6 + 4 * i, 7 + 4 * i) for i in range(8)], isik("okuma", (1, .34, .06), 1.9))
def okuma(t, f):
    u = yumusak((t - TD1 + .10) / .45); x_, y_, a_ = POZ[min(f, N)]; A0 = np.array([x_ - .08 * math.cos(a_) + .25 * math.sin(a_), y_ - .08 * math.sin(a_) - .25 * math.cos(a_), 2.038]); X_ = HD.x + .045; g_, h_ = .30, .25; C = np.array([(X_, HD.y - g_, HD.z - h_), (X_, HD.y + g_, HD.z - h_), (X_, HD.y + g_, HD.z + h_), (X_, HD.y - g_, HD.z + h_)]); H_ = np.array(HD); C = H_ + (C - H_) * (1.5 - .5 * u); V = [*C]; A = [.15 * u] * 4
    for c_ in C: d_ = (c_ - A0); d_ /= np.linalg.norm(d_); m_ = np.cross(d_, (.3, .2, 1)); m_ = m_ / np.linalg.norm(m_) * .0060; V += [A0 - m_, c_ - m_, c_ + m_, A0 + m_]; A += [.20 * u, .75 * u, .75 * u, .20 * u]
    for i in range(4): p_, q_ = C[i], C[(i + 1) % 4]; d_ = (q_ - p_) / np.linalg.norm(q_ - p_) * .010; m_ = np.cross(d_, (1, 0, 0)); V += [p_ - d_ - m_, q_ + d_ - m_, q_ + d_ + m_, p_ - d_ + m_]; A += [.95 * u] * 4
    huz.koy(V, A)
# ---------- ışık ----------
IS = [alan(sc, (0, 0, 0), (0, 0, 1), 2.6, 300, (1, .97, .93)), alan(sc, (0, 0, 0), (0, 0, 1), 2.0, 170, (.80, .89, 1)), alan(sc, (0, 0, 0), (0, 0, 1), 1.6, 90, (1, .93, .86))]; UST = [alan(sc, (2.5, -2, 15), (2.5, 3, 0), 12, 1150, (1, .97, .94)), alan(sc, (-9, 12, 11), (2, 4, 0), 7, 520, (.74, .86, 1))]
for o in UST: o.data.specular_factor = 0
def isiklar(h, az):
    for o, (a, e, r) in zip(IS, ((-38, 42, 5.0), (62, 30, 4.6), (165, 48, 4.4))): a, e = math.radians(a) + az, math.radians(e); p = Vector(h) + Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * r; o.location = p; o.rotation_euler = (Vector(h) + Vector((0, 0, .6)) - p).to_track_quat("-Z", "Y").to_euler()
# ---------- kamera: hedef çevresinde küresel yörünge ----------
#      t     azimut  yükseliş  uzaklık  hedef_z  hedef kayması(x,y)  odak
KA = [(0.0,   -112,   17,   4.6,  .95,  (.0, .6),   27), (1.2,  -122,   27,   7.4,  .55,  (.1, 1.2),  26), (2.9,  -146,    40,  16.0, .00,  (.2, .6), 26), (4.1, -170, 36, 9.6, .20, (.0, .0), 28), (5.3,  -205,    21,   5.4,  .72,  (.0, .0),   30), (6.4,  -240,    22,   5.8,  .60,  (.0, -.3),   30), (7.6,  -272,    34,  10.4,  .0,  (-.6, -2.6), 28), (8.7,  -282,    34,  10.6,  .0,  (-.6, -2.4), 28), (10.2,  -308,    19,   5.0,  .92, (-.50, .05), 30), (12.7, -317,    9,   2.75,  1.42, (-.66, .12), 33)]
KT_ = np.array([k[0] for k in KA]); KD = np.array([[k[1], k[2], math.log(k[3]), k[4], *k[5], k[6]] for k in KA])
from bisect import bisect_right
def ara(t):   # monoton olmayan kübik (Catmull-Rom, düzensiz aralık)
    i = max(0, min(len(KA) - 2, bisect_right(KT_, t) - 1)); h = KT_[i + 1] - KT_[i]; u = max(0, min(1, (t - KT_[i]) / h)); m = lambda j: np.zeros(KD.shape[1]) if j in (0, len(KA) - 1) else (KD[j + 1] - KD[j - 1]) / (KT_[j + 1] - KT_[j - 1])
    return KD[i] * (2 * u ** 3 - 3 * u ** 2 + 1) + m(i) * h * (u ** 3 - 2 * u ** 2 + u) + KD[i + 1] * (-2 * u ** 3 + 3 * u ** 2) + m(i + 1) * h * (u ** 3 - u ** 2)
c = bpy.data.cameras.new("k"); kam = bpy.data.objects.new("k", c); sc.collection.objects.link(kam); sc.camera = kam; c.sensor_width = 36; c.clip_start = .05; c.clip_end = 300
g_ = np.exp(-.5 * (np.arange(-14, 15) / 6) ** 2); g_ /= g_.sum(); PY = np.c_[[np.convolve(np.pad(POZ[:, i], 14, "edge"), g_, "valid") for i in (0, 1)]].T
def kamera_koy(t, f): az, el, lr, hz, kx, ky, L = ara(t); r = math.exp(lr); h = Vector((PY[min(f, N), 0] + kx, PY[min(f, N), 1] + ky, hz)); az, el = math.radians(az), math.radians(el); p = h + Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * r; bak(kam, p, h); c.lens = L; isiklar((PY[min(f, N), 0], PY[min(f, N), 1], .4), az); return L
yol_ = np.r_[0, np.cumsum(np.hypot(*np.diff(POZ[:, :2], axis=0).T))]
def kur(f):
    t = f / FPS; ZA.outputs[0].default_value = t; duvar(t, f); seritler(t, f); lazer(t, f); tahmin(t, f); raf(t); okuma(t, f); x, y, a = POZ[min(f, N)]; K.kok.location = (x, y, 0); K.kok.rotation_euler[2] = a
    for w_ in K.tekerler: w_.rotation_euler = (0, yol_[min(f, N)] / rb.R_T, 0)
    return kamera_koy(t, f)
if i0 == 0:
    KK = []
    for f in range(N + 1): L = kamera_koy(f / FPS, f); M = Matrix.LocRotScale(kam.location, kam.rotation_euler, None).inverted(); KK.append(dict(f=L / 36 * 1920, M=[list(r) for r in M]))
    json.dump(dict(W=1920, H=1080, K=KK, poz=POZ.tolist(), okunan=dict(no=hed["no"], p=list(HD)), raf=[[.86, YB, 0], [.86, YB + 3.6, 0], [.86, YB + 3.6, 1.95], [.86, YB, 1.95]], rota=RO[::10].tolist(), zaman=[TM, TR0, TR1, TD0, TD1]), open(T + "veri/w8.json", "w"))
s_ = sc.render.image_settings; s_.file_format = "JPEG"; s_.quality = 95; kl = os.environ.get("KARELER")
for f in (map(int, kl.split(",")) if kl else range(i0, min(i1, N) + 1, ad)): sc.frame_set(f); kur(f); sc.render.filepath = f"{cik}{f:04d}.jpg"; bpy.ops.render.render(write_still=True)
