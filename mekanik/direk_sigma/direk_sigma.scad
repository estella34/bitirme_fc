// DepoGöz — sigma profilli teleskopik direk (3 kademe): basılacak parçalar
//
// Düzen (üstten, önden arkaya):  40 | 20 | 20 | 20 | 40
//   - İki 40'lık araca sabit (biri önde, biri arkada), aralarında 80 mm boşluk.
//   - Boşlukta iki 20'lik birlikte kayar (20 çifti), ortadaki 20'lik onların arasında kayar.
//   - Motor ipi (A) 40'ın tepesindeki makaradan 20 çiftinin dibine iner: 20 çifti x çıkar.
//   - İkinci ip (B) ucu şasiye bağlı, 20 çiftinin tepesindeki makaradan ortadaki 20'liğin
//     dibine iner: ortadaki 2x çıkar. İpler iki yanda simetrik (önde ve arkada birer takım).
//   - Her geçişte baskı parçanın T biçimli dili karşıdaki profilin kanalına girer;
//     5 mm'lik aradaki blok (pabuç) karşı yüze dayanır.
//   - Tam açıklıkta ayaklar, kanala vidalanan durdurucu takozlara dayanır (kama ile
//     boşluk alınır). Takoz kanalda kaydırılarak ayarlanır: profil boyları birebir
//     aynı olmasa da çalışır.
//
// Eksenler: x önden (-) arkaya (+), y aracın solundan (-) sağına (+), z yukarı.
// z = 0 aracın üst plakası (40'lıkların oturduğu yüzey).
// Sağ (+y): bağlantı plakaları, kameralar.  Sol (-y): ipler, makaralar, motor.
//
// Kullanım:  openscad -D 'part="yaka40_on"' -o yaka40_on.stl direk_sigma.scad
//            part="montaj" → montaj görünümü, e = 20 çiftinin açıklığı (mm)

part = "montaj";   // parcalar.scad içinden "yok" verilir
e = 0;
ipler = true;          // montajda ipleri çiz

// ---------------------------------------------------------------------------
// Profil ölçüleri. STANDART DEĞERLER: kumpasla ölçüp düzeltin, sonra build.sh.
// [kenar, kanal ağzı, dudak kalınlığı, kanal içi genişlik, kanal derinliği, orta delik]
P20 = [20, 6.2, 1.8, 11.0,  6.1, 4.9];   // 20x20, 6'lık kanal (orta delik: 4,8 pim oturdu)
P40 = [35, 8.2, 2.2, 14.0, 11.0, 6.8];   // kalın profil: 35x35 ("40'lık" denen profil ölçülünce 35 çıktı,
                                         // 26 Kasım). KANAL ÖLÇÜSÜ BİLİNMİYOR: 40'lık deneme dilleri
                                         // bu kanala girmedi. Ölçülünce düzeltilecek; o zamana dek
                                         // kalın profile giren parçalar (ayak20 dili, durdurucu40) yanlış.

L   = 1650;    // profil boyu (hepsi; birkaç mm fark durdurucuyla karşılanır)
OVL = 300;     // tam açıkken iki kademe arası bindirme
G   = 5;       // komşu profil yüzleri arası
Z1C = 40;      // kapalıyken 20 çiftinin dibi (araç plakasından)
Z2C = 60;      // kapalıyken ortadaki 20'liğin dibi
STROKE = L - OVL - Z1C;   // 20 çiftinin yolu; ortadaki bunun iki katı

CAP_T = 8;     // profil ucuna oturan başlık kalınlığı
FIN_H = 40;    // kayma dilinin boyu (kanal boyunca)
CL    = 0.2;   // pabuç ile karşı yüz arası boşluk
NECK_CL = 0.2; // dil boynu ile kanal ağzı arası (her yanda); denemede en iyi kayan buydu
PIN20 = 4.8;   // başlıkların orta deliğe giren pimi (20'likte denendi: tam oturuyor)
PIN40 = 6.6;   // kalın profilin orta deliği için (denenmedi; standart delik 6,8)

// İp düzlemi ve makaralar
ROPE_Y = -30;
PA_X = 33;     // 40 yakasındaki A makarası (x = -PA_X önde, +PA_X arkada)
PB_X = 12;     // 20 yakasındaki B makarası
P_R  = 8;      // ipin makara merkezine uzaklığı
DRUM_Y = -75; DRUM_Z = 24;

