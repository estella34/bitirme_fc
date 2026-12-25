export type Status = "verified" | "observed" | "unreadable" | "empty" | "conflict";
export type ReviewStatus = "none" | "pending" | "approved" | "corrected";
export type Role = "viewer" | "operator" | "admin";

export interface User {
  id: number | null;
  username: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  created_at: string | null;
  last_login_at: string | null;
  sessions?: number;
}

export interface AuthStatus {
  /** Geçerli oturum varsa kullanıcı; yoksa null. */
  user: User | null;
  setup_required: boolean;
  site_name: string;
  organization: string;
  version: string;
  simulation: boolean;
}

export interface SessionInfo {
  id: number;
  current: boolean;
  created_at: string;
  last_seen_at: string;
  ip: string | null;
  user_agent: string | null;
}

export interface Warehouse {
  id: number;
  code: string;
  name: string;
  width_m: number;
  length_m: number;
}

export interface LocationState {
  id: number;
  code: string;
  rack_id: number;
  level: number;
  position: number;
  expected: string[];
  status: Status | null;
  reason: string | null;
  codes: string[];
  missing: string[];
  unexpected: string[];
  /** Koli kodu biçimine uymayan, sayılmayan kodlar (kargo barkodu vb.) */
  ignored?: string[];
  /** Her koddan sayılan koli adedi (KL numarası ürünü gösterir, K-026) */
  counts?: Record<string, number>;
  /** Stokta beklenen adet (yalnız göz durumunda) */
  expected_qty?: Record<string, number>;
  /** Gözde adedi tutmayan ürünler */
  count_diff?: CountDiff[];
  box_count: number | null;
  review_status: ReviewStatus | null;
  observation_id: number | null;
  scan_id: string | null;
  updated_at: string | null;
}

export interface RackBase {
  id: number;
  code: string;
  aisle: string | null;
  levels: number;
  positions: number;
  x: number;
  y: number;
  yaw_deg: number;
  bay_width_m: number;
  depth_m: number;
  level_height_m: number;
  /** Alt katın yerden yüksekliği: üst üste konan raflarda alttakinin tepesi. */
  base_height_m?: number;
  /** Etiketlerin bulunabileceği yükseklik aralığı (m); boş: rafın tamamı. */
  label_min_m?: number | null;
  label_max_m?: number | null;
}

/** Kapsama planı (GET /api/warehouses/{id}/coverage). */
export interface CoverageLevel {
  level: number;
  lo: number;
  hi: number;
  covered?: number;
  state: "tam" | "kismi" | "yok" | "etiketsiz";
  seen_by?: { camera: string; mast_m: number }[];
}
export interface RackCoverage {
  rack_id: number;
  code: string;
  zone: [number, number];
  mast_stops: { mast_m: number; levels: number[] }[];
  levels: CoverageLevel[];
  gaps: [number, number][];
}
export interface Coverage {
  side: "left" | "right";
  sides: { left: number; right: number };
  distance_m: number;
  mast_travel_m: number;
  cameras: { id: string; name: string; height_m: number; vfov_deg: number; band: [number, number] }[];
  racks: RackCoverage[];
}

export interface Rack extends RackBase {
  locations: LocationState[];
}

export type RobotMode = "idle" | "manual" | "auto" | "estop" | "offline";

export interface SafetyState {
  level: "clear" | "slow" | "stop" | "blind" | "unknown" | "off";
  front_m: number | null;
  rear_m: number | null;
  scale: number;
  source: string | null;
  /** Bu hızdaki durma mesafesi (hıza bağlı koruma alanı). */
  stop_m?: number | null;
}

export interface MissionLive {
  id: string;
  kind: MissionKind;
  scan_id: string;
  status: "running" | "paused";
  pause_reason: string | null;
  progress: number;
  message: string;
  state: string;
  captures: number;
  codes: number;
  errors: number;
  created_by: string;
  /** Süren çekimin aşaması (çekim yoksa null) */
  reading?: { stage: ReadStage; elapsed_s: number } | null;
  /** Son biten okuma: okunan koli kodları ve işlendikleri göz */
  last_read?: LastRead | null;
}

