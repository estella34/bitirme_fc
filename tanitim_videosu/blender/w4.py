"""Sahne 4: robotun içi. Son argüman 'kati' ya da 'nokta' (nokta bulutu görünümü, yalnız geçişte kullanılır).
Kamera 2:17 karesinin kamerasından başlar, 0:34 karesinin kamerasında biter; iki uçta da gerçek görüntüye geçilir."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import robot as rb, numpy as np, bmesh
from mathutils import Quaternion
mot, orn, yz, i0, i1, ad, cik = arg(); kip = sys.argv[-1]; T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); S = json.load(open(T + "veri/s4.json")); FPS = 30
k137, k34 = json.load(open(T + "calisma/k137.json")), json.load(open(T + "calisma/k34.json"))
kr = lambda t: int(round(t * FPS)); N = kr(S["son"])
TUR, KIR, TEAL, BEY = (1.0, .235, .025), (1.0, .055, .045), (.10, .62, .70), (.86, .84, .80)

# ---------- stüdyo: sonsuz koyu zemin, ince ızgara ----------
ZEM = (.0165, .0185, .0230)
w = dunya(sc, ZEM, 1.0); n, l = w.node_tree.nodes, w.node_tree.links; bg = n["Background"]; out = n["World Output"]; lp = n.new("ShaderNodeLightPath"); b2 = n.new("ShaderNodeBackground"); mi = n.new("ShaderNodeMixShader")
tc = n.new("ShaderNodeTexCoord"); se = n.new("ShaderNodeSeparateXYZ"); cr = n.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements; e[0].position = .42; e[0].color = (.02, .022, .026, 1); e[1].position = .95; e[1].color = (.95, .95, .97, 1); x = e.new(.58); x.color = (.20, .21, .23, 1); mp = n.new("ShaderNodeMapRange"); mp.inputs[1].default_value = -1
l.new(tc.outputs["Generated"], se.inputs[0]); l.new(se.outputs[2], mp.inputs[0]); l.new(mp.outputs[0], cr.inputs[0]); l.new(cr.outputs[0], b2.inputs[0]); b2.inputs[1].default_value = .9; l.new(lp.outputs["Is Camera Ray"], mi.inputs[0]); l.new(b2.outputs[0], mi.inputs[1]); l.new(bg.outputs[0], mi.inputs[2]); l.new(mi.outputs[0], out.inputs[0])
zm = bpy.data.materials.new("studyo"); zm.use_nodes = True; n, l = zm.node_tree.nodes, zm.node_tree.links; pb = n["Principled BSDF"]; pb.inputs["Base Color"].default_value = (.030, .032, .037, 1); pb.inputs["Roughness"].default_value = .34; pb.inputs["Specular IOR Level"].default_value = .35
ge = n.new("ShaderNodeNewGeometry"); sp = n.new("ShaderNodeSeparateXYZ"); l.new(ge.outputs["Position"], sp.inputs[0])
def mt(op, a, b=None, c=None):
    m = n.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: l.new(v, m.inputs[i])
    return m.outputs[0]
def cizgi(k, ara, kal):  # |frac(k/ara)-.5| > .5-kal
    f = mt("FRACT", mt("ADD", mt("DIVIDE", k, ara), 100.5)); return mt("LESS_THAN", mt("ABSOLUTE", mt("SUBTRACT", f, .5)), kal / ara / 2)
g1 = mt("MAXIMUM", cizgi(sp.outputs[0], .5, .006), cizgi(sp.outputs[1], .5, .006)); uz = n.new("ShaderNodeVectorMath"); uz.operation = "LENGTH"; l.new(ge.outputs["Position"], uz.inputs[0]); d = uz.outputs["Value"]
sol = n.new("ShaderNodeMapRange"); sol.interpolation_type = "SMOOTHSTEP"; sol.inputs[1].default_value = 1.6; sol.inputs[2].default_value = 6.5; l.new(d, sol.inputs[0])
iz = mt("MULTIPLY", g1, mt("SUBTRACT", 1, sol.outputs[0])); em = n.new("ShaderNodeEmission"); em.inputs[0].default_value = (.42, .45, .50, 1); l.new(mt("MULTIPLY", iz, .16), em.inputs[1]); ad1 = n.new("ShaderNodeAddShader"); l.new(pb.outputs[0], ad1.inputs[0]); l.new(em.outputs[0], ad1.inputs[1])
bge = n.new("ShaderNodeEmission"); bge.inputs[0].default_value = (*ZEM, 1); mx = n.new("ShaderNodeMixShader"); l.new(sol.outputs[0], mx.inputs[0]); l.new(ad1.outputs[0], mx.inputs[1]); l.new(bge.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], n["Material Output"].inputs[0])
me = bpy.data.meshes.new("zemin"); me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)]); me.materials.append(zm); sc.collection.objects.link(bpy.data.objects.new("zemin", me))
LI = [alan(sc, (2.6, 2.4, 4.2), (0, 0, .7), 2.0, 190, (1, .98, .95)), alan(sc, (-3.2, 1.6, 3.0), (0, 0, .8), 1.6, 120, (.82, .90, 1)), alan(sc, (.5, -3.4, 2.4), (0, 0, .8), 1.8, 90, (1, .93, .86)), alan(sc, (3.4, -.6, 1.2), (.2, 0, .2), 1.4, 45)]
zl = alan(sc, (1.2, 1.4, 5.0), (0, 0, 0), 1.6, 230, (1, .98, .95)); zl.data.specular_factor = 0

# ---------- robot ----------
K = rb.robot_kur(sc.collection); E0 = 2.578 - 2.016; K.kayan.location.z = E0; rb.tele_kablo(K, E0)

zk_ = bpy.data.collections.new("yalniz_zemin"); zk_.objects.link(bpy.data.objects["zemin"]); zl.light_linking.receiver_collection = zk_
rk_ = bpy.data.collections.new("zemin_haric"); rk_.objects.link(bpy.data.objects["zemin"])
for co in rk_.collection_objects: co.light_linking.link_state = "EXCLUDE"
for o in LI: o.light_linking.receiver_collection = rk_
# ---------- AR malzemesi ----------
class AR:
    """Işıyan yarı saydam malzeme; 'guc' değeri kare kare değişir."""
    def __init__(s, ad, renk, isik=1.0):
        m = s.m = bpy.data.materials.new(ad); m.use_nodes = True; s.n, s.l = m.node_tree.nodes, m.node_tree.links; s.n.remove(s.n["Principled BSDF"])
        try: m.surface_render_method = "BLENDED"; m.show_transparent_back = True; m.use_transparent_shadow = True
        except Exception as h: print(h)
        s.em = s.n.new("ShaderNodeEmission"); s.em.inputs[0].default_value = (*renk, 1); s.em.inputs[1].default_value = isik; tr = s.n.new("ShaderNodeBsdfTransparent"); s.mx = s.n.new("ShaderNodeMixShader"); s.l.new(tr.outputs[0], s.mx.inputs[1]); s.l.new(s.em.outputs[0], s.mx.inputs[2]); s.l.new(s.mx.outputs[0], s.n["Material Output"].inputs[0]); s.v = {}
    def deger(s, ad, ilk=0.0): v = s.n.new("ShaderNodeValue"); v.name = ad; v.outputs[0].default_value = ilk; s.v[ad] = v; return v.outputs[0]
    def nit(s, ad): a = s.n.new("ShaderNodeAttribute"); a.attribute_name = ad; return a.outputs["Fac"]
    def f(s, op, a, b=None, c=None):
        m = s.n.new("ShaderNodeMath"); m.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: s.l.new(v, m.inputs[i])
        return m.outputs[0]
    def saydam(s, x): s.l.new(s.f("MULTIPLY", s.f("MINIMUM", s.f("MAXIMUM", x, 0), 1), s.deger("guc") if "guc" not in s.v else s.v["guc"].outputs[0]), s.mx.inputs[0])
    def anah(s, ad, *kv):
        for t, v in kv: o = s.v[ad].outputs[0]; o.default_value = v; o.keyframe_insert("default_value", frame=kr(t))
def ag(ad, V, F, m, nit=None, ust=None, kenar=None):
    me = bpy.data.meshes.new(ad); me.from_pydata([tuple(map(float, v)) for v in V], kenar or [], F)
    for a, d in (nit or {}).items(): t = me.attributes.new(a, "FLOAT", "POINT"); t.data.foreach_set("value", np.asarray(d, np.float32))
    me.materials.append(m); o = bpy.data.objects.new(ad, me); sc.collection.objects.link(o); o.parent = ust; o.visible_shadow = False; return o
def noktala(o, r, m):
    g = bpy.data.node_groups.new("nokta", "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    a, b, p, s = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput"), g.nodes.new("GeometryNodeMeshToPoints"), g.nodes.new("GeometryNodeSetMaterial"); p.inputs["Radius"].default_value = r; s.inputs["Material"].default_value = m
    g.links.new(a.outputs[0], p.inputs[0]); g.links.new(p.outputs[0], s.inputs[0]); g.links.new(s.outputs[0], b.inputs[0]); o.modifiers.new("nokta", "NODES").node_group = g

if kip == "nokta":
    import random
    sc.frame_set(0); dg = bpy.context.evaluated_depsgraph_get(); rs = np.random.RandomState(3); P, C = [], []
    renk = dict(alu=(.50, .57, .65), celik=(.55, .60, .66), beyaz=(.80, .84, .88), plaka_b=(.66, .71, .77), siyah=(.20, .24, .30), kosebent=(.26, .30, .37), lastik=(.23, .27, .33), jant=(.72, .77, .83), turuncu=(1, .32, .03), kirmizi=(.75, .10, .08), kirmizi_koyu=(.45, .08, .07), ip=(.85, .16, .08), kablo_b=(.70, .74, .78), aku=(.17, .25, .36), gri=(.36, .41, .48), cam=(.08, .45, .52), pirinc=(.85, .60, .25), led_yesil=(.1, .7, .35), led_mavi=(.3, .5, 1), sari_e=(.9, .75, .1))
    pr = bpy.data.images.load(T + "veri/plaka.png"); pw, ph = pr.size; px = np.array(pr.pixels[:], np.float32).reshape(ph, pw, -1)[..., :3] ** 2.2
    for o in list(sc.collection.objects):
        if o.type not in ("MESH", "CURVE") or o.name.startswith("zemin"): continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        if me is None or not me.polygons: continue
        me.calc_loop_triangles(); M = np.array(ev.matrix_world); v = np.array([q.co[:] for q in me.vertices]) @ M[:3, :3].T + M[:3, 3]; t = np.array([q.vertices[:] for q in me.loop_triangles]); a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]; al = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        k = int(al.sum() * 60000) + 6; i = rs.choice(len(t), k, p=al / al.sum()); u = rs.rand(k, 2); u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]; q = a[i] + (b - a)[i] * u[:, :1] + (c - a)[i] * u[:, 1:]
        m = o.material_slots[0].material.name if o.material_slots else "alu"; col = np.tile(np.array(renk.get(m, (.5, .55, .6))), (k, 1))
        if o.name == "plaka": col = px[np.clip(((q[:, 2] - .101) / .08 * ph).astype(int), 0, ph - 1), np.clip(((q[:, 1] + .199) / .398 * pw).astype(int), 0, pw - 1)]
        P.append(q); C.append(col * rs.uniform(.82, 1.15, (k, 1))); ev.to_mesh_clear()
    P, C = np.concatenate(P), np.concatenate(C); G = .0062; key = np.round(P / G).astype(int); _, ix = np.unique(key, axis=0, return_index=True); P, C = key[ix] * G, C[ix]; print("nokta sayısı", len(P))
    m = bpy.data.materials.new("nokta"); m.use_nodes = True; n = m.node_tree.nodes; at = n.new("ShaderNodeAttribute"); at.attribute_name = "renk"; em = n.new("ShaderNodeEmission"); em.inputs[1].default_value = 1.05; m.node_tree.links.new(at.outputs["Color"], em.inputs[0]); m.node_tree.links.new(em.outputs[0], n["Material Output"].inputs[0])
    o = ag("bulut", P, [], m); c = o.data.attributes.new("renk", "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel()); noktala(o, .0019, m)
    for o in sc.collection.objects:
        if o.name.split(".")[0] not in ("zemin", "bulut") and o.type in ("MESH", "CURVE"): o.hide_render = True
else:
    kok = K.kok; LX, LY, LZ = .110, -.045, .586
    # --- gerçek LiDAR taraması ---
    R = [json.loads(s) for s in open(T + "../video/20261226-012327/veri.jsonl")]; L = [r["lidar"] for r in R if r.get("lidar")]; q = np.array(L[379], float).reshape(-1, 2); ac = np.degrees(np.arctan2(q[:, 1], q[:, 0])); r = np.hypot(q[:, 0], q[:, 1]); s = (r > .5) & (r < 6.5); q, ac, r = q[s], ac[s], r[s]; o = np.argsort(ac); q, ac, r = q[o], ac[o], r[o]
    fr = (ac + 135) / 270
    # yelpaze
    fan = AR("yelpaze", TUR, 1.5); a, rr = fan.nit("a"), fan.nit("r"); sw = fan.deger("sup"); on = fan.f("LESS_THAN", a, sw); iz = fan.f("EXPONENT", fan.f("MULTIPLY", fan.f("SUBTRACT", sw, a), -9)); halka = fan.f("LESS_THAN", fan.f("ABSOLUTE", fan.f("SUBTRACT", fan.f("FRACT", fan.f("MULTIPLY", rr, 3.2)), .5)), .010)
    isn = fan.f("LESS_THAN", fan.f("ABSOLUTE", fan.f("SUBTRACT", fan.f("FRACT", fan.f("MULTIPLY", a, 54)), .5)), .035)
    al = fan.f("MULTIPLY", on, fan.f("ADD", fan.f("MULTIPLY", iz, .42), fan.f("ADD", .036, fan.f("ADD", fan.f("MULTIPLY", isn, fan.f("MULTIPLY", fan.f("SUBTRACT", 1.05, rr), .20)), fan.f("MULTIPLY", halka, .16))))); fan.saydam(al)
    NA, NR, RM = 540, 26, 3.2; V, A, RR, F = [], [], [], []
    for i in range(NA + 1):
        f = i / NA; th = math.radians(-135 + 270 * f); yak = r[np.abs(fr - f) < .006]; rm = min(RM, float(np.median(yak)) if len(yak) else RM)
        for j in range(NR + 1): d = .05 + (rm - .05) * j / NR; V.append((LX + d * math.cos(th), LY + d * math.sin(th), LZ)); A.append(f); RR.append(d / RM)
    for i in range(NA):
        for j in range(NR): p = i * (NR + 1) + j; F.append((p, p + 1, p + NR + 2, p + NR + 1))
    ag("yelpaze", V, F, fan.m, {"a": A, "r": RR}, kok); B, Cc, D, Ee, Ff, Gg = (S[k] for k in "BCDEFG")
    fan.anah("sup", (0, 0), (B + .2, 0), (B + 1.9, 1.0), (B + 2.6, 1.6)); fan.anah("guc", (0, 0), (B + .2, 0), (B + .4, 1), (Cc + .4, 1), (Cc + 1.4, .24), (D + .3, .24), (D + 1.2, .20), (Ee - .3, .20), (Ee + .4, 0))
    # tarama noktaları ve alçak duvar perdeleri
    nk = AR("tarama", (1, .42, .10), 3.2); a = nk.nit("a"); sw = nk.deger("sup"); nk.saydam(nk.f("LESS_THAN", a, sw)); nk.anah("sup", (0, 0), (B + .2, 0), (B + 1.9, 1.0)); nk.anah("guc", (0, 0), (B + .2, 0), (B + .4, 1), (D + .2, 1), (D + .9, .25), (Ee - .3, .25), (Ee + .4, 0))
    o = ag("tarama", np.c_[q, np.full(len(q), LZ)], [], nk.m, {"a": fr}); noktala(o, .011, nk.m)
    pe = AR("perde", (.95, .55, .32), .8); a, h = pe.nit("a"), pe.nit("h"); sw = pe.deger("sup"); pe.saydam(pe.f("MULTIPLY", pe.f("LESS_THAN", a, sw), pe.f("MULTIPLY", pe.f("SUBTRACT", 1, h), .12))); pe.anah("sup", (0, 0), (B + .2, 0), (B + 1.9, 1.0)); pe.anah("guc", (0, 0), (B + .2, 0), (B + .4, 1), (D + .2, 1), (D + .9, .3), (Ee - .3, .3), (Ee + .4, 0))
    V, F, A, H = [], [], [], []
    for i in range(len(q) - 1):
        if np.hypot(*(q[i + 1] - q[i])) < .16 and fr[i + 1] - fr[i] < .01:
            p = len(V); V += [(*q[i], 0), (*q[i + 1], 0), (*q[i + 1], .95), (*q[i], .95)]; A += [fr[i]] * 4; H += [0, 0, 1, 1]; F.append((p, p + 1, p + 2, p + 3))
    ag("perde", V, F, pe.m, {"a": A, "h": H})
    # kör dilim
    kr_ = AR("kor", KIR, 1.25); rr, st, hh = kr_.nit("r"), kr_.nit("s"), kr_.nit("h"); tar = kr_.f("LESS_THAN", kr_.f("FRACT", kr_.f("MULTIPLY", st, 9)), .40); ken = kr_.f("GREATER_THAN", rr, .985)
    kr_.saydam(kr_.f("ADD", kr_.f("MULTIPLY", kr_.f("ADD", .13, kr_.f("MULTIPLY", tar, .13)), kr_.f("SUBTRACT", 1.0, kr_.f("MULTIPLY", hh, .75))), kr_.f("MULTIPLY", ken, .55))); kr_.anah("guc", (0, 0), (Cc + .5, 0), (Cc + 1.3, 1), (D + .1, 1), (D + .9, 0))
    V, F, RR, ST, H = [], [], [], [], []; NA, NR, RM = 60, 24, 2.0
    for i in range(NA + 1):
        th = math.radians(135 + 90 * i / NA)
        for j in range(NR + 1): d = .42 + (RM - .42) * j / NR; X, Y = LX + d * math.cos(th), LY + d * math.sin(th); V.append((X, Y, .006)); RR.append(j / NR); ST.append((X + Y) * .9 + 20); H.append(0)
    for i in range(NA):
        for j in range(NR): p = i * (NR + 1) + j; F.append((p, p + 1, p + NR + 2, p + NR + 1))
    for th in (135, 225):                      # iki dik kenar yüzü
        c_, s_ = math.cos(math.radians(th)), math.sin(math.radians(th)); p = len(V); V += [(LX + .42 * c_, LY + .42 * s_, .006), (LX + RM * c_, LY + RM * s_, .006), (LX + RM * c_, LY + RM * s_, LZ), (LX + .42 * c_, LY + .42 * s_, LZ)]; RR += [.3] * 4; ST += [20.42 / 1] * 4; H += [0, 0, 1.2, 1.2]; F.append((p, p + 1, p + 2, p + 3))
    ag("kor", V, F, kr_.m, {"r": RR, "s": ST, "h": H}, kok)
    # derinlik kamerası: piramit, yerdeki noktalar, alçak engel
    OX, OY, OZ = 1.28, .10, .13; ob = rb.Kur.kutu(K, "engel", (OX, OY, OZ / 2), (.30, .42, OZ), "beyaz", grup="engel", pah=.006); ob.parent = None
    for t, v in ((0, .001), (D + .1, .001), (D + .6, 1), (Ee - .2, 1), (Ee + .3, .001)): ob.scale = (max(v, .001),) * 3; ob.location.z = OZ / 2 * v; ob.keyframe_insert("scale", frame=kr(t)); ob.keyframe_insert("location", frame=kr(t))
    c0 = np.array((.118, -.035, .422)); eg = math.radians(14.4); ry = lambda v: np.array((v[0] * math.cos(eg) + v[2] * math.sin(eg), v[1], -v[0] * math.sin(eg) + v[2] * math.cos(eg)))
    hx, hy = math.tan(math.radians(43.5)), math.tan(math.radians(29)); D1 = 1.55
    pir = AR("piramit", TEAL, 1.6); u = pir.nit("u"); pir.saydam(u); pir.anah("guc", (0, 0), (D + .7, 0), (D + 1.4, 1), (Ee - .3, 1), (Ee + .3, 0)); V = [tuple(c0)]; F, U = [], [.075]
    def ucu(a, b): 
        v = ry(np.array((1, a * hx, b * hy))); k = D1; 
        if v[2] < 0: k = min(k, -(c0[2] - .004) / v[2])
        return c0 + v * k
    M_ = 24; kn = [ucu(-1 + 2 * i / M_, 1) for i in range(M_ + 1)] + [ucu(1, 1 - 2 * i / M_) for i in range(1, M_ + 1)] + [ucu(1 - 2 * i / M_, -1) for i in range(1, M_ + 1)] + [ucu(-1, -1 + 2 * i / M_) for i in range(1, M_)]
    V += [tuple(p) for p in kn]; U += [.012] * len(kn); m_ = len(kn); F = [(0, 1 + i, 1 + (i + 1) % m_) for i in range(m_)]; ag("piramit", V, F, pir.m, {"u": U}, kok)
    ke = AR("kenar", (.45, .92, 1), 1.6); ke.deger("guc"); ke.saydam(ke.f("ADD", 0, .75)); ke.anah("guc", (0, 0), (D + .7, 0), (D + 1.4, 1), (Ee - .3, 1), (Ee + .3, 0))
    for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1)): c = K.egri("pk", [tuple(c0), tuple(ucu(a, b))], .0022, "alu", yum=False); c.data.materials[0] = ke.m; c.visible_shadow = False
    dn = AR("derin", (.40, .90, 1), 1.8); a, eng = dn.nit("a"), dn.nit("e"); sw = dn.deger("sup"); mxr = dn.n.new("ShaderNodeMix"); mxr.data_type = "RGBA"; mxr.inputs[6].default_value = (.30, .80, .92, 1); mxr.inputs[7].default_value = (*TUR, 1); dn.l.new(eng, mxr.inputs[0]); dn.l.new(mxr.outputs[2], dn.em.inputs[0]); dn.saydam(dn.f("MULTIPLY", dn.f("LESS_THAN", a, sw), dn.f("ADD", .55, dn.f("MULTIPLY", eng, .45)))); dn.anah("sup", (0, 0), (D + 1.5, 0), (D + 2.7, 1.05)); dn.anah("guc", (0, 0), (D + 1.4, 0), (D + 1.5, 1), (Ee - .3, 1), (Ee + .3, 0))
    V, A, EE = [], [], []
    for b in np.linspace(-1, .30, 58):
        for a_ in np.linspace(-1, 1, 92):
            v = ry(np.array((1, a_ * hx, b * hy))); t = -(c0[2] - .006) / v[2] if v[2] < 0 else 9; e_ = 0
            tx = (OX - .15 - c0[0]) / v[0]; y, z = c0[1] + v[1] * tx, c0[2] + v[2] * tx
            if tx < t and OY - .21 < y < OY + .21 and 0 < z < OZ: t, e_ = tx - .012, 1
            elif v[2] < 0:
                tz = -(c0[2] - OZ) / v[2]; xx, yy = c0[0] + v[0] * tz, c0[1] + v[1] * tz
                if tz < t and OX - .15 < xx < OX + .15 and OY - .21 < yy < OY + .21: t, e_ = tz - .014, 1
            if t < 2.6: V.append(tuple(c0 + v * t)); A.append(t / 2.6); EE.append(e_)
    o = ag("derin", V, [], dn.m, {"a": A, "e": EE}); noktala(o, .0060, dn.m)
    # ip: tamburdan yön makarasına, yukarı, tepe makarasının üstünden kayan katın ayağına; akan çizgiler
    mx_, ry_, rz_ = rb.MX, rb.RY, rb.RZ; ZM = rz_ + 1.226; IC = []
    def kanallar(idb):
        a = idb.animation_data.action if idb.animation_data else None
        if not a: return []
        if hasattr(a, "fcurves") and a.fcurves: return list(a.fcurves)
        return [fc for l_ in a.layers for st_ in l_.strips for cb in st_.channelbags for fc in cb.fcurves]
    ipm = AR("ipar", (1.0, .20, .015), 2.4); h = ipm.nit("h"); ak = ipm.deger("ak"); cz = ipm.f("LESS_THAN", ipm.f("FRACT", ipm.f("ADD", h, ak)), .62); ipm.saydam(ipm.f("ADD", .30, ipm.f("MULTIPLY", cz, .70))); ipm.anah("guc", (0, 0), (Ff + 2.0, 0), (Ff + 2.7, 1), (Gg - .5, 1), (Gg - .05, 0)); ipm.anah("ak", (Ff, 0), (Gg + 1, 12))
    for fc in kanallar(ipm.m.node_tree):
        if '"ak"' in fc.data_path:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    def boru(ad, yol, yc, h0=0.0):
        yol = [Vector(p) for p in yol]; V, F, H = [], [], []; n2 = 10; s_ = h0; u0 = None
        for i, p in enumerate(yol):
            d = (yol[min(i + 1, len(yol) - 1)] - yol[max(i - 1, 0)]).normalized(); u0 = d.orthogonal().normalized() if u0 is None else (u0 - d * u0.dot(d)).normalized(); u2 = d.cross(u0)
            if i: s_ += (p - yol[i - 1]).length
            for j in range(n2): t = 2 * math.pi * j / n2; V.append(tuple(p + (u0 * math.cos(t) + u2 * math.sin(t)) * yc)); H.append(s_ / .06)
        for i in range(len(yol) - 1):
            for j in range(n2): F.append((i * n2 + j, i * n2 + (j + 1) % n2, (i + 1) * n2 + (j + 1) % n2, (i + 1) * n2 + j))
        return ag(ad, V, F, ipm.m, {"h": H}, kok), s_
    for i, sg in enumerate((1, -1)):
        X0, X1 = mx_ + sg * .068, mx_ + sg * .048; y1 = ry_ + .030
        yol = [(X0, ry_ + .098, rz_ + .0062), (X0, ry_ + .070, rz_ + .0050), (X0, ry_ + .040, rz_ + .0035)] + [(X0, y1 + .010 - .0105 * math.sin(q_), rz_ + .014 - .0105 * math.cos(q_)) for q_ in np.linspace(.2, math.pi / 2, 6)] + [(X0, y1, rz_ + .014 + (ZM - rz_ - .014) * k_) for k_ in np.linspace(.02, 1, 50)]
        yol += [(mx_ + sg * (.058 + .0115 * math.cos(q_)), y1, ZM + .0115 * math.sin(q_)) for q_ in np.linspace(0, math.pi, 16)]; _, son = boru(f"ipd{i}", yol, .0021)
        LI_ = ZM - rz_ - .05; o, _ = boru(f"ipi{i}", [(0, 0, -LI_ * k_) for k_ in np.linspace(0, 1, 50)], .0021, son); o.location = (X1 - sg * .0015, y1, ZM); IC.append(o)
    # braketler makara yakınlaşmasında yarı saydam
    xr = bpy.data.materials.new("rontgen"); xr.use_nodes = True; xr.surface_render_method = "DITHERED"; bs = xr.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = (.05, .055, .065, 1); bs.inputs["Roughness"].default_value = .4
    for t, v in ((0, 1), (Ff + 4.0, 1), (Ff + 4.8, .16), (Gg - 1.0, .16), (Gg - .3, 1)): bs.inputs["Alpha"].default_value = v; bs.inputs["Alpha"].keyframe_insert("default_value", frame=kr(t))
    for o in sc.collection.objects:
        if o.name.split(".")[0] in ("yaka40_on", "yaka40_arka", "ust_bag"): o.data.materials[0] = xr
    # kör dilimde geri sürüş, sonra engele ilerleyiş
    yolx = [(Cc + 2.0, 0), (Cc + 5.2, -.42), (D + .4, -.42), (D + 2.0, 0)]
    def x_(t):
        if t <= yolx[0][0]: return 0
        for (a, b), (c, d) in zip(yolx, yolx[1:]):
            if t <= c: return b + (d - b) * yumusak((t - a) / (c - a))
        return 0
    # direk yüksekliği: kapanışta gerçek çekimle aynı hızda yükselir
    H0, HG, VG = .10, 2.580 - 1.998, .204      # Gg anında gerçek çekimin en alçak yüksekliği; sonra aynı hızla yukarı
    def e_(t):
        if t < Ee + .5: return E0
        if t < Ff - .3: return E0 + (H0 - E0) * yumusak((t - Ee - .5) / (Ff - .3 - Ee - .5))
        if t < Ff + 2.4: return H0
        if t < Gg: return H0 + (HG - H0) * (t - Ff - 2.4) / (Gg - Ff - 2.4)
        return HG + VG * (t - Gg)
    for f in range(0, N + 1):
        t = f / FPS; kok.location.x = x_(t); kok.keyframe_insert("location", index=0, frame=f)
        for w_ in K.tekerler: w_.rotation_euler = (0, x_(t) / rb.R_T, 0); w_.keyframe_insert("rotation_euler", index=1, frame=f)
        K.kayan.location.z = e_(t); K.kayan.keyframe_insert("location", index=2, frame=f); K.tamb.rotation_euler[0] = (e_(t) - E0) / .018; K.tamb.keyframe_insert("rotation_euler", index=0, frame=f)
        for o in IC: o.scale.z = (ZM - rz_ - .05 - e_(t)) / (ZM - rz_ - .05); o.keyframe_insert("scale", index=2, frame=f)
    json.dump(dict(v=VG, Gg=Gg, E=[e_(f / FPS) for f in range(N + 1)], X=[x_(f / FPS) for f in range(N + 1)]), open(T + "veri/s4_hareket.json", "w"))

# ---------- kamera ----------
c = bpy.data.cameras.new("k"); k = bpy.data.objects.new("k", c); sc.collection.objects.link(k); sc.camera = k; c.sensor_width = 36; c.clip_start = .03; c.clip_end = 120; k.rotation_mode = "QUATERNION"
def sabit(kj, z=1, cx=1920, cy=1080):
    F = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1))); Rb = F @ Matrix(kj["R"]); tb = F @ Vector(kj["t"]); f = kj["f"]
    return dict(p=-(Rb.transposed() @ tb), q=Rb.transposed().to_quaternion(), lens=f / 3840 * 36 * z, sx=(cx - 1920) * z / 3840, sy=-(cy - 1080) * z / 3840)
def yor(az, el, d, h, lens): a, e = math.radians(az), math.radians(el); h = Vector(h); p = h + Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * d; return dict(p=p, q=(h - p).to_track_quat("-Z", "Y"), lens=lens, sx=0, sy=0, y=(az, el, d, h))
B, Cc, D, Ee, Ff, Gg = (S[x] for x in "BCDEFG"); ZA, CX, CY = 1.6, 1930, 1485
P = [(B - .1, None), (B + 1.5, (46, 33, 4.3, (.35, .05, .42), 27)), (Cc + .1, (36, 31, 4.1, (.35, .05, .42), 27)), (Cc + 2.0, (136, 31, 3.55, (-.45, .05, .28), 27)), (D + .1, (148, 27, 3.45, (-.50, .05, .28), 27)), (D + 1.9, (52, 14, 2.75, (.72, .03, .30), 28)), (Ee - .1, (43, 12.5, 2.65, (.74, .03, .29), 28)),
     (Ee + 1.4, (50, 30, 1.50, (.0, .03, .30), 33)), (Ee + 2.5, (44, 28, 1.45, (.02, .02, .29), 33)), (Ee + 3.6, (17, 9, 1.05, (.30, .0, .150), 33)), (Ff - .1, (10, 8, 1.00, (.30, .0, .150), 33)), (Ff + 1.15, (52, 9, 3.7, (.0, .0, 1.18), 27)), (Ff + 1.85, (56, 9, 3.6, (.0, .0, 1.18), 27)),
     (Ff + 2.9, (62, 14, 1.05, (-.03, .07, .68), 36)), (Ff + 3.9, (68, 11, 1.02, (-.03, .06, .72), 36)), (Ff + 4.95, (74, 9, .50, (-.018, .03, 1.785), 36)), (Gg - 1.2, (80, 7, .47, (-.018, .03, 1.79), 36)), (Gg, "k34")]
def poz(t):
    if t <= B - .1: z = 1 + (ZA - 1) * yumusak(t / 1.7); f = (z - 1) / (ZA - 1) * ZA / z; return sabit(k137, z, 1920 + (CX - 1920) * f, 1080 + (CY - 1080) * f)
    for (a, x), (b, y) in zip(P, P[1:]):
        if t <= b:
            e = yumusak((t - a) / (b - a)); X0 = sabit(k137, ZA, CX, CY) if x is None else x; X1 = sabit(k34) if y == "k34" else y
            if x is not None and y != "k34":
                h = Vector(x[3]).lerp(Vector(y[3]), e); return yor(*[p + (q - p) * e for p, q in zip(x[:3], y[:3])], h, x[4] + (y[4] - x[4]) * e)
            A = X0 if x is None else yor(*x[:3], x[3], x[4]); Z = X1 if y == "k34" else yor(*y[:3], y[3], y[4])
            if y == "k34": az0, r0 = math.atan2(A["p"].y, A["p"].x), math.hypot(A["p"].x, A["p"].y); 
            else: az0, r0 = math.atan2(A["p"].y, A["p"].x), math.hypot(A["p"].x, A["p"].y)
            az1, r1 = math.atan2(Z["p"].y, Z["p"].x), math.hypot(Z["p"].x, Z["p"].y); az, r_ = az0 + (az1 - az0) * e, r0 + (r1 - r0) * e
            return dict(p=Vector((r_ * math.cos(az), r_ * math.sin(az), A["p"].z + (Z["p"].z - A["p"].z) * e)), q=A["q"].slerp(Z["q"], e), **{k_: A[k_] + (Z[k_] - A[k_]) * e for k_ in ("lens", "sx", "sy")})
    return sabit(k34)
KK = []
for f in range(0, N + 1):
    z = poz(f / FPS); k.location, k.rotation_quaternion, c.lens, c.shift_x, c.shift_y = z["p"], z["q"], z["lens"], z["sx"], z["sy"]
    for h, a in ((k, "location"), (k, "rotation_quaternion"), (c, "lens"), (c, "shift_x"), (c, "shift_y")): h.keyframe_insert(a, frame=f)
    M = Matrix.LocRotScale(z["p"], z["q"], None).inverted(); fp = z["lens"] / 36 * 1920
    # 3x4 izdüşüm (1920x1080 piksel)
    KM = np.array([[fp, 0, -(960 - z["sx"] * 1920)], [0, -fp, -(540 + z["sy"] * 1920)], [0, 0, -1]]); KK.append((KM @ np.array(M)[:3]).tolist())
c.dof.use_dof = False
if i0 == 0 and kip == "kati": json.dump(dict(W=1920, H=1080, P=KK), open(T + "veri/s4_kam.json", "w"))
kl = os.environ.get("KARELER")
if kl:
    for f in map(int, kl.split(",")): ciz(sc, f, f, 1, cik)
else: ciz(sc, i0, min(i1, N), ad, cik)
print("bitti", N)
