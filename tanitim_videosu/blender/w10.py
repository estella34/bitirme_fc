"""Sahne 10: gece deposu. Işıklar kısık; robot koridorda kameraya doğru gelir, lazeri ve okuma ışını görünür."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp, robot as rb
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); dunya(sc, (.035, .055, .095), .55); D = dp.Depo(sc, 21); W = 1.75
D.raf(Matrix.Translation((-40.6, W, 0)), 16, ad="A"); D.raf(Matrix.Translation((2.6, -W, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), 16, ad="B")
D.zemin(-48, 10, -9, 9, (-W + .22, W - .22)); D.tavan(-46, 6, -9, 9, lamba_y=(0,), guc=16, ara=6.4, renk=(.52, .70, 1)); led = bpy.data.materials["led"].node_tree.nodes["Principled BSDF"]; led.inputs["Emission Strength"].default_value = 2.2
D.ob("son", dp.duz("son", [(-44, -9, 0), (-44, 9, 0), (-44, 9, 7.2), (-44, -9, 7.2)], dp._m("sonm", (.10, .14, .20), 0, .7)), Matrix())
N, FPS = 270, 30; K = rb.robot_kur(sc.collection); K.kayan.location.z = .62; rb.tele_kablo(K, .62); YR = .42
def xr(t): u = min(1, t / 7.4); return -13.2 + 9.35 * (1 - (1 - u) ** 1.55)
for f in range(0, N + 1, 2):
    x = xr(f / FPS); K.kok.location = (x, YR, 0); K.kok.keyframe_insert("location", frame=f)
    for w_ in K.tekerler: w_.rotation_euler = (0, x / rb.R_T, 0); w_.keyframe_insert("rotation_euler", index=1, frame=f)
def izle(o): o.parent = K.kok; return o
izle(alan(sc, (2.1, -.9, 2.8), (0, 0, 1.1), .5, 105, (1, .95, .88))); izle(alan(sc, (2.3, .5, .75), (.3, 0, .25), .5, 16, (1, .96, .92))); izle(alan(sc, (-1.2, .5, 3.4), (0, 0, 1.4), .4, 70, (.62, .78, 1))); izle(alan(sc, (.5, -.5, 2.7), (0, -2.2, 2.2), .35, 34, (1, .93, .84)))
pl = bpy.data.lights.new("lz", "POINT"); pl.energy = 9; pl.color = (1, .33, .05); pl.shadow_soft_size = .05; po = bpy.data.objects.new("lz", pl); sc.collection.objects.link(po); po.location = (.30, -.045, .66); izle(po)
def isik(ad, renk, guc):
    m = bpy.data.materials.new(ad); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.remove(n["Principled BSDF"]); m.surface_render_method = "BLENDED"; m.show_transparent_back = True; m.use_transparent_shadow = True
    e = n.new("ShaderNodeEmission"); e.inputs[0].default_value = (*renk, 1); e.inputs[1].default_value = guc; t = n.new("ShaderNodeBsdfTransparent"); x = n.new("ShaderNodeMixShader"); a = n.new("ShaderNodeAttribute"); a.attribute_name = "a"; l.new(a.outputs["Fac"], x.inputs[0]); l.new(t.outputs[0], x.inputs[1]); l.new(e.outputs[0], x.inputs[2]); l.new(x.outputs[0], n["Material Output"].inputs[0]); return m
def ag(ad, V, F, A, m, ust=None):
    me = bpy.data.meshes.new(ad); me.from_pydata([tuple(v) for v in V], [], F); t = me.attributes.new("a", "FLOAT", "POINT"); t.data.foreach_set("value", A); me.materials.append(m); o = bpy.data.objects.new(ad, me); sc.collection.objects.link(o); o.parent = ust; o.visible_shadow = False; return o
TU = isik("lazer", (1, .22, .02), 2.0); V, F, A = [], [], []; NA, NR = 270, 14; LX, LY, LZ = .110, -.045, .586
for i in range(NA + 1):                        # tarama düzlemi raf yüzlerinde biter
    th = math.radians(-135 + 270 * i / NA); c_, s_ = math.cos(th), math.sin(th); rm = 3.4
    if abs(s_) > 1e-4: rm = min(rm, ((W - YR - LY) if s_ > 0 else (W + YR + LY)) / abs(s_))
    for j in range(NR + 1): r = .08 + (rm - .08) * j / NR; V.append((LX + r * c_, LY + r * s_, LZ)); A.append((.20 if i % 6 == 0 else .055) * (1.05 - r / 3.6) + (.75 if j == NR and rm < 3.39 else 0))
for i in range(NA):
    for j in range(NR): p = i * (NR + 1) + j; F.append((p, p + 1, p + NR + 2, p + NR + 1))
ag("lazer", V, F, A, TU, K.kok)
BE = isik("okuma", (1, .80, .60), 1.5); a = Vector((-.08, -.25, 2.638)); yy = -W - YR + .006; B_ = [Vector((-.55, yy, 2.16)), Vector((.60, yy, 2.16)), Vector((.60, yy, 3.02)), Vector((-.55, yy, 3.02))]
ag("huzme", [a] + B_, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)], [.10] + [.012] * 4, BE, K.kok); V, F = [], []
for p, q in zip(B_, B_[1:] + B_[:1]):
    d = (q - p).normalized() * .010; nn = Vector((-d.z, 0, d.x)); r = len(V); V += [p - nn, q - nn, q + nn, p + nn]; F.append((r, r + 1, r + 2, r + 3))
ag("cerceve", V, F, [.95] * len(V), isik("cerc", (1, .30, .03), 3.0), K.kok)
c = bpy.data.cameras.new("k"); k = bpy.data.objects.new("k", c); sc.collection.objects.link(k); sc.camera = k; c.sensor_width = 36; c.lens = 29; c.clip_end = 200; c.dof.use_dof = True; c.dof.aperture_fstop = 4.0
for f in range(0, N + 1, 3):
    t = f / FPS; u = yumusak(t / 9.0); p = Vector((2.0 - .9 * u, -.62 - .10 * u, .95 + .45 * u)); bak(k, p, (-5.4, -.24 - .08 * u, 1.72 - .10 * u), f); c.dof.focus_distance = max(2.2, (Vector((xr(t), YR, 1.4)) - p).length); c.dof.keyframe_insert("focus_distance", frame=f)
dp.sis(.050, (.055, .085, .145), .62)
if i0 == 0: disa(sc, k, N, T + "veri/w10.json", X=[xr(f / FPS) for f in range(N + 1)])
kl = os.environ.get("KARELER")
if kl:
    for f in map(int, kl.split(",")): ciz(sc, f, f, 1, cik)
else: ciz(sc, i0, min(i1, N), ad, cik)