export type ReadStage = "capturing" | "decoding" | "refocusing" | "saving";

export interface LastRead {
  ok: boolean;
  codes: { text: string; location?: string | null }[];
  more?: number;
  /** Koli kodu biçimine uymadığı için sayılmayan kod sayısı */
  ignored?: number;
  failed?: string[];
  error?: string;
  total_ms?: number | null;
  at: string;
}

/** Dijital ikizdeki robot: konum her zaman vardır; diğer alanlar robot çalışma zamanı açıkken gelir. */
export interface RobotState {
  x: number;
  y: number;
  yaw: number;
  mast_mm: number;
  state: string;
  online: boolean;
  mode?: RobotMode;
  v?: number;
  w?: number;
  source?: string | null;
  holder?: string | null;
  estop?: boolean;
  estop_reason?: string | null;
  /** Motor sürücü arıza bildirdi: iki taraf durduruldu; arıza kalkıp kol bırakılınca sürülür. */
  drive_fault?: boolean;
  /** Motor gücü kesik (röle düşmüş olabilir): kart güç uyguluyor, motorlar akım çekmiyor. */
  motor_power_cut?: boolean;
  /** Yön seçici (-1 GERİ, 0 N, 1 İLERİ): kabin ile robottaki kol paylaşır. */
  gear?: number;
  /** Ön görüntü türü: kabin ile robottaki kolun L2'si paylaşır. */
  front_view?: "color" | "depth";
  /** Robottaki kolun sol çubuğu [sağ +, yukarı +]; kabindeki joystick bunu izler. Kol yoksa null. */
  pad_stick?: [number, number] | null;
  safety?: SafetyState;
  battery_v?: number | null;
  battery_low?: boolean;
  pose_source?: string;
  /** "harita": konum kayıtlı haritadan geliyor (raflar haritaya yerleştirilmiş). */
  pose_ref?: string | null;
  /** Robot kayıtlı haritada konumlu ve raflar o haritaya yerleştirilmiş: tam tur haritayla yürür. */
  map_tour?: boolean;
  /** Robotun rafa döndüğü yan (kameraların çoğunun baktığı yan). */
  scan_side?: "left" | "right";
  /** Kameralar iki yana bölünmüşse uyarı. */
  side_warning?: string | null;
  pose_reliable?: boolean;
  sim?: boolean;
  sim_speed?: number;
  drive?: boolean;
  lidar?: boolean;
  depth?: boolean;
  pad?: boolean;
  duty?: [number, number];
  mission?: MissionLive | null;
  limits?: { speed: number; turn: number };
  pad_scale?: number;
  /** Motor akımı (A), sol/sağ: ortalama ve son telemetriden beri tepe. Eski firmware'de yok. */
  current?: [number, number] | null;
  current_peak?: [number, number] | null;
  warehouse_id?: number | null;
}

export interface TeleopState extends RobotState {
  t: "state";
  control: boolean;
  can_drive: boolean;
  scan?: number[];
}

export interface TwinCamera {
  id: string;
  name: string;
  height_mm: number;
  side: "left" | "right" | "front";
}

export interface Twin {
  warehouse: Warehouse;
  racks: Rack[];
  robot: RobotState;
  trail: [number, number][];
  cameras: TwinCamera[];
}

export interface CodeRead {
  text: string;
  symbology: string;
  method: string;
  confidence?: number;
  polygon: number[][];
}

export interface Capture {
  id: number;
  scan_id: string;
  location_id: number | null;
  location_code: string | null;
  camera_id: string;
  vertical_position_mm: number | null;
  image_url: string;
  thumb_url: string;
  width: number;
  height: number;
  sharpness: number;
  decode_ms: number;
  captured_at: string;
  reads: CodeRead[];
}

export interface LocationDetail extends LocationState {
  rack_code: string;
  camera_height_mm: number | null;
  expected_items: { code: string; description: string | null; quantity: number }[];
  review_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  captures: Capture[];
  history: { scan_id: string; status: Status; updated_at: string }[];
}

