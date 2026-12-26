"""Sahne 5, ilerleme: telefon çekimiyle aynı açıdan yalnız sanal depo (robot sonradan gerçek görüntüden eklenir). Tek kare."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp, robot as rb
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); dunya(sc, (.10, .115, .14), .45)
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
if ia == ib: oz[(ia, kat)] = doldur([(xa, 4, 5), (xb, 3, 5)])
else: oz[(ia, kat)] = doldur([(xa, 4, 5)]); oz[(ib, kat)] = doldur([(xb, 3, 5)])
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
# ---- telefon çekiminin (2:28) kamerası, sabitlenmiş tuval üzerinde: calisma/kalib148.py + veri/pano5_R.npy
c5 = json.load(open(T + "calisma/k5b.json")); W5, H5, OX, OY = 2720, 1530, -120, -230; sc.render.resolution_x, sc.render.resolution_y = W5, H5
kam = kamera(sc, c5["R"], c5["t"], c5["f"], W=W5); kam.data.shift_x = ((OX + W5 / 2) - c5["cx"]) / W5; kam.data.shift_y = -((OY + H5 / 2) - c5["cy"]) / W5
alan(sc, (1.6, 1.4, 3.4), (.4, -.6, 2.2), 1.4, 95, (1, .97, .93), 1.6); alan(sc, (-1.2, 1.6, 2.4), (.2, -.6, 1.4), 1.2, 45, (.82, .90, 1), 1.6)
dp.sis(.020, (.34, .41, .50), .42)
Mi = kam.matrix_world.inverted()
json.dump(dict(W=W5, H=H5, ox=OX, oy=OY, M=[list(r) for r in Mi], f=c5["f"], koliler=D.koliler), open(T + "veri/w5b.json", "w"))
sc.render.filepath = cik; sc.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True)
