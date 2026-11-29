// Görüntüleyici için montaj parçaları, e = 0 konumunda, montaj koordinatlarında.
// Kullanım: openscad -D 'c="yaka40_on"' -o parca/yaka40_on.stl parcalar.scad  (disa_aktar.sh)
include <../direk_sigma.scad>
c = "";
if (c == "p40_on")        translate([-X40, 0, 0]) prof(P40, L);
if (c == "p40_arka")      translate([X40, 0, 0]) prof(P40, L);
if (c == "yaka40_on")     translate([0, 0, L]) yaka40();
if (c == "yaka40_arka")   translate([0, 0, L]) mirror([1, 0, 0]) yaka40();
if (c == "ust_bag")       translate([0, 0, L]) ust_bag();
if (c == "baglanti_alt")  translate([0, 0, 70]) baglanti40();
if (c == "taban")         taban();
if (c == "durdurucu40")   { translate([0, 0, STOP40]) durdurucu40(); translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40(); }
if (c == "tambur")        translate([-DL/2, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
if (c == "makara_a")      for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
if (c == "makara_yon")    for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
if (c == "kamera1")       kamera_kutu(0, CAM_Z0[0]);
if (c == "kol1")          kamera_kol(0, CAM_Z0[0]);
if (c == "zincir_sabit")  translate([F40 + 17.5, 0, CH_ZF]) zincir_sabit();
if (c == "p20_on")        translate([-X20, 0, Z1C]) prof(P20, L);
if (c == "p20_arka")      translate([X20, 0, Z1C]) prof(P20, L);
if (c == "ayak20")        translate([0, 0, Z1C]) ayak20();
if (c == "yaka20")        translate([0, 0, Z1C + L]) { yaka20(); kablo_kulagi(); }
if (c == "durdurucu20")   { translate([0, 0, Z1C + STOP20]) durdurucu20(); translate([0, 0, Z1C + STOP20]) mirror([1, 0, 0]) durdurucu20(); }
if (c == "makara_b")      for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z1C + L - 15]) rotate([90, 0, 0]) makara();
if (c == "kablo_makara")  translate([SHV_X, CAB_Y + SHV_T/2, Z1C + L + SHV_Z]) rotate([90, 0, 0]) kablo_makara();
if (c == "kamera2")       kamera_kutu(1, Z1C + CAM_Z0[1]);
if (c == "kol2")          kamera_kol(1, Z1C + CAM_Z0[1]);
if (c == "zincir_hareketli") translate([ARM_X[1], 0, arm_z(Z1C + CAM_Z0[1]) - 10]) zincir_hareketli();
if (c == "p_orta_on")     translate([-XM, 0, Z2C]) prof(P20, L);
if (c == "p_orta_arka")   translate([XM, 0, Z2C]) prof(P20, L);
if (c == "ayak_orta")     translate([0, 0, Z2C]) ayak_orta();
if (c == "yaka_orta")     translate([0, 0, Z2C + L]) yaka_orta();
if (c == "kamera3")       kamera_kutu(2, Z2C + CAM_Z0[2]);
if (c == "kol3")          kamera_kol(2, Z2C + CAM_Z0[2]);
if (c == "denetim")       {
    for (m = [0, 1]) mirror([m, 0, 0]) translate([0, 0, Z1C - CAP_T - 25]) durdurucu_alt();
    for (s = [-1, 1]) translate([s*(PB_X + P_R), ROPE_Y, 6]) gergi_kizagi();
    translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu();
    mirror([1, 0, 0]) translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu();
}
if (c == "anahtarlar")    {
    translate([0, -41 + SW_W/2 + 0.7, 16]) kw11();
    for (m = [0, 1]) mirror([m, 0, 0]) translate([PA_X + P_R + 0.6 + 2.5 + SW_H + 5, ROPE_Y, 43]) rotate([0, -90, 0]) kw11();
}
