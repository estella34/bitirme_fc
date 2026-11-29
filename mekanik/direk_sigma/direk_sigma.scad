// DepoGöz — sigma profilli teleskopik direk (3 kademe, ortası çift): basılacak parçalar
//
// Düzen (üstten, önden arkaya):  35 | 20 | 20 | (boş) | 20 | 20 | 35      toplam 200 mm
//   - İki 35'lik araca sabit (önde ve arkada), iç yüzleri arası 130 mm.
//   - 20 çifti 35'liklerin iç yüzlerinde birlikte kayar.
//   - Orta çift (iki 20'lik) 20 çiftinin iç yüzlerinde birlikte kayar. Aralarındaki 30 mm
//     boşluk ileride eklenecek 4. kademe için.
//   - Motor ipi (A) 35'liğin tepesindeki makaradan 20 çiftinin dibine iner: 20 çifti x çıkar.
//   - İkinci ip (B) ucu tabana bağlı, 20 çiftinin tepesindeki makaradan orta çiftin dibine
//     iner: orta çift 2x çıkar. İpler önde ve arkada birer takım.
//   - Her geçişte baskı parçanın T biçimli dili karşıdaki profilin kanalına girer; 5 mm'lik
//     aradaki blok (pabuç) karşı yüze dayanır.
//   - Tam açıklıkta ayaklar kanala vidalı durdurucu takozlara kama ile oturur.
//   - Başlıklar orta deliğe pimle oturur, yan kanala çekiç başlı T somunla vidalanır.
//   - SAĞ TARAF (raf) BOŞ: her kademenin kamerası 20x20 sigma bir kolun ucunda. Kol kendi
//     profilinin sağ kanalına iki metal 90° köşe bağlantısıyla (biri üstte biri altta)
//     bağlanır; kanalda kaydırılarak yükseklik ayarlanır. Kutu arkasındaki yuvayla kolun ucuna
//     geçer (pim + iki havşa M4). Kameralar önden arkaya ayrı şeritlerde (kamera 1: 35'lik,
//     önde; kamera 3: orta çift, ortada; kamera 2: 20 çifti, arkada). Kademeleri bağlayan
//     köprüler, ipler, makaralar, motor ve 3. kameranın kablosu SOLDA. 2. kameranın kablosu
//     sağda kablo zincirinde. 35'likler sağdan yalnız en altta bağlı.
//   - Tepedeki kameranın kablosu sabit boylu yoldan gider: tabandan 20 çiftinin tepesindeki
//     büyük makaraya çıkar, orta çiftin dibine iner, oradan orta çift boyunca yukarı. Açılınca
//     da kapanınca da boyu değişmez, sarkmaz.
//
// Eksenler: x önden (-) arkaya (+), y aracın solundan (-) sağına (+), z yukarı.
// z = 0: 35'liklerin oturduğu yüzey (aracın üst çerçevesindeki iki çubuğun üstü).
//
// Kullanım:  openscad -D 'part="yaka40_on"' -o yaka40_on.stl direk_sigma.scad
//            part="montaj" → montaj görünümü, e = 20 çiftinin açıklığı (mm)

part = "montaj";   // parcalar.scad içinden "yok" verilir
e = 0;
ipler = true;          // montajda ipleri ve kabloyu çiz
kameralar = true;      // montajda kamera kutularını çiz

// ---------------------------------------------------------------------------
// Profil ölçüleri. [kenar, kanal ağzı, dudak kalınlığı, kanal içi genişlik, kanal derinliği, orta delik]
P20 = [20, 6.2, 1.8, 11.0,  6.1, 4.9];   // 20x20, 6'lık kanal (orta delik: 4,8 pim oturdu)
P40 = [35, 8.2, 2.2, 14.0, 11.0, 6.8];   // kalın profil: 35x35 ("40'lık" denen profil ölçülünce 35 çıktı,
                                         // 26 Kasım). KANAL ÖLÇÜSÜ BİLİNMİYOR: 40'lık deneme dilleri
                                         // bu kanala girmedi. Ölçülünce düzeltilecek; o zamana dek
                                         // kalın profile giren parçalar (ayak20 dili, durdurucu40,
                                         // kalın profile giden vidalar) yanlış olabilir.

L   = 1650;    // profil boyu (hepsi; birkaç mm fark durdurucuyla karşılanır)
OVL = 300;     // tam açıkken iki kademe arası bindirme
G   = 5;       // komşu profil yüzleri arası
Z1C = 40;      // kapalıyken 20 çiftinin dibi
Z2C = 60;      // kapalıyken orta çiftin dibi
STROKE = L - OVL - Z1C;   // 20 çiftinin yolu; orta çift bunun iki katı

CAP_T = 8;     // profil ucuna oturan başlık kalınlığı
FIN_H = 40;    // kayma dilinin boyu (kanal boyunca)
CL    = 0.2;   // pabuç ile karşı yüz arası boşluk
NECK_CL = 0.2; // dil boynu ile kanal ağzı arası (her yanda); denemede en iyi kayan buydu
PIN20 = 4.8;   // başlıkların orta deliğe giren pimi (20'likte denendi: tam oturuyor)
PIN40 = 6.6;   // kalın profilin orta deliği için (denenmedi; standart delik 6,8)

// Yerleşim (x)
XM  = 25;              // orta çiftin merkezi (±)
X20 = 50;              // 20 çiftinin merkezi (±)
F40 = 65;              // 35'liklerin iç yüzü (±)
HW  = P40[0]/2;        // kalın profilin yarı genişliği
X40 = F40 + HW;        // 35'liklerin merkezi (±)
XO  = F40 + P40[0];    // 35'liklerin dış yüzü (±)

// İpler (y = ROPE_Y düzleminde) ve makaralar
ROPE_Y = -30;
P_R  = 8;              // ipin makara merkezine uzaklığı
PA_X = X20 + P_R;      // A makarası: iner kolu 20'liğin ortasında
PB_X = XM + P_R;       // B makarası: iner kolu orta çiftin ortasında
DRUM_Y = -100; DRUM_Z = 24;
// Direk denetimi: tur sayacı (tamburun sol ucunda 8 mıknatıs, tabanın sol duvarında Hall sensörü),
// alt limit anahtarı (20 çiftinin ayağı oturunca), gevşek ip anahtarları (A iplerinde, tabanda).
MAG_N = 8;             // mıknatıs sayısı: bir atım = 66,6 / 8 ≈ 8,3 mm (20 çifti), 16,7 mm (orta çift)
MAG_D = 6.3; MAG_H = 3.2;   // 6 x 3 mm neodim disk
MAG_R = 15;            // mıknatısların tambur ekseninden uzaklığı
// Limit anahtarı: KW11-3Z makaralı (20 x 10 x 6,4 mm; iki delik 9,5 mm arayla, gövdenin
// alt kenarından ~2,9 mm). Başka model gelirse yuvalar ayarlanır.
SW_L = 20; SW_H = 10; SW_W = 6.4; SW_HOLE = 9.5; SW_HOLE_Z = 2.9;
DL  = 2*(PA_X + P_R + 18);   // tambur boyu: iki A ipi ±(PA_X + P_R)'de sarılır

// Sol köprüler: kayan parçaların ipten (y = -30) uzaktaki bağları
TIE_Y = [-40, -35];    // ayakların sol bağı (y aralığı)