// Hırdavat delikleri
M3 = 3.4; M4 = 4.5; M5 = 5.5; M6 = 6.5; M8 = 8.5;

$fn = 40;

// ---------------------------------------------------------------------------
function nw(P) = P[1] - 2*NECK_CL;                // dil boynu genişliği
function hw(P) = P[3] - 1.5;                       // dil başı genişliği
function ht(P) = min(3, P[4] - P[2] - 0.8);       // dil başı kalınlığı
function nd(P) = P[2] + 0.4;                       // boynun kanala girdiği derinlik

HW  = P40[0]/2;       // kalın profilin yarı genişliği
X40 = 40 + HW;        // kalın profillerin merkezi (±); iç yüzleri ±40'ta (20'ler ve aralar)
XO  = 40 + P40[0];    // kalın profillerin dış yüzü (±)
BR_T = min(5, HW - 13 - 0.5);   // 20 çiftinin sağ köprüsü: kalın profilin sağ yüzündeki
                                 // bağlantı plakasının altından 0,5 mm boşlukla geçer
X20 = 25;      // 20 çiftinin merkezi (±)

// Profil (yalnız görünüm ve çakışma kontrolü için)
module prof2d(P) {
    difference() {
        square(P[0], center=true);
        for (a = [0:90:270]) rotate(a) {
            translate([P[0]/2 - P[2] - 0.01, -P[1]/2]) square([P[2] + 0.02, P[1]]);
            translate([P[0]/2 - P[4], -P[3]/2]) square([P[4] - P[2], P[3]]);
        }
        circle(d=P[5]);
    }
}
module prof(P, len) linear_extrude(len) prof2d(P);

// Kayma eklemi. face: dilin girdiği profil yüzünün x'i; dir: +1 dil +x'e, -1 -x'e.
// Aradaki pabuç bloğu, dil boynu ve başı; wedge: üstte kama sırtı (ayaklar için).
module joint(face, dir, P, z0, z1, wedge=false) {
    translate([face, 0, 0]) scale([dir, 1, 1]) {
        translate([-G, -10, z0]) cube([G - CL, 20, z1 - z0]);
        translate([-G, -nw(P)/2, z0]) cube([G + nd(P), nw(P), z1 - z0]);
        translate([nd(P), -hw(P)/2, z0]) cube([ht(P), hw(P), z1 - z0]);
        if (wedge)
            hull() {
                translate([-G, -10, z1 - 0.01]) cube([G - CL, 20, 0.01]);
                translate([-(G + CL)/2 - 0.25, -10, z1]) cube([0.5, 20, 2.2]);
            }
    }
}

// Durdurucu takozun kama yuvası (alt yüzde V oluk)
module v_oluk(xc) {
    translate([xc, 0, 0]) rotate([90, 0, 0])
        linear_extrude(30, center=true) polygon([[-2.6, -0.01], [2.6, -0.01], [0, 2.4]]);
}

