"""Turda canlı okuma: süren çekimin aşaması ve son okunan kodlar görev durumunda görünür."""

from conftest import run_until

from envanter.robot.missions import _read_summary


def test_capture_reports_stages_in_order(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    seen: list[str] = []
    rt.submit_capture(None, on_stage=seen.append).result(timeout=60)
    assert seen[:2] == ["capturing", "decoding"] and seen[-1] == "saving"


def test_tour_shows_reading_stage_and_last_read(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    stages: set[str] = set()
    last: list[dict] = []

    def watch() -> bool:
        cur = rt.missions.current()
        if cur is None:
            return True
        if cur["reading"]:
            stages.add(cur["reading"]["stage"])
            assert cur["reading"]["elapsed_s"] >= 0
            assert cur["state"] == "capturing"
        if cur["last_read"]:
            last.append(cur["last_read"])
        return False

    m = rt.missions.start("tour", {"location": "A01-1-2"}, "ayse")
    run_until(rt, watch, max_s=600)
    assert rt.missions.last(m["id"])["status"] == "completed"
    assert "capturing" in stages or "decoding" in stages
    assert last, "son okuma görev sürerken görünmeli"
    lr = last[-1]
    assert lr["ok"] and lr["codes"] and lr["codes"][0]["text"]


def test_read_summary_keeps_items_once_and_caps():
    codes = [{"text": f"K-{i}", "kind": "item", "location_code": "A01-1-2"} for i in range(10)]
    codes += [{"text": "K-0", "kind": "item"}, {"text": "A01-1-2", "kind": "label"}]
    res = {"cameras": [{"codes": codes}], "failed": ["cam2"], "timing": {"total_ms": 1400}}
    s = _read_summary(res)
    assert [c["text"] for c in s["codes"]] == [f"K-{i}" for i in range(8)]
    assert s["more"] == 2 and s["failed"] == ["cam2"] and s["total_ms"] == 1400
    assert s["codes"][0]["location"] == "A01-1-2"
