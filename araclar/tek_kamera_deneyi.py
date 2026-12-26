"""Tam tur deneyi, gerçek robottaki gibi TEK etiket kamerasıyla (sanal robot, sanal depo).
Raflar 1,75-3,25 m'de (kameranın görebildiği yükseklik). Direk üç yüksekliğe ayarlanır, her yükseklikte bir geçiş yapılır.
Kullanım: python tek_kamera.py <tohum,tohum,...> [taban_m] [yükseklikler mm,virgülle]"""
import os, sys, json, time, math
B = "/Users/emreercin/Desktop/bitirme/backend"; sys.path[:0] = [B, B + "/tests"]; sys.dont_write_bytecode = True
import conftest  # noqa: geçici veri klasörü, sanal kip
from sqlalchemy import select, update
T = [int(x) for x in sys.argv[1].split(",")]; TABAN = float(sys.argv[2]) if len(sys.argv) > 2 else 1.75
H = [float(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "2000,2500,3000").split(",")]
CIK = os.environ.get("CIKTI", "/Users/emreercin/Desktop/bitirme/var.nosync/tek_kamera/sonuc"); os.makedirs(CIK, exist_ok=True)
from envanter.db import init_db, SessionLocal
from envanter.models import Rack, Location, Observation
from envanter.robot.cameras import CameraHub, set_hub
from envanter.robot.runtime import RobotRuntime, set_runtime
from envanter.services.demo import ensure_demo_world
from envanter.services.settings_store import store, CameraNode
init_db(); ensure_demo_world()
with SessionLocal() as s: s.execute(update(Rack).values(base_height_m=TABAN)); s.commit()
store.invalidate()
store.update("localization", {"sim_realistic": True, "mode": "builtin"})
store.update("scan", {"sim_box_count": False})  # görünen koli sayısı verilmez: gerçek robot da bilmiyor
store.update("cameras", {"nodes": [CameraNode(id="cam1", name="Kamera 1", height_mm=H[0]).model_dump()]})
rt = RobotRuntime(None); hub = CameraHub(world_getter=lambda: rt.world); rt.hub = hub; rt.build(); set_runtime(rt); set_hub(hub)
for _ in range(3): rt.step(.05)
def direk(mm):  # direk yalnız robot dururken, geçişler arasında oynar
    for d in hub.devices.values(): d.node.height_mm = mm
    for n in store.cameras.nodes: n.height_mm = mm
    assert [d.node.height_mm for d in hub.devices.values()] == [mm]
for tohum in T:
    b = time.time(); t0 = rt.t
    while rt.localizer.state != "ok" and rt.t - t0 < 10: rt.step(.05)
    goz = {}; gec = []; hata = []; carp0 = rt.world.collisions
    for i, mm in enumerate(H):
        direk(mm); m = rt.missions.start("tour", {"scenario_seed": tohum, "reset": i == 0}, "deney"); g0 = rt.t; yol = 0.; son = rt.world.pose()
        while rt.missions.current() is not None:
            rt.step(.05); p = rt.world.pose(); yol += math.dist(p[:2], son[:2]); son = p; hata.append(math.dist(p[:2], (rt.x, rt.y))); assert rt.t - g0 < 3000
        r = rt.missions.last(m["id"]); gec.append(dict(mm=mm, durum=r["status"], sure=round(rt.t - g0, 1), yol=round(yol, 1), mesaj=r.get("message")))
        with SessionLocal() as s:
            son_t = s.scalar(select(Observation.scan_id).order_by(Observation.id.desc()).limit(1))
            n = 0
            for k, st in s.execute(select(Location.code, Observation.status).join(Location, Observation.location_id == Location.id).where(Observation.scan_id == son_t).order_by(Observation.id)): goz.setdefault(k, {})[i] = str(getattr(st, "value", st)); n += 1
            gec[-1]["goz"] = sum(i in v for v in goz.values())
    A = set(map(str, rt.world.anomalies)); bek = {k: len(v) for k, v in rt.world.expected.items()}
    sonra = {k: v[max(v)] for k, v in goz.items()}; bayrak = {k for k, v in sonra.items() if v in ("conflict", "unreadable")}; dogru = {k for k, v in sonra.items() if v == "verified"}
    o = dict(tohum=tohum, taban=TABAN, H=H, gecis=gec, goz=len(sonra), toplam=len(bek), anomali=len(A), bulunan=len(A & bayrak), yanlis_onay=sorted(A & dogru), gereksiz=sorted(bayrak - A), gereksiz_bos=sum(bek.get(k) == 0 for k in bayrak - A),
             gorulmeyen=sorted(set(bek) - set(sonra)), carpisma=rt.world.collisions - carp0, hata_ort=sum(hata) / len(hata), hata_max=max(hata), durumlar=sonra)
    json.dump(o, open(f"{CIK}/{tohum:02d}.json", "w"), ensure_ascii=False, indent=1)
    print(tohum, [g["durum"] for g in gec], "göz", o["goz"], "/", o["toplam"], "bulunan", o["bulunan"], "/", o["anomali"], "yanlış onay", o["yanlis_onay"], "gereksiz", len(o["gereksiz"]), "boş", o["gereksiz_bos"], "çarpışma", o["carpisma"], "hata cm", round(100 * o["hata_ort"], 1), round(100 * o["hata_max"], 1), "süre", [g["sure"] for g in gec], "yol", [g["yol"] for g in gec], "gerçek", round(time.time() - b), "sn", flush=True)
os._exit(0)
