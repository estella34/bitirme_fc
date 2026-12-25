import type {
  ApiKeyInfo,
  AuditEntry,
  AuthStatus,
  CameraInfo,
  CameraRead,
  CekimBilgisi,
  Coverage,
  DataFormat,
  DecodeResult,
  DevicesInfo,
  DiscoveredCamera,
  KareKodu,
  LocationDetail,
  LocationState,
  LogLine,
  MapChangeCells,
  MapChanges,
  MappingSource,
  MappingStatus,
  MastState,
  Mission,
  MissionKind,
  MissionLive,
  NavPlan,
  NavStatus,
  RackBase,
  ReviewItem,
  RobotState,
  Role,
  SavedMap,
  Scan,
  ScanDetail,
  ScanReportData,
  SessionInfo,
  SettingsBundle,
  StockList,
  Summary,
  SystemInfo,
  Twin,
  User,
  Warehouse,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Oturum düştüğünde (401) çağrılır; uygulama giriş ekranına döner. */
let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void): void {
  onUnauthorized = fn;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { credentials: "same-origin", ...init });
  } catch {
    throw new ApiError(0, "Sunucuya ulaşılamıyor");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail =
        typeof body.detail === "string"
          ? body.detail
          : Array.isArray(body.detail) // doğrulama hatası: alan iletilerini okunur birleştir
            ? body.detail.map((d: { msg?: string }) => String(d.msg ?? "").replace(/^Value error, /, "")).join(" ")
            : JSON.stringify(body.detail);
    } catch {
      /* gövde JSON değil */
    }
    if (res.status === 401 && !path.startsWith("/api/auth/login")) onUnauthorized();
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T; // gövdesiz yanıt (ör. harita silme)
  return res.json() as Promise<T>;
}

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: body === undefined ? undefined : { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});
const post = (body?: unknown) => send("POST", body);

const q = (params: Record<string, string | number | boolean | undefined | null>) => {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  const s = sp.toString();
  return s ? `?${s}` : "";
};