// ---------------------------------------------------------------------------
// Kalın profil yakası (öndeki; arkadaki aynasıdır). Yerel z = 0: kalın profilin tepesi.
// Orta deliğe pimle oturur, sol yüzdeki kanala iki M6 vidayla sabitlenir.
module yaka40() {
    difference() {
        union() {
            translate([-XO, -HW, 0]) cube([XO - 35.5, 2*HW, CAP_T]);
            translate([-X40, 0, -10]) cylinder(d=PIN40, h=10, $fn=48);  // orta deliğe pim
            joint(-35, 1, P20, -FIN_H, CAP_T);
            // sol: kalın profilin sol yüzüne iki vidayla (çekiç başlı T somun) bağlanan kulak
            // ve A makarası taşıyıcısı
            translate([-(XO - 5), -(HW + 6), -40]) cube([XO - 45, 6, 40 + CAP_T]);
            translate([-45, -37, 0]) cube([22, 37 - HW, CAP_T]);
            translate([-45, -37, -27]) cube([22, 3.5, 27]);
            translate([-45, -26.5, -27]) cube([22, 26.5 - HW, 27]);
        }
        for (z = [-30, -14]) translate([-X40, -40, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=25);
        translate([-46, -33.5, -28]) cube([24, 7, 26]);              // makara yeri
        translate([-PA_X, -40, -15]) rotate([-90, 0, 0]) cylinder(d=M3, h=25);
    }
}

// 20'liğin sağ (+y) kanalına havşa başlı M4: delik y = y0'dan içeri, baş y0'da gömülü.
module vida_sag(x, z, y0) {
    translate([x, y0 + 1, z]) rotate([90, 0, 0]) cylinder(d=M4, h=y0 - 9 + 1);
    translate([x, y0 + 0.01, z]) rotate([90, 0, 0]) cylinder(d1=8.4, d2=4.4, h=2.2);
}

// 20 çiftinin ayağı (tek parça, U). Yerel z = 0: 20'liklerin dibi.
// Orta deliklere pimle oturur, sağ kanallara birer M4 ile sabitlenir.
module ayak20() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                translate([-35, -10, -CAP_T]) cube([20, 20, CAP_T]);
                joint(-40, -1, P40, -CAP_T, FIN_H, wedge=true);
                translate([-35, 10, -CAP_T]) cube([20, 3, CAP_T + 20]);
                translate([-28, -33, -CAP_T]) cube([6, 23, CAP_T + 12]);    // ip kolu
            }
            translate([-35, 13, -CAP_T]) cube([70, BR_T, CAP_T + 20]);       // sağ köprü
            for (s = [-1, 1]) translate([s*X20, 0, 0]) cylinder(d=PIN20, h=10, $fn=40);
        }
        for (s = [-1, 1]) {
            vida_sag(s*X20, 10, 13 + BR_T);
            translate([s*X20, ROPE_Y, -CAP_T - 1]) cylinder(d=2.5, h=30);  // ip deliği
            translate([s*X20, ROPE_Y, -CAP_T - 1]) cylinder(d=5.5, h=5);   // düğüm yuvası
        }
    }
}

// 20 çiftinin yakası (tek parça). Yerel z = 0: 20'liklerin tepesi.
// Orta deliklere pimle oturur, sağ kanallara birer M4 ile sabitlenir.
module yaka20() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                translate([-35, -10, 0]) cube([20, 20, CAP_T]);
                joint(-10, 1, P20, -FIN_H, CAP_T);
                translate([-35, 10, -20]) cube([20, 3, 20 + CAP_T]);
                translate([-35, -12, 0]) cube([20, 2, CAP_T]);
            }
            translate([-35, 13, -20]) cube([70, BR_T, 20 + CAP_T]);   // sağ köprü
            translate([-35, -37, 0]) cube([70, 25, CAP_T]);        // sol plaka
            translate([-23.5, -37, -27]) cube([47, 3.5, 27]);
            translate([-23.5, -26.5, -27]) cube([47, 14.5, 27]);
            for (s = [-1, 1]) translate([s*X20, 0, -10]) cylinder(d=PIN20, h=10, $fn=40);
        }
        for (s = [-1, 1]) {
            vida_sag(s*X20, -10, 13 + BR_T);
            translate([s < 0 ? -24 : 1.5, -33.5, -28]) cube([22.5, 7, 26]);
            translate([s*PB_X, -40, -15]) rotate([-90, 0, 0]) cylinder(d=M3, h=25);
        }
    }
}

// Ortadaki 20'liğin ayağı. Yerel z = 0: profilin dibi.
// Orta deliğe pimle oturur, sağ kanala ince sekmeden bir M4 ile sabitlenir (sekme 20 çiftinin
// köprüsüyle arasında yer kalsın diye 2,6 mm).
module ayak_orta() {
    difference() {
        union() {
            translate([-10, -10, -CAP_T]) cube([20, 20, CAP_T]);
            for (s = [-1, 1]) scale([s, 1, 1]) joint(-15, -1, P20, -CAP_T, FIN_H, wedge=true);
            translate([-8, -33, -CAP_T]) cube([16, 23, CAP_T + 12]);
            translate([-8, 10, -CAP_T]) cube([16, 2.6, CAP_T + 22]);      // sağ sekme
            translate([0, 0, 0]) cylinder(d=PIN20, h=10, $fn=40);
        }
        vida_sag(0, 8, 12.6);
        for (s = [-1, 1]) {
            translate([s*(PB_X - P_R), ROPE_Y, -CAP_T - 1]) cylinder(d=2.5, h=30);
            translate([s*(PB_X - P_R), ROPE_Y, -CAP_T - 1]) cylinder(d=4.5, h=5);
        }
    }
}

