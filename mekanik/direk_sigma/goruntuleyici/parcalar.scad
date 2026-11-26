// Görüntüleyici için montaj parçaları, e = 0 konumunda, montaj koordinatlarında.
// Kullanım: openscad -D 'c="yaka40_on"' -o parca/yaka40_on.stl parcalar.scad  (disa_aktar.sh)
include <../direk_sigma.scad>
c = "";
if (c == "p40_on")        translate([-X40, 0, 0]) prof(P40, L);
if (c == "p40_arka")      translate([X40, 0, 0]) prof(P40, L);
if (c == "yaka40_on")     translate([0, 0, L]) yaka40();
if (c == "yaka40_arka")   translate([0, 0, L]) mirror([1, 0, 0]) yaka40();
if (c == "baglanti_ust")  translate([0, 0, L - 50]) baglanti40();
if (c == "baglanti_alt")  translate([0, 0, 70]) baglanti40();
if (c == "taban")         taban();
if (c == "durdurucu40")   { translate([0, 0, STOP40]) durdurucu40(); translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40(); }
if (c == "tambur")        translate([-59, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
if (c == "makara_a")      for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
if (c == "makara_yon")    for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
if (c == "p20_on")        translate([-X20, 0, Z1C]) prof(P20, L);
if (c == "p20_arka")      translate([X20, 0, Z1C]) prof(P20, L);
if (c == "ayak20")        translate([0, 0, Z1C]) ayak20();
if (c == "yaka20")        translate([0, 0, Z1C + L]) yaka20();
if (c == "durdurucu20")   { translate([0, 0, Z1C + STOP20]) durdurucu20(); translate([0, 0, Z1C + STOP20]) mirror([1, 0, 0]) durdurucu20(); }
if (c == "makara_b")      for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z1C + L - 15]) rotate([90, 0, 0]) makara();
if (c == "p_orta")        translate([0, 0, Z2C]) prof(P20, L);
if (c == "ayak_orta")     translate([0, 0, Z2C]) ayak_orta();
if (c == "kapak_orta")    translate([0, 0, Z2C + L]) kapak_orta();
