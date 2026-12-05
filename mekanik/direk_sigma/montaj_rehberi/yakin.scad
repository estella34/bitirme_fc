// Küçük parçaların yakın resmi: taşıyıcı parça gri, takılan parça turuncu ve yerinden biraz dışarıda, ok takma yönü.
include <../direk_sigma.scad>
part = "yok";
mod = "a_makara";
TUR = "#f08a24"; GRI = "#c9cfd6"; PRF = "#e4e7ea";
module ok(p, yon=[0,0,-1], len=30, d=4) color("#d12f2f") translate(p)
    rotate(yon == [0,0,-1] ? [0,0,0] : yon == [0,1,0] ? [90,0,0] : yon == [0,-1,0] ? [-90,0,0] : yon == [-1,0,0] ? [0,90,0] : [0,-90,0])
    { translate([0, 0, 8]) cylinder(d=d/2, h=len, $fn=16); cylinder(d1=0, d2=d*1.6, h=8, $fn=24); }
dx = 28;
if (mod == "a_makara") {
    color(GRI) { yaka40(); mirror([1, 0, 0]) yaka40(); }
    color(TUR) translate([PA_X, ROPE_Y + 3 - dx, -15]) rotate([90, 0, 0]) makara();
    ok([PA_X, ROPE_Y - dx + 10, -15 + 14], [0,1,0], 14);
}
if (mod == "b_makara") {
    color(GRI) { yaka20(); kablo_kulagi(); }
    color(TUR) translate([PB_X, ROPE_Y + 3 - dx, -15]) rotate([90, 0, 0]) makara();
    ok([PB_X, ROPE_Y - dx + 10, -15 + 14], [0,1,0], 14);
}
if (mod == "yon_makara") {
    color(GRI) taban();
    color(TUR) translate([PA_X + P_R - 3, -38, 14 + 45]) rotate([0, 90, 0]) makara();
    ok([PA_X + P_R, -38, 40], [0,0,-1], 14);
}
if (mod == "gergi") {
    color(GRI) taban();
    color(TUR) translate([PB_X + P_R, ROPE_Y, 6 + 50]) gergi_kizagi();
    ok([PB_X + P_R, ROPE_Y, 48], [0,0,-1], 14);
}
// takozlar: üstten kesit
module kesit(z0, z1) intersection() { children(); translate([-500, -500, z0]) cube([1000, 1000, z1 - z0]); }
module profiller() {
    color(PRF) for (s = [-1, 1]) translate([s*X40, 0, 0]) prof(P40, L);
    color(PRF) for (s = [-1, 1]) translate([s*X20, 0, Z1C]) prof(P20, L);
    color(PRF) for (s = [-1, 1]) translate([s*XM, 0, Z2C]) prof(P20, L);
}
if (mod == "alt_takoz") kesit(-5, 30) { profiller(); color(TUR) for (m = [0, 1]) mirror([m, 0, 0]) translate([0, 0, Z1C - CAP_T - 25]) durdurucu_alt(); }
if (mod == "ust_takoz35") kesit(STOP40 - 20, STOP40 + 25) { profiller(); color(TUR) { translate([0, 0, STOP40]) durdurucu40(); translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40(); } }
if (mod == "ust_takoz20") kesit(Z1C + STOP20 - 20, Z1C + STOP20 + 25) { profiller(); color(TUR) { translate([0, 0, Z1C + STOP20]) durdurucu20(); translate([0, 0, Z1C + STOP20]) mirror([1, 0, 0]) durdurucu20(); } }
