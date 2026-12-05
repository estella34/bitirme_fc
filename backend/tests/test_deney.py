"""Okuma süresinin parçaları ve deney kaydı (görev ölçütleri, CSV)."""

from conftest import run_until

from envanter.robot.cameras.hub import pi_timing
from envanter.robot.deney import COLUMNS, Olcum, csv_metni


def test_pi_timing_splits_camera_and_transfer():
    t = pi_timing(9000.0, {"X-Capture-Ms": "1200", "X-Sensor-Ms": "900", "X-Encode-Ms": "300"})
    assert t == {
        "fetch_ms": 9000.0,
        "camera_ms": 1200.0,
        "sensor_ms": 900.0,
        "encode_ms": 300.0,
        "transfer_ms": 7800.0,
    }
    old = pi_timing(9000.0, {})  # ajan < 1.3.0: yalnız toplam bilinir
    assert old["fetch_ms"] == 9000.0 and old["camera_ms"] is None and old["transfer_ms"] is None


def test_capture_reports_timing_per_camera_and_phase(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01 rafının önü
    res = rt.submit_capture(None).result(timeout=60)
    t = res["timing"]
    assert set(t) == {"capture_ms", "decode_ms", "refocus_ms", "commit_ms", "total_ms"}
    assert t["total_ms"] >= t["capture_ms"] + t["decode_ms"] - 1
    for cam in res["cameras"]:
        ct = cam["timing"]
        assert ct["transfer_ms"] == 0 and ct["camera_ms"] >= 0 and "decode_ms" in ct


def test_mission_result_carries_metrics(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    m = rt.missions.start("tour", {"location": "A01-1-2"}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=600)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    met = res["result"]["metrics"]
    assert met["captures"] >= 1 and met["captures_with_codes"] >= 1 and met["read_rate"] > 0
    assert met["duration_s"] > 0 and met["distance_m"] > 0.1
    assert met["bays_total"] == 1 and met["bays_read"] == 1 and met["seconds_per_bay"] > 0
    assert met["wait_avg_s"] is not None and met["decode_avg_ms"] is not None
    assert met["transfer_avg_ms"] == 0
    assert met["conditions"]["simulation"] is True and met["conditions"]["cameras"]


def test_metrics_count_distance_pauses_and_arrivals():
    o = Olcum(t0=0.0, conditions={})
    for i in range(11):  # 1 m düz, 5–8 sn arası duraklamada
        o.izle(float(i), i * 0.1, 0.0, paused=5 < i <= 8)
    o.izle(11.0, 50.0, 0.0, paused=False)  # ışınlama yol sayılmaz
    o.okuma({"total_codes": 2, "failed": [], "cameras": [], "timing": {"total_ms": 3000}}, 4.0)
    o.basarisiz_okuma(2.0)
    o.varis({"pos_cm": 2.0, "yaw_deg": -1.0})
    o.varis({"pos_cm": 6.0, "yaw_deg": 0.5})
    met = o.ozet(12.0, {"bays": {"total": 3, "done": 3, "skipped": 1}})
    assert met["distance_m"] == 1.0 and met["paused_s"] == 3.0 and met["active_s"] == 9.0
    assert met["captures"] == 2 and met["read_rate"] == 0.5 and met["camera_failures"] == 1
    assert met["wait_avg_s"] == 3.0 and met["read_total_avg_ms"] == 3000
    assert met["bays_read"] == 2 and met["seconds_per_bay"] == 4.5
    assert met["arrival_pos_avg_cm"] == 4.0 and met["arrival_yaw_max_deg"] == 1.0


def test_csv_has_turkish_header_and_decimal_comma():
    mission = {
        "id": "G1",
        "kind": "tour",
        "status": "completed",
        "started_at": "2026-12-05T10:00:00+03:00",
        "result": {
            "note": "R2, pozlama 1000 µs",
            "metrics": {
                "read_rate": 0.75,
                "conditions": {"barcode_formats": ["Code128", "QRCode"]},
            },
        },
    }
    text = csv_metni([mission, {**mission, "id": "G0", "result": None}])
    lines = text.lstrip("﻿").splitlines()
    assert text.startswith("﻿") and lines[0].split(";") == [name for _, name in COLUMNS]
    row = dict(zip([k for k, _ in COLUMNS], lines[1].split(";"), strict=True))
    assert row["read_rate"] == "0,75" and row["note"] == "R2, pozlama 1000 µs"
    assert row["barcode_formats"] == "Code128 QRCode"
    assert len(lines) == 3  # ölçütü olmayan eski görev de satır olarak gelir


def test_csv_and_note_endpoints(client):
    r = client.get("/api/missions/metrics.csv", params={"warehouse_id": 1})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "okuma oranı" in r.text
    r = client.post("/api/missions/yok/note", json={"note": "x"})
    assert r.status_code == 404
