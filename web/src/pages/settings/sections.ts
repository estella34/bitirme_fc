/**
 * Ayar bölümlerinin form tanımları. Her alan sunucudaki şemayla (backend/envanter/services/
 * settings_store.py) aynı anahtarı taşır; doğrulama sunucudadır, burada yalnız sunum var.
 */

export type FieldDef =
  | { type: "heading"; label: string; hint?: string }
  | { type: "number"; key: string; label: string; unit?: string; hint?: string }
  | { type: "text"; key: string; label: string; hint?: string; placeholder?: string; secret?: boolean }
  | { type: "bool"; key: string; label: string; hint?: string }
  | { type: "warehouse"; key: string; label: string; hint?: string }
  | { type: "select"; key: string; label: string; hint?: string; options: { value: string; label: string }[] }
  /** Çoklu seçim (liste değer). Hiçbiri seçili değilse `emptyNote` gösterilir. */
  | { type: "checks"; key: string; label: string; hint?: string; emptyNote?: string; options: { value: string; label: string }[] };

export interface SectionDef {
  id: string; // adres çubuğundaki ad
  section: string; // sunucudaki bölüm
  title: string;
  lead: string;
  fields: FieldDef[];
}

export const SECTIONS: SectionDef[] = [
  {
    id: "genel",
    section: "general",
    title: "Genel",
    lead: "Kurulumun adı ve robotun çalıştığı depo.",
    fields: [
      { type: "text", key: "site_name", label: "Sistem adı", hint: "Giriş ekranında ve menüde görünür." },
      { type: "text", key: "organization", label: "Kurum", placeholder: "ör. Kuzey Lojistik A.Ş." },
      {
        type: "warehouse",
        key: "warehouse_id",
        label: "Robotun bulunduğu depo",
        hint: "Robotun konumu, görevleri ve simülasyonu bu depoya göredir.",
      },
    ],
  },
  {
    id: "robot",
    section: "robot",
    title: "Robot ve sürüş",
    lead:
      "Araç dört tekerden çekişli ve direksiyonsuzdur: sol ve sağ taraf ayrı sürülür, dönüş iki tarafın hız farkıyla yapılır.",
    fields: [
      { type: "heading", label: "Şasi", hint: "Bu değerleri robot üzerinde ölçün; konum tahmini bunlara dayanır." },
      { type: "number", key: "track_width_m", label: "İz genişliği", unit: "m", hint: "Sol ve sağ teker izleri arası." },
      { type: "number", key: "wheel_diameter_m", label: "Teker çapı", unit: "m" },
      {
        type: "number",
        key: "max_speed_mps",
        label: "Tam güçte hız",
        unit: "m/s",
        hint: "Düz zeminde tam güçle 2 m'yi kaç saniyede aldığını ölçün: hız = 2 / süre.",
      },
      {
        type: "number",
        key: "turn_efficiency",
        label: "Dönüş verimi",
        hint: "Yerinde dönüşte tekerlerin kayması. 1: kayma yok. Robot ekranda gerçekte olduğundan çok dönüyorsa düşürün.",
      },
      { type: "heading", label: "Hız sınırları" },
      { type: "number", key: "manual_speed_mps", label: "Elle sürüş hızı", unit: "m/s" },
      { type: "number", key: "manual_turn_rps", label: "Elle dönüş hızı", unit: "rad/s" },
      {
        type: "number",
        key: "manual_arc_radius_m",
        label: "İleri + dönüşte yay yarıçapı",
        unit: "m",
        hint: "Tam ileri + tam yan verilince çizilen yayın yarıçapı; az yan verilince yay genişler. Yalnız dönüşte robot yerinde döner. Küçültün: daha sert döner.",
      },
      { type: "number", key: "auto_speed_mps", label: "Otonom hız", unit: "m/s" },
      {
        type: "number",
        key: "mast_travel_m",
        label: "Kamera direği kaldırma boyu",
        unit: "m",
        hint: "Direk kameraları bu kadar yükseltebiliyorsa yazın; 0: direk sabit. Haritalama → Raflar'daki kapsama planı direk duraklarını buna göre hesaplar.",
      },
      { type: "number", key: "auto_turn_rps", label: "Otonom dönüş hızı", unit: "rad/s" },
      { type: "heading", label: "Kalkış ve duruş", hint: "Küçük değer yumuşak, büyük değer sert. Önde engel varsa ve acil duruşta fren bunlardan etkilenmez." },
      {
        type: "number",
        key: "manual_accel_mps2",
        label: "Elle sürüşte kalkış ivmesi",
        unit: "m/s²",
        hint: "W'ye basınca ya da kol itilince ne kadar çabuk hızlanır (0,6: 0,6 m/s'ye 1 sn'de çıkar).",
      },
      {
        type: "number",
        key: "release_decel_mps2",
        label: "Elle sürüşte duruş (bırakınca)",
        unit: "m/s²",
        hint: "W ya da kol bırakılınca yavaşlama, en az 0,4 (1,0: 0,6 m/s'den ~0,6 sn ve ~18 cm'de durur).",
      },
      { type: "number", key: "turn_accel_rps2", label: "Dönüş ivmesi", unit: "rad/s²" },
      { type: "number", key: "accel_mps2", label: "Otonom sürüşte ivme", unit: "m/s²", hint: "Fren bu değerin üç katıdır; engel karşısında da bu kullanılır." },
      {
        type: "number",
        key: "max_duty",
        label: "En yüksek motor gücü",
        hint: "0–1 arası oran; normalde 1. Güç kaynağı akıma yetmeyip motorlar kesilirse düşürün: robot yavaşlar ama dönüş yayı bozulmaz.",
      },
      { type: "heading", label: "Sürüş kartı (Arduino)" },
      {
        type: "text",
        key: "drive_port",
        label: "Seri port",
        placeholder: "auto",
        hint: "“auto”: kart USB kimliğinden bulunur. Elle: /dev/ttyACM0 gibi.",
      },
      { type: "bool", key: "invert_left", label: "Sol yönü ters çevir", hint: "İleri komutunda sol tekerler geri dönüyorsa." },
      { type: "bool", key: "invert_right", label: "Sağ yönü ters çevir" },
      { type: "bool", key: "swap_sides", label: "Sol ve sağı değiştir", hint: "Sürücüler karta çapraz bağlandıysa." },
      {
        type: "number",
        key: "min_pwm",
        label: "En küçük PWM",
        hint: "Motorun dönmeye başladığı değer (0–255). Küçük komutlarda robot kıpırdamıyorsa artırın; sıçrıyorsa azaltın.",
      },
      { type: "number", key: "command_timeout_ms", label: "Komut zaman aşımı", unit: "ms", hint: "Bu kadar süre komut gelmezse motorlar durur." },
      { type: "heading", label: "Sensörler" },
      {
        type: "number",
        key: "encoder_ticks_per_rev",
        label: "Enkoder sayımı",
        unit: "sayım/tur",
        hint: "Tekerin bir turundaki sayım (4× çözme sonrası). Enkoder takılı değilse 0. Bu robotta ölçülen: 1269350.",
      },
      {
        type: "select",
        key: "encoder_source",
        label: "Enkoderi sayan kart",
        options: [
          { value: "pico", label: "Raspberry Pi Pico" },
          { value: "drive", label: "Sürüş kartı (Arduino)" },
        ],
        hint: "Pico susarsa konum komuttan tahmin edilir ve otonom görev duraklar.",
      },
      { type: "text", key: "encoder_port", label: "Enkoder seri portu", placeholder: "auto", hint: "“auto”: Pico USB kimliğinden bulunur." },
      { type: "bool", key: "encoder_invert_left", label: "Sol enkoder ters", hint: "İleri giderken sol sayım azalıyorsa." },
      { type: "bool", key: "encoder_invert_right", label: "Sağ enkoder ters", hint: "İleri giderken sağ sayım azalıyorsa. Sağ motor aynalı durduğu için açık." },
      { type: "number", key: "battery_low_v", label: "Batarya uyarı eşiği", unit: "V", hint: "Gerilim ölçümü bağlı değilse 0." },
    ],
  },
  {
    id: "koruma",
    section: "safety",
    title: "Engel koruması",
    lead:
      "LiDAR ve derinlik kamerası gidiş yönündeki en yakın engele bakar. Bu yazılımsal korumadır; donanımsal acil durdurmanın yerini tutmaz.",
    fields: [
      { type: "bool", key: "enabled", label: "Engel koruması açık" },
      { type: "bool", key: "protect_manual", label: "Elle sürüşte de uygula", hint: "Kapalıyken operatör engele doğru sürebilir." },
      { type: "bool", key: "lidar_required_for_auto", label: "Otonom görev LiDAR verisi ister", hint: "LiDAR kesilirse görev duraklar." },
      { type: "heading", label: "Mesafeler" },
      { type: "number", key: "stop_distance_m", label: "Durma mesafesi", unit: "m", hint: "Tampondan bu kadar yakında engel varsa o yöne hareket kesilir (en az; hızlıyken aşağıdaki formülle büyür)." },
      { type: "number", key: "slow_distance_m", label: "Yavaşlama mesafesi", unit: "m" },
      {
        type: "heading",
        label: "Hıza bağlı koruma alanı (ISO 3691-4)",
        hint: "Durma mesafesi en az: hız × tepki süresi + hız² / (2 × fren ivmesi) + pay. Örnek: 0,30 m/s'de 0,34 m.",
      },
      { type: "number", key: "response_time_s", label: "Tepki süresi", unit: "sn", hint: "LiDAR iki tur + yazılım + motor sürücüsü." },
      { type: "number", key: "brake_decel_mps2", label: "Fren ivmesi", unit: "m/s²", hint: "Direk sallanmasın diye yumuşak tutulur." },
      { type: "number", key: "field_margin_m", label: "Pay", unit: "m", hint: "Sensör hatası ve açıklık." },
      {
        type: "number",
        key: "blind_speed_mps",
        label: "Görülmeyen yöne en yüksek hız",
        unit: "m/s",
        hint: "LiDAR arkayı görmüyorsa geri gidiş bu hızla sınırlanır.",
      },
      { type: "heading", label: "Robotun ölçüleri", hint: "Koruma koridorunun genişliği: gövde + iki yandan pay." },
      { type: "number", key: "robot_width_m", label: "Genişlik", unit: "m" },
      { type: "number", key: "robot_length_m", label: "Boy", unit: "m" },
      { type: "number", key: "side_margin_m", label: "Yan pay", unit: "m" },
    ],
  },
  {
    id: "lidar",
    section: "lidar",
    title: "LiDAR",
    lead: "Robotun önündeki 2B LiDAR. Engel koruması, koridor taraması ve harita bunu kullanır.",
    fields: [
      {
        type: "select",
        key: "driver",
        label: "Sürücü",
        hint: "Otomatik: takılı cihaza göre Hokuyo ya da RPLIDAR denenir.",
        options: [
          { value: "auto", label: "Otomatik" },
          { value: "hokuyo", label: "Hokuyo (SCIP 2.0: URG, UTM, UST)" },
          { value: "rplidar", label: "Slamtec RPLIDAR (A1 / A2 / A3)" },
          { value: "off", label: "Kapalı" },
        ],
      },
      {
        type: "text",
        key: "port",
        label: "Bağlantı",
        placeholder: "auto",
        hint: "“auto”, bir seri port (/dev/ttyACM1) ya da Ethernet'li Hokuyo için tcp://192.168.0.10:10940",
      },
      { type: "heading", label: "Montaj", hint: "Robotun dönme merkezine göre: x ileri, y sol." },
      { type: "number", key: "x_m", label: "İleri konum (x)", unit: "m" },
      { type: "number", key: "y_m", label: "Yan konum (y)", unit: "m" },
      { type: "number", key: "z_m", label: "Yükseklik", unit: "m" },
      { type: "number", key: "yaw_deg", label: "Yön", unit: "°", hint: "Sensörün önü robotun önüne bakıyorsa 0." },
      { type: "bool", key: "upside_down", label: "Ters (baş aşağı) takılı" },
      { type: "heading", label: "Ölçüm" },
      { type: "number", key: "fov_deg", label: "Kullanılan açı", unit: "°", hint: "Robot gövdesini görmesin diye arkayı kesin. 300° ve üstünde arka da korunur; altında geri gidiş yavaş hızla sınırlanır." },
      { type: "number", key: "min_range_m", label: "En yakın", unit: "m" },
      { type: "number", key: "max_range_m", label: "En uzak", unit: "m" },
      {
        type: "bool",
        key: "build_map",
        label: "Noktaları haritaya ekle",
        hint: "Konum tahmini kaydığında harita bulanır; o durumda kapatın ve dijital ikizde haritayı sıfırlayın.",
      },
    ],
  },
  {
    id: "derinlik",
    section: "depth",
    title: "Derinlik kamerası",
    lead: "Öndeki Intel RealSense. LiDAR'ın göremediği alçak ve yüksek engelleri yakalar; sürüş ekranındaki ön görüşü verir.",
    fields: [
      { type: "bool", key: "enabled", label: "Derinlik kamerası açık" },
      { type: "bool", key: "color", label: "Renkli akış", hint: "Sürüş ekranındaki ön görüş için." },
      {
        type: "select",
        key: "color_res",
        label: "Renkli görüntü çözünürlüğü",
        hint: "Yüksek çözünürlük daha net ama ağı ve Jetson'ı biraz daha yorar.",
        options: [
          { value: "424x240", label: "424 × 240 (düşük)" },
          { value: "640x360", label: "640 × 360" },
          { value: "848x480", label: "848 × 480 (önerilen)" },
          { value: "1280x720", label: "1280 × 720 (HD)" },
        ],
      },
      { type: "bool", key: "use_for_safety", label: "Engel korumasında kullan" },
      { type: "bool", key: "use_for_map", label: "3B haritaya ekle" },
      { type: "text", key: "serial", label: "Seri numarası", hint: "Boş: ilk bulunan kamera." },
      { type: "heading", label: "Akış" },
      { type: "number", key: "width", label: "Genişlik", unit: "px" },
      { type: "number", key: "height", label: "Yükseklik", unit: "px" },
      { type: "number", key: "fps", label: "Kare hızı", unit: "kare/s" },
      { type: "number", key: "max_range_m", label: "En uzak", unit: "m" },
      { type: "heading", label: "Montaj" },
      { type: "number", key: "x_m", label: "İleri konum (x)", unit: "m" },
      { type: "number", key: "y_m", label: "Yan konum (y)", unit: "m" },
      { type: "number", key: "z_m", label: "Yükseklik", unit: "m" },
      { type: "number", key: "pitch_deg", label: "Eğim", unit: "°", hint: "Artı: aşağı bakar." },
    ],
  },
  {
    id: "tarama",
    section: "scan",
    title: "Tarama",
    lead: "Görüntü alma, kod çözme ve okunan kodun raf gözüne bağlanması.",
    fields: [
      {
        type: "select",
        key: "association",
        label: "Kod hangi göze ait?",
        hint: "Adres etiketi robotun konumunu bilmesini gerektirmez ve yanlış göze konmuş koliyi de yakalar. Stok listesi, kolinin kayıtlı yerinde durduğunu varsayar.",
        options: [
          { value: "auto", label: "Önce adres etiketi, yoksa stok listesi" },
          { value: "labels", label: "Yalnız raf adres etiketi" },
          { value: "stock", label: "Yalnız stok listesi" },
        ],
      },
      {
        type: "checks",
        key: "barcode_formats",
        label: "Okunacak kod türleri",
        hint:
          "Yalnız kendi etiketlerinizin türünü açın (ör. Code 128); raf adres etiketleri başka türdeyse onu da. Kolideki üretici barkodları (EAN-13, ITF-14) böylece koli kodu sanılmaz ve çözücü öteki türler için kareyi taramaz (K-022).",
        emptyNote: "Hiçbiri seçili değil: bütün türler okunur.",
        options: [
          { value: "Code128", label: "Code 128" },
          { value: "QRCode", label: "QR" },
          { value: "EAN13", label: "EAN-13" },
          { value: "EAN8", label: "EAN-8" },
          { value: "UPCA", label: "UPC-A" },
          { value: "UPCE", label: "UPC-E" },
          { value: "ITF", label: "ITF (ITF-14)" },
          { value: "Code39", label: "Code 39" },
          { value: "Code93", label: "Code 93" },
          { value: "Codabar", label: "Codabar" },
          { value: "DataMatrix", label: "Data Matrix" },
          { value: "Aztec", label: "Aztec" },
          { value: "PDF417", label: "PDF417" },
          { value: "DataBar", label: "GS1 DataBar" },
        ],
      },
      { type: "text", key: "location_label_prefix", label: "Adres etiketi öneki", placeholder: "ör. LOC:", hint: "Boş: etiket doğrudan göz kodudur (A01-2-3)." },
      { type: "bool", key: "robust_decode", label: "Hasarlı etiketler için ek çözme", hint: "Koli bandı parlaması ve çizikler için ek ön işleme; kod bulunamayan karelerde süreyi uzatır." },
      { type: "number", key: "min_sharpness", label: "En düşük keskinlik", hint: "Bundan bulanık kare yeniden çekilir. 0: denetim yok." },
      { type: "number", key: "retries", label: "Yeniden çekim sayısı" },
      { type: "heading", label: "Elle tarama" },
      { type: "number", key: "manual_interval_s", label: "Çekim aralığı", unit: "sn" },
      { type: "heading", label: "Koridor taraması" },
      { type: "number", key: "rack_distance_m", label: "Rafa mesafe", unit: "m", hint: "Kamera ile rafın ön yüzü arası." },
      {
        type: "select",
        key: "aisle_mode",
        label: "Nerede çeksin?",
        hint: "Kod görünce: robot yavaşça ilerler, önizlemede yeni kod görünce durup tam çözünürlükte okur.",
        options: [
          { value: "targeted", label: "Kod görünce (önerilen)" },
          { value: "step", label: "Sabit aralıkla" },
        ],
      },
      { type: "number", key: "creep_speed_mps", label: "Arama hızı", unit: "m/s", hint: "Kod görünce kipinde ilerleme hızı." },
      { type: "number", key: "max_gap_m", label: "En uzun çekimsiz yol", unit: "m", hint: "Kod görülmese de bu aralıkla bir çekim yapılır (önizlemenin seçemediği küçük kodlar için)." },
      { type: "number", key: "detect_max_travel_m", label: "Önizleme beklerken en çok", unit: "m", hint: "Kamera gecikirse robot bu kadardan fazla kör ilerlemez." },
      { type: "number", key: "step_m", label: "Adım (sabit aralık kipi)", unit: "m", hint: "İki çekim arasında gidilen yol." },
      { type: "number", key: "settle_ms", label: "Durduktan sonra bekleme", unit: "ms", hint: "Titreşim yatışsın." },
      { type: "number", key: "max_aisle_length_m", label: "En uzun koridor", unit: "m" },
      { type: "heading", label: "Tam tur", hint: "Robot kayıtlı haritada konumlu ve raflar haritaya yerleştirilmişken." },
      {
        type: "select",
        key: "tour_mode",
        label: "Gözlere nasıl gitsin?",
        hint: "Akarak: rafın başına bir kez gider, rafın önünden düz geçerek her gözde çeker. Hassas: her göze ayrı ayrı 2 cm'ye kadar yaklaşır (yavaş).",
        options: [
          { value: "sweep", label: "Rafın önünden akarak (önerilen)" },
          { value: "precise", label: "Her göze hassas yaklaşarak" },
        ],
      },
      {
        type: "number",
        key: "read_speed_mps",
        label: "Okuma hızı",
        unit: "m/s",
        hint: "Hareket hâlinde kodların hâlâ okunduğu en yüksek hız; 0: her gözde kısa durup çeker. Sürüş → Hız ölçümü görevi bulur; robotta ölçmeden büyütmeyin.",
      },
      { type: "number", key: "bay_tol_m", label: "Göz ortasına pay", unit: "m", hint: "Akarak taramada göz ortasına bu kadar kala çekilir." },
    ],
  },
  {
    id: "kol",
    section: "gamepad",
    title: "Oyun kolu",
    lead: "Robota (Jetson'a) bağlı PS4 kolu. Arayüzü açan bilgisayara bağlı kol ayrıca çalışır ve bu ayarlardan etkilenmez.",
    fields: [
      { type: "bool", key: "enabled", label: "Robota bağlı kolu dinle" },
      { type: "bool", key: "require_deadman", label: "Hareket için ölü adam tuşu basılı tutulsun", hint: "Kapatmayın: kol yere düşerse robot durmalı. Hangi tuş olduğu aşağıdaki atamada." },
      {
        type: "select",
        key: "profile",
        label: "Tuş düzeni",
        hint: "Cihazlar → Kol testi'nde tuşlar yanlış yanıyorsa değiştirin.",
        options: [
          { value: "auto", label: "Otomatik (önerilen)" },
          { value: "ds4", label: "PS4 (Linux oyun kolu sürücüsü)" },
          { value: "ds4_generic", label: "PS4 (genel HID sürücüsü)" },
        ],
      },
      { type: "text", key: "device", label: "Aygıt", placeholder: "auto", hint: "“auto” ya da /dev/input/event5" },
      { type: "number", key: "deadzone", label: "Ölü bölge", hint: "Çubuğun ortasındaki boşluk (0–0,5)." },
      { type: "number", key: "expo", label: "Hassasiyet eğrisi", hint: "0: doğrusal. Yüksek değer küçük hareketleri kolaylaştırır." },
    ],
  },
  {
    id: "oturum",
    section: "security",
    title: "Oturum güvenliği",
    lead: "Parola kuralları ve oturum süreleri.",
    fields: [
      { type: "number", key: "password_min_length", label: "En kısa parola", unit: "karakter" },
      { type: "number", key: "session_idle_minutes", label: "Boşta oturum süresi", unit: "dk", hint: "Bu kadar süre işlem yapılmazsa yeniden giriş istenir." },
      { type: "number", key: "session_max_days", label: "En uzun oturum", unit: "gün" },
      { type: "number", key: "login_max_attempts", label: "Hatalı giriş sınırı", hint: "Bu kadar hatalı denemeden sonra giriş geçici olarak kilitlenir." },
      { type: "number", key: "lockout_seconds", label: "Kilit süresi", unit: "sn", hint: "Her yeni hatada ikiye katlanır (en çok 15 dk)." },
    ],
  },
];
