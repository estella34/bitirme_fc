// Baskı parçalarının yeri: vurgu = parça adı; o parça turuncu, gerisi gri. Direk kapalı.
include <../direk_sigma.scad>
part = "yok";
vurgu = "taban";
yalniz = [];   // boşsa hepsi; doluysa yalnız bu parçalar (+ profiller)
kz = [];       // [z0, z1]: yalnız bu yükseklik dilimi
saydam = false;
TUR = "#f08a24"; GRI = saydam ? [0.62, 0.66, 0.71, 0.3] : "#c9cfd6"; PRF = saydam ? [0.75, 0.78, 0.82, 0.25] : "#e4e7ea";
TAK = ["#e8462b", "#2b7de8", "#16a36b"];   // takoz/makara haritası: 3 yer, 3 renk
module p(k, harita=-1) if (len(yalniz) == 0 || vurgu == k || len([for (y = yalniz) if (y == k) 1]) > 0) color(vurgu == k ? TUR : (vurgu == "harita_mak" || vurgu == "harita_tak") && harita >= 0 ? TAK[harita] : GRI) children();
Z0k = Z1C; Z2k = Z2C;
module sahne() {
color(PRF) for (s = [-1, 1]) translate([s*X40, 0, 0]) prof(P40, L);
color(PRF) for (s = [-1, 1]) translate([s*X20, 0, Z0k]) prof(P20, L);
color(PRF) for (s = [-1, 1]) translate([s*XM, 0, Z2k]) prof(P20, L);
if (len(yalniz) == 0) color([0.35, 0.38, 0.42, 0.3]) translate([0, 0, 70]) baglanti40();
p("taban") taban();
p("alt_takoz", vurgu == "harita_tak" ? 0 : -1) for (m = [0, 1]) mirror([m, 0, 0]) translate([0, 0, Z1C - CAP_T - 25]) durdurucu_alt();
p("tambur") translate([-DL/2, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
p("yon_makara", vurgu == "harita_mak" ? 0 : -1) for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
p("gergi") for (s = [-1, 1]) translate([s*(PB_X + P_R), ROPE_Y, 6]) gergi_kizagi();
p("gevsek") { translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu(); mirror([1, 0, 0]) translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu(); }
if (len(yalniz) == 0) color([0.27, 0.27, 0.27, 0.3]) translate([DL/2 + 7, DRUM_Y - 20, DRUM_Z - 20]) cube([58, 40, 40]);   // motor (temsilî)
p("ayak20") translate([0, 0, Z0k]) ayak20();
p("ust_takoz35", vurgu == "harita_tak" ? 1 : -1) { translate([0, 0, STOP40]) durdurucu40(); translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40(); }
p("yaka40") { translate([0, 0, L]) yaka40(); translate([0, 0, L]) mirror([1, 0, 0]) yaka40(); }
p("ust_bag") translate([0, 0, L]) ust_bag();
p("a_makara", vurgu == "harita_mak" ? 1 : -1) for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
p("ayak_orta") translate([0, 0, Z2k]) ayak_orta();
p("yaka_orta") translate([0, 0, Z2k + L]) yaka_orta();
p("ust_takoz20", vurgu == "harita_tak" ? 2 : -1) { translate([0, 0, Z0k + STOP20]) durdurucu20(); translate([0, 0, Z0k + STOP20]) mirror([1, 0, 0]) durdurucu20(); }
p("yaka20") translate([0, 0, Z0k + L]) yaka20();
p("kablo_kulagi") translate([0, 0, Z0k + L]) kablo_kulagi();
p("b_makara", vurgu == "harita_mak" ? 2 : -1) for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z0k + L - 15]) rotate([90, 0, 0]) makara();
p("kablo_makara") translate([SHV_X, CAB_Y + SHV_T/2, Z0k + L + SHV_Z]) rotate([90, 0, 0]) kablo_makara();
if (vurgu == "kutu" || vurgu == "zincir") {
    p("kutu") { kamera_kol(0, CAM_Z0[0]); kamera_kutu(0, CAM_Z0[0]);
                kamera_kol(1, Z0k + CAM_Z0[1]); kamera_kutu(1, Z0k + CAM_Z0[1]);
                kamera_kol(2, Z2k + CAM_Z0[2]); kamera_kutu(2, Z2k + CAM_Z0[2]); }
    p("zincir") { translate([F40 + 17.5, 0, CH_ZF]) zincir_sabit();
                  translate([ARM_X[1], 0, arm_z(Z0k + CAM_Z0[1]) - 10]) zincir_hareketli(); }
    color("#6b4f3a") zincir(0);
}
}
if (len(kz) == 2) intersection() { sahne(); translate([-1000, -1000, kz[0]]) cube([2000, 2000, kz[1] - kz[0]]); }
else sahne();
