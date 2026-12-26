"""DepoGöz robotunun Blender modeli. Eksenler robotunki gibi: x ileri, y sol, z yukarı; birim metre.

Ölçüler: 26 Aralık çekiminin 2:17 karesinden (kamera yeri çözülerek) ve mekanik/direk_sigma
STL'lerinden. Direğin kayan katı `kayan` boşluğuna bağlıdır: z'si 0 iken kapalı, E_MAX iken açık.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

KOK = "/Users/emreercin/Desktop/bitirme"
STL = KOK + "/mekanik/direk_sigma/goruntuleyici/parca/"
VERI = KOK + "/var.nosync/tanitim/veri/"

MX, RY, RZ = -0.018, 0.022, 0.576      # direk tabanının orta noktası (SCAD başlangıcı)
L35, L20 = 1.241, 1.400                # sabit 35x35 ve kayan 20x20 profil boyu
E_MAX = 1.09                           # kayan katın yolu (tepe 2,04 m → 3,13 m)
WB, HY, R_T = 0.172, 0.215, 0.09       # yarım dingil, teker ortası, teker yarıçapı

_mat = {}

def mat(ad, renk, metal=0.0, puruz=0.5, isik=0.0, kabartma=0.0, olcek=400.0, cizgi=None):
    if ad in _mat and ad in bpy.data.materials:
        return bpy.data.materials[ad]
    m = bpy.data.materials.new(ad); m.use_nodes = True
    n = m.node_tree.nodes; b = n["Principled BSDF"]; l = m.node_tree.links
    b.inputs["Base Color"].default_value = (*renk, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = puruz
    if isik:
        b.inputs["Emission Color"].default_value = (*renk, 1); b.inputs["Emission Strength"].default_value = isik
    if kabartma:
        tc = n.new("ShaderNodeTexCoord"); no = n.new("ShaderNodeTexNoise"); bu = n.new("ShaderNodeBump"); mp = n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = cizgi or (1, 1, 1)
        no.inputs["Scale"].default_value = olcek; no.inputs["Detail"].default_value = 3
        bu.inputs["Strength"].default_value = kabartma; bu.inputs["Distance"].default_value = 0.0006
        l.new(tc.outputs["Object"], mp.inputs["Vector"]); l.new(mp.outputs["Vector"], no.inputs["Vector"])
        l.new(no.outputs["Fac"], bu.inputs["Height"]); l.new(bu.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*renk, 1)
    _mat[ad] = m
    return m

def malzemeler():
    return dict(
        alu=mat("alu", (0.72, 0.73, 0.75), 1.0, 0.34, kabartma=0.12, olcek=260, cizgi=(1, 1, 0.04)),
        celik=mat("celik", (0.62, 0.63, 0.65), 1.0, 0.25),
        beyaz=mat("beyaz", (0.83, 0.83, 0.80), 0.0, 0.42, kabartma=0.10, olcek=300, cizgi=(0.02, 0.02, 1)),
        plaka_b=mat("plaka_b", (0.80, 0.80, 0.77), 0.0, 0.35),
        siyah=mat("siyah", (0.018, 0.018, 0.020), 0.0, 0.45, kabartma=0.08, olcek=300, cizgi=(0.02, 0.02, 1)),
        kosebent=mat("kosebent", (0.055, 0.06, 0.068), 0.6, 0.45),
        lastik=mat("lastik", (0.020, 0.020, 0.021), 0.0, 0.82, kabartma=0.3, olcek=500),
        jant=mat("jant", (0.50, 0.52, 0.55), 0.8, 0.40),
        pirinc=mat("pirinc", (0.75, 0.55, 0.25), 1.0, 0.30),
        turuncu=mat("turuncu", (1.0, 0.16, 0.01), 0.0, 0.35),
        kirmizi=mat("kirmizi", (0.40, 0.012, 0.015), 0.0, 0.45), kirmizi_koyu=mat("kirmizi_koyu", (0.16, 0.008, 0.010), 0.0, 0.5),
        ip=mat("ip", (0.26, 0.02, 0.022), 0.0, 0.8),
        kablo_b=mat("kablo_b", (0.80, 0.80, 0.80), 0.0, 0.45),
        aku=mat("aku", (0.045, 0.06, 0.085), 0.2, 0.22),
        led_mavi=mat("led_mavi", (0.10, 0.22, 1.0), 0, 0.3, isik=9.0),
        led_yesil=mat("led_yesil", (0.02, 0.5, 0.18), 0, 0.3, isik=0.6),
        gri=mat("gri", (0.30, 0.31, 0.33), 0.5, 0.45),
        cam=mat("cam", (0.01, 0.01, 0.015), 0.0, 0.08),
    )

class Kur:
    def __init__(self, kol):
        self.kol, self.M = kol, malzemeler()
        self.kok = self.bos("robot", None)
        self.kayan = self.bos("kayan", self.kok)
        self.tamb = None; self.tekerler = []
        self.grup = {}

    def bos(self, ad, ust, yer=(0, 0, 0)):
        o = bpy.data.objects.new(ad, None); o.empty_display_size = 0.05; o.location = yer
        self.kol.objects.link(o); o.parent = ust
        return o

    def koy(self, ad, me, m, ust=None, grup="govde", yer=(0, 0, 0), don=(0, 0, 0), pah=0.0, puruzsuz=False):
        o = bpy.data.objects.new(ad, me); self.kol.objects.link(o)
        o.data.materials.clear(); o.data.materials.append(self.M[m] if isinstance(m, str) else m)
        o.location, o.rotation_euler = yer, don; o.parent = ust or self.kok
        o["grup"] = grup
        if pah:
            b = o.modifiers.new("pah", "BEVEL"); b.width = pah; b.segments = 2; b.limit_method = "ANGLE"; b.harden_normals = True
        if puruzsuz or pah:
            for p in me.polygons: p.use_smooth = True
        if puruzsuz and not pah:
            try: me.set_sharp_from_angle(angle=math.radians(35))
            except Exception: pass
        return o

    def kutu(self, ad, merkez, olcu, m, **k):
        me = bpy.data.meshes.new(ad); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=olcu, verts=bm.verts); bm.to_mesh(me); bm.free()
        k.setdefault("pah", min(0.0012, min(olcu) * 0.18))
        return self.koy(ad, me, m, yer=merkez, **k)

    def silindir(self, ad, merkez, r, h, m, eksen="z", seg=48, r2=None, **k):
        me = bpy.data.meshes.new(ad); bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
        if eksen == "y": bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.radians(90), 3, "X"), verts=bm.verts)
        if eksen == "x": bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.radians(90), 3, "Y"), verts=bm.verts)
        bm.to_mesh(me); bm.free()
        k.setdefault("pah", min(0.001, h * 0.15, r * 0.15))
        return self.koy(ad, me, m, yer=merkez, **k)

    def torna(self, ad, prof, m, seg=72, eksen="y", **k):
        """prof: [(yarıçap, eksen boyunca)] çizgisi; eksen çevresinde döndürülür."""
        me = bpy.data.meshes.new(ad); bm = bmesh.new(); hal = []
        for i in range(seg):
            a = 2 * math.pi * i / seg; c, s = math.cos(a), math.sin(a)
            hal.append([bm.verts.new((r * c, h, r * s) if eksen == "y" else (r * c, r * s, h)) for r, h in prof])
        for i in range(seg):
            for j in range(len(prof) - 1):
                f = [hal[i][j], hal[i][j + 1], hal[(i + 1) % seg][j + 1], hal[(i + 1) % seg][j]]
                try: bm.faces.new(f)
                except ValueError: pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        k.setdefault("puruzsuz", True)
        return self.koy(ad, me, m, **k)

    def profil(self, ad, a, b, boyut, m="alu", don=0.0, **k):
        """a→b arası sigma profil; boyut (genişlik, yükseklik) m; 20 ya da 35 tabanlı kanal."""
        a, b = Vector(a), Vector(b); d = b - a; L = d.length
        w, h = boyut; birim = 0.035 if min(w, h) > 0.03 else 0.020
        ag, ic, der, dud = (0.008, 0.0145, 0.0095, 0.003) if birim > 0.03 else (0.0058, 0.0105, 0.0058, 0.0018)
        def kenar(n, uz):  # bir kenarın noktaları: soldan sağa, kanallar içeri
            P = []; adet = max(1, round(n / birim))
            for i in range(adet):
                c = -n / 2 + birim * (i + .5) if adet > 1 else 0
                P += [(c - ag / 2, 0), (c - ag / 2, dud), (c - ic / 2, dud), (c - ic / 2, dud + (der - dud) * .55), (c - ag / 2 * .8, der),
                      (c + ag / 2 * .8, der), (c + ic / 2, dud + (der - dud) * .55), (c + ic / 2, dud), (c + ag / 2, dud), (c + ag / 2, 0)]
            return P
        r = 0.0012 if birim < .03 else .002
        P = []
        for n, u, (ux, uy), (vx, vy) in ((w, h, (1, 0), (0, 1)), (h, w, (0, 1), (-1, 0)), (w, h, (-1, 0), (0, -1)), (h, w, (0, -1), (1, 0))):
            ox, oy = -vx * u / 2, -vy * u / 2
            for s, t in [(-n / 2 + r, 0)] + kenar(n, u) + [(n / 2 - r, 0)]:
                P.append((ox + ux * s + vx * t, oy + uy * s + vy * t))
        me = bpy.data.meshes.new(ad); bm = bmesh.new()
        alt = [bm.verts.new((x, y, 0)) for x, y in P]; ust_ = [bm.verts.new((x, y, L)) for x, y in P]
        bm.faces.new(alt[::-1]); bm.faces.new(ust_)
        for i in range(len(P)):
            j = (i + 1) % len(P); bm.faces.new((alt[i], alt[j], ust_[j], ust_[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = self.koy(ad, me, m, **k)
        z = d.normalized(); x = Vector((1, 0, 0)) if abs(z.x) < .9 else Vector((0, 1, 0))
        x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
        M = Matrix((x, y, z)).transposed().to_4x4(); o.matrix_local = Matrix.Translation(a) @ M @ Matrix.Rotation(don, 4, "Z")
        return o

    def stl(self, ad, m, dz=0.0, ust=None, grup="direk", pah=0.0):
        """SCAD (mm; x arkaya, y sağa) parçasını robot eksenine çevirip koyar; dz mm kaydırır."""
        once = set(bpy.data.objects); bpy.ops.wm.stl_import(filepath=STL + ad + ".stl"); o = (set(bpy.data.objects) - once).pop()
        for c in list(o.users_collection): c.objects.unlink(o)
        me = o.data; T = Matrix(((-.001, 0, 0, MX), (0, -.001, 0, RY), (0, 0, .001, RZ + dz * .001), (0, 0, 0, 1)))
        me.transform(T); bpy.data.objects.remove(o)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(me); bm.free()
        n = self.koy(ad, me, m, ust=ust, grup=grup, puruzsuz=True)
        return n

    def egri(self, ad, noktalar, r, m, ust=None, grup="kablo", yum=True):
        c = bpy.data.curves.new(ad, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 3; c.resolution_u = 10
        if yum:
            s = c.splines.new("NURBS"); s.points.add(len(noktalar) - 1); s.order_u = 4; s.use_endpoint_u = True
            for p, q in zip(s.points, noktalar): p.co = (*q, 1)
        else:
            s = c.splines.new("POLY"); s.points.add(len(noktalar) - 1)
            for p, q in zip(s.points, noktalar): p.co = (*q, 1)
        o = bpy.data.objects.new(ad, c); self.kol.objects.link(o); c.materials.append(self.M[m]); o.parent = ust or self.kok; o["grup"] = grup
        return o

def plaka_resmi():
    yol = VERI + "plaka.png"
    if os.path.exists(yol): return yol
    raise SystemExit("önce veri/plaka.png üretilmeli")

def teker(K, x, y, dis):
    """dis: +1 sol (dış yüz +y), −1 sağ."""
    g = K.bos(f"teker_{x:+.2f}_{y:+.2f}", K.kok, (x, y, R_T)); K.tekerler.append(g)
    w = 0.074 / 2
    prof = [(0.071, -w * .96), (0.078, -w), (0.0835, -w * .90), (0.0862, -w * .62), (0.0868, 0), (0.0862, w * .62), (0.0835, w * .90), (0.078, w), (0.071, w * .96)]
    K.torna("lastik", prof, "lastik", ust=g, grup="teker", seg=96)
    # diş blokları: üç sıra, kaydırmalı
    me = bpy.data.meshes.new("dis"); bm = bmesh.new(); N = 54
    for sira, (yy, rr, gen) in enumerate(((-w * .72, 0.0855, .017), (-w * .36, .0872, .016), (0, .0874, .016), (w * .36, .0872, .016), (w * .72, .0855, .017))):
        for i in range(N):
            a = 2 * math.pi * (i + (.5 if sira % 2 else 0)) / N
            r = bmesh.ops.create_cube(bm, size=1)["verts"]
            bmesh.ops.scale(bm, vec=(.0056, gen * .82, .0062), verts=r)
            egik = math.radians(24) * (yy / w)
            bmesh.ops.rotate(bm, matrix=Matrix.Rotation(egik, 3, "X" if False else "Z"), verts=r)
            bmesh.ops.translate(bm, vec=(rr + .0012, yy, 0), verts=r)
            bmesh.ops.rotate(bm, matrix=Matrix.Rotation(a, 3, "Y"), verts=r)
    bm.to_mesh(me); bm.free(); K.koy("dis", me, "lastik", ust=g, grup="teker")
    s = dis
    K.torna("jant_halka", [(0.0655, s * w * .55), (0.0655, s * w * .99), (0.0675, s * w * 1.03), (0.0715, s * w * 1.03), (0.073, s * w * .97), (0.073, s * w * .5)], "jant", ust=g, grup="teker")
    K.torna("jant_disk", [(0.0, s * w * .80), (0.020, s * w * .80), (0.024, s * w * .72), (0.058, s * w * .68), (0.0655, s * w * .78)], "siyah", ust=g, grup="teker")
    K.silindir("gobek", (0, s * w * .92, 0), 0.0115, 0.012, "jant", eksen="y", seg=6, ust=g, grup="teker")
    K.silindir("somun", (0, s * w * 1.05, 0), 0.0070, 0.010, "pirinc", eksen="y", seg=6, ust=g, grup="teker")
    for i in range(12):
        a = 2 * math.pi * i / 12
        K.silindir("civata", (0.0693 * math.cos(a), s * w * 1.04, 0.0693 * math.sin(a)), 0.0016, 0.002, "celik", eksen="y", seg=10, ust=g, grup="teker", pah=0)
    K.torna("jant_ic", [(0.073, -s * w * .9), (0.068, -s * w * .9), (0.066, s * w * .5)], "jant", ust=g, grup="teker")
    return g

def kosebent(K, yer, yon, ust=None, b=0.018):
    """Üçgen köşebent: yon = (u ekseni, v ekseni) birim vektörleri."""
    u, v = Vector(yon[0]), Vector(yon[1]); w = u.cross(v); t = b * .86
    me = bpy.data.meshes.new("kosebent"); bm = bmesh.new()
    P = [(0, 0), (b, 0), (b, .004), (.007, .0075 + .004), (.004, b), (0, b)]
    A = [bm.verts.new(Vector(yer) + u * p + v * q - w * t / 2) for p, q in P]; B = [bm.verts.new(Vector(yer) + u * p + v * q + w * t / 2) for p, q in P]
    bm.faces.new(A); bm.faces.new(B[::-1])
    for i in range(len(P)): bm.faces.new((A[i], B[i], B[(i + 1) % len(P)], A[(i + 1) % len(P)]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    return K.koy("kosebent", me, "kosebent", ust=ust, pah=0.0008)

def robot_kur(kol):
    K = Kur(kol); X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1); nX, nY, nZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)
    # --- alt gövde ---
    for s in (1, -1):
        K.profil("yan", (-0.165, s * .163, .205), (0.165, s * .163, .205), (.02, .02)); K.profil("yan_alt", (-0.165, s * .163, .185), (0.165, s * .163, .185), (.02, .02))
        for sx in (1, -1):
            K.kutu("kose_plaka", (sx * .172, s * .163, .192), (.046, .026, .052), "alu", pah=.0015)
            for i in range(3):
                for j in range(2): K.silindir("vida", (sx * (.158 + .014 * i), s * .1765, .178 + .026 * j), .0032, .003, "celik", eksen="y", seg=12)
            K.kutu("aks_yatak", (sx * WB, s * .150, .115), (.044, .040, .11), "gri", pah=.002)
            K.silindir("aks", (sx * WB, s * .165, R_T), .008, .09, "celik", eksen="y", seg=20)
            K.silindir("motor", (sx * WB, s * .085, .118), .021, .10, "gri", eksen="y", seg=32)
        # yan kulp
        K.egri("kulp", [(.10, s * .176, .186), (.10, s * .205, .184), (.085, s * .212, .182), (0, s * .213, .181), (-.045, s * .212, .182), (-.06, s * .205, .184), (-.06, s * .176, .186)], .0085, "siyah", grup="govde")
    K.profil("on_enine", (.180, -.14, .197), (.180, .14, .197), (.02, .02)); K.profil("arka_enine", (-.195, -.14, .197), (-.195, .14, .197), (.02, .02))
    K.kutu("guverte", (-.008, .005, .2165), (.366, .285, .005), "plaka_b"); K.kutu("alt_tabla", (0, 0, .150), (.32, .27, .004), "siyah")
    K.kutu("yesil_dugme", (.1915, .062, .196), (.006, .018, .022), "led_yesil")
    # ön koruma ve plaka
    for s in (1, -1): K.profil("on_kol", (.185, s * .060, .172), (.300, s * .060, .172), (.02, .02))
    K.profil("on_cubuk", (.308, -.262, .172), (.308, .262, .172), (.02, .02))
    pm = bpy.data.materials.new("plaka_resim"); pm.use_nodes = True; nt = pm.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .30
    im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(plaka_resmi()); nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
    K.kutu("plaka_govde", (.3205, 0, .141), (.003, .400, .082), "siyah", grup="plaka")
    me = bpy.data.meshes.new("plaka"); h, w = .080 / 2, .398 / 2; xx = .3222
    me.from_pydata([(xx, -w, -h + .141), (xx, w, -h + .141), (xx, w, h + .141), (xx, -w, h + .141)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="uv"); 
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = c
    K.koy("plaka", me, pm, grup="plaka")
    # arka tutamak
    K.silindir("tutamak", (-.262, 0, .176), .0085, .56, "celik", eksen="y", seg=28)
    for s in (1, -1):
        K.silindir("tutamak_kol", (-.232, s * .115, .178), .0085, .06, "celik", eksen="x", seg=24); K.silindir("tutamak_T", (-.262, s * .115, .176), .0125, .034, "celik", eksen="y", seg=28)
        K.silindir("on_konnektor", (.200, s * .128, .186), .011, .018, "celik", eksen="x", seg=24)
    # tekerler
    for sx in (1, -1):
        for s in (1, -1): teker(K, sx * WB, s * HY, s)
    # --- orta kat: dört dikme, üst çerçeve ---
    D = [(.061, .163), (.061, -.130), (-.074, .163), (-.074, -.130)]
    for x, y in D:
        K.profil("dikme", (x, y, .215), (x, y, .500), (.02, .02))
        kosebent(K, (x + .010, y, .2195), (X, Z)); kosebent(K, (x + (.010 if x > 0 else -.010), y, .500), (X if x > 0 else nX, nZ))
    for y in (.163, -.130): K.profil("ust_boy", (.135, y, .510), (-.175, y, .510), (.02, .02))
    for x, y0, y1 in ((.120, -.092, .060), (.098, -.092, .178), (.050, -.150, .178), (.026, -.150, .178), (-.050, -.165, .185), (-.098, -.165, .185), (-.142, -.165, .185)): K.profil("ust_en", (x, y0, .530), (x, y1, .530), (.02, .02))
    for x, y in ((.061, .163), (-.005, .163), (-.074, .163), (-.155, .163), (.061, -.130), (-.074, -.130)): kosebent(K, (x - .010, y, .520), (nX, Z), b=.017)
    for y in (RY + .055, RY - .012): K.profil("direk_alt", (.080, y, .5575), (-.125, y, .5575), (.02, .035), don=0)
    # akü, beyaz kapak
    K.kutu("aku", (-.030, .078, .256), (.142, .058, .062), "aku", pah=.006); K.kutu("aku2", (-.040, -.030, .252), (.110, .058, .054), "aku", pah=.006)
    K.kutu("aku_kapak", (-.020, .030, .2915), (.165, .150, .005), "plaka_b"); 
    K.kutu("aku_kayis", (.010, .078, .258), (.016, .062, .072), "siyah", pah=.002); K.kutu("aku_kayis", (-.075, .078, .258), (.016, .062, .066), "siyah", pah=.002)
    # acil stop
    K.kutu("acil_kutu", (.150, .020, .228), (.052, .052, .020), "siyah", pah=.002); K.silindir("acil_boyun", (.150, .020, .243), .0085, .012, "siyah", seg=28)
    K.silindir("acil_dugme", (.150, .020, .2475), .0125, .009, "kirmizi", seg=40, pah=.003); K.silindir("acil_halka", (.150, .020, .2405), .0150, .003, "led_mavi", seg=40)
    # antenler
    for y, a in ((.095, 38), (-.02, 14), (-.10, 22)):
        o = K.silindir("anten", (0, 0, .085), .0052, .17, "siyah", seg=16, r2=.0040); g = K.bos("anten_yon", K.kok, (-.165, y, .225)); g.rotation_euler = (0, math.radians(-a - 20), 0); o.parent = g
    K.kutu("modem", (-.150, -.040, .232), (.060, .120, .026), "siyah", pah=.002)
    # --- RealSense ---
    K.profil("kamera_cubuk", (.081, -.150, .418), (.081, .176, .418), (.02, .02), grup="derinlik")
    g = K.bos("rs_yon", K.kok, (.1035, -.035, .424)); g.rotation_euler = (0, math.radians(14.4), 0)
    o = K.kutu("realsense", (0, 0, 0), (.025, .090, .025), "alu", ust=g, grup="derinlik", pah=.010); o.modifiers["pah"].segments = 6
    K.kutu("rs_cam", (.0126, 0, 0), (.001, .078, .016), "cam", ust=g, grup="derinlik", pah=.0004)
    for y, r in ((-.030, .0042), (-.012, .0052), (.012, .0042), (.030, .0042)): K.silindir("rs_goz", (.0133, y, 0), r, .001, "siyah", eksen="x", seg=24, ust=g, grup="derinlik", pah=0)
    # --- LiDAR (UTM-30LX 60×60×87) ---
    lx, ly, lz = .110, -.045, .520; g = K.bos("lidar", K.kok, (lx, ly, lz))
    K.kutu("lidar_taban", (0, 0, .0185), (.060, .060, .037), "siyah", ust=g, grup="lidar", pah=.003)
    K.silindir("lidar_govde", (0, 0, .049), .0262, .024, "cam", ust=g, grup="lidar", seg=64)
    K.silindir("lidar_halka", (0, 0, .066), .0275, .010, "turuncu", ust=g, grup="lidar", seg=64, pah=.002)
    K.silindir("lidar_kapak", (0, 0, .079), .0275, .016, "siyah", ust=g, grup="lidar", seg=64, pah=.004)
    K.kutu("lidar_etiket", (.0302, .010, .020), (.0006, .020, .012), mat("sari_e", (.85, .72, .05), 0, .5), ust=g, grup="lidar", pah=0)
    # --- direk: sabit kat ---
    for sx in (.0825, -.0825): K.profil("p35", (MX + sx, RY, RZ), (MX + sx, RY, RZ + L35), (.035, .035), grup="direk")
    K.stl("taban", "beyaz"); d1 = (L35 * 1000 - 1650)
    for p in ("yaka40_on", "yaka40_arka", "ust_bag"): K.stl(p, "siyah", dz=d1)
    K.stl("makara_a", "beyaz", dz=d1); K.stl("makara_yon", "beyaz")
    # tambur ayrı dönsün
    t = K.stl("tambur", "beyaz"); c = Vector((MX, RY + .100, RZ + .024)); t.data.transform(Matrix.Translation(-c)); t.location = c; K.tamb = t
    for sx in (.066, -.066):
        N = 9; P = []
        for i in range(N * 14 + 1):
            a = 2 * math.pi * i / 14; P.append((sx + (i / (N * 14) - .5) * .020 * (1 if sx > 0 else -1), .0172 * math.cos(a), .0172 * math.sin(a)))
        K.egri("ip_sarim", P, .0011, "ip", ust=t, grup="ip", yum=False)
    K.kutu("vinc_reduktor", (MX - .118, RY + .098, RZ + .024), (.026, .046, .032), "gri", grup="vinc", pah=.002)
    K.kutu("vinc_motor_kutu", (MX - .118, RY + .098, RZ + .066), (.036, .036, .052), "siyah", grup="vinc", pah=.002)
    K.silindir("vinc_motor", (MX - .118, RY + .098, RZ + .100), .0125, .022, "gri", grup="vinc", seg=32)
    K.egri("vinc_kablo", [(MX - .118, RY + .098, RZ + .112), (MX - .12, RY + .09, RZ + .135), (MX - .13, RY + .05, RZ + .11), (MX - .12, RY - .02, RZ + .02), (MX - .10, RY - .06, RZ - .02)], .0018, "kirmizi")
    # sabit ipler: tamburdan makaraya (dışta)
    for sg in (1, -1): X0 = MX + sg * .068; K.egri("ip_sabit", [(X0, RY + .098, RZ + .0062), (X0, RY + .045, RZ + .0035), (X0, RY + .031, RZ + .008), (X0, RY + .030, RZ + .03), (X0, RY + .030, RZ + 1.226)], .0010, "ip", grup="ip", yum=False)
    # --- direk: kayan kat (e = 0 konumunda, `kayan` boşluğuna bağlı) ---
    alt20 = RZ + .040; ust20 = alt20 + L20; d2 = (ust20 - RZ) * 1000 - 1690; kay = K.kayan
    for sx in (.045, -.045): K.profil("p20", (MX + sx, RY, alt20), (MX + sx, RY, ust20), (.02, .02), ust=kay, grup="kayan")
    K.stl("ayak20", "siyah", ust=kay, grup="kayan"); K.stl("yaka20", "siyah", dz=d2, ust=kay, grup="kayan")
    # tepedeki büyük kablo makarası
    K.torna("kablo_makara", [(0, -.0095), (.030, -.0095), (.033, -.0085), (.033, -.0055), (.027, 0), (.033, .0055), (.033, .0085), (.030, .0095), (0, .0095)], "siyah", ust=kay, grup="kayan", yer=(MX + .042, RY + .052, ust20 + .046))
    K.silindir("makara_mil", (MX + .042, RY + .052, ust20 + .046), .004, .024, "celik", eksen="y", ust=kay, grup="kayan", seg=16)
    # kamera kolu
    zk = ust20 - .070
    K.profil("kol_en", (MX + .040, RY, zk), (MX - .040, RY, zk), (.02, .02), ust=kay, grup="kayan")
    K.profil("kol", (MX - .062, RY + .010, zk), (MX - .062, RY - .240, zk), (.02, .02), ust=kay, grup="kayan")
    kosebent(K, (MX - .040, RY - .010, zk), (nY, X), ust=kay); kosebent(K, (MX - .040, RY + .010, zk), (Y, X), ust=kay)
    g = K.bos("kam1", kay, (MX - .062, RY - .238, zk + .042))
    K.kutu("pi_kutu", (0, 0, .010), (.066, .038, .168), "siyah", ust=g, grup="kamera1", pah=.002)
    K.kutu("pi_kapak", (0, .0205, .010), (.060, .003, .160), "siyah", ust=g, grup="kamera1", pah=.001)
    K.kutu("cam_kart", (0, -.020, .030), (.040, .008, .040), "siyah", ust=g, grup="kamera1", pah=.002)
    K.silindir("mercek", (0, -.027, .030), .0095, .010, "cam", eksen="y", ust=g, grup="kamera1", seg=40); K.silindir("mercek_h", (0, -.025, .030), .0120, .008, "gri", eksen="y", ust=g, grup="kamera1", seg=40)
    K.kutu("pi_led", (.024, .0225, .070), (.004, .001, .003), "led_yesil", ust=g, grup="kamera1", pah=0)
    # kabloların toplandığı düğüm
    random.seed(4)
    for i in range(7):
        P = []; m = "kablo_b" if i % 2 else "kirmizi"; r = .026 + .006 * random.random(); f = random.random() * 6
        for j in range(15):
            a = f + 2 * math.pi * j / 14 * 1.1; P.append((MX - .062 + r * math.cos(a) * .9, RY - .165 + r * math.sin(a), zk + .012 * math.sin(a * 2 + i) + .004 * i - .012))
        K.egri("dugum", P, .0021, m, ust=kay)
    # --- sabit kablolar ---
    for i, (dx, m) in enumerate(((0, "siyah"), (.004, "siyah"), (-.003, "kirmizi"), (.002, "siyah"), (-.005, "kirmizi_koyu"))):
        K.egri("demet", [(.045 + dx, .010 + .004 * i, .222), (.047 + dx, .008 + .003 * i, .30), (.060 + dx, -.004 + .003 * i, .40), (.082 + dx, -.020 + .004 * i, .47), (.092 + dx, -.040 + .002 * i, .515), (.085, -.040, .545)], .0021, m)
    for i in range(3): K.egri("kirmizi_demet", [(-.095 - .004 * i, -.050, .225), (-.10, -.055 + .006 * i, .34), (-.105 + .004 * i, -.03, .45), (-.10, -.02 + .006 * i, .515)], .003, "kirmizi" if i % 2 else "siyah")
    for i in range(4): K.egri("aku_kablo", [(.055, .03 + .012 * i, .245), (.085 + .008 * i, .05 + .015 * i, .232), (.095, .02 - .02 * i, .230), (.07, -.05 - .008 * i, .232), (.045, -.06, .245)], .0022, "kirmizi" if i % 2 else "siyah")
    xk = MX - .082 - .0205
    K.egri("beyaz_kablo", [(xk, RY + .010, RZ + L35 - .06), (xk - .002, RY + .012, RZ + .9), (xk, RY + .010, RZ + .4), (xk - .004, RY + .02, RZ + .08), (xk - .02, RY + .05, RZ - .01), (xk - .045, RY + .07, .53), (xk - .055, RY + .075, .42), (-.165, .08, .30), (-.170, .06, .235)], .0036, "kablo_b")
    return K

def tele_kablo(K, e):
    """Kayan kattan sarkan kablo: kamera düğümünden sabit direğin tepesine. e'ye göre yeniden çizilir."""
    ad = "sarkan"
    if ad in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[ad])
    zu = RZ + .040 + L20 - .080 + e; za = RZ + L35 - .03; bos = max(0, 1.18 - (zu - za)); xk, yk = MX - .050, RY - .120
    P = [(xk, yk, zu), (xk + .01, yk + .05, zu - .10), (xk + .035 - .10 * bos, RY - .03 - .10 * bos, zu * .62 + za * .38), (xk + .015 - .16 * bos, RY - .04 - .10 * bos, zu * .3 + za * .7), (xk - .01 - .26 * bos, RY - .03 - .06 * bos, za + .05 - .36 * bos), (xk - .03 - .12 * bos, RY - .02, za - .02 - .30 * bos), (MX - .105, RY - .010, za - .02)]
    a = K.egri(ad, P, .0034, "kablo_b"); return a
