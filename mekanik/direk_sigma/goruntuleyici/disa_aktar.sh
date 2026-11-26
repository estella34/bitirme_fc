#!/usr/bin/env bash
# Montajı görüntüleyici için parça parça STL'ye çevirir ve parca.json'a paketler.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p parca
for c in p40_on p40_arka yaka40_on yaka40_arka baglanti_ust baglanti_alt taban durdurucu40 tambur makara_a makara_yon \
         p20_on p20_arka ayak20 yaka20 durdurucu20 makara_b p_orta ayak_orta kapak_orta; do
    openscad --backend=manifold --export-format binstl -D 'part="yok"' -D "c=\"$c\"" -o "parca/$c.stl" parcalar.scad 2>/dev/null
done
python3 paketle.py
