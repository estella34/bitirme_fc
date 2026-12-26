"""Sahne 2: raf önünde merdiven; kamera aşağıdan yukarı bakıp yükselir (7 sn)."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); dunya(sc, (.10, .115, .14), .45)
D = dp.Depo(sc, 23); D.raf(Matrix.Translation((-13.5, 0, 0)), 10, ad="A"); D.raf(Matrix.Translation((13.5, -3.1, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), 10, ad="B")
D.zemin(-20, 20, -8, 8, (-.22, -2.88)); D.tavan(-20, 20, -8, 8, lamba_y=(-1.55,), guc=360)
# merdiven: iki ray, basamaklar, lastik ayaklar
alu = dp._m("merdiven", (.70, .71, .73), 1.0, .32); sar = dp._m("merd_s", (.85, .42, .02), 0, .45); kara = dp._m("kara", (.02, .02, .02), 0, .6)
L, egim = 4.55, math.radians(16); G = Matrix.Translation((.62, -1.33, 0)) @ Matrix.Rotation(-egim, 4, "X")
for s in (-1, 1):
    D.ob("ray", dp.duz_kutu("ray", (.028, .075, L), alu), G @ Matrix.Translation((s * .215, 0, L / 2))); D.ob("ayak", dp.duz_kutu("ayak", (.045, .10, .07), kara), G @ Matrix.Translation((s * .215, 0, .035))); D.ob("uc", dp.duz_kutu("uc", (.034, .082, .09), sar), G @ Matrix.Translation((s * .215, 0, L - .045)))
z = .30
while z < L - .15: D.ob("bas", dp.duz_kutu("bas", (.42, .055, .026), alu), G @ Matrix.Translation((0, 0, z)) @ Matrix.Rotation(egim, 4, "X")); z += .28
dp.sis(.030, (.42, .49, .58), .50)
N = 220; c = bpy.data.cameras.new("k"); k = bpy.data.objects.new("k", c); sc.collection.objects.link(k); sc.camera = k; c.sensor_width = 36; c.lens = 27; c.dof.use_dof = True; c.dof.aperture_fstop = 3.5; c.dof.focus_distance = 3.6; c.clip_end = 200
for f in range(0, N + 1, 5):
    e = yumusak(f / N * .92 + .04); bak(k, (2.55 - .75 * e, -2.62 + .10 * e, .62 + 1.55 * e), (.30 - .10 * e, .25, 2.10 + 1.62 * e), f)
if i0 == 0: disa(sc, k, N, T + "veri/w2.json", koliler=D.koliler)
ciz(sc, i0, i1, ad, cik)
