"""Direk parçalarını Bambu Lab A1 + ABS ayarlarıyla dilimlenmiş proje dosyalarına (.3mf) çevirir.

Bambu Studio'nun komut satırı ön ayarların "inherits" zincirini çözmüyor (filament PLA,
hızlar varsayılan kalıyor). Bu betik sistem ön ayarlarını zincir boyunca birleştirip
tam ayar dosyaları üretir, sonra her tablayı dilimletir. Çıkan .3mf Bambu Studio'da
açılınca ayarlarıyla gelir; doğrudan yazıcıya gönderilebilir.

Kullanım:  python3 bambu/tablalar.py        (önce ./build.sh ile stl/ üretilmiş olmalı)
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SYS = Path.home() / "Library/Application Support/BambuStudio/system/BBL"
BS = Path("/Applications/BambuStudio.app/Contents/MacOS/BambuStudio")

MACHINE = "Bambu Lab A1 0.4 nozzle"
PROCESS = HERE / "DepoGoz ABS direk @BBL A1.json"
FILAMENT = HERE / "DepoGoz ABS @BBL A1.json"

# A1'in standart tablası dokulu PEI. Başka tabla kullanılıyorsa burayı değiştirin.
BED_TYPE = "Textured PEI Plate"

# tabla adı: [(stl, adet)]
# Direğin bütün parçaları tek tablada (sığmazsa Bambu ikinci tabla açar).
# 35'liğe yalnız vida ve pimle bağlananlar (dış ölçü 34,5, orta delik 7,7: 30 Kasım ölçüsü).
VIDALI_35 = [
    ("taban", 1), ("yaka40_on", 1), ("yaka40_arka", 1), ("ust_bag", 1),   # baglanti40: demir (kullanıcı)
    ("zincir_sabit", 1), ("gergi_kizagi", 2), ("gevsek_ip_tutucu", 1), ("gevsek_ip_tutucu_on", 1),
]
# 35'liğin kanalına dil ile giren parçalar: kanal 30 Kasım'da ölçüldü (çıkıntılı kanal). Önce
# ek_deneme_dilleri'ndeki deneme40 ile baslik_deneme40'ı basıp kanala sokun; kayıyorsa bunları basın.
KANAL_35 = [("ayak20", 1), ("durdurucu40", 2), ("durdurucu_alt", 2)]
# 35'liğe hiç bağlı olmayanlar.
SIMDI = [
    ("yaka20", 1), ("kablo_kulagi", 1), ("ayak_orta", 1), ("yaka_orta", 1), ("durdurucu20", 2),
    ("tambur", 1), ("makara", 6), ("kablo_makara_yarim", 2), ("zincir_hareketli", 1), ("kablo_klips", 12),
]
TEK = SIMDI + VIDALI_35 + KANAL_35   # direğin bütün parçaları
# Sıra numaralı baskılar: her dosya tek tabla, sırayla basılır; kamera kutuları en sonda.
KUTU = [("kutu_govde", 1), ("kutu_kapak", 1)]
PLATES = {
    "1_direk_yakalar_makaralar": SIMDI,
    "2_direk_taban_ve_35_yakalari": VIDALI_35,
    "3_direk_35_kanal_parcalari": KANAL_35,
    "4_kamera_kutulari_PLA": [("kutu_govde", 3), ("kutu_kapak", 3)],
    "ek_deneme_dilleri": [("deneme20", 1), ("deneme40", 1), ("baslik_deneme20", 1), ("baslik_deneme40", 1)],
}


def index(kind: str) -> dict[str, Path]:
    out = {}
    for p in (SYS / kind).glob("*.json"):
        try:
            out[json.loads(p.read_text())["name"]] = p
        except (KeyError, json.JSONDecodeError):
            pass
    return out


def resolve(data: dict, idx: dict[str, Path]) -> dict:
    parent = data.get("inherits")
    base = resolve(json.loads(idx[parent].read_text()), idx) if parent else {}
    merged = {**base, **data}
    return merged


def flatten(src: Path | str, kind: str, out: Path) -> Path:
    idx = index(kind)
    data = json.loads(Path(src).read_text()) if isinstance(src, Path) else json.loads(idx[src].read_text())
    flat = resolve(data, idx)
    flat["inherits"] = data.get("inherits", "")
    flat["from"] = data.get("from", "system")
    for k in ("instantiation", "setting_id", "base_id"):
        flat.pop(k, None)
    if kind == "process":
        flat["curr_bed_type"] = BED_TYPE
    if kind == "machine":
        # Bambu Studio'nun yeni sürümleri makinenin başlangıç / bitiş / katman / filament değiştirme
        # kodlarını "<ad> template <anahtar>.json" dosyalarında tutuyor. Bunlar okunmazsa en alttaki
        # genel şablon kalıyor (A1'e uymaz, nozulu yalnız 205 °C'ye ısıtır). Hepsini ekle.
        name = data.get("name", src if isinstance(src, str) else "")
        for tp in (SYS / "machine").glob(f"{name} template *.json"):
            td = json.loads(tp.read_text())
            for k, v in td.items():
                if k not in ("name", "instantiation", "inherits", "from", "setting_id"):
                    flat[k] = v
    out.write_text(json.dumps(flat, indent=2, ensure_ascii=False))
    return out


# Tablaya özel işlem ayarı: deneme parçaları yalnız ölçü içindir, hızlı basılsın.
KUTU_AYAR = {"wall_loops": "3", "sparse_infill_density": "10%", "sparse_infill_pattern": "gyroid",
             "top_shell_layers": "4", "bottom_shell_layers": "3", "brim_type": "outer_only", "brim_width": "5"}
PLATE_PROCESS = {
    "ek_deneme_dilleri": {"wall_loops": "2", "sparse_infill_density": "15%", "top_shell_layers": "3"},
    "4_kamera_kutulari_PLA": KUTU_AYAR,
}
# PLA basılacak tablalar: Bambu'nun kendi PLA ve 0,20 mm ayarları (+ yukarıdaki farklar).
PLA = {"4_kamera_kutulari_PLA"}
PLA_PROCESS = "0.20mm Standard @BBL A1"
PLA_FILAMENT = "Generic PLA @BBL A1"

META = {"type", "name", "inherits", "from", "print_settings_id", "filament_settings_id",
        "compatible_printers", "version", "instantiation", "setting_id"}


def mark_differences(path: Path, extra: dict | None = None, pla: bool = False) -> None:
    """Komut satırı 3MF'e 'sistemden farklı ayarlar' listesini boş yazıyor; Bambu Studio açarken
    bu liste boşsa ayarlarımızı yok sayıp sistem ön ayarını gösteriyor. Listeyi doldur."""
    import zipfile
    base = set() if pla else set(json.loads(PROCESS.read_text()))
    proc = sorted((base | set(extra or {})) - META) + ["curr_bed_type"]
    fil = [] if pla else sorted(set(json.loads(FILAMENT.read_text())) - META)
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "Metadata/project_settings.config":
                cfg = json.loads(data)
                cfg["different_settings_to_system"] = [";".join(proc), ";".join(fil), ""]
                data = json.dumps(cfg, indent=4, ensure_ascii=False).encode()
            zout.writestr(item, data)
    tmp.replace(path)


def main() -> None:
    if not BS.exists():
        sys.exit("Bambu Studio bulunamadı: " + str(BS))
    tmp = HERE / ".duz"
    tmp.mkdir(exist_ok=True)
    machine = flatten(MACHINE, "machine", tmp / "makine.json")
    process = flatten(PROCESS, "process", tmp / "islem.json")
    filament = flatten(FILAMENT, "filament", tmp / "filament.json")
    pla_process = flatten(PLA_PROCESS, "process", tmp / "islem_pla.json")
    pla_filament = flatten(PLA_FILAMENT, "filament", tmp / "filament_pla.json")
    outdir = ROOT / "tablalar"
    outdir.mkdir(exist_ok=True)
    for plate, parts in PLATES.items():
        files = [str(ROOT / "stl" / f"{stl}.stl") for stl, n in parts for _ in range(n)]
        out = outdir / f"{plate}.3mf"
        pla = plate in PLA
        proc, fil = (pla_process, pla_filament) if pla else (process, filament)
        if plate in PLATE_PROCESS:
            base = proc
            proc = tmp / f"islem_{plate}.json"
            proc.write_text(json.dumps({**json.loads(base.read_text()), **PLATE_PROCESS[plate]}, indent=2))
        cmd = [str(BS), "--load-settings", f"{machine};{proc}", "--load-filaments", str(fil),
               "--arrange", "1", "--allow-rotations", "--slice", "0", "--export-3mf", str(out), *files]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0 or not out.exists():
            errs = [line for line in (r.stdout + r.stderr).splitlines() if "[error]" in line]
            sys.exit(f"{plate}: dilimlenemedi\n" + "\n".join(errs[-5:]))
        mark_differences(out, PLATE_PROCESS.get(plate), pla)
        # SD kart için: A1 dilimlenmiş dosyayı .gcode.3mf adıyla okur
        sd = ROOT / "sd_kart"
        sd.mkdir(exist_ok=True)
        shutil.copyfile(out, sd / f"{plate}.gcode.3mf")
        print(f"{plate}.3mf: {len(files)} parça" + (" (PLA)" if pla else " (ABS)"))


if __name__ == "__main__":
    main()
