# Gövde baskı parçaları (eski)

Araç için daha önce basılmış parçaların STL dosyaları. Mac'te `son_3d_bitirme/` klasöründe duruyordu (22 Kasım 2026), hiçbir dalda yoktu; 26 Kasım'da buraya kopyalandı. **Kaynak çizim (CAD) dosyaları yok**, yalnız STL'ler var. Resimler `onizleme/` içinde.

| Dosya | Ölçü (mm) | Ne olduğu |
|---|---|---|
| `on_SAG_64mm.stl`, `on_SOL_64mm.stl` | 46 × 20 × 77 | 20'lik gövde profilinin ucuna geçen uzatma, yanında delikli kulak. Uçta profilin orta deliğine giren Ø4,8 × 3 mm pim ve kanallara giren diller var |
| `arka_SAG_31mm.stl`, `arka_SOL_34mm.stl` | 46 × 20 × 44 / 47 | Aynı türden, daha kısa uzatmalar |
| `far_SAG_on.stl`, `far_SOL_on.stl` | 70 × 70 × 7 | Ön farlar için (adından) |
| `far_cercevesi.stl` | 70 × 70 × 7 | Far çerçevesi |
| `kilit_anahtari_1.stl` | 14 × 23 × 4 | Kilit anahtarı (adından) |
| `pcb_ek_parcasi_1.stl` | 54 × 13,8 × 14,5 | Kart (PCB) ek parçası (adından) |

Ölçüler STL'lerden okundu; "adından" yazanların ne işe yaradığı dosya adından tahmin edildi.

**Bilinen:** profil uzatmaları profile "tık" diye geçiyor ama çıkarmaya çalışınca pimden kırılıyor (kullanıcı). Pim kısa ve ince (3 mm, Ø4,8) ve dik basıldığı için katmanlarından kopuyor. Direğin başlıklarında bu yüzden pim daha uzun ve kalın, asıl tutmayı kanal dilleri yapıyor: [../direk_sigma/README.md](../direk_sigma/README.md) (başlık denemesi).
