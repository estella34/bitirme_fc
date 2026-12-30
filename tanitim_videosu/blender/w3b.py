"""Sahne 3, tersine ifşa: robotun gözünden tek bir etiket görünür; kamera geri açılınca gözün robota ait olduğu anlaşılır.
Son kare telefon çekiminin 2:17'deki kamerasıyla aynıdır (w3 ile aynı depo, aynı robot konumu)."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp, robot as rb
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
DIK = bool(os.environ.get("DIK"))      # DIK=1: telefon (1080x1920) sürümü, 2:17 karesinin robotu ortalayan dik kırpması
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, *((1080, 1920) if DIK else (1920, 1080)), yuzde=yz); dunya(sc, (.10, .115, .14), .45)
g = json.load(open(T + "calisma/geo137.json")); k137 = json.load(open(T + "calisma/k137.json"))
D = dp.Depo(sc, 5)
# raf yerel x ekseni duvar boyunca; ön yüz (yerel −y) robota bakmalı
yon = math.radians(g["yon"]); u = Vector((math.cos(yon), math.sin(yon), 0)); n = Vector((0, 0, 1)).cross(u)   # yerel +y = z × x
P = Vector(g["alin"]); P.z = 0
if n.dot(Vector((0, 0, 0)) - P) > 0: u = -u; n = -n                       # derinlik robottan uzağa
R3 = Matrix((u, n, Vector((0, 0, 1)))).transposed().to_4x4(); M = Matrix.Translation(P) @ R3
def yerel(p): return M.inverted() @ Vector(p)
a, b = yerel(g["KL2"]), yerel(g["KL3"]); print("etiket yerel", a, b)
G = dp.GOZ; i2 = 6; x0 = a.x - (i2 + .5) * G - (-.62 if a.x > b.x else .62)      # KL-2, gözün ortasından biraz yanda
def goz(x): i = int((x - x0) // G); return i, x - (x0 + (i + .5) * G)
(ia, xa), (ib, xb) = goz(a.x), goz(b.x); kat = 2; z = dp.KATLAR[kat]; oz = {"z": a.z - z}
print("göz", ia, xa, ib, xb, "etiket yüksekliği", oz["z"])
def doldur(liste):  # aynı gözdeki öteki koliler
    L = list(liste); dolu = [(x - .29, x + .29) for x, _, _ in L]
    for x, no, bb in ((-.98, 11, 2), (-.40, 17, 0), (.22, 23, 2), (.86, 31, 0)):
        w = D.boylar[bb][0] / 2
        if all(x + w < s - .01 or x - w > e + .01 for s, e in dolu): L.append((x, no, bb)); dolu.append((x - w, x + w))
    return L
if ia == ib: oz[(ia, kat)] = doldur([(xa, 2, 5), (xb, 3, 5)])
else: oz[(ia, kat)] = doldur([(xa, 2, 5)]); oz[(ib, kat)] = doldur([(xb, 3, 5)])
D.boylar[5] = (.52, .55, .62); D.kme[5] = dp.kutu_me("koli5b", .52, .55, .62, [D.kar, D.ban, D.ciz])
# KL-4'ü de taşıyan göz yok; raf boydan boya
D.raf(M, 13, x0=x0, ad="A", ozel=oz)
M2 = Matrix.Translation(P - n * 7.6) @ R3 @ Matrix.Rotation(math.pi, 4, "Z")           # kameranın arkasında kalan karşı raf (yansıma ve gölge için)
M3 = Matrix.Translation(P + n * 4.2) @ R3
D.raf(M3, 13, x0=x0, ad="C")
Z = M; import bmesh
D.ob("zemin", dp.duz("zemin", [(-30, -9, 0), (30, -9, 0), (30, 12, 0), (-30, 12, 0)], dp.zemin_m()), Z)
for y in (-.28, -3.6): D.ob("cizgi", dp.duz("cizgi", [(-30, y - .045, .0012), (30, y - .045, .0012), (30, y + .045, .0012), (-30, y + .045, .0012)], D.sari), Z)
em = dp._m("led", (1, 1, 1)); bb = em.node_tree.nodes["Principled BSDF"]; bb.inputs["Emission Color"].default_value = (1, .965, .91, 1); bb.inputs["Emission Strength"].default_value = 14
D.ob("tavan", dp.duz("tavan", [(-30, -9, 7.2), (-30, 12, 7.2), (30, 12, 7.2), (30, -9, 7.2)], dp._m("tavan", (.055, .06, .068), 0, .8)), Z)
D.ob("arka", dp.duz("arka", [(-30, 11.5, 0), (30, 11.5, 0), (30, 11.5, 7.2), (-30, 11.5, 7.2)], dp._m("sonm", (.35, .39, .44), 0, .7)), Z)
D.ob("yan", dp.duz("yan", [(26, -9, 0), (26, 12, 0), (26, 12, 7.2), (26, -9, 7.2)], dp._m("sonm", (.35, .39, .44), 0, .7)), Z); D.ob("yan", dp.duz("yan", [(-26, -9, 0), (-26, 12, 0), (-26, 12, 7.2), (-26, -9, 7.2)], dp._m("sonm", (.35, .39, .44), 0, .7)), Z)
for x in range(-20, 22, 4):
    for yy, gg in ((-1.9, 185), (2.7, 60)):
        D.ob("led", dp.duz_kutu("led", (1.6, .14, .05), em), Z @ Matrix.Translation((x, yy, 6.2))); L = bpy.data.lights.new("led", "AREA"); L.shape = "RECTANGLE"; L.size, L.size_y = 1.6, .4; L.energy = gg; L.color = (1, .965, .91); o = bpy.data.objects.new("li", L); sc.collection.objects.link(o); o.matrix_world = Z @ Matrix.Translation((x, yy, 6.15))
u_ = Vector((u.x, u.y, 0))
# robot
K = rb.robot_kur(sc.collection); e = 2.578 - 2.016; K.kayan.location.z = e; rb.tele_kablo(K, e)
N = 171                                   # 23.2 -> 28.9 sn
# kamera: etiketin 30 cm önü -> robotun başının yanından arkaya -> yay çizerek 2:17 karesinin kamerasına
kam = kamera(sc, k137["R"], k137["t"], k137["f"]); Ms = kam.matrix_world.copy(); hedefP, hedefQ = Ms.to_translation(), Ms.to_quaternion(); kam.rotation_mode = "QUATERNION"
CXD, L0 = 1945, kam.data.lens
if DIK: kam.data.sensor_fit = "VERTICAL"; kam.data.sensor_height = 20.25; kam.data.shift_x = (CXD - 1920) / 2160
ET = Vector(g["KL2"]); nd = Vector((n.x, n.y, 0)) * -1; BAS = Vector((-.085, -.16, 2.545)); print("etiket", ET, "robota doğru", nd)
YP = [ET + nd * .212, ET + nd * .60 + Vector((-.05, 0, .045)), Vector((-.10, .74, 2.70)), Vector((.95, 2.05, 2.36)), hedefP]
def cr(P, x):      # Catmull-Rom
    k = min(int(x), len(P) - 2); u = x - k; a, b, c_, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
    if k == 0: a = b - (c_ - b) * .3
    if k == len(P) - 2: d = c_ + (c_ - b) * .15
    return .5 * ((2 * b) + (c_ - a) * u + (2 * a - 5 * b + 4 * c_ - d) * u * u + (3 * b - a - 3 * c_ + d) * u ** 3)
def ss(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)
UZ = []
for f in range(0, N + 1):
    t = f / 30; u = .55 * ss((t - .50) / 4.75) + .45 * yumusak((t - .50) / 4.75); x = 4 * u; p = cr(YP, x) + nd * (.022 * min(t, 1.4) * (1 - ss((x - .3) / 1.0))); hd = ET.lerp(BAS, ss((x - .55) / 1.35)); q = (hd - p).to_track_quat("-Z", "Y"); q = q.slerp(hedefQ, ss((x - 1.75) / 1.95)); kam.location = p; kam.rotation_quaternion = q
    if f and kam.rotation_quaternion.dot(UZ[-1]) < 0: kam.rotation_quaternion = -kam.rotation_quaternion
    UZ.append(kam.rotation_quaternion.copy()); kam.keyframe_insert("location", frame=f); kam.keyframe_insert("rotation_quaternion", frame=f)
    kam.data.dof.focus_distance = max(.2, (hd.lerp(Vector((0, 0, 1.4)), ss((x - 2) / 1.6)) - p).length); kam.data.dof.keyframe_insert("focus_distance", frame=f); kam.data.dof.aperture_fstop = 7.0 + 60 * ss((x - 2.2) / 1.5); kam.data.dof.keyframe_insert("aperture_fstop", frame=f)
    if DIK: kam.data.lens = L0 * (.80 + .20 * ss((x - 1.6) / 2.2)); kam.data.keyframe_insert("lens", frame=f)
kam.data.dof.use_dof = True
def izle(o): o.parent = K.kok
izle(alan(sc, (1.5, 1.9, 3.3), (0, 0, 1.2), .8, 150, (1, .97, .93), 1.6)); izle(alan(sc, (-1.7, 1.2, 2.6), (0, 0, 1.2), .7, 70, (.80, .89, 1), 1.6))
dp.sis(.020, (.34, .41, .50), .42)
# robotun yakınındaki malzemeler de sisten geçer; mesafe küçük olduğu için fark etmez
if i0 == 0: disa(sc, kam, N, T + ("dik/w3b.json" if DIK else "veri/w3b.json"), koliler=D.koliler, etiket=list(ET), n=[nd.x, nd.y], u=[u_.x, u_.y])
MASKE = bool(os.environ.get("MASKE"))      # MASKE=1: yalnız robotun saydam görüntüsü (yazı robotun arkasından geçsin diye)
if MASKE:
    def robotun(o):
        while o: 
            if o == K.kok: return True
            o = o.parent
        return False
    for o in list(sc.collection.all_objects):
        if o.type in ("MESH", "CURVE") and not robotun(o): o.hide_render = True
    kam.data.dof.use_dof = False
kl = os.environ.get("KARELER")
if kl:
    for f in map(int, kl.split(",")): ciz(sc, f, f, 1, cik, MASKE)
else: ciz(sc, i0, i1, ad, cik, MASKE)
