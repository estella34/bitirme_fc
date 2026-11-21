"""sablon.html ile katman/ içindekileri tek dosyalık kokpit.html'e paketler.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/paketle.py
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

BURASI = Path(__file__).resolve().parent
KATMAN = BURASI / "katman"

html = (BURASI / "sablon.html").read_text(encoding="utf-8")
yer = json.loads((KATMAN / "yerlesim.json").read_text(encoding="utf-8"))
html = html.replace("__YERLESIM__", json.dumps(yer, ensure_ascii=False, separators=(",", ":")))


def gom(m: re.Match) -> str:
    ad = m.group(1)
    for uzanti, tur in (("png", "image/png"), ("jpg", "image/jpeg")):
        yol = KATMAN / f"{ad}.{uzanti}"
        if yol.exists():
            return f"data:{tur};base64,{base64.b64encode(yol.read_bytes()).decode()}"
    raise SystemExit(f"katman bulunamadı: {ad}")


html = re.sub(r"__IMG_([a-z0-9-]+)__", gom, html)
cikti = BURASI / "kokpit.html"
cikti.write_text(html, encoding="utf-8")
print(f"{cikti} · {cikti.stat().st_size / 1024:.0f} KB")
