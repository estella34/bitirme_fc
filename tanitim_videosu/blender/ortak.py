import bpy, math, sys, os, json
from mathutils import Matrix, Vector
def temizle():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def motor(sc, ad="BLENDER_EEVEE", ornek=32, w=1920, h=1080, yuzde=100):
    try: sc.render.engine = ad
    except TypeError: sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, yuzde; sc.render.fps = 30
    if ad == "CYCLES":
        p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = d.type == "METAL"
        sc.cycles.device = "GPU"; sc.cycles.samples = ornek; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02
        sc.cycles.max_bounces = 6; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False; sc.render.use_persistent_data = True
    else:
        e = sc.eevee; e.taa_render_samples = ornek
        for a, v in (("use_raytracing", True), ("use_shadows", True), ("shadow_pool_size", "1024"), ("shadow_ray_count", 1), ("shadow_step_count", 4)):
            try: setattr(e, a, v)
            except Exception as h: print("ayar yok", a, h)
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
def kamera(sc, R, t, f, W=3840, ad="kamera"):
    """OpenCV (R, t, f piksel) → Blender kamerası."""
    c = bpy.data.cameras.new(ad); o = bpy.data.objects.new(ad, c); sc.collection.objects.link(o)
    c.sensor_width = 36; c.lens = f / W * 36; c.clip_start = .05; c.clip_end = 200
    R = Matrix(R); F = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1))); Rb = F @ R; tb = F @ Vector(t)
    M = Rb.transposed().to_4x4(); M.translation = -(Rb.transposed() @ tb); o.matrix_world = M; sc.camera = o
    return o
def dunya(sc, renk=(.05, .05, .055), guc=1.0):
    w = bpy.data.worlds.new("d"); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (*renk, 1); b.inputs[1].default_value = guc; return w
def alan(sc, yer, hedef, boy, guc, renk=(1, 1, 1), boy2=None):
    l = bpy.data.lights.new("alan", "AREA"); l.energy = guc; l.color = renk; l.size = boy
    if boy2: l.shape = "RECTANGLE"; l.size_y = boy2
    o = bpy.data.objects.new("alan", l); sc.collection.objects.link(o); o.location = yer; o.rotation_euler = (Vector(hedef) - Vector(yer)).to_track_quat("-Z", "Y").to_euler(); return o

def arg():
    a = sys.argv[sys.argv.index("--") + 1:]; return a[0], int(a[1]), int(a[2]), int(a[3]), int(a[4]), int(a[5]), a[6]
def bak(k, p, h, f=None):
    k.location = p; k.rotation_euler = (Vector(h) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    if f is not None: k.keyframe_insert("location", frame=f); k.keyframe_insert("rotation_euler", frame=f)
def yumusak(t): t = max(0, min(1, t)); return t * t * t * (t * (6 * t - 15) + 10)
def cikis(t): t = max(0, min(1, t)); return 1 - (1 - t) ** 3
def ciz(sc, i0, i1, ad, cik, saydam=False):
    sc.frame_start, sc.frame_end, sc.frame_step = i0, i1, ad; s = sc.render.image_settings
    if saydam: sc.render.film_transparent = True; s.file_format = "PNG"; s.color_mode = "RGBA"; s.compression = 20
    else: s.file_format = "JPEG"; s.quality = 95
    sc.render.filepath = cik; bpy.ops.render.render(animation=True)
def disa(sc, k, N, yol, **ek):
    """Her karenin kamera matrisini yazar (sayfada 3B→2B izdüşüm için)."""
    K = []
    for f in range(0, N + 1): sc.frame_set(f); K.append([list(r) for r in k.matrix_world.inverted()])
    json.dump(dict(f=k.data.lens / 36 * 1920, W=1920, H=1080, M=K, **ek), open(yol, "w"))
