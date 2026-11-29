#!/usr/bin/env bash
# direk_sigma.scad'dan baskı dosyalarını (stl/) ve önizlemeleri (onizleme/) üretir.
# Profil ölçüsü değişince direk_sigma.scad'ın başındaki P20 / P40 / L değerlerini düzeltip yeniden çalıştırın.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p stl onizleme
OS=(openscad --backend=manifold)
PARTS=(deneme20 deneme40 baslik_deneme20 baslik_deneme40 yaka40_on yaka40_arka ust_bag ayak20 yaka20
       ayak_orta yaka_orta durdurucu40 durdurucu20 baglanti40 taban tambur makara kablo_makara_yarim kablo_kulagi kablo_klips
       zincir_hareketli zincir_sabit kutu_govde kutu_kapak kutu_kapak1 durdurucu_alt gergi_kizagi gevsek_ip_tutucu gevsek_ip_tutucu_on)
for p in "${PARTS[@]}"; do
    echo "STL: $p"
    "${OS[@]}" --export-format binstl -D "part=\"$p\"" -o "stl/$p.stl" direk_sigma.scad 2>/dev/null
    "${OS[@]}" --render -D "part=\"$p\"" --imgsize=700,600 --colorscheme=Tomorrow \
        --autocenter --viewall --camera=0,0,0,55,0,30,0 -o "onizleme/$p.png" direk_sigma.scad 2>/dev/null
done
# Montaj: kapalı ve tam açık (bütün boy)
for ev in 0 1310; do
    echo "Montaj e=$ev"
    "${OS[@]}" --render -D 'part="montaj"' -D "e=$ev" --imgsize=500,1400 --colorscheme=Tomorrow \
        --autocenter --viewall --camera=0,0,0,80,0,325,0 -o "onizleme/montaj_e$ev.png" direk_sigma.scad 2>/dev/null
done
# Yakın planlar: 40'ların tepesi (yarı açık) ve taban (kapalı)
"${OS[@]}" --render -D 'part="montaj"' -D 'e=400' --imgsize=1000,900 --colorscheme=Tomorrow \
    --camera=0,-20,1660,65,0,300,520 -o onizleme/yakin_40_tepe.png direk_sigma.scad 2>/dev/null
"${OS[@]}" --render -D 'part="montaj"' -D 'e=0' --imgsize=1000,900 --colorscheme=Tomorrow \
    --camera=0,-30,40,60,0,300,520 -o onizleme/yakin_taban.png direk_sigma.scad 2>/dev/null
"${OS[@]}" --render -D 'part="montaj"' -D 'e=0' -D 'ipler=false' --imgsize=900,700 --colorscheme=Tomorrow \
    --camera=0,0,1700,0,0,0,330 -o onizleme/ustten.png direk_sigma.scad 2>/dev/null
# Bambu Studio varsa ABS tablalarını da dilimle
if [ -x /Applications/BambuStudio.app/Contents/MacOS/BambuStudio ]; then python3 bambu/tablalar.py; fi
echo "Bitti."
