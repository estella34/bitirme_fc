"""Sanal depo: iki yanı raflı koridor. Raf ön yüzleri x boyunca; birim metre."""
import bpy, bmesh, math, random, json
from mathutils import Vector, Matrix
V = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/veri/"
GOZ, DER = 2.70, 1.00                      # bir gözün genişliği, raf derinliği
KATLAR = (0.10, 1.20, 2.30, 3.40, 4.50)    # rafların üst yüzü

def _m(ad, renk, metal=0, puruz=.5):
    m = bpy.data.materials.get(ad)
    if m: return m
    m = bpy.data.materials.new(ad); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*renk, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = puruz
    return m

def karton():
    m = _m("karton", (.42, .27, .15), 0, .78); n, l = m.node_tree.nodes, m.node_tree.links; b = n["Principled BSDF"]
    oi = n.new("ShaderNodeObjectInfo"); r = n.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (.335, .205, .110, 1); r.color_ramp.elements[1].color = (.520, .355, .210, 1); e = r.color_ramp.elements.new(.5); e.color = (.430, .280, .155, 1)
    l.new(oi.outputs["Random"], r.inputs["Fac"]); tc = n.new("ShaderNodeTexCoord")
    n1 = n.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 5; n1.inputs["Detail"].default_value = 6; l.new(tc.outputs["Object"], n1.inputs["Vector"])
    mx = n.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = .55; cr = n.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (.62, .60, .58, 1); cr.color_ramp.elements[0].position = .3; cr.color_ramp.elements[1].color = (1.08, 1.06, 1.04, 1); cr.color_ramp.elements[1].position = .7
    l.new(n1.outputs["Fac"], cr.inputs["Fac"]); l.new(r.outputs["Color"], mx.inputs[6]); l.new(cr.outputs["Color"], mx.inputs[7]); l.new(mx.outputs[2], b.inputs["Base Color"])
    w = n.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 60; w.inputs["Distortion"].default_value = .4; l.new(tc.outputs["Object"], w.inputs["Vector"])
    bu = n.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = .10; bu.inputs["Distance"].default_value = .002; l.new(n1.outputs["Fac"], bu.inputs["Height"]); l.new(bu.outputs["Normal"], b.inputs["Normal"])
    return m

def zemin_m():
    m = _m("zemin", (.2, .2, .21), 0, .3); n, l = m.node_tree.nodes, m.node_tree.links; b = n["Principled BSDF"]; tc = n.new("ShaderNodeTexCoord")
    a = n.new("ShaderNodeTexNoise"); a.inputs["Scale"].default_value = .9; a.inputs["Detail"].default_value = 9; a.inputs["Roughness"].default_value = .62; l.new(tc.outputs["Object"], a.inputs["Vector"])
    c = n.new("ShaderNodeValToRGB"); c.color_ramp.elements[0].position = .32; c.color_ramp.elements[0].color = (.115, .117, .122, 1); c.color_ramp.elements[1].position = .72; c.color_ramp.elements[1].color = (.225, .225, .228, 1); l.new(a.outputs["Fac"], c.inputs["Fac"]); l.new(c.outputs["Color"], b.inputs["Base Color"])
    d = n.new("ShaderNodeTexNoise"); d.inputs["Scale"].default_value = 3.2; d.inputs["Detail"].default_value = 8; l.new(tc.outputs["Object"], d.inputs["Vector"])
    e = n.new("ShaderNodeMapRange"); e.inputs["From Min"].default_value = .35; e.inputs["From Max"].default_value = .68; e.inputs["To Min"].default_value = .24; e.inputs["To Max"].default_value = .36; l.new(d.outputs["Fac"], e.inputs["Value"]); l.new(e.outputs["Result"], b.inputs["Roughness"])
    f = n.new("ShaderNodeTexNoise"); f.inputs["Scale"].default_value = 90; l.new(tc.outputs["Object"], f.inputs["Vector"]); bu = n.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = .05; bu.inputs["Distance"].default_value = .002; l.new(f.outputs["Fac"], bu.inputs["Height"]); l.new(bu.outputs["Normal"], b.inputs["Normal"])
    return m

def resimli(ad, yol, puruz=.45):
    m = bpy.data.materials.get(ad)
    if m: return m
    m = _m(ad, (1, 1, 1), 0, puruz); n = m.node_tree.nodes; t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(yol, check_existing=True); m.node_tree.links.new(t.outputs["Color"], n["Principled BSDF"].inputs["Base Color"]); return m

