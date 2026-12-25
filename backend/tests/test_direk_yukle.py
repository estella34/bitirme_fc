"""Direk kartı yükleyicisi: sürüş kartının üstüne asla yazılmaz."""

import importlib.util
from pathlib import Path

import pytest

from envanter.robot import protocol

YOL = Path(__file__).resolve().parents[2] / "jetson" / "scripts" / "direk_yukle.py"
spec = importlib.util.spec_from_file_location("direk_yukle", YOL)
dy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dy)


def test_boards_are_recognised_by_what_the_sketches_print():
    fw = YOL.parents[2] / "firmware"
    assert 'FW_NAME "depogoz-surus"' in (fw / "surus/surus.ino").read_text("utf-8")
    assert 'FW_NAME "depogoz-direk"' in (fw / "direk/direk.ino").read_text("utf-8")
    assert "Hazir. i=ileri g=geri" in (fw / "direk_test/direk_test.ino").read_text("utf-8")
    assert dy.siniflandir("ID depogoz-surus 1.3.1 style=4*00") == dy.SURUS
    assert dy.siniflandir("ID depogoz-direk 1.0.0*00") == dy.DIREK
    assert dy.siniflandir("Hazir. i=ileri g=geri d=dur +/-=hiz") == dy.ESKI_TEST
    assert dy.siniflandir("T 100 0 0 0 0 0 0*00") == dy.BILINMIYOR
    assert protocol.CMD_IDENT == b"I*49\n"


def test_picks_only_the_mast_board():
    kartlar = {"/dev/ttyUSB0": dy.SURUS, "/dev/ttyUSB1": dy.ESKI_TEST}
    assert dy.sec(kartlar, None) == "/dev/ttyUSB1"
    with pytest.raises(SystemExit, match="sürüş kartı"):
        dy.sec(kartlar, "/dev/ttyUSB0")


@pytest.mark.parametrize(
    "kartlar",
    [
        {},
        {"a": dy.SURUS},
        {"a": dy.SURUS, "b": dy.BILINMIYOR},
        {"a": dy.DIREK, "b": dy.ESKI_TEST},
    ],
)
def test_refuses_when_not_certain(kartlar):
    with pytest.raises(SystemExit):
        dy.sec(kartlar, None)


def _calistir(monkeypatch, metinler, argv=()):
    komutlar = []

    class Sonuc:
        returncode = 3  # servis kapalı

    monkeypatch.setattr(dy.shutil, "which", lambda ad, path=None: ad)
    monkeypatch.setattr(dy.subprocess, "run", lambda k, **_: komutlar.append(k) or Sonuc())
    monkeypatch.setattr(dy.time, "sleep", lambda _s: None)
    monkeypatch.setattr(dy, "portlar", lambda: list(metinler))
    monkeypatch.setattr(dy, "dinle", lambda p: metinler[p].pop(0))
    monkeypatch.setattr("sys.argv", ["direk_yukle.py", *argv])
    try:
        dy.main()
    finally:
        yukleme = [k for k in komutlar if "upload" in k]
    return yukleme


def test_full_run_uploads_to_mast_board_only(monkeypatch):
    y = _calistir(
        monkeypatch,
        {
            "usb0": ["ID depogoz-surus 1.3.1"],
            "usb1": ["Hazir. i=ileri g=geri d=dur", "ID depogoz-direk 1.0.0"],
        },
    )
    assert len(y) == 1 and y[0][y[0].index("-p") + 1] == "usb1"


def test_look_only_uploads_nothing(monkeypatch):
    assert _calistir(monkeypatch, {"usb1": ["ID depogoz-direk 1.0.0"]}, ["--bak"]) == []


def test_reports_when_board_does_not_come_back(monkeypatch):
    with pytest.raises(SystemExit, match="tanıtmadı"):
        _calistir(monkeypatch, {"usb1": ["ID depogoz-direk 1.0.0", ""]})
