"""parca/*.stl dosyalarını görüntüleyicinin okuduğu tek parca.json'a paketler (base64).
Artifact yayını .stl sunmuyor. Kullanım: önce disa_aktar.sh, sonra python3 paketle.py"""
import base64, json, pathlib
here = pathlib.Path(__file__).resolve().parent
data = {p.stem: base64.b64encode(p.read_bytes()).decode() for p in sorted((here / "parca").glob("*.stl"))}
(here / "parca.json").write_text(json.dumps(data))
print(len(data), "parça →", (here / "parca.json").stat().st_size // 1024, "KB")
