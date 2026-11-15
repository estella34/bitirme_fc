import { create } from "zustand";
import { ApiError, api, setUnauthorizedHandler } from "./api";
import { appendCells, clearLive, clearMap, robotLive, setLidarPalette, setScan, trailBuf } from "./buffers";
import { SCENE, applyTheme, currentTheme, savedTheme, type ThemeName } from "./theme";
import type {
  AuthStatus,
  Capture,
  FeedEvent,
  LocationState,
  Mission,
  RobotState,
  Role,
  Scan,
  Summary,
  Twin,
  User,
  Warehouse,
} from "./types";

export type Page =
  | "genel"
  | "ikiz"
  | "surus"
  | "taramalar"
  | "inceleme"
  | "envanter"
  | "kameralar"
  | "cihazlar"
  | "ayarlar"
  | "okuma";
export const PAGES: Page[] = [
  "genel",
  "ikiz",
  "surus",
  "taramalar",
  "inceleme",
  "envanter",
  "kameralar",
  "cihazlar",
  "ayarlar",
  "okuma",
];
export interface Route {
  page: Page;
  arg: string | null;
}
export type CameraMode = "perspektif" | "ust" | "takip" | "odak";
export type AuthPhase = "loading" | "setup" | "login" | "password" | "ready";

export interface Toast {
  id: number;
  kind: "ok" | "error" | "info";
  text: string;
}

const ROLE_RANK: Record<Role, number> = { viewer: 0, operator: 1, admin: 2 };

interface State {
  auth: AuthPhase;
  authStatus: AuthStatus | null;
  user: User | null;
  route: Route;

  warehouses: Warehouse[];
  warehouseId: number | null;
  twin: Twin | null;
  locations: Record<number, LocationState>;
  summary: Summary | null;
  events: FeedEvent[];
  selectedId: number | null;
  hoverId: number | null;
  conn: "connecting" | "open" | "closed";
  robot: RobotState | null;
  lastCapture: Capture | null;
  /** Son biten / süren görev (WebSocket'ten); listeler bunun değişimiyle tazelenir. */
  lastMission: Mission | null;
  layers: { map: boolean; beam: boolean; trail: boolean };
  camera: { mode: CameraMode; nonce: number };
  /** Bir gözün ayrıntısı yeniden çekilmeli (canlı güncelleme geldi). */
  locationVersion: Record<number, number>;
  error: string | null;
  theme: ThemeName;
  toasts: Toast[];

  boot: () => Promise<void>;
  signedIn: (user: User) => Promise<void>;
  signOut: () => Promise<void>;
  can: (role: Role) => boolean;
  go: (page: Page, arg?: string | null) => void;
  toggleTheme: () => void;
  select: (id: number | null) => void;
  /** Gözü seçer ve kamerayı ona çevirir (panelden, listeden yapılan seçimler için). */
  focus: (id: number) => void;
  hover: (id: number | null) => void;
  toggleLayer: (k: keyof State["layers"]) => void;
  setCamera: (mode: CameraMode) => void;
  loadWarehouses: () => Promise<void>;
  loadWarehouse: (id: number) => Promise<void>;
  refreshSummary: () => void;
  applyLocation: (loc: LocationState) => void;
  toast: (kind: Toast["kind"], text: string) => void;
  dismissToast: (id: number) => void;
}

let eventSeq = 0;
let toastSeq = 0;
let socket: WebSocket | null = null;
let socketFor: number | null = null;
let reconnectTimer: number | undefined;
let pingTimer: number | undefined;
let summaryTimer: number | undefined;
let lastRobotUi = 0;

