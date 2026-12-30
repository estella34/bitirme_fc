"""Simülasyondaki tam turun izi (videodaki çizgiler için). TOHUM=1,2,3 python -m pytest test_iz.py"""
import json, os, sys, time
sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/backend/tests")
from conftest import _database, run_until, sim_robot_estimated  # noqa
import pytest
CIK = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/veri/tur/"
@pytest.mark.parametrize("tohum", [int(x) for x in os.environ.get("TOHUM", "1").split(",")])
def test_iz(sim_robot_estimated, tohum):
    rt = sim_robot_estimated; b = time.time(); run_until(rt, lambda: rt.localizer.state == 'ok', max_s=10); m = rt.missions.start("tour", {"scenario_seed": tohum}, "ayse"); I = []; t0 = rt.t; n = 0; D = []; son = None
    while (c := rt.missions.current()) is not None:
        rt.step(.05); n += 1
        if n % 5 == 0: x, y, a = rt.world.pose(); I.append([round(rt.t - t0, 2), round(float(x), 3), round(float(y), 3), round(float(a), 3)])
        if c["state"] != son: son = c["state"]; D.append([round(rt.t - t0, 2), son])
        assert rt.t - t0 < 3000
    r = rt.missions.last(m["id"]); json.dump(dict(tohum=tohum, durum=r["status"], sonuc=r["result"], carpisma=rt.world.collisions, senaryo=rt.world.scenario, anomali=[str(k) for k in rt.world.anomalies], iz=I, hal=D), open(f"{CIK}{tohum:02d}.json", "w"), ensure_ascii=False, default=str)
    print(tohum, r["status"], "çarpışma", rt.world.collisions, "süre", I[-1][0], "gerçek", round(time.time() - b, 1), "sn", list(rt.world.anomalies)[:8])