export type ScanStatus = "running" | "completed" | "failed" | "cancelled";
export type ScanMode = "robot" | "manual" | "demo";

export interface Scan {
  id: string;
  warehouse_id: number;
  status: ScanStatus;
  mode: ScanMode;
  note: string | null;
  started_at: string;
  finished_at: string | null;
  counts: Partial<Record<Status, number>>;
}

export interface ScanObservation {
  location_id: number;
  code: string;
  status: Status;
  reason: string;
  codes: string[];
  expected: string[];
  missing: string[];
  unexpected: string[];
  /** Koli kodu biçimine uymayan, sayılmayan kodlar (kargo barkodu vb.) */
  ignored?: string[];
  /** Her koddan sayılan koli adedi (KL numarası ürünü gösterir, K-026) */
  counts?: Record<string, number>;
  /** Stokta beklenen adet (yalnız göz durumunda) */
  expected_qty?: Record<string, number>;
  /** Gözde adedi tutmayan ürünler */
  count_diff?: CountDiff[];
  box_count: number | null;
  review_status: ReviewStatus;
  review_note: string | null;
  reviewed_by: string | null;
  updated_at: string;
}

export interface ScenarioResult {
  summary: string[];
  anomalies: number;
  detected: number;
  false_alarms: number;
  details: Record<string, string>;
}

export interface MissionResult {
  captures?: number;
  codes?: number;
  errors?: number;
  distance_m?: number;
  ended?: string;
  counts?: Partial<Record<Status, number>>;
  scenario?: ScenarioResult;
  /** Tam tur */
  mode?: string;
  skipped?: number;
  moving_misses?: number;
  /** Hız ölçümü */
  rows?: { speed_mps: number; shot_speed_mps: number; read: number; expected: number; missing: string[]; qr_ok: boolean; other_ok: boolean }[];
  best_mps?: number;
  best_qr_mps?: number | null;
  best_other_mps?: number | null;
  saved?: boolean;
  /** Tur sonunda başlangıca dönüş: ok false ise robot yolda kaldı */
  home?: { ok: boolean; target: "map" | "tour_start"; message?: string };
  /** Deney notu (operatör yazar) */
  note?: string;
  /** Deney kaydı ölçütleri (görev bitince) */
  metrics?: MissionMetrics;
}

/** Görev ölçütleri: süreler sn, okuma parçaları ms (kamera başına ortalama). */
export interface MissionMetrics {
  duration_s: number;
  active_s: number;
  paused_s: number;
  distance_m: number;
  captures: number;
  captures_with_codes: number;
  read_rate: number | null;
  codes: number;
  camera_failures: number;
  wait_avg_s: number | null;
  wait_max_s: number | null;
  read_total_avg_ms: number | null;
  read_total_max_ms: number | null;
  camera_avg_ms: number | null;
  sensor_avg_ms: number | null;
  encode_avg_ms: number | null;
  transfer_avg_ms: number | null;
  decode_avg_ms: number | null;
  retry_avg_ms: number | null;
  refocus_avg_ms: number | null;
  bays_total?: number;
  bays_read?: number;
  bays_skipped?: number;
  seconds_per_bay?: number | null;
  arrivals?: number;
  arrival_pos_avg_cm?: number | null;
  arrival_pos_max_cm?: number | null;
  arrival_yaw_avg_deg?: number | null;
  anomalies?: number;
  anomalies_detected?: number;
  false_alarms?: number;
  conditions: Record<string, unknown>;
}

export interface ScanDetail extends Scan {
  captures: number;
  mission: {
    id: string;
    kind: MissionKind;
    status: MissionStatus;
    message: string;
    created_by: string;
    result: MissionResult | null;
  } | null;
  observations: ScanObservation[];
  unassigned: Capture[];
}