// Kablo (tepedeki kameranın Ethernet + güç kablosu)
CAB_Y = -56;           // kablo düzlemi (iki kablo yan yana; ust_bag ile 1 mm)
SHV_R = 27;            // kablo makarasının oluk yarıçapı (kablonun bükülme yarıçapı)
SHV_X = -30;           // makara merkezi (20 çiftinin tepesinde)
SHV_Z = CAP_T + 40;    // makara merkezi, 20 çiftinin tepesinden yukarı (altında kulak tabanı)
CAB_UP = SHV_X - SHV_R;   // kablonun tabandan çıkan kolu (x)
CAB_DN = SHV_X + SHV_R;   // orta çifte inen kolu (x)
UT_R = 20;             // orta çiftin dibindeki dönüş yarıçapı
CAB_UP2 = CAB_DN + 2*UT_R; // dönüşten sonra orta çift boyunca yukarı çıkan kol (x)
UB_Y = [-74, -66];     // 35'liklerin tepesini soldan bağlayan çubuk (y aralığı)

// Kamera kutuları (sağda); x: şeridin ortası
CAM_X = [-78, 75, 0];  // kamera 1 (35'lik, önde), 2 (20 çifti, arkada), 3 (orta çift)
ARM_X = [-(F40 + 17.5), 50, -25];   // kolların x'i: kendi profillerinin ortası
// Kol (20x20 sigma) boyu: profil yüzünden kutunun sırtına. Mercekler aynı düzlemde olsun diye
// 35'likteki kol 7,5 mm kısa (35'liğin yüzü 7,5 mm daha sağda).
ARM_L = [192.5, 200, 200];
SOCK_Z = 58;           // kutudaki yuvanın merkezi (kutunun iç tabanından); Pi delikleri arası
SOCK_D = 30;           // yuvanın derinliği (kolun ucunu bu kadar sarar)
SOCK_W = 3.5;          // yuva duvarı
SOCK_CL = 0.2;         // kol ile yuva arası boşluk (her yanda)

// 2. kameranın kablo zinciri (sağda, arkada; U biçiminde, döngü aşağıda)
CH_T = 18;             // zincirin dış kalınlığı (x; bükülme düzleminde)
CH_B = 24;             // zincirin dış genişliği (y)
CH_R = 28;             // bükülme yarıçapı (zincirin ortasından)
CH_YC = 48;            // zincirin y ortası (alttaki köşe bağlantısının önünde)
CH_XM = 50;            // hareketli kol (2. kameranın kolu altında)
CH_XF = CH_XM + 2*CH_R;   // sabit kol
CH_ZF = 1600;          // sabit ucun yüksekliği (arkadaki 35'liğin sağ yüzünde)
CH_LC0 = 880;          // kapalıyken döngünün merkezi (açıldıkça yolun yarısı kadar yükselir)

// Hırdavat delikleri
M2 = 2.4; M25 = 2.8; M3 = 3.4; M4 = 4.5; M5 = 5.5; M6 = 6.5; M8 = 8.5;

$fn = 40;

// ---------------------------------------------------------------------------
function nw(P) = P[1] - 2*NECK_CL;                // dil boynu genişliği
function hw(P) = P[3] - 1.5;                       // dil başı genişliği
function ht(P) = min(3, P[4] - P[2] - 0.8);       // dil başı kalınlığı
function nd(P) = P[2] + 0.4;                       // boynun kanala girdiği derinlik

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

// 20'liğin sol (-y) kanalına havşa başlı M4: delik y = y0'dan içeri (profil yüzü y = -10).
module vida_sol(x, z, y0) {
    translate([x, y0 - 1, z]) rotate([-90, 0, 0]) cylinder(d=M4, h=-9 - y0 + 1);
    translate([x, y0 - 0.01, z]) rotate([-90, 0, 0]) cylinder(d1=8.4, d2=4.4, h=2.2);
}

// 20'liğin uç başlığı: orta deliğe pim, sol yüze 3 mm'lik bağlantı. up: başlık profilin
// tepesinde mi (pim aşağı), dibinde mi (pim yukarı).
module baslik20(x, up) {
    translate([x - 10, -10, up ? 0 : -CAP_T]) cube([20, 20, CAP_T]);
    translate([x, 0, up ? -10 : 0]) cylinder(d=PIN20, h=10, $fn=40);
}

// ---------------------------------------------------------------------------
// 35'lik yakası (öndeki; arkadaki aynasıdır). Yerel z = 0: 35'liğin tepesi.
// Orta deliğe pimle oturur, sol kanala iki M6 ile sabitlenir. A makarasını taşır; sol
// uzantısı 35'likleri tepeden bağlayan çubuğu taşır ve tabandan gelen kablo için delikli.
module yaka40() {
    difference() {
        union() {
            translate([-XO, -HW, 0]) cube([XO - (X20 + 10) - 0.5, 2*HW, CAP_T]);
            translate([-X40, 0, -10]) cylinder(d=PIN40, h=10, $fn=48);
            joint(-(X20 + 10), 1, P20, -FIN_H, CAP_T);
            translate([-(XO - 5), -(HW + 6), -40]) cube([XO - 5 - F40, 6, 40 + CAP_T]);
            // A makarası taşıyıcısı ve sol uzantı
            translate([-(PA_X + 12), UB_Y[0], 0]) cube([22, -UB_Y[0] - HW, CAP_T]);
            translate([-(PA_X + 12), -37, -27]) cube([22, 3.5, 27]);
            translate([-(PA_X + 12), -26.5, -27]) cube([22, 26.5 - HW, 27]);
        }
        for (z = [-30, -14]) translate([-X40, -40, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=25);
        translate([-(PA_X + 13), -33.5, -28]) cube([24, 7, 26]);              // makara yeri
        translate([-PA_X, -40, -15]) rotate([-90, 0, 0]) cylinder(d=M3, h=25);
        translate([CAB_UP - 6, CAB_Y - 8, -1]) cube([12, 16, CAP_T + 2]);     // kablo geçişi (iki kablo yan yana)
        translate([-(PA_X + 1), (UB_Y[0] + UB_Y[1])/2, -1]) cylinder(d=M3, h=CAP_T + 2);  // çubuk vidası
        translate([-(PA_X + 1), (UB_Y[0] + UB_Y[1])/2, -1]) cylinder(d=6.4, h=4, $fn=6); // somun
    }
}

// 35'liklerin tepesini soldan bağlayan çubuk (yakaların sol uzantılarının üstüne vidalanır).
module ust_bag() {
    difference() {
        translate([-XO, UB_Y[0], CAP_T]) cube([2*XO, UB_Y[1] - UB_Y[0], 5]);
        for (s = [-1, 1]) translate([s*(PA_X + 1), (UB_Y[0] + UB_Y[1])/2, CAP_T - 1]) cylinder(d=M3, h=7);
    }
}

// 20 çiftinin ayağı (tek parça). Yerel z = 0: 20'liklerin dibi.
// Diller 35'liklerin kanalına girer; A ipleri sol kollara bağlanır; sol köprü iki 20'liği bağlar.
module ayak20() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                baslik20(-X20, false);
                joint(-F40, -1, P40, -CAP_T, FIN_H, wedge=true);
                translate([-(X20 + 3), TIE_Y[0], -CAP_T]) cube([6, -10 - TIE_Y[0], CAP_T + 10]);  // ip kolu
                translate([-(X20 + 10), -13, -CAP_T]) cube([20, 3, CAP_T + 20]);  // sol yüze bağlantı
            }
            translate([-(X20 + 10), TIE_Y[0], -CAP_T]) cube([2*(X20 + 10), TIE_Y[1] - TIE_Y[0], CAP_T + 12]);
        }
        for (s = [-1, 1]) {
            vida_sol(s*X20, 16, -13);      // ip kolunun üstünde, tornavida yandan ulaşır
            translate([s*X20, ROPE_Y, -CAP_T - 1]) cylinder(d=2.5, h=40);  // ip deliği
            translate([s*X20, ROPE_Y, -CAP_T - 1]) cylinder(d=5.5, h=5);   // düğüm yuvası
        }
    }
}