// Ortadaki 20'liğin tepe kapağı (kamera tutucusu sonra). Yerel z = 0: tepe.
// Orta deliğe pimle oturur, sağ kanala ince sekmeden bir M4 ile sabitlenir.
module kapak_orta() {
    difference() {
        union() {
            translate([-10, -10, 0]) cube([20, 20, 6]);
            translate([-10, 10, 0]) cube([20, 4, 30]);             // sağda kamera kulağı
            translate([-8, 10, -20]) cube([16, 2.6, 20]);           // sağ sekme (aşağı)
            translate([0, 0, -10]) cylinder(d=PIN20, h=10, $fn=40);
        }
        vida_sag(0, -10, 12.6);
        for (z = [12, 24]) translate([0, 8, z]) rotate([-90, 0, 0]) cylinder(d=M3, h=8);
    }
}

// Durdurucu takoz: kanala T somunla vidalanır, ayağın kaması altındaki V oluğa oturur.
// Takoz kanalına vidalandığı profilin yüzündedir; önünden kayan profile 0,4 mm boşluk bırakır.
module durdurucu(P, screw) {
    difference() {
        union() {
            translate([-G + 0.4, -10, 0]) cube([G - 0.4, 20, 25]);
            translate([-G + 0.4, -nw(P)/2, 0]) cube([G - 0.4 + P[2], nw(P), 25]);
        }
        v_oluk(-(G + CL)/2);
        translate([-G - 1, 0, 14]) rotate([0, 90, 0]) cylinder(d=screw + 0.4, h=G + P[2] + 2);
        translate([-G + 0.39, 0, 14]) rotate([0, 90, 0]) cylinder(d1=2*screw, d2=screw, h=screw/2);
    }
}
module durdurucu40() translate([-40, 0, 0]) scale([-1, 1, 1]) durdurucu(P40, 5);
module durdurucu20() translate([-15, 0, 0]) scale([-1, 1, 1]) durdurucu(P20, 4);

