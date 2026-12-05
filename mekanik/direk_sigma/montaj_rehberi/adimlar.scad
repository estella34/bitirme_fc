// Montaj rehberi sahneleri: adim = 2..10. Yeni takılanlar turuncu, öncekiler gri.
include <../direk_sigma.scad>
part = "yok";
adim = 2;
YENI = "#f08a24"; ESKI = "#b8c0c9"; PROF = "#d9dde2"; DEMIR = "#59616b"; DON = "#e8c040";
module c(a) color(a == adim ? YENI : (a < adim ? ESKI : [0,0,0,0])) children();
module cp(a) color(a == adim ? YENI : PROF) children();   // profil: hep görünür
module ok(p, len=250, d=14) color("#d12f2f") translate(p) { translate([0,0,40]) cylinder(d=d/2, h=len); cylinder(d1=0, d2=d*2, h=40); }

ZK = 0;                                  // kapalı
Z0k = Z1C; Z2k = Z2C;
// 2. 35'likler, taban, alt takozlar, alt sağ bağ (demir)
if (adim >= 2) {
    cp(2) for (s = [-1, 1]) translate([s*X40, 0, 0]) prof(P40, L);
    c(2) taban();
    c(2) for (m = [0, 1]) mirror([m, 0, 0]) translate([0, 0, Z1C - CAP_T - 25]) durdurucu_alt();
    color(adim == 2 ? YENI : DEMIR) translate([0, 0, 70]) baglanti40();
}
// 3. taban donanımı
if (adim >= 3) {
    c(3) translate([-DL/2, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
    c(3) for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
    c(3) for (s = [-1, 1]) translate([s*(PB_X + P_R), ROPE_Y, 6]) gergi_kizagi();
    c(3) { translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu(); mirror([1, 0, 0]) translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu(); }
    if (adim == 3) color(YENI) {
        translate([0, -41 + SW_W/2 + 0.7, 16]) kw11();
        for (m = [0, 1]) mirror([m, 0, 0]) translate([PA_X + P_R + 0.6 + 2.5 + SW_H + 5, ROPE_Y, 43]) rotate([0, -90, 0]) kw11();
        translate([DL/2 + 7, DRUM_Y - 20, DRUM_Z - 20]) cube([58, 40, 40]);   // motor (temsilî)
    }
    if (adim > 3) color(ESKI) {
        translate([0, -41 + SW_W/2 + 0.7, 16]) cube([SW_L, SW_W, SW_H], center=true);
        translate([DL/2 + 7, DRUM_Y - 20, DRUM_Z - 20]) cube([58, 40, 40]);
    }
}
// 4. 20 çifti + ayak20, yukarıdan iniyor (adım 4'te havada)
d4 = adim == 4 ? L - Z0k + 70 : 0;
if (adim >= 4) {
    cp(4) for (s = [-1, 1]) translate([s*X20, 0, Z0k + d4]) prof(P20, L);
    c(4) translate([0, 0, Z0k + d4]) ayak20();
    if (adim == 4) for (s = [-1, 1]) ok([s*(X40 + 30), 0, L + 10], 60, 12);
}
// 5. üst takozlar (35'in iç kanalı)
z5 = adim == 5 ? L + 90 : STOP40;
if (adim >= 5) c(5) { translate([0, 0, z5]) durdurucu40(); translate([0, 0, z5]) mirror([1, 0, 0]) durdurucu40(); }
if (adim == 5) for (s = [-1, 1]) ok([s*(X40 - 6), 0, L + 40], 30, 10);
// 6. 35 yakaları, A makaraları, üst bağ
if (adim >= 6) {
    c(6) { translate([0, 0, L]) yaka40(); translate([0, 0, L]) mirror([1, 0, 0]) yaka40(); translate([0, 0, L]) ust_bag(); }
    c(6) for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
}
// 7. orta çift + ayak_orta + yaka_orta, yukarıdan iniyor
d7 = adim == 7 ? Z0k + L - Z2k + 70 : 0;
if (adim >= 7) {
    cp(7) for (s = [-1, 1]) translate([s*XM, 0, Z2k + d7]) prof(P20, L);
    c(7) { translate([0, 0, Z2k + d7]) ayak_orta(); translate([0, 0, Z2k + d7 + L]) yaka_orta(); }
    if (adim == 7) for (s = [-1, 1]) ok([s*(X20 + 28), 0, Z0k + L + 10], 60, 12);
}
// 8. üst takozlar (20'nin iç kanalı), 20 yakası, B makaraları, kablo kulağı ve makarası
if (adim >= 8) {
    c(8) { translate([0, 0, Z0k + STOP20]) durdurucu20(); translate([0, 0, Z0k + STOP20]) mirror([1, 0, 0]) durdurucu20(); }
    c(8) { translate([0, 0, Z0k + L]) yaka20(); translate([0, 0, Z0k + L]) kablo_kulagi(); }
    c(8) for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z0k + L - 15]) rotate([90, 0, 0]) makara();
    c(8) translate([SHV_X, CAB_Y + SHV_T/2, Z0k + L + SHV_Z]) rotate([90, 0, 0]) kablo_makara();
}
// 9. ipler ve 3. kameranın kablosu (kalın çizildi)
module kalin(x, z0, z1, y=ROPE_Y, d=6) if (z1 > z0) translate([x, y, z0]) cylinder(d=d, h=z1 - z0, $fn=10);
if (adim >= 9) color(adim == 9 ? "#d12f2f" : "#c96a6a") {
    for (s = [-1, 1]) {
        kalin(s*(PA_X + P_R), 14, L - 15); kalin(s*(PA_X - P_R), Z0k + 12, L - 15);
        kalin(s*(PB_X + P_R), 25, Z0k + L - 15); kalin(s*(PB_X - P_R), Z2k + 12, Z0k + L - 15);
    }
}
if (adim >= 9) color(adim == 9 ? "#1d9e75" : "#7fbfa8") {
    kalin(CAB_UP, 40, Z0k + L + SHV_Z, CAB_Y, 9);
    kalin(CAB_DN, Z2k - CAP_T + UT_R + 4, Z0k + L + SHV_Z, CAB_Y, 9);
    kalin(CAB_UP2, Z2k - CAP_T + UT_R + 4, Z2k + L, CAB_Y, 9);
}
// 10. kameralar: kollar + köşeler + kutular, kablo zinciri
if (adim >= 10) color(YENI) {
    kamera_kol(0, CAM_Z0[0]); kamera_kutu(0, CAM_Z0[0]);
    kamera_kol(1, Z0k + CAM_Z0[1]); kamera_kutu(1, Z0k + CAM_Z0[1]);
    kamera_kol(2, Z2k + CAM_Z0[2]); kamera_kutu(2, Z2k + CAM_Z0[2]);
    translate([F40 + 17.5, 0, CH_ZF]) zincir_sabit();
    translate([ARM_X[1], 0, arm_z(Z0k + CAM_Z0[1]) - 10]) zincir_hareketli();
}
if (adim >= 10) color("#6b4f3a") zincir(0);