def sis(kats, renk=(.40, .44, .50), guc=.55):
    """Mesafeyle sis: her malzemenin çıkışına kamera uzaklığına bağlı ışıma karıştırır."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("sis"): continue
        n, l = m.node_tree.nodes, m.node_tree.links; o = next((x for x in n if x.type == "OUTPUT_MATERIAL"), None)
        if not o or not o.inputs["Surface"].links: continue
        s = o.inputs["Surface"].links[0].from_socket; cd = n.new("ShaderNodeCameraData"); k = n.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = -kats
        ex = n.new("ShaderNodeMath"); ex.operation = "EXPONENT"; ter = n.new("ShaderNodeMath"); ter.operation = "SUBTRACT"; ter.inputs[0].default_value = 1
        em = n.new("ShaderNodeEmission"); em.inputs[0].default_value = (*renk, 1); em.inputs[1].default_value = guc; mi = n.new("ShaderNodeMixShader")
        l.new(cd.outputs["View Distance"], k.inputs[0]); l.new(k.outputs[0], ex.inputs[0]); l.new(ex.outputs[0], ter.inputs[1]); l.new(ter.outputs[0], mi.inputs[0]); l.new(s, mi.inputs[1]); l.new(em.outputs[0], mi.inputs[2]); l.new(mi.outputs[0], o.inputs["Surface"]); m["sis"] = 1

def kutu_me(ad, w, d, h, mats, pah=.004, bant=True):
    """Koli: ön yüzü −y'ye bakar, alt yüzü z=0; üstünde ve önünde bant."""
    me = bpy.data.meshes.new(ad); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts); bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=pah, segments=2, affect="EDGES", profile=.6)
    if bant:
        e = .0012; b = .05
        for P in ([(-b / 2, -d / 2 - e, h - .10), (b / 2, -d / 2 - e, h - .10), (b / 2, -d / 2 - e, h - pah), (-b / 2, -d / 2 - e, h - pah)], [(-b / 2, -d / 2, h + e), (b / 2, -d / 2, h + e), (b / 2, d / 2, h + e), (-b / 2, d / 2, h + e)]):
            f = bm.faces.new([bm.verts.new(p) for p in P]); f.material_index = 1
        # kapak birleşme çizgisi
        for P in ([(-w / 2 + .01, -.0015, h + e / 2), (w / 2 - .01, -.0015, h + e / 2), (w / 2 - .01, .0015, h + e / 2), (-w / 2 + .01, .0015, h + e / 2)],):
            f = bm.faces.new([bm.verts.new(p) for p in P]); f.material_index = 2
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    for p in me.polygons: p.use_smooth = False
    return me