/** Tarama raporu (yazdırılabilir): eksik, yanlış yerde, kayıt dışı, okunamayan. */
export interface ScanReportData {
  scan: Scan;
  warehouse: string | null;
  mission: {
    id: string;
    kind: MissionKind;
    status: MissionStatus;
    message: string;
    created_by: string;
    started_at: string | null;
    finished_at: string | null;
    duration_s: number | null;
    distance_m: number | null;
    read_rate: number | null;
    home_ok: boolean | null;
  } | null;
  locations: number;
  boxes_read: number;
  boxes_expected: number;
  /** Ürün başına sayılan ve beklenen koli (taranan gözlerde) */
  products?: { code: string; seen: number; expected: number }[];
  count_diffs?: (CountDiff & { location: string })[];
  missing: { code: string; location: string; found_at: string | null }[];
  misplaced: { code: string; location: string; should_be: string[] }[];
  unregistered: { code: string; location: string }[];
  unreadable: { location: string; reason: string; box_count: number | null }[];
  ignored: { code: string; location: string }[];
  pending_review: number;
}

export interface CountDiff {
  code: string;
  expected: number;
  seen: number;
}

export type MissionKind = "manual" | "aisle" | "tour" | "speed";
export type MissionStatus = "running" | "paused" | "completed" | "failed" | "cancelled";

export interface Mission {
  id: string;
  warehouse_id: number;
  kind: MissionKind;
  status: MissionStatus;
  params: Record<string, unknown>;
  progress: number;
  message: string;
  result: MissionResult | null;
  scan_id: string | null;
  created_by: string;
  started_at: string;
  finished_at: string | null;
}

export interface Summary {
  locations: number;
  scanned: number;
  by_status: Partial<Record<Status, number>>;
  pending_review: number;
  verified_ratio: number | null;
  last_scan: Scan | null;
}

export interface FeedEvent {
  id: number;
  ts: string;
  level: "info" | "ok" | "warn" | "error";
  text: string;
  location_id?: number;
}

export interface ReviewItem extends LocationState {
  thumb_url: string | null;
}

export interface DecodeResult {
  width: number;
  height: number;
  sharpness: number;
  elapsed_ms: number;
  methods_tried: string[];
  codes: CodeRead[];
}

export interface FocusInfo {
  supported: boolean;
  position?: number | null;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
}

export interface CameraInfo {
  id: string;
  name: string;
  kind: "pi" | "jetson_csi" | "sim";
  enabled: boolean;
  height_mm: number;
  side: "left" | "right" | "front";
  online: boolean;
  error: string | null;
  warning?: string | null;
  focus: FocusInfo;
  model?: string | null;
  width?: number | null;
  height?: number | null;
  fps?: number | null;
  address?: string;
  version?: string;
  temp_c?: number | null;
  looking_at?: string | null;
}

export interface DiscoveredCamera {
  id: string;
  ip: string;
  port: number;
  version: string;
  model: string;
  age_s: number;
  configured: boolean;
}

export interface CameraReadCode extends CodeRead {
  kind: "item" | "label";
  location_code: string | null;
}

export interface CameraReadEntry {
  camera: string;
  name: string;
  ok: boolean;
  error: string | null;
  width?: number;
  height?: number;
  sharpness?: number;
  elapsed_ms?: number;
  codes: CameraReadCode[];
  locations: { location_code: string | null; location: LocationState | null; capture_id: number }[];
}

export interface CameraRead {
  scan_id: string | null;
  cameras: CameraReadEntry[];
  total_codes: number;
  failed: string[];
}

export type DeviceStateName = "ok" | "sim" | "offline" | "disabled";

export interface Device {
  id: string;
  name: string;
  state: DeviceStateName;
  detail: string | null;
  info: Record<string, unknown>;
}

export interface SerialPort {
  device: string;
  description: string;
  usb_id: string | null;
  hint: string | null;
  owner: string | null;
}

/** Direk (vinç) motoru: ayrı Arduino. Sunucu: robot/mast.py */
/** Canlı karede okunan kod; köşeler görüntü boyutuna bölünmüş (0–1). */
export interface KareKodu {
  text: string;
  symbology: string;
  polygon: [number, number][];
}