// 40 bağlantı plakası (sağ yüzlere, T somun + M6). Yerel: plakanın alt kenarı z = 0.
module baglanti40() {
    difference() {
        translate([-XO, HW, 0]) cube([2*XO, 6, 40]);
        for (s = [-1, 1], z = [12, 28]) translate([s*X40, HW - 2, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=10);
        translate([-30, HW - 1, 10]) cube([60, 8, 20]);            // hafifletme
    }
}

// Taban köprüsü: 40'ların sol yüzlerine vidalanır; A yönlendirme makaraları,
// B ip bağlantıları, tambur ve motor yatağı.
module taban() {
    difference() {
        union() {
            translate([-XO, -45, 0]) cube([2*XO, 45 - HW, 25]);
            for (s = [-1, 1]) translate([s*X40 - 15, -(HW + 6), 0]) cube([30, 6, 60]);
            translate([-66, -95, 0]) cube([132, 50, 4]);
            for (s = [-1, 1]) translate([s > 0 ? 60 : -66, -95, 0]) cube([6, 50, 40]);
        }
        for (s = [-1, 1]) {
            // A yönlendirme makarası: ip yukarıdan iner, tambura doğru döner
            translate([s*(PA_X + P_R) - 3.5, -50, 3]) cube([7, 24, 25]);
            translate([s*(PA_X + P_R) - 12, -38, 14]) rotate([0, 90, 0]) cylinder(d=M3, h=24);
            // B ipinin sabit ucu: delikten iner, sol yüzden çıkar, vidaya bağlanır
            translate([s*(PB_X + P_R), ROPE_Y, 7]) cylinder(d=3, h=20);
            translate([s*(PB_X + P_R), -50, 8]) rotate([-90, 0, 0]) cylinder(d=3, h=21);
            translate([s*(PB_X + P_R), -50, 18]) rotate([-90, 0, 0]) cylinder(d=4, h=10);
            // 40'ların sol kanallarına vidalar
            for (z = [12, 45]) translate([s*X40, -50, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=40);
            translate([s*X40, -50, 12]) rotate([-90, 0, 0]) cylinder(d=12, h=22);
        }
        // tambur: solda 608 yatağı, sağda motor mili
        translate([-67, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=9, h=8);
        translate([-63.5, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=22.2, h=4);
        translate([59, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=16, h=8);
    }
}

// Çift oluklu tambur, baskı yönünde (z = tambur ekseni). Montajda x eksenine yatar.
// A ipleri z = 18 ve z = 100'de (x = -41 ve +41) sarılır.
module tambur() {
    difference() {
        union() {
            cylinder(d=34, h=3);
            cylinder(d=20, h=33);
            translate([0, 0, 33]) cylinder(d1=20, d2=34, h=8);
            translate([0, 0, 41]) cylinder(d=34, h=36);
            cylinder(d=20, h=115);
            translate([0, 0, 115]) cylinder(d1=20, d2=26, h=3);
        }
        translate([0, 0, -1]) cylinder(d=8.3, h=120);
        // motor mili D kesitli (8 mm, düz yüz 7 mm), üst uçta 20 mm
        translate([0, 0, 98]) intersection() {
            cylinder(d=8.3, h=21);
            translate([-5, -4.15, 0]) cube([10, 7.65, 21]);
        }
        for (z = [18, 100]) translate([0, 0, z]) rotate([90, 0, 0]) cylinder(d=2.5, h=30, center=true);
    }
}

// Makara: içine 623ZZ (3x10x4) preslenir.
module makara() {
    rotate_extrude($fn=64) polygon([[5, 0], [10, 0], [10, 0.8], [7.8, 3], [10, 5.2], [10, 6],
                                    [4, 6], [4, 4], [5, 4]]);
}

// Deneme dilleri: kanala uçtan sokulup kaydırılır. Boyun genişliği farklı üç tane;
// üstteki çıkıntı sayısı hangisi olduğunu gösterir (1 = en dar).
DEN_H = 20;    // deneme dilinin boyu
module deneme(P, necks) {
    for (i = [0:len(necks) - 1]) translate([i*30, 0, 0]) {
        translate([-G, -10, 0]) cube([G - CL, 20, DEN_H]);
        translate([-G, -necks[i]/2, 0]) cube([G + nd(P), necks[i], DEN_H]);
        translate([nd(P), -hw(P)/2, 0]) cube([ht(P), hw(P), DEN_H]);
        for (k = [0:i]) translate([-G + 0.6, -8 + k*5, DEN_H]) cube([2, 3, 2]);
    }
}


// Deneme başlığı: profilin ucuna geçer. Orta deliğe pim, iki yan kanala dil. Pim çapı üç
// farklı (kenardaki çıkıntı sayısı: 1 = en ince). Ortadakinde çekiç başlı T somuna giden
// vida için kulak var. Baskıda başlık tablada, pim ve diller yukarı bakar.
module baslik_deneme(P, pins, screw) {
    w = P[0];
    for (i = [0:len(pins) - 1]) translate([i*(w + 16), 0, 0]) difference() {
        union() {
            difference() {                                                     // başlık (40'lıkta ortası boş)
                translate([-w/2, -w/2, 0]) cube([w, w, 3]);
                if (w > 30) for (sx = [-1, 1], sy = [-1, 1]) translate([sx*w/4 - 5, sy*w/4 - 5, -1]) cube([10, 10, 5]);
            }
            translate([0, 0, 3]) cylinder(d=pins[i], h=10, $fn=48);
            translate([0, 0, 13]) cylinder(d1=pins[i], d2=pins[i] - 1.2, h=1, $fn=48);
            for (s = [-1, 1]) scale([1, s, 1]) {
                translate([-nw(P)/2, w/2 - P[2], 3]) cube([nw(P), P[2], 10]);
                translate([-hw(P)/2, w/2 - P[2] - ht(P), 3]) cube([hw(P), ht(P), 10]);
            }
            if (i == 1) translate([-8, -w/2 - 3.5, 0]) cube([16, 3.5, 26]);   // vida kulağı (yalnız ortadakinde)
            for (k = [0:i]) translate([-7 + k*5, -w/2 - 2, 0]) cube([3, 2, 3]);  // işaret çıkıntıları
        }
        if (i == 1) translate([0, -w/2 - 6, 19]) rotate([-90, 0, 0]) cylinder(d=screw + 0.4, h=8);
    }
}

// ---------------------------------------------------------------------------
// Montaj
Z0 = Z1C + e;          // 20 çiftinin dibi
Z2 = Z2C + 2*e;        // ortadaki 20'liğin dibi
STOP40 = L - OVL + FIN_H;
STOP20 = Z2C - Z1C + STROKE + FIN_H;    // 20 çiftine göre

module ip(x, z0, z1) if (ipler && z1 > z0) color("orange") translate([x, ROPE_Y, z0]) cylinder(d=1.2, h=z1 - z0, $fn=8);

module sabit() {
    color("silver") for (s = [-1, 1]) translate([s*X40, 0, 0]) prof(P40, L);
    color("steelblue") {
        translate([0, 0, L]) yaka40();
        translate([0, 0, L]) mirror([1, 0, 0]) yaka40();
        translate([0, 0, L - 50]) baglanti40();
        translate([0, 0, 70]) baglanti40();
        taban();
        translate([0, 0, STOP40]) durdurucu40();
        translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40();
    }
    color("dimgray") translate([-59, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
    color("gold") {
        for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
        for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
    }
}
module kademe1() {
    color("seagreen") for (s = [-1, 1]) translate([s*X20, 0, Z0]) prof(P20, L);
    color("mediumseagreen") {
        translate([0, 0, Z0]) ayak20();
        translate([0, 0, Z0 + L]) yaka20();
        translate([0, 0, Z0 + STOP20]) durdurucu20();
        translate([0, 0, Z0 + STOP20]) mirror([1, 0, 0]) durdurucu20();
    }
    color("gold") for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z0 + L - 15]) rotate([90, 0, 0]) makara();
}
module kademe2() {
    color("mediumpurple") translate([0, 0, Z2]) prof(P20, L);
    color("plum") {
        translate([0, 0, Z2]) ayak_orta();
        translate([0, 0, Z2 + L]) kapak_orta();
    }
}
module ip_tumu() for (s = [-1, 1]) {
    ip(s*(PA_X + P_R), 14, L - 15);                   // A: tamburdan makaraya
    ip(s*(PA_X - P_R), Z0 + 12, L - 15);              // A: makaradan 20 ayağına
    ip(s*(PB_X + P_R), 25, Z0 + L - 15);              // B: şasiden makaraya
    ip(s*(PB_X - P_R), Z2 + 12, Z0 + L - 15);         // B: makaradan orta ayağa
}

// Baskı yönünde parçalar (tablaya oturan yüz z = 0)
module baski(p) {
    if (p == "yaka40_on")    translate([0, 0, CAP_T]) rotate([180, 0, 0]) yaka40();
    if (p == "yaka40_arka")  translate([0, 0, CAP_T]) rotate([180, 0, 0]) mirror([1, 0, 0]) yaka40();
    if (p == "ayak20")       translate([0, 0, CAP_T]) ayak20();
    if (p == "yaka20")       translate([0, 0, CAP_T]) rotate([180, 0, 0]) yaka20();
    if (p == "ayak_orta")    translate([0, 0, CAP_T]) ayak_orta();
    if (p == "kapak_orta")   kapak_orta();
    if (p == "durdurucu40")  durdurucu40();
    if (p == "durdurucu20")  durdurucu20();
    if (p == "baglanti40")   rotate([-90, 0, 0]) translate([0, -26, 0]) baglanti40();
    if (p == "taban")        taban();
    if (p == "tambur")       tambur();
    if (p == "makara")       makara();
    if (p == "deneme20")     deneme(P20, [nw(P20) - 0.2, nw(P20), nw(P20) + 0.2]);
    if (p == "deneme40")     deneme(P40, [nw(P40) - 0.2, nw(P40), nw(P40) + 0.2]);
    if (p == "baslik_deneme20") baslik_deneme(P20, [4.6, 4.8, 5.0], 4);
    if (p == "baslik_deneme40") baslik_deneme(P40, [6.6, 6.8, 7.0], 6);
}

// Çakışma kontrolü: grup çiftlerinin kesişimi boş olmalı (check.sh)
module kontrol(c) {
    if (c == "sabit-k1")  intersection() { sabit(); kademe1(); }
    if (c == "sabit-k2")  intersection() { sabit(); kademe2(); }
    if (c == "k1-k2")     intersection() { kademe1(); kademe2(); }
}

if (part == "montaj") { sabit(); kademe1(); kademe2(); ip_tumu(); }
else if (part == "sabit-k1" || part == "sabit-k2" || part == "k1-k2") kontrol(part);
else baski(part);

echo(STROKE=STROKE, tepe_kapali=Z2C + L, tepe_acik=Z2C + 2*STROKE + L);