def duz(ad, P, m, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    me = bpy.data.meshes.new(ad); me.from_pydata(P, [], [(0, 1, 2, 3)]); u = me.uv_layers.new(name="uv")
    for i, c in enumerate(uv): u.data[i].uv = c
    me.materials.append(m); return me

class Depo:
    def __init__(s, sc, tohum=7):
        s.sc = sc; s.rnd = random.Random(tohum); s.koliler = []
        s.mavi = _m("raf_mavi", (.030, .052, .090), .25, .42); s.tur = _m("raf_tur", (.80, .175, .018), .05, .40); s.celik = _m("raf_celik", (.42, .43, .45), .9, .42)
        s.kar = karton(); s.ban = _m("bant", (.46, .31, .17), 0, .28); s.ciz = _m("cizgi", (.12, .07, .04), 0, .9); s.tahta = _m("tahta", (.36, .25, .15), 0, .8); s.sari = _m("sari", (.72, .48, .03), 0, .5); s.bey = _m("bey_e", (.75, .75, .73), 0, .5); s.kara = _m("kara", (.02, .02, .02), 0, .6)
        s.eti = [resimli(f"et{i}", V + f"etiket_KL-{i}.png") for i in range(1, 41)]
        s.boylar = [(.58, .60, .42), (.46, .55, .36), (.38, .50, .46), (.62, .60, .52), (.42, .50, .28), (.52, .55, .58)]
        s.kme = [kutu_me(f"koli{i}", *b, [s.kar, s.ban, s.ciz]) for i, b in enumerate(s.boylar)]
        s.eme = [duz(f"etk{i}", [(-.05, 0, -.0625), (.05, 0, -.0625), (.05, 0, .0625), (-.05, 0, .0625)], m) for i, m in enumerate(s.eti)]
        s._direk(); s._kiris()

    def ob(s, ad, me, M):
        o = bpy.data.objects.new(ad, me); o.matrix_world = M; s.sc.collection.objects.link(o); return o

    def _direk(s):
        me = bpy.data.meshes.new("dikme"); bm = bmesh.new(); H = 5.4
        def k(c, b, mi=0):
            r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=b, verts=r); bmesh.ops.translate(bm, vec=c, verts=r)
            for f in {f for v in r for f in v.link_faces}: f.material_index = mi
        for y in (.035, DER - .035):
            k((0, y, H / 2), (.090, .070, H)); k((0, y, .006), (.14, .12, .012), 1)
        for i in range(int(H / .075) - 1):
            for x in (-.022, .022): k((x, -.0004, .06 + i * .075), (.011, .001, .026), 2)
        z = .25; yon = 1
        while z < H - .6:
            a, b = Vector((0, .05, z)), Vector((0, DER - .05, z + .55)); 
            if yon < 0: a, b = Vector((0, DER - .05, z)), Vector((0, .05, z + .55))
            d = b - a; r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=(.03, d.length, .03), verts=r); bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.atan2(d.z, d.y), 3, "X"), verts=r); bmesh.ops.translate(bm, vec=(a + b) / 2, verts=r)
            for f in {f for v in r for f in v.link_faces}: f.material_index = 1
            z += .55; yon *= -1
        bm.to_mesh(me); bm.free()
        for m in (s.mavi, s.celik, s.kara): me.materials.append(m)
        s.dikme = me

    def _kiris(s):
        me = bpy.data.meshes.new("kiris"); bm = bmesh.new()
        def k(c, b, mi=0):
            r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=b, verts=r); bmesh.ops.translate(bm, vec=c, verts=r)
            for f in {f for v in r for f in v.link_faces}: f.material_index = mi
            return r
        for y in (.02, DER - .02): 
            k((0, y, -.06), (GOZ - .09, .045, .12))
            for x in (-1, 1): k((x * (GOZ / 2 - .055), y - (.026 if y < .5 else -.026), -.07), (.045, .006, .20))
        k((0, DER / 2, -.004), (GOZ - .09, DER - .06, .012), 1)
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_length() > .5], offset=.004, segments=2, affect="EDGES")
        bm.to_mesh(me); bm.free()
        for m in (s.tur, s.tahta): me.materials.append(m)
        s.kiris = me

    def raf(s, M, n, x0=0, doluluk=.93, ozel=None, ad="A"):
        """M: raf yerel (x boyunca, ön yüz −y'ye bakar, derinlik +y) → dünya. ozel: {(göz, kat): [(x, etiketno, kutu)]}"""
        ozel = ozel or {}
        for i in range(n + 1): s.ob("dikme", s.dikme, M @ Matrix.Translation((x0 + i * GOZ, 0, 0)))
        for i in range(n):
            xm = x0 + (i + .5) * GOZ
            for kt, z in enumerate(KATLAR):
                s.ob("kiris", s.kiris, M @ Matrix.Translation((xm, 0, z)))
                ys = duz("rafetk", [(-.06, -.0047, -.085), (.06, -.0047, -.085), (.06, -.0047, -.035), (-.06, -.0047, -.035)], s.bey); s.ob("rafetk", ys, M @ Matrix.Translation((xm - GOZ * .30, -.001, z)))
                if (i, kt) in ozel: L = ozel[(i, kt)]
                else:
                    L = []; x = -GOZ / 2 + .09
                    while True:
                        b = s.rnd.randrange(len(s.boylar)); w = s.boylar[b][0]
                        if x + w > GOZ / 2 - .08: break
                        if s.rnd.random() < doluluk: L.append((x + w / 2, s.rnd.randrange(40) + 1, b))
                        x += w + s.rnd.uniform(.015, .07)
                for x, no, b in L:
                    w, d, h = s.boylar[b]; yy = d / 2 + s.rnd.uniform(.015, .05) if (i, kt) not in ozel else d / 2 + .004; a = math.radians(s.rnd.gauss(0, 1.1)) if (i, kt) not in ozel else 0
                    K = M @ Matrix.Translation((xm + x, yy, z)) @ Matrix.Rotation(a, 4, "Z"); s.ob("koli", s.kme[b], K)
                    ex, ez = s.rnd.uniform(-.06, .06) + (.09 if w > .45 else .0), h * s.rnd.uniform(.40, .58)
                    if (i, kt) in ozel: ex, ez = 0, (ozel["z"][kt] if isinstance(ozel["z"], dict) else ozel["z"])
                    E = K @ Matrix.Translation((ex, -d / 2 - .0015, ez)) @ Matrix.Rotation(math.radians(s.rnd.gauss(0, 1.6)) if (i, kt) not in ozel else 0, 4, "Y"); s.ob("etiket", s.eme[no - 1], E)
                    p = E.translation; q = K @ Vector((0, -d / 2, h / 2)); s.koliler.append(dict(id=f"KL-{no}", raf=ad, goz=i, kat=kt, etiket=list(p), merkez=list(q), w=w, h=h, on=[list(K @ Vector(c)) for c in ((-w/2, -d/2, 0), (w/2, -d/2, 0), (w/2, -d/2, h), (-w/2, -d/2, h))]))
                    if h < .40 and s.rnd.random() < .55 and kt < 4 and (i, kt) not in ozel:  # üstüne ikinci koli
                        b2 = s.rnd.choice((1, 4)); w2, d2, h2 = s.boylar[b2]
                        if h + h2 < .92 and w2 <= w + .06: 
                            K2 = M @ Matrix.Translation((xm + x + s.rnd.uniform(-.02, .02), d2 / 2 + s.rnd.uniform(.03, .08), z + h + .002)) @ Matrix.Rotation(math.radians(s.rnd.gauss(0, 2)), 4, "Z"); s.ob("koli", s.kme[b2], K2); no2 = s.rnd.randrange(40)
                            E = K2 @ Matrix.Translation((s.rnd.uniform(-.05, .05), -d2 / 2 - .0015, h2 * .5)); s.ob("etiket", s.eme[no2], E); q = K2 @ Vector((0, -d2 / 2, h2 / 2)); s.koliler.append(dict(id=f"KL-{no2+1}", raf=ad, goz=i, kat=kt, etiket=list(E.translation), merkez=list(q), w=w2, h=h2, on=[list(K2 @ Vector(c)) for c in ((-w2/2, -d2/2, 0), (w2/2, -d2/2, 0), (w2/2, -d2/2, h2), (-w2/2, -d2/2, h2))]))

    def zemin(s, x0, x1, y0, y1, cizgiler=()):
        s.ob("zemin", duz("zemin", [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], zemin_m()), Matrix())
        for y in cizgiler: s.ob("cizgi", duz("cizgi", [(x0, y - .04, .0012), (x1, y - .04, .0012), (x1, y + .04, .0012), (x0, y + .04, .0012)], s.sari), Matrix())
        x = math.ceil(x0 / 5) * 5
        while x < x1: s.ob("derz", duz("derz", [(x, y0, .0006), (x + .006, y0, .0006), (x + .006, y1, .0006), (x, y1, .0006)], s.kara), Matrix()); x += 5

    def tavan(s, x0, x1, y0, y1, z=7.2, lamba_y=(0,), guc=260, ara=3.2, renk=(1, .965, .91)):
        s.ob("tavan", duz("tavan", [(x0, y0, z), (x0, y1, z), (x1, y1, z), (x1, y0, z)], _m("tavan", (.055, .06, .068), 0, .8)), Matrix()); c = _m("makas", (.10, .11, .125), .4, .5)
        x = x0 + 1
        while x < x1:
            me = bpy.data.meshes.new("makas"); bm = bmesh.new()
            for zz in (z - .15, z - .70):
                r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=(.10, y1 - y0, .10), verts=r); bmesh.ops.translate(bm, vec=(x, (y0 + y1) / 2, zz), verts=r)
            bm.to_mesh(me); bm.free(); me.materials.append(c); s.ob("makas", me, Matrix()); x += 5.4
        em = _m("led", (1, 1, 1)); b = em.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (*renk, 1); b.inputs["Emission Strength"].default_value = 14
        lm = bpy.data.meshes.new("led"); bm = bmesh.new(); r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=(1.6, .14, .05), verts=r); bm.to_mesh(lm); bm.free(); lm.materials.append(em)
        for ly in lamba_y:
            x = x0 + 1.5
            while x < x1:
                s.ob("led", lm, Matrix.Translation((x, ly, z - 1.0))); L = bpy.data.lights.new("led", "AREA"); L.shape = "RECTANGLE"; L.size, L.size_y = 1.6, .3; L.energy = guc; L.color = renk; o = bpy.data.objects.new("led_i", L); s.sc.collection.objects.link(o); o.location = (x, ly, z - 1.04); x += ara

    def bariyer(s, x, y):
        s.ob("bar", duz_kutu("bar", (.12, 1.1, .02), s.sari), Matrix.Translation((x, y, .35))); 
        for dy in (-.5, .5): s.ob("bar", duz_kutu("bar2", (.10, .10, .42), s.sari), Matrix.Translation((x, y + dy, .21)))

def duz_kutu(ad, b, m):
    me = bpy.data.meshes.new(ad); bm = bmesh.new(); r = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=b, verts=r); bm.to_mesh(me); bm.free(); me.materials.append(m); return me