export interface CekimBilgisi {
  aktif: { id: string; ad: string; sure_s: number; akislar: Record<string, number>; mb: number; okuma: number; hata: string | null } | null;
  liste: {
    id: string;
    ad: string;
    yarim?: boolean;
    sure_s?: number;
    akislar?: Record<string, { kare: number; fps: number; mb: number }>;
    hata?: string | null;
  }[];
}

export interface MastState {
  connected: boolean;
  direction: -1 | 0 | 1;
  power: number;
  firmware: string | null;
  port: string | null;
  error: string | null;
  stopped_by: string | null;
  simulated: boolean;
  estop: boolean;
}

export interface DevicesInfo {
  simulation: boolean;
  robot_enabled: boolean;
  devices: Device[];
  ports: SerialPort[];
  discovered: DiscoveredCamera[];
}

export interface StockItem {
  id: number;
  code: string;
  description: string | null;
  quantity: number;
  source: string;
  location_id: number;
  location_code: string;
  state: StockState;
  scan_id: string | null;
  seen_at: string | null;
}

export type StockState = "found" | "missing" | "unreadable" | "unscanned";

export interface StockList {
  total: number;
  counts: Partial<Record<StockState, number>>;
  locations: number;
  items: StockItem[];
}

export interface CameraNode {
  id: string;
  name: string;
  kind: "pi" | "jetson_csi";
  address: string;
  enabled: boolean;
  height_mm: number;
  side: "left" | "right" | "front";
  rotation: 0 | 90 | 180 | 270;
  /** Görüntünün dikey açısı (derece); kapsama planı için. */
  vfov_deg?: number;
  /** Odak kilidi uzaklığı (m); 0: Pi kendi odaklar. */
  focus_m?: number;
  /** Odağı sistem hesaplasın (rafa uzaklık, gövde genişliği, kenardan içeride, etiket derinliği). */
  focus_auto?: boolean;
  /** Merceğin baktığı yandaki gövde kenarından içeride olduğu uzaklık (m). */
  edge_inset_m?: number;
  /** Kameranın yana tam dik bakmaktan sapması (derece, sola +); kodun hangi göze düştüğü bununla hesaplanır. */
  yaw_offset_deg?: number;
  /** Pozlama (µs); 0: otomatik. */
  exposure_us?: number;
  gain?: number;
}

export type SettingsValues = Record<string, Record<string, unknown>>;

export interface SettingsBundle {
  values: SettingsValues;
  defaults: SettingsValues;
  simulation: boolean;
  simulation_locked: boolean;
}

export interface ApiKeyInfo {
  id: number;
  name: string;
  prefix: string;
  role: Role;
  created_by: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  key?: string;
}

export interface AuditEntry {
  id: number;
  ts: string;
  actor: string;
  action: string;
  target: string | null;
  detail: Record<string, unknown> | null;
  ip: string | null;
}

export interface SystemInfo {
  version: string;
  hostname: string;
  platform: string;
  python: string;
  jetson: boolean;
  simulation: boolean;
  simulation_locked: boolean;
  robot_enabled: boolean;
  started_at: string;
  uptime_s: number;
  time: string;
  addresses: string[];
  storage: {
    data_dir: string;
    db_bytes: number;
    captures_bytes: number;
    captures_files: number;
    disk_free_bytes: number;
    disk_total_bytes: number;
  };
  host: {
    load1: number | null;
    cpu_temp_c: number | null;
    mem_total_bytes: number | null;
    mem_free_bytes: number | null;
  };
}

export interface LogLine {
  id: number;
  ts: string;
  level: string;
  logger: string;
  text: string;
}

