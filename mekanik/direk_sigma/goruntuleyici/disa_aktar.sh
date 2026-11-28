#!/usr/bin/env bash
# Montajı görüntüleyici için parça parça STL'ye çevirir ve parca.json'a paketler.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p parca
rm -f parca/*.stl
for c in p40_on p40_arka yaka40_on yaka40_arka ust_bag baglanti_alt taban durdurucu40 tambur makara_a makara_yon kamera1 kol1 zincir_sabit denetim anahtarlar \
         p20_on p20_arka ayak20 yaka20 durdurucu20 makara_b kablo_makara kamera2 kol2 zincir_hareketli p_orta_on p_orta_arka ayak_orta yaka_orta kamera3 kol3; do
    openscad --backend=manifold --export-format binstl -D 'part="yok"' -D "c=\"$c\"" -o "parca/$c.stl" parcalar.scad 2>/dev/null
done
python3 paketle.py