// 20 çiftinin yakası (tek parça). Yerel z = 0: 20'liklerin tepesi.
// Diller orta çiftin dış kanallarına girer; B makaraları ve kablo makarası solda.
module yaka20() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                baslik20(-X20, true);
                joint(-(XM + 10), 1, P20, -FIN_H, CAP_T);
                translate([-(X20 + 10), -13, -20]) cube([20, 3, 20 + CAP_T]);   // sol yüze bağlantı
            }
            // sol plaka: orta çiftin geçtiği yerde 20'liklerin yüzünden 1 mm geride (y = -14)
            translate([-(X20 + 10), -37, 0]) cube([2*(X20 + 10), 23, CAP_T]);
            for (s = [-1, 1]) translate([s*X20 - 10, -14, 0]) cube([20, 1, CAP_T]);
            for (s = [-1, 1]) {
                translate([s*PB_X - 11.5, -37, -27]) cube([23, 3.5, 27]);
                translate([s*PB_X - 11.5, -26.5, -27]) cube([23, 12.5, 27]);
            }
            // kablo makarası kulağının oturduğu uzantı (kulak ayrı parça: yaka iki yüzlü olmasın,
            // desteksiz basılsın)
            translate([SHV_X - 15, KUL_Y0 - 6, 0]) cube([30, -37 - KUL_Y0 + 6, CAP_T]);
        }
        for (s = [-1, 1]) {
            vida_sol(s*X20, -10, -13);
            translate([s*PB_X - 12, -33.5, -28]) cube([24, 7, 26]);
            translate([s*PB_X, -40, -15]) rotate([-90, 0, 0]) cylinder(d=M3, h=25);
        }
        for (dx = [-11, 11]) {                                   // kulağın iki M3'ü ve somunları
            translate([SHV_X + dx, CAB_Y, -1]) cylinder(d=M3, h=CAP_T + 2);
            translate([SHV_X + dx, CAB_Y, -1]) cylinder(d=6.4, h=3.5, $fn=6);
        }
    }
}

// Orta çiftin ayağı (tek parça). Yerel z = 0: orta çiftin dibi.
// Diller 20 çiftinin iç kanallarına girer; B ipleri sol kollara; kablo burada döner.
module ayak_orta() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                baslik20(-XM, false);
                joint(-(X20 - 10), -1, P20, -CAP_T, FIN_H, wedge=true);
                translate([-(XM + 3), TIE_Y[0], -CAP_T]) cube([6, -10 - TIE_Y[0], CAP_T + 12]);   // ip kolu
                translate([-(XM + 10), -13, -CAP_T]) cube([20, 3, CAP_T + 20]);
            }
            translate([-(XM + 10), TIE_Y[0], -CAP_T]) cube([2*(XM + 10), TIE_Y[1] - TIE_Y[0], CAP_T + 12]);
            // kablo dönüş yuvası: kablo aşağı iner, yarım daire çizip orta çift boyunca yukarı çıkar
            translate([CAB_DN - 6, CAB_Y - 9, -CAP_T]) cube([CAB_UP2 - CAB_DN + 12, -CAB_Y + 9 + TIE_Y[0], 6]);
            translate([CAB_DN - 6, CAB_Y - 9, -CAP_T]) cube([CAB_UP2 - CAB_DN + 12, 18, UT_R + 4]);
        }
        for (s = [-1, 1]) {
            vida_sol(s*XM, 10, -13);
            translate([s*(PB_X - P_R), ROPE_Y, -CAP_T - 1]) cylinder(d=2.5, h=40);
            translate([s*(PB_X - P_R), ROPE_Y, -CAP_T - 1]) cylinder(d=4.5, h=5);
        }
        // kablonun döndüğü oluk (yarıçap UT_R; iki kablo yan yana, 14 mm)
        translate([(CAB_DN + CAB_UP2)/2, CAB_Y, -CAP_T + UT_R + 4]) rotate([90, 0, 0])
            difference() { cylinder(r=UT_R + 3, h=14, center=true, $fn=64); cylinder(r=UT_R - 3, h=15, center=true, $fn=64); }
        translate([(CAB_DN + CAB_UP2)/2 - UT_R - 3, CAB_Y - 7, -CAP_T + UT_R + 4]) cube([2*UT_R + 6, 14, 20]);
        for (x = [CAB_DN, CAB_UP2]) translate([x - 5, CAB_Y + 7.5, -CAP_T + 6]) cube([10, 1.5, 3]);   // kelepçe
    }
}