/** Dışa / içe aktarılan veri biçimi (sunucu: services/veri_bicimleri.py). */
export type MappingSource = "lidar" | "birlikte";
/** Harita görüntüsünün boyu (hücre), sol alt köşesi (m) ve hücre boyu (m). */
export interface MapFrame {
  w: number;
  h: number;
  x: number;
  y: number;
  res: number;
}
export interface MappingStatus {
  state: "bos" | "calisiyor" | "bitiriliyor" | "izliyor";
  error: string | null;
  last_saved: string | null;
  source?: MappingSource;
  name?: string;
  elapsed_s?: number;
  pose?: number[];
  score?: number;
  degenerate?: boolean;
  lost?: boolean;
  distance_m?: number;
  keyframes?: number;
  odom?: string;
  /** Başa dönüş hatası: metre, derece. */
  return_error?: [number, number] | null;
  home_m?: number;
  trail_from?: number;
  trail?: [number, number][];
  scan?: number[];
  version?: number;
  frame?: MapFrame;
  warnings?: { kod: string; ton: "warn" | "bad"; metin: string }[];
  progress?: number;
  // kayıtlı haritada konum izleme
  map?: { id: string; name: string; frame: MapFrame; depo?: MapDepo | null; revision?: number };
  located?: boolean;
  message?: string;
  no_scan?: boolean;
  /** Robotun dolaşırken öğrendiği harita değişiklikleri (açık haritada). */
  changes?: MapChanges | null;
  nav?: NavStatus;
}
/** Harita değişiklik katmanının durumu: yazılıyor mu, neden yazılmıyor, kaç hücre. */
export interface MapChanges {
  writing: boolean;
  /** Haritanın dışı / bilinmeyen yerler çiziliyor (Haritaya işle haritayı büyütür). */
  extending?: boolean;
  message: string;
  version: number;
  /** LiDAR'ın gördüğü yeni sabit engel (5 cm hücre sayısı). */
  added: number;
  /** Yalnız RealSense'in gördüğü alçak engel; haritaya işlenmez. */
  low: number;
  /** Haritada dolu, artık kalkmış. */
  removed: number;
  /** Haritada bilinmeyen, artık boş görülmüş. */
  opened: number;
  /** Haritaya eklenecek yeni alan (harita dışı ya da bilinmeyen, 5 cm hücre sayısı). */
  extended?: number;
}
/** Değişikliklerin hücre ortaları [x, y, x, y…] (harita ekseni). */
export interface MapChangeCells {
  version: number;
  res: number;
  added: number[];
  low: number[];
  removed: number[];
  opened: number[];
  /** Yeni alanın duvarları. */
  extended?: number[];
}
/** Yol önizlemesi. `near`: hedefe yol yok, robot bu bakış noktasına gidip hedefe bakacak. */
export interface NavPlan {
  length_m: number;
  path: [number, number][];
  near?: [number, number] | null;
  why?: string;
}
/** Haritada hedefe gidiş. */
export interface NavStatus {
  state: "bos" | "gidiyor" | "bekliyor" | "vardi" | "durdu";
  message: string;
  goal?: [number, number];
  remaining_m?: number;
  path?: [number, number][];
  /** Robotun yola kattığı, haritada olmayan engeller (10 cm hücre ortaları). */
  obstacles?: [number, number][];
  /** Hedefe yol yoktu: robotun gittiği / baktığı bakış noktası. */
  near?: { point: [number, number]; phase: "yol" | "don" | "incele"; why: string };
  /** Durunca neden kodu (HEDEF_DUVARDA, HEDEF_DOLU, YOL_KAPALI…). */
  code?: string;
}
/** Depo düzeninin haritadaki yeri: harita = R(yaw) · depo + (x, y). */
export interface MapDepo {
  warehouse_id: number;
  x: number;
  y: number;
  yaw: number;
}
export interface SavedMap {
  id: string;
  name: string;
  /** Değişiklikler kaç kez haritaya işlendi (eskileri harita_v{N}.pgm). */
  revision?: number;
  depo?: MapDepo;
  created_at: string;
  source: MappingSource;
  odom: string;
  duration_s: number;
  distance_m: number;
  keyframes: number;
  loops: number;
  return_error: [number, number] | null;
  frame: MapFrame;
  trail?: [number, number][];
}

export interface DataFormat {
  ad: string;
  baslik: string;
  amac: string;
  yon: string;
  adres: string;
  notlar: string[];
  sutunlar: { ad: string; aciklama: string; zorunlu: boolean; ornek: string }[];
}
