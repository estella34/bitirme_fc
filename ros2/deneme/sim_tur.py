#!/usr/bin/env python3
"""Simülasyonda uçtan uca deneme: tam turu başlatır, bitene kadar izler, özet yazar.

Önce sunucu simülasyonda, ROS tarafı da çalışıyor olmalı (ros2/README.md → "Simülasyonda
deneme"). Yalnız standart kütüphane kullanır.

    python3 ros2/deneme/sim_tur.py --key dg_...            # ya da DEPOGOZ_API_KEY
    python3 ros2/deneme/sim_tur.py --key dg_... --engel    # yola engel koyarak (yalnız sim)

Çıkış kodu: tur tamamlandıysa ve senaryodaki bütün sorunlar yakalandıysa 0.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--key", default=os.environ.get("DEPOGOZ_API_KEY", ""))
    ap.add_argument("--seed", type=int, default=7, help="senaryo numarası")
    ap.add_argument("--timeout", type=float, default=3600, help="en uzun bekleme (sn)")
    ap.add_argument("--kind", default="tour", choices=["tour", "aisle", "manual"])
    args = ap.parse_args()
    if not args.key:
        sys.exit("API anahtarı gerekli (--key ya da DEPOGOZ_API_KEY)")

    def call(method: str, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(args.url + path, data=data, method=method)
        req.add_header("X-API-Key", args.key)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read()[:300].decode('utf-8', 'replace')}") from e

    st = call("GET", "/api/robot/state")
    if not st.get("sim"):
        sys.exit("Bu deneme yalnız simülasyon içindir (sunucu gerçek donanım kipinde).")
    print(f"konum kaynağı: {st['pose_source']}, konumlama kipi: {st.get('localization_mode')}")

    t0 = time.monotonic()
    while not st.get("pose_reliable"):
        if time.monotonic() - t0 > 60:
            sys.exit(f"Konum 60 sn içinde güvenilir olmadı: {st.get('ros') or st.get('localization')}")
        time.sleep(0.5)
        st = call("GET", "/api/robot/state")
    print(f"konum güvenilir ({time.monotonic() - t0:.1f} sn); ROS: {st.get('ros')}")

    params = {"scenario_seed": args.seed} if args.kind == "tour" else {}
    mission = call("POST", "/api/missions", {"kind": args.kind, "params": params})
    print("görev başladı:", mission["id"])

    worst_xy = worst_yaw = 0.0
    pauses, last_msg = [], ""
    t0 = time.monotonic()
    while True:
        time.sleep(0.5)
        st = call("GET", "/api/robot/state")
        err = st.get("pose_error")
        if err:
            worst_xy, worst_yaw = max(worst_xy, err["xy_m"]), max(worst_yaw, err["yaw_deg"])
        cur = st.get("mission")
        if cur is None:
            break
        if cur["status"] == "paused" and (not pauses or pauses[-1] != cur["pause_reason"]):
            pauses.append(cur["pause_reason"])
            print(f"  [{time.monotonic() - t0:6.0f} sn] DURAKLADI: {cur['pause_reason']}")
        if cur["message"] != last_msg:
            last_msg = cur["message"]
            print(f"  [{time.monotonic() - t0:6.0f} sn] {last_msg}  (%{cur['progress'] * 100:.0f})")
        if time.monotonic() - t0 > args.timeout:
            call("POST", "/api/missions/current/stop")
            sys.exit("Zaman aşımı: görev durduruldu")

    done = next(m for m in call("GET", f"/api/missions?warehouse_id={st['warehouse_id']}&limit=5") if m["id"] == mission["id"])
    res = done.get("result") or {}
    sc = res.get("scenario") or {}
    print()
    print(f"sonuç      : {done['status']} — {done['message']}")
    print(f"süre       : {time.monotonic() - t0:.0f} sn")
    print(f"çekim / kod: {res.get('captures')} / {res.get('codes')}  (hata: {res.get('errors')})")
    print(f"sayım      : {res.get('counts')}")
    if sc:
        print(f"senaryo    : {sc['detected']}/{sc['anomalies']} sorun yakalandı, {sc['false_alarms']} yanlış alarm")
    if st.get("pose_error") is not None:
        print(f"konum hatası (en kötü): {worst_xy:.3f} m, {worst_yaw:.1f}°")
    if pauses:
        print(f"duraklamalar: {pauses}")
    ok = done["status"] == "completed" and (not sc or (sc["detected"] == sc["anomalies"] and not sc["false_alarms"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
