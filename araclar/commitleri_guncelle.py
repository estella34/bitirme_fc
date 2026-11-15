#!/usr/bin/env python3
"""docs/commitler.js dosyasını git geçmişinden yeniden üretir.

Proje günlüğü sayfası (docs/index.html) commit listesini bu dosyadan okur;
böylece sayfa internetsiz ve depo gizliyken de çalışır.

Kullanım (depo kökünden, push etmeden önce):
    python araclar/commitleri_guncelle.py
    git add docs/commitler.js && git commit -m "docs: commit listesi güncellendi"
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
HEDEF = KOK / "docs" / "commitler.js"
AYRAC = "\x1f"
ADET = 200


def main() -> None:
    bicim = AYRAC.join(["%h", "%H", "%an", "%aI", "%s"])
    cikti = subprocess.run(
        ["git", "log", f"-{ADET}", f"--format={bicim}", "--shortstat"],
        cwd=KOK, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    commitler: list[dict] = []
    for satir in cikti.splitlines():
        if AYRAC in satir:
            kisa, uzun, yazar, tarih, mesaj = satir.split(AYRAC, 4)
            commitler.append({"kisa": kisa, "hash": uzun, "yazar": yazar,
                              "tarih": tarih, "mesaj": mesaj, "dosya": 0})
        elif "changed" in satir and commitler:
            commitler[-1]["dosya"] = int(satir.strip().split()[0])
    HEDEF.write_text(
        "// Bu dosya araclar/commitleri_guncelle.py tarafından üretilir; elle düzenlemeyin.\n"
        "window.DEPOGOZ_COMMITLER = "
        + json.dumps(commitler, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8", newline="\n",
    )
    print(f"{len(commitler)} commit -> {HEDEF.relative_to(KOK)}")


if __name__ == "__main__":
    main()