// Orta çiftin yakası (tek parça). Yerel z = 0: orta çiftin tepesi. Sol plaka iki 20'liği bağlar.
module yaka_orta() {
    difference() {
        union() {
            for (s = [-1, 1]) scale([s, 1, 1]) {
                baslik20(-XM, true);
                translate([-(XM + 10), -13, -20]) cube([20, 3, 20 + CAP_T]);
            }
            translate([-(XM + 10), -37, 0]) cube([2*(XM + 10), 24, CAP_T]);
            translate([CAB_UP2 - 6, CAB_Y - 9, 0]) cube([12, -37 - (CAB_Y - 9), CAP_T]);  // kablo kelepçesi
        }
        for (s = [-1, 1]) vida_sol(s*XM, -10, -13);
        translate([CAB_UP2 - 4, CAB_Y - 7, -1]) cube([8, 14, CAP_T + 2]);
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
module durdurucu40() translate([-F40, 0, 0]) scale([-1, 1, 1]) durdurucu(P40, 5);

// Alt takoz: 35'liğin iç kanalında, 20 çiftinin ayağı kapalıyken bunun üstüne oturur (direğin
// en alt noktası; kanalda kaydırılarak ayarlanır, profil boyundan bağımsız). Yerel z = 0 alt
// yüz, üst yüz düz.
module durdurucu_alt() translate([-F40, 0, 0]) scale([-1, 1, 1]) difference() {
    union() {
        translate([-G + 0.4, -10, 0]) cube([G - 0.4, 20, 25]);
        translate([-G + 0.4, -nw(P40)/2, 0]) cube([G - 0.4 + P40[2], nw(P40), 25]);
    }
    translate([-G - 1, 0, 11]) rotate([0, 90, 0]) cylinder(d=5.4, h=G + P40[2] + 2);
    translate([-G + 0.39, 0, 11]) rotate([0, 90, 0]) cylinder(d1=10, d2=5, h=2.5);
}

// B ipi gergi kızağı: tabandaki cebe soldan girer. İp üstteki delikten iner, kızağın altında
// düğümlenir; üstten gelen M4 kızaktaki somuna vidalanır. Vidayı gevşetmek kızağı indirir
// (ip gerilir). Yerel: ip deliği x = 0, y = 0.
module gergi_kizagi() difference() {
    translate([-5, -13, 0]) cube([10, 20, 8]);
    translate([0, 0, -1]) cylinder(d=2.6, h=10);                          // ip
    translate([0, 0, -1]) cylinder(d=6, h=3);                            // düğüm yuvası
    translate([0, -6, -1]) cylinder(d=M4, h=10);                         // gergi vidası
    translate([0, -6, 3]) cylinder(d=8.1, h=3.4, $fn=6);                 // M4 somunu
    translate([-6, -6 - 4.05, 3]) cube([6, 8.1, 3.4]);                   // somun yandan girer
}

// KW11 makaralı limit anahtarı (yalnız görünüm). Yerel: gövdenin alt kenarı z = 0, düğme +z
// yüzünde, makara kolun ucunda.
module kw11() {
    color("black") translate([-SW_L/2, -SW_W/2, 0]) cube([SW_L, SW_W, SW_H]);
    color("silver") hull() { translate([-SW_L/2 + 1, -2, SW_H]) cube([1, 4, 1]); translate([SW_L/2 - 3, -2, SW_H + 4]) cube([1, 4, 1]); }
    color("white") translate([SW_L/2 - 2.5, 0, SW_H + 5]) rotate([90, 0, 0]) cylinder(d=5, h=3, center=true);
}

// Gevşek ip anahtarı tutucusu: tabanın üstüne, A ipinin dik koluna yanından bakar. Anahtarın
// makarası gergin ipe dayanınca anahtar basılı kalır; ip gevşeyince anahtarın yayı ipi iter,
// anahtar bırakılır, motor durur. Oluklar makarayı ipe ±4 mm yaklaştırıp uzaklaştırır.
// Yerel: A ipinin ekseni x = 0, y = ROPE_Y; taban üstü z = 25. s: +1 arka, -1 ön (aynalı).
module gevsek_ip_tutucu() {
    x0 = 5;                                  // tutucunun ipe yakın kenarı
    difference() {
        union() {
            translate([x0, -46, 25]) cube([18, 20, 4]);                      // taban plakası
            translate([x0 + 2, ROPE_Y - SW_W/2 - 3, 25]) cube([16, 3, 32]);  // dik plaka (anahtar ipin hizasında)
        }
        for (dx = [4, 12]) translate([x0 + dx, -39, 24]) cylinder(d=M3, h=6);
        // anahtar delikleri: dikey plakada, x yönünde oluk
        for (dz = [-SW_HOLE/2, SW_HOLE/2]) hull() for (dx = [-4, 4])
            translate([x0 + 12 + dx, ROPE_Y - SW_W/2 - 4, 43 + dz]) rotate([-90, 0, 0]) cylinder(d=2.9, h=5);
    }
}
module durdurucu20() translate([-(X20 - 10), 0, 0]) scale([-1, 1, 1]) durdurucu(P20, 4);

// 35'likleri sağ yüzden en altta bağlayan plaka (kameralar oraya inmez).
module baglanti40() {
    difference() {
        translate([-XO, HW, 0]) cube([2*XO, 6, 40]);
        for (s = [-1, 1], z = [12, 28]) translate([s*X40, HW - 2, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=10);
        translate([-40, HW - 1, 10]) cube([80, 8, 20]);            // hafifletme
    }
}

// Taban: 35'liklerin sol yüzüne vidalanır; A yönlendirme makaraları, B ip bağlantıları,
// kablonun çıkış kelepçesi, tambur ve motor yatağı.
module taban() {
    wx = DL/2 + 1;                   // tambur duvarının iç yüzü
    difference() {
        union() {
            translate([-XO, -45, 0]) cube([2*XO, 45 - HW, 25]);
            for (s = [-1, 1]) translate([s*X40 - 15, -(HW + 6), 0]) cube([30, 6, 60]);
            translate([-(wx + 6), DRUM_Y - 25, 0]) cube([2*(wx + 6), -DRUM_Y + 25 - 45, 4]);
            for (s = [-1, 1]) translate([s > 0 ? wx : -(wx + 6), DRUM_Y - 25, 0]) cube([6, -DRUM_Y + 25 - 45, DRUM_Z + 20]);
            translate([CAB_UP - 6, CAB_Y - 9, 0]) cube([12, -CAB_Y + 9 - 45, 40]);   // kablo kelepçesi
        }
        for (s = [-1, 1]) {
            translate([s*(PA_X + P_R) - 3.5, -50, 3]) cube([7, 24, 25]);
            translate([s*(PA_X + P_R) - 12, -38, 14]) rotate([0, 90, 0]) cylinder(d=M3, h=24);
            translate([s*(PB_X + P_R), ROPE_Y, 7]) cylinder(d=3, h=20);              // ip kızağa iner
            for (z = [12, 45]) translate([s*X40, -50, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=40);
            translate([s*X40, -50, 12]) rotate([-90, 0, 0]) cylinder(d=12, h=22);
        }
        translate([CAB_UP - 4, CAB_Y - 7, 30]) cube([8, 14, 11]);                  // kablo yuvası (iki kablo)
        translate([CAB_UP - 7, CAB_Y - 10, 33]) cube([14, 2, 3]);                   // kelepçe kayışı
        // Hall sensörü (A3144, TO-92) sol duvarın iç yüzünde, mıknatısların geçtiği yarıçapta;
        // bacakları duvarın içindeki oluktan yukarı çıkar
        translate([-wx - 2.2, DRUM_Y - 2.6, DRUM_Z + MAG_R - 2.2]) cube([2.21, 5.2, 4.4]);
        translate([-wx - 1.6, DRUM_Y - 1.2, DRUM_Z + MAG_R]) cube([1.61, 2.4, 30]);
        // alt limit anahtarı cebi: 20 çiftinin ayağının sol köprüsünün altında; anahtar soldan iki
        // M2,5 ile, dikey oluklarda yüksekliği ayarlanır (somunlar cebin içinde)
        translate([-SW_L/2 - 1, -41, 6]) cube([SW_L + 2, SW_W + 1.4, 25]);
        for (dx = [-SW_HOLE/2, SW_HOLE/2]) hull() for (z = [12, 20])
            translate([dx, -46, z]) rotate([-90, 0, 0]) cylinder(d=2.9, h=8);
        translate([-SW_L/2 - 1, -41 + SW_W + 1.4 - 0.01, 6]) cube([SW_L + 2, 2.6, 22]);  // somun boşluğu
        // gevşek ip tutucusunun iki M3'ü (plastiğe kendi diş açar)
        for (s = [-1, 1], dx = [4, 12]) translate([s*(PA_X + P_R + 5 + dx), -39, 10]) cylinder(d=2.6, h=16);
        // B ipi gergisi: ip tabandaki kızağa bağlı; üstten M4 çevrilince kızak iner (ip gerilir)
        // ya da çıkar. Kızak soldan cebe sokulur.
        for (s = [-1, 1]) {
            translate([s*(PB_X + P_R) - 5.3, -46, 3]) cube([10.6, 23, 20]);          // kızak cebi
            translate([s*(PB_X + P_R), ROPE_Y - 6, 20]) cylinder(d=M4, h=10);        // gergi vidası
        }
        translate([-(wx + 7), DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=9, h=8);
        translate([-(wx + 3.5), DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=22.2, h=4);
        translate([wx - 1, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) cylinder(d=16, h=8);
    }
}

// Çift oluklu tambur, baskı yönünde (z = tambur ekseni). Montajda x eksenine yatar.
// A ipleri z = 18 ve z = DL - 18'de sarılır.
module tambur() {
    difference() {
        union() {
            cylinder(d=38, h=5);                              // sol uç: mıknatıslar burada
            cylinder(d=20, h=DL - 3);
            translate([0, 0, 33]) cylinder(d1=20, d2=34, h=8);
            translate([0, 0, 41]) cylinder(d=34, h=DL - 82);
            translate([0, 0, DL - 3]) cylinder(d1=20, d2=26, h=3);
        }
        translate([0, 0, -1]) cylinder(d=8.3, h=DL + 2);
        translate([0, 0, DL - 20]) intersection() {        // motor mili D kesitli (8 mm, düz 7 mm)
            cylinder(d=8.3, h=21);
            translate([-5, -4.15, 0]) cube([10, 7.65, 21]);
        }
        for (z = [18, DL - 18]) translate([0, 0, z]) rotate([90, 0, 0]) cylinder(d=2.5, h=30, center=true);
        // tur sayacı mıknatısları (hepsi aynı kutup dışarı; yapıştırılır)
        for (i = [0:MAG_N - 1]) rotate(i*360/MAG_N) translate([MAG_R, 0, -0.01]) cylinder(d=MAG_D, h=MAG_H, $fn=32);
    }
}

// Makara: içine 623ZZ (3x10x4) preslenir.
module makara() {
    rotate_extrude($fn=64) polygon([[5, 0], [10, 0], [10, 0.8], [7.8, 3], [10, 5.2], [10, 6],
                                    [4, 6], [4, 4], [5, 4]]);
}

// Kablo makarası: M5 mil, iki 625ZZ (5x16x5). Oluk yarıçapı SHV_R; oluğun dibi 13 mm: Ethernet
// ve güç kablosu yan yana (ikisi tek demet, 30 cm'de bir kelepçeli).
// Desteksiz basılsın diye iki eş yarım: her biri flanşı tablada basılır, içinde bir 625ZZ;
// sırt sırta M5 milde birleşir, üç M3 ile birbirine sıkılır.
SHV_T = 19;            // makaranın kalınlığı (iki yarım)
module kablo_makara_yarim() {
    h = SHV_T/2;
    difference() {
        rotate_extrude($fn=96) polygon([[8, 0], [SHV_R + 6, 0], [SHV_R + 6, 1.5], [SHV_R, 3],
                                        [SHV_R, h], [2.75, h], [2.75, 5], [8, 5]]);
        for (a = [0, 120, 240]) rotate(a) translate([17, 0, -1]) cylinder(d=M3, h=h + 2);
        for (a = [0, 120, 240]) rotate(a + 60) translate([17, 0, -1]) cylinder(d=6.4, h=3.5, $fn=6);
    }
}
module kablo_makara() {   // montaj: iki yarım sırt sırta (z = 0 … SHV_T)
    kablo_makara_yarim();
    translate([0, 0, SHV_T]) mirror([0, 0, 1]) rotate(60) kablo_makara_yarim();
}

// Kablo makarasının kulağı: 20 çiftinin yakasına iki havşa M3 ile; makara iki kulağın arasında
// M5 milde döner. Yerel: yakanın tepesi z = 0 (kulak tabanı yakanın üstünde).
KUL_Y0 = CAB_Y - SHV_T/2 - 0.5 - 3;          // dış kulağın dış yüzü
module kablo_kulagi() {
    t = 3;                                   // kulak kalınlığı
    y1 = CAB_Y + SHV_T/2 + 0.5;              // iç kulağın iç yüzü
    difference() {
        union() {
            translate([SHV_X - 15, KUL_Y0 - 6, CAP_T]) cube([30, y1 + t - KUL_Y0 + 12, 4]);
            for (y = [KUL_Y0, y1]) translate([SHV_X - 12, y, CAP_T]) cube([24, t, SHV_Z - CAP_T + 12]);
            // dış yanlarda destek üçgenleri (kulak sallanmasın)
            for (dx = [-10, 7]) {
                translate([SHV_X + dx, KUL_Y0, CAP_T + 4]) rotate([90, 0, 90])
                    linear_extrude(3) polygon([[0, 0], [-6, 0], [0, 14]]);
                translate([SHV_X + dx, y1 + t, CAP_T + 4]) rotate([90, 0, 90])
                    linear_extrude(3) polygon([[0, 0], [6, 0], [0, 14]]);
            }
        }
        translate([SHV_X, KUL_Y0 - 1, SHV_Z]) rotate([-90, 0, 0]) cylinder(d=M5, h=y1 + t - KUL_Y0 + 2);
        for (dx = [-11, 11]) {
            translate([SHV_X + dx, CAB_Y, CAP_T - 1]) cylinder(d=M3, h=6);
            translate([SHV_X + dx, CAB_Y, CAP_T + 4 - 1.7]) cylinder(d1=3.4, d2=6.6, h=1.71);   // havşa
        }
    }
}

// Metal 90° köşe bağlantısı (satın alınır; yalnız görünüm). Yerel: köşe orijinde, bir kol +y
// boyunca (kolun yüzünde), öbürü +z boyunca (profilin yüzünde).
module kose() {
    color("lightgray") {
        translate([-9, 0, 0]) cube([18, 20, 3]);
        translate([-9, 0, 0]) cube([18, 3, 20]);
        translate([-1.5, 0, 0]) rotate([0, 90, 0]) linear_extrude(3) polygon([[0, 3], [0, 18], [-15, 3]]);
    }
}

// Kanal klipsi: kablo demetini (Ethernet + güç, yan yana) 20'liğin kanalına tutturur.
// Çeyrek tur kilitli: başı kanala boyuna sokulur, 90° çevrilince dudakların arkasına oturur.
// Yerel: profil yüzü y = 0 (klips +y'de), kanal boyu z.
KL_IN = 14;            // halkanın iç çapı
KL_H = 10;             // halkanın boyu (kanal boyunca)
module kablo_klips() {
    head_l = P20[3] - 0.6;          // baş kanalın içinde enine (10,4)
    head_w = P20[1] - 0.8;          // baş ağızdan geçerken (5,4)
    difference() {
        union() {
            // halka ve tabanı
            translate([0, 2 + KL_IN/2 + 2, 0]) cylinder(d=KL_IN + 4, h=KL_H, $fn=48);
            translate([-6, 0, 0]) cube([12, 4, KL_H]);
            // boyun ve baş (kanalın içinde)
            translate([0, 0, 0]) {   // boyun ve baş tabladan başlar (baskıda havada kalmasın)
                translate([0, 0.01, head_w/2]) rotate([90, 0, 0]) cylinder(d=head_w, h=P20[2] + 0.3, $fn=32);
                translate([0, -P20[2] - 0.3, 0]) rotate([90, 0, 0]) intersection() {
                    translate([-head_l/2, 0, 0]) cube([head_l, head_w, 2.4]);
                    translate([0, head_w/2, 0]) cylinder(d=P20[3] - 0.3, h=2.4, $fn=48);
                }
            }
        }
        translate([0, 2 + KL_IN/2 + 2, -1]) cylinder(d=KL_IN, h=KL_H + 2, $fn=48);
        // halkanın ağzı: demet itilerek girer
        translate([-4.5, 2 + KL_IN/2 + 2, -1]) cube([9, KL_IN, KL_H + 2]);
    }
}

// Kablo zincirinin hareketli ucu: 2. kameranın kolunun altına (kanala iki havşa M4 + çekiç
// somun). Zincirin uç parçası alttan iki M3 ile bağlanır (oluklar 10–20 mm aralığa uyar).
// Yerel: kolun alt yüzü z = 0, kolun ekseni y; tutucu kolun altında.
module zincir_hareketli() {
    difference() {
        union() {
            translate([-10, CH_YC - CH_B/2 - 4, -6]) cube([20, CH_B + 8, 6]);
            translate([-CH_T/2 - 3, CH_YC - CH_B/2 - 4, -14]) cube([CH_T + 6, CH_B + 8, 8]);
        }
        for (y = [CH_YC - 8, CH_YC + 8]) {
            translate([0, y, -15]) cylinder(d=M4, h=20);
            translate([0, y, -2.2]) cylinder(d1=4.4, d2=8.4, h=2.21);   // havşa (kola bakan yüz)
            translate([0, y, -15]) cylinder(d=8, h=4);                  // vida başı alttan girer
        }
        for (sx = [-1, 1]) hull() for (y = [CH_YC - 10, CH_YC + 10])
            translate([sx*(CH_T/2 - 3), y, -15]) cylinder(d=M3, h=10);
    }
}

// Kablo zincirinin sabit ucu: arkadaki 35'liğin sağ yüzüne (iki M6; 35'liğin kanal ölçüsü
// bekleniyor), zincirin sabit kolunun üstünde raf gibi uzanır; zincir alttan iki M3 ile.
// Yerel: 35'liğin sağ yüzü y = HW, profilin ortası x = 0, rafın alt yüzü z = 0.
module zincir_sabit() {
    dx = CH_XF - (F40 + 17.5);
    difference() {
        union() {
            translate([-15, HW, -30]) cube([30, 6, 44]);                       // 35'liğe dayanan plaka
            translate([-12, HW, 0]) cube([dx + CH_T/2 + 15, CH_YC + CH_B/2 + 4 - HW, 6]);  // raf
            translate([-12, HW, 6]) cube([dx + CH_T/2 + 15, 6, 8]);            // raf ile plaka arası
            hull() {                                                           // destek üçgeni
                translate([-2, HW, -30]) cube([4, 6, 1]);
                translate([-2, CH_YC - CH_B/2 - 4, 0]) cube([4, 1, 6]);
            }
        }
        for (z = [-20, 5]) translate([0, HW - 1, z]) rotate([-90, 0, 0]) cylinder(d=M6, h=8);
        for (sx = [-1, 1]) hull() for (y = [CH_YC - 10, CH_YC + 10])
            translate([dx + sx*(CH_T/2 - 3), y, -1]) cylinder(d=M3, h=8);
    }
}

// ---------------------------------------------------------------------------
// Kamera kutusu: Raspberry Pi 4 (dik), IMX519 kamera (mercek rafa, +y), regülatör (~40x30x20).
// Gövde (ön, yanlar, alt, üst) + arka kapak (Pi ve regülatör buna takılır, kola vidalanır).
// Hava alttan girer, üstten çıkar; üstte 30 mm fan yeri. Kablolar alttaki yuvadan girer.
BOX_IN = [62, 34, 150];   // iç ölçü (x, y, z)
BOX_W  = 2.4;             // duvar
BACK_T = 3;               // arka kapak
PI_Z0  = 26;              // Pi'nin alt kenarı (altında kablo kıvrımı için yer)
CAM_Z  = 136;             // kameranın merkezi (iç)

module kutu_govde() {
    ix = BOX_IN[0]; iy = BOX_IN[1]; iz = BOX_IN[2];
    difference() {
        translate([-ix/2 - BOX_W, 0, -BOX_W]) cube([ix + 2*BOX_W, iy + BOX_W, iz + 2*BOX_W]);
        translate([-ix/2, -0.01, 0]) cube([ix, iy, iz]);
        // mercek deliği ve kamera vidaları (Arducam kartı 25x24, delikler 21 x 12,5)
        translate([0, iy - 1, CAM_Z]) rotate([-90, 0, 0]) cylinder(d=14, h=BOX_W + 2);
        for (dx = [-10.5, 10.5], dz = [-12.5 + 2, 2]) translate([dx, iy - 1, CAM_Z + dz - 1.25 + 6.25 - 6.25]) rotate([-90, 0, 0]) cylinder(d=M2, h=BOX_W + 2);
        // alttan kablo girişi (RJ45 fişi + güç)
        translate([-14, 6, -BOX_W - 1]) cube([28, 16, BOX_W + 2]);
        // alt ve üst havalandırma yarıkları
        for (x = [-26:6:26]) if (abs(x) > 17) translate([x - 1.5, 4, -BOX_W - 1]) cube([3, iy - 8, BOX_W + 2]);
        for (x = [-24:6:24]) translate([x - 1.5, 4, iz - 1]) cube([3, iy - 8, BOX_W + 2]);
        // yanlarda alt ve üst yarıklar
        for (s = [-1, 1], z = [8, 18, iz - 28, iz - 18]) translate([s > 0 ? ix/2 - 1 : -ix/2 - BOX_W - 1, 6, z]) cube([BOX_W + 2, iy - 12, 3]);
        // üstte 30 mm fan delikleri (24 mm aralık)
        for (dx = [-12, 12], dy = [-12, 12]) translate([dx, iy/2 + dy, iz - 1]) cylinder(d=M3, h=BOX_W + 2);
    }
    // arka kapak vidaları için köşe sütunları
    for (sx = [-1, 1], z = [8, iz - 8]) difference() {
        translate([sx*(ix/2 - 4) - 4, 0, z - 4]) cube([8, 10, 8]);
        translate([sx*(ix/2 - 4), -1, z]) rotate([-90, 0, 0]) cylinder(d=2.8, h=9);
    }
    // kamera kartı için dayanak çıkıntıları
    for (dx = [-10.5, 10.5], dz = [-6.25, 6.25]) difference() {
        translate([dx, iy - 4, CAM_Z + dz]) rotate([-90, 0, 0]) cylinder(d=5, h=4);
        translate([dx, iy - 5, CAM_Z + dz]) rotate([-90, 0, 0]) cylinder(d=1.8, h=6);
    }
}
// Arka kapak: Pi 4 dört M2,5 ara parçayla (5 mm) içeriden; regülatör kelepçeyle (yarıklar).
// Dışında 20x20 sigma kolun ucuna geçen yuva: içinde orta deliğe 4,8 pim, üst ve yan duvarda
// havşa M4 (kolun kanalına önceden sokulmuş çekiç somuna). dx: yuvanın kutu ortasına göre yeri
// (kutular şeritlerinde dursun diye kola göre kaydırılmış). Baskıda kapak tablada, yuva yukarı.
module kutu_kapak(dx = -25) {
    ix = BOX_IN[0]; iz = BOX_IN[2];
    so = 20 + 2*SOCK_CL + 2*SOCK_W;       // yuvanın dış ölçüsü
    side = dx < 0 ? 1 : -1;               // yan vida kutunun ortasına bakan duvarda
    difference() {
        union() {
            translate([-ix/2 - BOX_W, -BACK_T, -BOX_W]) cube([ix + 2*BOX_W, BACK_T, iz + 2*BOX_W]);
            // yuva kutunun kenarından taşabilir (kutular şeritlerinde dursun diye); altında plakadan
            // dil var, baskıda havada kalmaz
            translate([dx - so/2, -BACK_T - SOCK_D, SOCK_Z - so/2]) cube([so, SOCK_D, so]);
            translate([dx - so/2, -BACK_T, SOCK_Z - so/2]) cube([so, BACK_T, so]);
            // yuvanın çevresinde kalın taban ve destek kanatları (kutunun dışına taşmaz)
            intersection() {
                union() {
                    translate([dx - so/2 - 8, -BACK_T - 4, SOCK_Z - so/2 - 8]) cube([so + 16, 4, so + 16]);
                    for (r = [0, 90, 180, 270])   // dört destek kanadı
                        translate([dx, -BACK_T, SOCK_Z]) rotate([0, r, 0])
                            translate([so/2, 0, -1.5]) rotate([90, 0, 0])
                                linear_extrude(SOCK_D - 4) polygon([[0, 0], [10, 0], [0, 1]]);
                }
                translate([-ix/2 - BOX_W, -BACK_T - SOCK_D - 1, -BOX_W]) cube([ix + 2*BOX_W, SOCK_D + 1, iz + 2*BOX_W]);
            }
            // orta deliğe pim
            translate([dx, -BACK_T + 0.01, SOCK_Z]) rotate([90, 0, 0]) cylinder(d=PIN20, h=10, $fn=40);
        }
        // kolun girdiği boşluk
        translate([dx - 10 - SOCK_CL, -BACK_T - SOCK_D - 1, SOCK_Z - 10 - SOCK_CL]) cube([20 + 2*SOCK_CL, SOCK_D + 1, 20 + 2*SOCK_CL]);
        // üst ve yan havşa M4 (yuvanın ortası)
        translate([dx, -BACK_T - SOCK_D/2, SOCK_Z + 9]) cylinder(d=M4, h=so);
        translate([dx, -BACK_T - SOCK_D/2, SOCK_Z + so/2 - 2.2]) cylinder(d1=4.4, d2=8.6, h=2.21);
        translate([dx + side*9, -BACK_T - SOCK_D/2, SOCK_Z]) rotate([0, side*90, 0]) cylinder(d=M4, h=so);
        translate([dx + side*(so/2 - 2.2), -BACK_T - SOCK_D/2, SOCK_Z]) rotate([0, side*90, 0]) cylinder(d1=4.4, d2=8.6, h=2.21);
        // kapak vidaları, Pi delikleri, regülatör kelepçe yarıkları
        for (sx = [-1, 1], z = [8, iz - 8]) translate([sx*(ix/2 - 4), -BACK_T - 1, z]) rotate([-90, 0, 0]) cylinder(d=M3, h=BACK_T + 2);
        for (sx = [-1, 1], z = [8, iz - 8]) translate([sx*(ix/2 - 4), -BACK_T - 5, z]) rotate([-90, 0, 0]) cylinder(d=6, h=4.5);
        for (px = [-24.5, 24.5], dz = [3.5, 61.5]) translate([px, -BACK_T - 5, PI_Z0 + dz]) rotate([-90, 0, 0]) cylinder(d=M25, h=BACK_T + 7);
        for (z = [PI_Z0 + 92, PI_Z0 + 112], sx = [-1, 1]) translate([sx*16 - 2, -BACK_T - 1, z - 0.5]) cube([4, BACK_T + 5, 5]);
        // kapağın içine numara (hangi kamera)
        translate([20, -0.6, iz - 30]) rotate([90, 0, 180]) linear_extrude(1) text(dx < -10 ? "2-3" : "1", size=8, halign="center");
    }
}
module kamera_kutusu(dx = -25) { kutu_govde(); kutu_kapak(dx); }

// ---------------------------------------------------------------------------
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
            difference() {
                translate([-w/2, -w/2, 0]) cube([w, w, 3]);
                if (w > 30) for (sx = [-1, 1], sy = [-1, 1]) translate([sx*w/4 - 5, sy*w/4 - 5, -1]) cube([10, 10, 5]);
            }
            translate([0, 0, 3]) cylinder(d=pins[i], h=10, $fn=48);
            translate([0, 0, 13]) cylinder(d1=pins[i], d2=pins[i] - 1.2, h=1, $fn=48);
            for (s = [-1, 1]) scale([1, s, 1]) {
                translate([-nw(P)/2, w/2 - P[2], 3]) cube([nw(P), P[2], 10]);
                translate([-hw(P)/2, w/2 - P[2] - ht(P), 3]) cube([hw(P), ht(P), 10]);
            }
            if (i == 1) translate([-8, -w/2 - 3.5, 0]) cube([16, 3.5, 26]);
            for (k = [0:i]) translate([-7 + k*5, -w/2 - 2, 0]) cube([3, 2, 3]);
        }
        if (i == 1) translate([0, -w/2 - 6, 19]) rotate([-90, 0, 0]) cylinder(d=screw + 0.4, h=8);
    }
}

// ---------------------------------------------------------------------------
// Montaj
Z0 = Z1C + e;          // 20 çiftinin dibi
Z2 = Z2C + 2*e;        // orta çiftin dibi
STOP40 = L - OVL + FIN_H;
STOP20 = Z2C - Z1C + STROKE + FIN_H;    // 20 çiftine göre

// Kameraların durduğu yükseklik (kutunun alt kenarı): kendi kademesinin üst yarısında
CAM_Z0 = [L - 180, L - 180, L - 180];   // kademenin dibinden

module ip(x, z0, z1, y=ROPE_Y, d=1.2) if (ipler && z1 > z0) color("orange") translate([x, y, z0]) cylinder(d=d, h=z1 - z0, $fn=8);

// i: kamera (0, 1, 2); zb: kutunun alt kenarı. Kol kendi profilinin sağ yüzünden (y0) çıkar.
function arm_z(zb) = zb + BOX_W + SOCK_Z;   // kolun ekseni
module kamera_kol(i, zb) {
    y0 = i == 0 ? HW : 10;
    ax = ARM_X[i]; az = arm_z(zb);
    color("silver") translate([ax, y0, az]) rotate([-90, 0, 0]) prof(P20, ARM_L[i]);
    translate([ax, y0, az + 10]) kose();                       // üstteki köşe
    translate([ax, y0, az - 10]) mirror([0, 0, 1]) kose();     // alttaki köşe
}
module kamera_kutu(i, zb) {
    y0 = i == 0 ? HW : 10;
    color("coral") translate([CAM_X[i], y0 + ARM_L[i] + BACK_T, zb + BOX_W]) kamera_kutusu(ARM_X[i] - CAM_X[i]);
}
module kamera(i, zb) if (kameralar) { kamera_kol(i, zb); kamera_kutu(i, zb); }

// 2. kameranın kablo zinciri: hareketli ucu kolun altında, sabit ucu arkadaki 35'likte.
// e: 20 çiftinin açıklığı. Döngü yolun yarısı kadar yükselir.
function ch_zm(e) = arm_z(Z1C + CAM_Z0[1] + e) - 10 - 14;   // hareketli ucun altı
module zincir(e) {
    zm = ch_zm(e); lc = CH_LC0 + e/2;
    color("dimgray") {
        translate([CH_XM - CH_T/2, CH_YC - CH_B/2, lc]) cube([CH_T, CH_B, zm - lc]);
        translate([CH_XF - CH_T/2, CH_YC - CH_B/2, lc]) cube([CH_T, CH_B, CH_ZF - lc]);
        translate([(CH_XM + CH_XF)/2, CH_YC + CH_B/2, lc]) rotate([90, 0, 0])
            difference() {
                cylinder(r=CH_R + CH_T/2, h=CH_B, $fn=48);
                translate([0, 0, -1]) cylinder(r=CH_R - CH_T/2, h=CH_B + 2, $fn=48);
                translate([-50, 0, -1]) cube([100, 50, CH_B + 2]);
            }
    }
}

module sabit() {
    color("silver") for (s = [-1, 1]) translate([s*X40, 0, 0]) prof(P40, L);
    color("steelblue") {
        translate([0, 0, L]) yaka40();
        translate([0, 0, L]) mirror([1, 0, 0]) yaka40();
        translate([0, 0, L]) ust_bag();
        translate([0, 0, 70]) baglanti40();
        taban();
        translate([0, 0, STOP40]) durdurucu40();
        translate([0, 0, STOP40]) mirror([1, 0, 0]) durdurucu40();
        // alt takozlar: üst yüzleri 20 çiftinin kapalıkenki ayak altında
        for (m = [0, 1]) mirror([m, 0, 0]) translate([0, 0, Z1C - CAP_T - 25]) durdurucu_alt();
        for (s = [-1, 1]) translate([s*(PB_X + P_R), ROPE_Y, 6]) gergi_kizagi();
        translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu();
        mirror([1, 0, 0]) translate([PA_X + P_R, 0, 0]) gevsek_ip_tutucu();
    }
    // anahtarlar (görünüm): alt limit tabanın cebinde, makara yukarı; gevşek ip anahtarları dik
    translate([0, -41 + SW_W/2 + 0.7, 16]) kw11();
    for (m = [0, 1]) mirror([m, 0, 0])
        translate([PA_X + P_R + 0.6 + 2.5 + SW_H + 5, ROPE_Y, 43]) rotate([0, -90, 0]) kw11();   // makara ipe değiyor
    color("dimgray") translate([-DL/2, DRUM_Y, DRUM_Z]) rotate([0, 90, 0]) tambur();
    color("gold") {
        for (s = [-1, 1]) translate([s*PA_X, ROPE_Y + 3, L - 15]) rotate([90, 0, 0]) makara();
        for (s = [-1, 1]) translate([s*(PA_X + P_R) - 3, -38, 14]) rotate([0, 90, 0]) makara();
    }
    kamera(0, CAM_Z0[0]);
    color("steelblue") translate([F40 + 17.5, 0, CH_ZF]) zincir_sabit();
}
module kademe1() {
    color("seagreen") for (s = [-1, 1]) translate([s*X20, 0, Z0]) prof(P20, L);
    color("mediumseagreen") {
        translate([0, 0, Z0]) ayak20();
        translate([0, 0, Z0 + L]) yaka20();
        translate([0, 0, Z0 + L]) kablo_kulagi();
        translate([0, 0, Z0 + STOP20]) durdurucu20();
        translate([0, 0, Z0 + STOP20]) mirror([1, 0, 0]) durdurucu20();
    }
    color("gold") {
        for (s = [-1, 1]) translate([s*PB_X, ROPE_Y + 3, Z0 + L - 15]) rotate([90, 0, 0]) makara();
        translate([SHV_X, CAB_Y + SHV_T/2, Z0 + L + SHV_Z]) rotate([90, 0, 0]) kablo_makara();
    }
    kamera(1, Z0 + CAM_Z0[1]);
    color("mediumseagreen") translate([ARM_X[1], 0, arm_z(Z0 + CAM_Z0[1]) - 10]) zincir_hareketli();
}
module kademe2() {
    color("mediumpurple") for (s = [-1, 1]) translate([s*XM, 0, Z2]) prof(P20, L);
    color("plum") {
        translate([0, 0, Z2]) ayak_orta();
        translate([0, 0, Z2 + L]) yaka_orta();
    }
    kamera(2, Z2 + CAM_Z0[2]);
}
module ip_tumu() {
    for (s = [-1, 1]) {
        ip(s*(PA_X + P_R), 14, L - 15);                   // A: tamburdan makaraya
        ip(s*(PA_X - P_R), Z0 + 12, L - 15);              // A: makaradan 20 ayağına
        ip(s*(PB_X + P_R), 25, Z0 + L - 15);              // B: tabandan makaraya
        ip(s*(PB_X - P_R), Z2 + 12, Z0 + L - 15);         // B: makaradan orta ayağa
    }
    // kablo: tabandan makaraya, makaradan orta çiftin dibine, oradan yukarı
    ip(CAB_UP, 40, Z0 + L + SHV_Z, CAB_Y, 6);
    ip(CAB_DN, Z2 - CAP_T + UT_R + 4, Z0 + L + SHV_Z, CAB_Y, 6);
    ip(CAB_UP2, Z2 - CAP_T + UT_R + 4, Z2 + L, CAB_Y, 6);
    if (ipler) zincir(e);
}

// Baskı yönünde parçalar (tablaya oturan yüz z = 0)
module baski(p) {
    if (p == "yaka40_on")    translate([0, 0, CAP_T]) rotate([180, 0, 0]) yaka40();
    if (p == "yaka40_arka")  translate([0, 0, CAP_T]) rotate([180, 0, 0]) mirror([1, 0, 0]) yaka40();
    if (p == "ust_bag")      translate([0, 0, -CAP_T]) ust_bag();
    if (p == "ayak20")       translate([0, 0, CAP_T]) ayak20();
    if (p == "yaka20")       translate([0, 0, CAP_T]) rotate([180, 0, 0]) yaka20();
    if (p == "ayak_orta")    translate([0, 0, CAP_T]) ayak_orta();
    if (p == "yaka_orta")    translate([0, 0, CAP_T]) rotate([180, 0, 0]) yaka_orta();
    if (p == "durdurucu40")  translate([0, 0, 25]) rotate([180, 0, 0]) durdurucu40();   // V oluk yukarı
    if (p == "durdurucu20")  translate([0, 0, 25]) rotate([180, 0, 0]) durdurucu20();
    if (p == "baglanti40")   rotate([-90, 0, 0]) translate([0, -(HW + 6), 0]) baglanti40();
    if (p == "taban")        taban();
    if (p == "tambur")       tambur();
    if (p == "makara")       makara();
    if (p == "kablo_makara_yarim") kablo_makara_yarim();
    if (p == "kablo_kulagi") translate([0, 0, -CAP_T]) kablo_kulagi();
    if (p == "kablo_klips")  kablo_klips();
    if (p == "durdurucu_alt") durdurucu_alt();
    if (p == "gergi_kizagi")  gergi_kizagi();
    if (p == "gevsek_ip_tutucu") translate([0, 0, -25]) gevsek_ip_tutucu();
    if (p == "gevsek_ip_tutucu_on") mirror([1, 0, 0]) translate([0, 0, -25]) gevsek_ip_tutucu();   // öndeki (ayna)
    if (p == "zincir_hareketli") rotate([180, 0, 0]) translate([0, -CH_YC, 0]) zincir_hareketli();
    if (p == "zincir_sabit") rotate([90, 0, 0]) translate([0, -HW, 0]) zincir_sabit();
    if (p == "kutu_govde")   rotate([-90, 0, 0]) translate([0, -BOX_IN[1] - BOX_W, 0]) kutu_govde();
    if (p == "kutu_kapak")   rotate([-90, 0, 0]) kutu_kapak(ARM_X[1] - CAM_X[1]);   // kamera 2 ve 3 (dx = -25)
    if (p == "kutu_kapak1")  rotate([-90, 0, 0]) kutu_kapak(ARM_X[0] - CAM_X[0]);   // kamera 1
    if (p == "deneme20")     deneme(P20, [nw(P20) - 0.2, nw(P20), nw(P20) + 0.2]);
    if (p == "deneme40")     deneme(P40, [nw(P40) - 0.2, nw(P40), nw(P40) + 0.2]);
    if (p == "baslik_deneme20") baslik_deneme(P20, [4.6, 4.8, 5.0], 4);
    if (p == "baslik_deneme40") baslik_deneme(P40, [6.6, 6.8, 7.0], 6);
}

// Çakışma kontrolü: grup çiftlerinin kesişimi boş olmalı
module kontrol(c) {
    if (c == "sabit-k1")  intersection() { sabit(); kademe1(); }
    if (c == "sabit-k2")  intersection() { sabit(); kademe2(); }
    if (c == "k1-k2")     intersection() { kademe1(); kademe2(); }
}

if (part == "montaj") { sabit(); kademe1(); kademe2(); ip_tumu(); }
else if (part == "sabit-k1" || part == "sabit-k2" || part == "k1-k2") kontrol(part);
else baski(part);

echo(STROKE=STROKE, tepe_kapali=Z2C + L, tepe_acik=Z2C + 2*STROKE + L, tambur=DL);