export const api = {
  // --- haritalama ---
  mappingStatus: (trailFrom: number) => request<MappingStatus>(`/api/mapping/status?trail_from=${trailFrom}`),
  mappingLiveUrl: (v: number) => `/api/mapping/live.png?v=${v}`,
  mappingStart: (source: MappingSource, name = "") => request<MappingStatus>("/api/mapping/start", post({ source, name })),
  mappingFinish: (name = "") => request<MappingStatus>("/api/mapping/finish", post({ name })),
  mappingTrack: (mapId: string | null, pose?: [number, number, number]) => request<MappingStatus>("/api/mapping/track", post({ map_id: mapId, pose: pose ?? null })),
  mappingUntrack: () => request<MappingStatus>("/api/mapping/untrack", post()),
  mappingPlan: (x: number, y: number) => request<NavPlan>("/api/mapping/plan", post({ x, y })),
  mappingGoto: (x: number, y: number, yaw?: number) => request<NavStatus>("/api/mapping/goto", post({ x, y, yaw: yaw ?? null })),
  mappingStop: () => request<NavStatus>("/api/mapping/stop", post()),
  mappingCancel: () => request<MappingStatus>("/api/mapping/cancel", post()),
  maps: () => request<SavedMap[]>("/api/mapping/maps"),
  mapInfo: (id: string) => request<SavedMap>(`/api/mapping/maps/${id}`),
  mapPngUrl: (id: string, rev = 0) => `/api/mapping/maps/${id}/harita.png${rev ? `?v=${rev}` : ""}`,
  mapZipUrl: (id: string) => `/api/mapping/maps/${id}/harita.zip`,
  mapDelete: (id: string) => request<void>(`/api/mapping/maps/${id}`, send("DELETE")),
  mapSetDepo: (id: string, t: { x: number; y: number; yaw: number; warehouse_id?: number }) =>
    request<SavedMap>(`/api/mapping/maps/${id}/depo`, send("PUT", t)),
  mapClearDepo: (id: string) => request<SavedMap>(`/api/mapping/maps/${id}/depo`, send("DELETE")),
  mapChanges: (id: string) => request<MapChanges & { cells: MapChangeCells }>(`/api/mapping/maps/${id}/changes`),
  mapChangesApply: (id: string) => request<SavedMap>(`/api/mapping/maps/${id}/changes/apply`, post()),
  mapChangesDiscard: (id: string) => request<MapChanges>(`/api/mapping/maps/${id}/changes`, send("DELETE")),
  // --- kimlik ---
  authStatus: () => request<AuthStatus>("/api/auth/status"),
  me: () => request<User>("/api/auth/me"),
  login: (username: string, password: string) => request<User>("/api/auth/login", post({ username, password })),
  setup: (body: { username: string; full_name: string; password: string }) =>
    request<User>("/api/auth/setup", post(body)),
  logout: () => request<{ ok: boolean }>("/api/auth/logout", post()),
  changePassword: (current_password: string, new_password: string) =>
    request<User>("/api/auth/password", post({ current_password, new_password })),
  updateProfile: (full_name: string) => request<User>("/api/auth/me", send("PATCH", { full_name })),
  sessions: () => request<SessionInfo[]>("/api/auth/sessions"),
  revokeSession: (id: number) => request<{ ok: boolean }>(`/api/auth/sessions/${id}`, send("DELETE")),

  // --- depo ve ikiz ---
  warehouses: () => request<Warehouse[]>("/api/warehouses"),
  createWarehouse: (body: { code: string; name: string; width_m: number; length_m: number }) =>
    request<Warehouse>("/api/warehouses", post(body)),
  updateWarehouse: (id: number, body: Partial<Pick<Warehouse, "name" | "width_m" | "length_m">>) =>
    request<Warehouse>(`/api/warehouses/${id}`, send("PATCH", body)),
  deleteWarehouse: (id: number) => request<{ ok: boolean }>(`/api/warehouses/${id}`, send("DELETE")),
  createRack: (body: Omit<RackBase, "id" | "aisle"> & { warehouse_id: number; aisle?: string | null }) =>
    request<RackBase>("/api/racks", post(body)),
  updateRack: (
    id: number,
    body: Partial<Pick<RackBase, "x" | "y" | "yaw_deg" | "aisle" | "level_height_m" | "base_height_m">> & { label_min_m?: number; label_max_m?: number },
  ) => request<RackBase>(`/api/racks/${id}`, send("PATCH", body)),
  coverage: (id: number) => request<Coverage>(`/api/warehouses/${id}/coverage`),
  deleteRack: (id: number) => request<{ ok: boolean }>(`/api/racks/${id}`, send("DELETE")),
  twin: (id: number) => request<Twin>(`/api/warehouses/${id}/twin`),
  map: (id: number) => request<{ resolution: number; cells: number[] }>(`/api/warehouses/${id}/map`),
  resetMap: (id: number) => request<{ ok: boolean }>(`/api/warehouses/${id}/map/reset`, post()),
  summary: (id: number) => request<Summary>(`/api/warehouses/${id}/summary`),
  location: (id: number) => request<LocationDetail>(`/api/locations/${id}`),
  review: (warehouseId: number) => request<ReviewItem[]>(`/api/review?warehouse_id=${warehouseId}`),
  reviewAction: (observationId: number, action: "approve" | "correct", note?: string) =>
    request<LocationState>(`/api/observations/${observationId}/review`, post({ action, note })),

  // --- taramalar ve görevler ---
  scans: (warehouseId: number, limit = 100) => request<Scan[]>(`/api/scans${q({ warehouse_id: warehouseId, limit })}`),
  scan: (id: string) => request<ScanDetail>(`/api/scans/${encodeURIComponent(id)}`),
  scanReport: (id: string) => request<ScanReportData>(`/api/scans/${encodeURIComponent(id)}/report`),
  deleteScan: (id: string) => request<{ ok: boolean }>(`/api/scans/${encodeURIComponent(id)}`, send("DELETE")),
  exportUrl: (scanId: string) => `/api/scans/${encodeURIComponent(scanId)}/export.csv`,
  missions: (warehouseId: number) => request<Mission[]>(`/api/missions${q({ warehouse_id: warehouseId })}`),
  missionsCsvUrl: (warehouseId: number) => `/api/missions/metrics.csv${q({ warehouse_id: warehouseId })}`,
  setMissionNote: (id: string, note: string) => request<Mission>(`/api/missions/${encodeURIComponent(id)}/note`, post({ note })),
  startMission: (kind: MissionKind, params: Record<string, unknown> = {}) =>
    request<Mission>("/api/missions", post({ kind, params })),
  missionAction: (action: "stop" | "pause" | "resume" | "capture") =>
    request<{ current: MissionLive | null; last: Mission | null }>(`/api/missions/current/${action}`, post()),

  // --- robot ---
  robotState: () => request<RobotState & { enabled: boolean }>("/api/robot/state"),
  estop: (reason?: string) => request<RobotState>("/api/robot/estop", post(reason ? { reason } : {})),
  estopReset: () => request<RobotState>("/api/robot/estop/reset", post()),
  setPose: (x: number, y: number, yaw: number) => request<RobotState>("/api/robot/pose", post({ x, y, yaw })),
  simSpeed: (speed: number) => request<{ sim_speed: number }>("/api/robot/sim", post({ speed })),
  restartRobot: () => request<{ ok: boolean }>("/api/robot/restart", post()),
  devices: () => request<DevicesInfo>("/api/devices"),
  /** Direk motoru. Durum sorgusu aynı zamanda "ekran açık" işaretidir: kesilirse motor durur. */
  mast: () => request<MastState>("/api/robot/mast", { signal: AbortSignal.timeout(2000) }),
  mastMove: (direction: -1 | 0 | 1) =>
    request<MastState>("/api/robot/mast", { ...post({ direction }), keepalive: true, signal: AbortSignal.timeout(2000) }),

  // --- kameralar ---
  cameras: () =>
    request<{ cameras: CameraInfo[]; discovered: DiscoveredCamera[]; simulation: boolean }>("/api/cameras"),
  cameraFocus: (id: string, position: number) => request<CameraInfo>(`/api/cameras/${id}/focus`, post({ position })),
  cameraAutofocus: (id: string) =>
    request<{ result: { position?: number; ok?: boolean }; status: CameraInfo }>(`/api/cameras/${id}/autofocus`, post()),
  cameraRead: (body: { warehouse_id?: number; location_code?: string; cameras?: string[] }) =>
    request<CameraRead>("/api/cameras/read", post(body)),
  cameraStreamUrl: (id: string, fps = 8, key = 0) => `/api/cameras/${id}/stream?fps=${fps}&k=${key}`,
  cameraSnapshotUrl: (id: string, key: number | string = 0) => `/api/cameras/${id}/snapshot?k=${key}`,
  /** Canlı kare ve üstündeki kodlar (köşeler 0–1 arası). */
  cameraKare: async (id: string): Promise<{ blob: Blob; kodlar: KareKodu[] }> => {
    const res = await fetch(`/api/cameras/${id}/kare?k=${Date.now()}`, { credentials: "same-origin", signal: AbortSignal.timeout(6000) });
    if (!res.ok) throw new ApiError(res.status, "Kamera yanıt vermiyor");
    return { blob: await res.blob(), kodlar: JSON.parse(decodeURIComponent(res.headers.get("X-Kodlar") ?? "%5B%5D")) as KareKodu[] };
  },
  cameraSnapshot: async (id: string, full = false): Promise<Blob> => {
    // Pi takılırsa istek asılı kalmasın: canlı okuma kendini toparlayabilsin.
    const res = await fetch(`/api/cameras/${id}/snapshot?full=${full}&k=${Date.now()}`, {
      credentials: "same-origin",
      signal: AbortSignal.timeout(full ? 20000 : 6000),
    }).catch(() => {
      throw new ApiError(0, "Kamera yanıt vermiyor");
    });
    if (!res.ok) throw new ApiError(res.status, res.status === 503 ? "Kamera yanıt vermiyor" : res.statusText);
    return res.blob();
  },

  // --- video çekimi (robotun ham kaydı) ---
  cekim: () => request<CekimBilgisi>("/api/cekim"),
  cekimBasla: (ad: string) => request<unknown>("/api/cekim/basla", post({ ad })),
  cekimBitir: () => request<unknown>("/api/cekim/bitir", post()),

  // --- stok ve araçlar ---
  stock: (warehouseId: number, params: { q?: string; state?: string; limit?: number; offset?: number } = {}) =>
    request<StockList>(`/api/stock${q({ warehouse_id: warehouseId, ...params })}`),
  stockExportUrl: (warehouseId: number) => `/api/stock/export.csv?warehouse_id=${warehouseId}`,
  /** Veri biçimleri (CSV): amaç, sütunlar, örnek. Sunucu: services/veri_bicimleri.py */
  formats: () => request<{ formats: DataFormat[]; status_codes: Record<string, string> }>(`/api/formats`),
  formatExportUrl: (format: string, warehouseId: number, sep: ";" | "," | "tab" = ";") =>
    `/api/export/${format}.csv${q({ warehouse_id: warehouseId, ayrac: sep })}`,
  labelSheetUrl: (warehouseId: number, rack?: string) => `/api/label-sheet${q({ warehouse_id: warehouseId, rack })}`,
  importStock: (warehouseId: number, file: File, replace: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<{ added: number; unknown_locations: string[] }>(
      `/api/stock/import${q({ warehouse_id: warehouseId, replace })}`,
      { method: "POST", body: fd },
    );
  },
  /** robust=false: hızlı tek geçiş (canlı kamera); true: ayrıntılı (yedek yöntemler de denenir). */
  decode: (file: Blob, robust = true) => {
    const fd = new FormData();
    fd.append("image", file, file instanceof File ? file.name : "kare.jpg");
    return request<DecodeResult>(`/api/decode${q({ robust })}`, { method: "POST", body: fd });
  },

  // --- yönetim ---
  settings: () => request<SettingsBundle>("/api/settings"),
  saveSettings: (section: string, values: Record<string, unknown>) =>
    request<{ values: Record<string, unknown>; changed: string[] }>(`/api/settings/${section}`, send("PUT", values)),
  resetSettings: (section: string) =>
    request<{ values: Record<string, unknown>; changed: string[] }>(`/api/settings/${section}/reset`, post()),
  users: () => request<User[]>("/api/users"),
  createUser: (body: { username: string; full_name: string; role: Role; password: string }) =>
    request<User>("/api/users", post(body)),
  updateUser: (id: number, body: { full_name?: string; role?: Role; is_active?: boolean }) =>
    request<User>(`/api/users/${id}`, send("PATCH", body)),
  resetUserPassword: (id: number, password: string) =>
    request<User>(`/api/users/${id}/password`, post({ password })),
  deleteUser: (id: number) => request<{ ok: boolean }>(`/api/users/${id}`, send("DELETE")),
  apiKeys: () => request<ApiKeyInfo[]>("/api/api-keys"),
  createApiKey: (name: string, role: "viewer" | "operator") => request<ApiKeyInfo>("/api/api-keys", post({ name, role })),
  revokeApiKey: (id: number) => request<ApiKeyInfo>(`/api/api-keys/${id}`, send("DELETE")),
  audit: (params: { limit?: number; offset?: number; q?: string; action?: string } = {}) =>
    request<{ total: number; items: AuditEntry[] }>(`/api/audit${q(params)}`),
  system: () => request<SystemInfo>("/api/system"),
  logs: (level?: string) => request<LogLine[]>(`/api/system/logs${q({ level, limit: 400 })}`),
  backupUrl: "/api/system/backup",
};