export const useStore = create<State>((set, get) => ({
  auth: "loading",
  authStatus: null,
  user: null,
  route: routeFromHash(),

  warehouses: [],
  warehouseId: null,
  twin: null,
  locations: {},
  summary: null,
  events: [],
  selectedId: null,
  hoverId: null,
  conn: "connecting",
  robot: null,
  lastCapture: null,
  lastMission: null,
  layers: { map: true, beam: true, trail: true },
  camera: { mode: "perspektif", nonce: 0 },
  locationVersion: {},
  error: null,
  theme: currentTheme(),
  toasts: [],

  boot: async () => {
    try {
      const authStatus = await api.authStatus();
      set({ authStatus, error: null });
      if (authStatus.setup_required) {
        set({ auth: "setup" });
        return;
      }
      try {
        await get().signedIn(await api.me());
      } catch (e) {
        // 401: oturum yok. 403: parola değişikliği bekleniyor (me yine de döner; buraya düşmez).
        if (e instanceof ApiError && e.status === 0) throw e;
        set({ auth: "login", user: null });
      }
    } catch (e) {
      set({ error: `Sunucuya ulaşılamadı: ${(e as Error).message}` });
      window.setTimeout(() => get().boot(), 3000);
    }
  },

  signedIn: async (user) => {
    if (user.must_change_password) {
      set({ user, auth: "password" });
      return;
    }
    set({ user, auth: "ready" });
    await get().loadWarehouses();
  },

  signOut: async () => {
    try {
      await api.logout();
    } catch {
      /* oturum zaten düşmüş olabilir */
    }
    disconnect();
    set({ user: null, auth: "login", twin: null, warehouseId: null, robot: null, events: [] });
  },

  can: (role) => {
    const user = get().user;
    return !!user && ROLE_RANK[user.role] >= ROLE_RANK[role];
  },

  go: (page, arg = null) => {
    const hash = `#/${page}${arg ? `/${arg}` : ""}`;
    if (location.hash !== hash) location.hash = hash;
    set({ route: { page, arg } });
  },

  toggleTheme: () => {
    const theme: ThemeName = get().theme === "dark" ? "light" : "dark";
    applyTheme(theme, true);
    setLidarPalette(SCENE[theme].lidar);
    set({ theme });
  },
  select: (selectedId) => set({ selectedId }),
  focus: (id) => set((s) => ({ selectedId: id, camera: { mode: "odak", nonce: s.camera.nonce + 1 } })),
  hover: (hoverId) => set({ hoverId }),
  toggleLayer: (k) => set((s) => ({ layers: { ...s.layers, [k]: !s.layers[k] } })),
  setCamera: (mode) => set((s) => ({ camera: { mode, nonce: s.camera.nonce + 1 } })),

  loadWarehouses: async () => {
    try {
      const warehouses = await api.warehouses();
      set({ warehouses, error: null });
      const current = get().warehouseId;
      const keep = warehouses.find((w) => w.id === current);
      // Açılışta robotun bulunduğu depo, yoksa ilk depo.
      let target = keep?.id ?? warehouses[0]?.id;
      if (!keep) {
        try {
          const robot = await api.robotState();
          if (robot.warehouse_id && warehouses.some((w) => w.id === robot.warehouse_id)) target = robot.warehouse_id;
        } catch {
          /* robot çalışma zamanı kapalı */
        }
      }
      if (target != null) await get().loadWarehouse(target);
    } catch (e) {
      if (get().auth !== "ready") return;
      set({ error: `Depo verisi alınamadı: ${(e as Error).message}` });
      window.setTimeout(() => get().auth === "ready" && get().loadWarehouses(), 3000);
    }
  },

  loadWarehouse: async (id) => {
    const [twin, map, summary] = await Promise.all([api.twin(id), api.map(id), api.summary(id)]);
    clearLive();
    appendCells(map.cells, map.resolution);
    trailBuf.points = twin.trail;
    trailBuf.version++;
    Object.assign(robotLive, twin.robot, { seen: twin.trail.length > 0 || twin.robot.online });
    set({
      warehouseId: id,
      twin,
      locations: indexLocations(twin),
      summary,
      robot: twin.robot,
      selectedId: null,
      error: null,
    });
    connect(id);
  },

  refreshSummary: () => {
    window.clearTimeout(summaryTimer);
    summaryTimer = window.setTimeout(async () => {
      const id = get().warehouseId;
      if (id != null) set({ summary: await api.summary(id) });
    }, 400);
  },

  applyLocation: (loc) =>
    set((s) => ({
      locations: { ...s.locations, [loc.id]: loc },
      locationVersion: { ...s.locationVersion, [loc.id]: (s.locationVersion[loc.id] ?? 0) + 1 },
    })),

  toast: (kind, text) => {
    const id = ++toastSeq;
    set((s) => ({ toasts: [...s.toasts, { id, kind, text }].slice(-4) }));
    window.setTimeout(() => get().dismissToast(id), kind === "error" ? 7000 : 3500);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));

setUnauthorizedHandler(() => {
  const st = useStore.getState();
  if (st.auth === "ready" || st.auth === "password") {
    disconnect();
    useStore.setState({ user: null, auth: "login" });
  }
});

function indexLocations(twin: Twin): Record<number, LocationState> {
  const out: Record<number, LocationState> = {};
  for (const r of twin.racks) for (const l of r.locations) out[l.id] = l;
  return out;
}

function routeFromHash(): Route {
  const [page, ...rest] = location.hash.replace(/^#\/?/, "").split("/");
  // Eski adresler: #/depo → dijital ikiz.
  const alias: Record<string, Page> = { depo: "ikiz", "": "genel" };
  const resolved = (PAGES as string[]).includes(page) ? (page as Page) : (alias[page] ?? "genel");
  return { page: resolved, arg: rest.length ? decodeURIComponent(rest.join("/")) : null };
}
window.addEventListener("hashchange", () => useStore.setState({ route: routeFromHash() }));

// LiDAR renkleri ilk temaya göre; kullanıcı tema seçmediyse sistem tercihini izle.
setLidarPalette(SCENE[currentTheme()].lidar);
window.matchMedia("(prefers-color-scheme: light)").addEventListener("change", (e) => {
  if (savedTheme()) return;
  const theme: ThemeName = e.matches ? "light" : "dark";
  applyTheme(theme, false);
  setLidarPalette(SCENE[theme].lidar);
  useStore.setState({ theme });
});

// --- canlı bağlantı -----------------------------------------------------------

type Message =
  | { type: "robot"; robot: RobotState; trail_point?: [number, number]; scan?: number[] }
  | { type: "map"; resolution: number; cells: number[] }
  | { type: "location"; location: LocationState }
  | { type: "capture"; capture: Capture }
  | { type: "scan"; scan: Scan }
  | { type: "mission"; mission: Mission }
  | { type: "event"; level: FeedEvent["level"]; text: string; ts: string; location_id?: number }
  | { type: "reset" }
  | { type: "map_reset" }
  | { type: "twin_changed" };

function disconnect() {
  window.clearTimeout(reconnectTimer);
  window.clearInterval(pingTimer);
  const ws = socket;
  socket = null;
  socketFor = null;
  ws?.close();
}

function connect(warehouseId: number) {
  if (socket && socketFor === warehouseId && socket.readyState <= WebSocket.OPEN) return;
  disconnect();
  socketFor = warehouseId;
  useStore.setState({ conn: "connecting" });

  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/api/ws?warehouse_id=${warehouseId}`);
  socket = ws;
  ws.onopen = () => {
    useStore.setState({ conn: "open" });
    pingTimer = window.setInterval(() => ws.readyState === WebSocket.OPEN && ws.send("p"), 20000);
  };
  ws.onclose = () => {
    if (socket !== ws) return;
    useStore.setState({ conn: "closed" });
    window.clearInterval(pingTimer);
    reconnectTimer = window.setTimeout(async () => {
      // Kopukluk sırasında kaçan güncellemeler için durumu baştan yükle. Oturum düştüyse
      // istek 401 döner ve uygulama giriş ekranına geçer.
      const st = useStore.getState();
      if (st.auth !== "ready" || st.warehouseId == null) return;
      const id = st.warehouseId;
      await st.loadWarehouse(id).catch(() => useStore.getState().auth === "ready" && connect(id));
    }, 2000);
  };
  ws.onmessage = (ev) => handle(JSON.parse(ev.data) as Message);
}

function handle(msg: Message) {
  const st = useStore.getState();
  switch (msg.type) {
    case "robot": {
      Object.assign(robotLive, msg.robot, { seen: true });
      if (msg.scan) setScan(msg.scan);
      if (msg.trail_point) {
        const pts = trailBuf.points;
        const last = pts[pts.length - 1];
        if (!last || Math.hypot(last[0] - msg.trail_point[0], last[1] - msg.trail_point[1]) > 0.1) {
          pts.push(msg.trail_point);
          trailBuf.version++;
        }
      }
      const now = performance.now();
      if (now - lastRobotUi > 200) {
        lastRobotUi = now;
        useStore.setState({ robot: msg.robot });
      }
      break;
    }
    case "map":
      appendCells(msg.cells, msg.resolution);
      break;
    case "map_reset":
      clearMap();
      break;
    case "location":
      st.applyLocation(msg.location);
      st.refreshSummary();
      break;
    case "capture":
      robotLive.flashAt = performance.now();
      useStore.setState({ lastCapture: msg.capture });
      break;
    case "scan":
      st.refreshSummary();
      break;
    case "mission":
      useStore.setState({ lastMission: msg.mission });
      break;
    case "event":
      useStore.setState((s) => ({
        events: [
          { id: ++eventSeq, ts: msg.ts, level: msg.level, text: msg.text, location_id: msg.location_id },
          ...s.events,
        ].slice(0, 120),
      }));
      break;
    case "reset":
      clearLive();
      if (st.warehouseId != null) {
        api
          .twin(st.warehouseId)
          .then((twin) => useStore.setState({ twin, locations: indexLocations(twin), lastCapture: null }));
      }
      st.refreshSummary();
      break;
    case "twin_changed":
      if (st.warehouseId != null) {
        api.twin(st.warehouseId).then((twin) => useStore.setState({ twin, locations: indexLocations(twin) }));
      }
      st.refreshSummary();
      break;
  }
}

/** İstek hatasını bildirim olarak gösterir; eylem düğmelerinin ortak sarmalayıcısı. */
export async function attempt<T>(fn: () => Promise<T>, okText?: string): Promise<T | undefined> {
  try {
    const out = await fn();
    if (okText) useStore.getState().toast("ok", okText);
    return out;
  } catch (e) {
    useStore.getState().toast("error", (e as Error).message);
    return undefined;
  }
}
