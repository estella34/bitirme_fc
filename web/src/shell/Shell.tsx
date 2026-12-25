import { useEffect, useRef, useState, type ReactNode } from "react";
import { api } from "../api";
import { cekimDegistir, robotKaydinaBak } from "../cekim";
import { MISSION_KIND, MODE, READ_STAGE, ROBOT_STATE, ROLE, fmtAgo, fmtNum } from "../format";
import { attempt, useStore, type Page } from "../store";
import type { Role, SessionInfo } from "../types";
import { Button, Field, Icon, Logo, Modal, Tabs, TextInput, type IconName } from "../ui";

interface NavItem {
  page: Page;
  label: string;
  icon: IconName;
  role?: Role;
}

const NAV: { group: string; items: NavItem[] }[] = [
  {
    group: "İzleme",
    items: [
      { page: "genel", label: "Genel bakış", icon: "overview" },
      { page: "ikiz", label: "Dijital ikiz", icon: "twin" },
    ],
  },
  {
    group: "Operasyon",
    items: [
      { page: "surus", label: "Sürüş ve görev", icon: "drive" },
      { page: "haritalama", label: "Haritalama", icon: "layout" },
      { page: "taramalar", label: "Taramalar", icon: "scans" },
      { page: "inceleme", label: "İnceleme", icon: "review" },
      { page: "envanter", label: "Envanter", icon: "stock" },
    ],
  },
  {
    group: "Donanım",
    items: [
      { page: "kameralar", label: "Kameralar", icon: "camera" },
      { page: "cihazlar", label: "Cihazlar", icon: "devices" },
      { page: "robot", label: "Robot", icon: "drive" },
    ],
  },
  {
    group: "Sistem",
    items: [
      { page: "okuma", label: "Okuma testi", icon: "decode" },
      { page: "cekim", label: "Video çekimi", icon: "video", role: "operator" },
      { page: "ayarlar", label: "Ayarlar", icon: "settings", role: "operator" },
    ],
  },
];

export function Shell({ children }: { children: ReactNode }) {
  const error = useStore((s) => s.error);
  useEffect(() => {
    if (useStore.getState().can("operator")) void robotKaydinaBak();
  }, []);
  // Shift + R: video kaydını her sayfada (kabinde de) başlatır / bitirir.
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.code !== "KeyR" || !e.shiftKey || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
      if (el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName))) return;
      if (!useStore.getState().can("operator")) return;
      e.preventDefault();
      cekimDegistir();
    };
    window.addEventListener("keydown", down);
    return () => window.removeEventListener("keydown", down);
  }, []);
  return (
    <div className="shell">
      <Rail />
      <div className="shell-main">
        <TopBar />
        {error && (
          <p className="banner" role="alert">
            {error}. Sunucu açılınca sayfa kendiliğinden bağlanır.
          </p>
        )}
        {children}
      </div>
    </div>
  );
}

/** Sol menü: raf dikmesi gibi (mavi, delikli profil); etkin sayfa turuncu kirişle işaretlenir. */
function Rail() {
  const page = useStore((s) => s.route.page);
  const go = useStore((s) => s.go);
  const can = useStore((s) => s.can);
  const pending = useStore((s) => s.summary?.pending_review ?? 0);
  const siteName = useStore((s) => s.authStatus?.site_name ?? "DepoGöz");
  return (
    <nav className="rail" aria-label="Bölümler">
      <button type="button" className="rail-brand" onClick={() => go("genel")} title="Genel bakış">
        <Logo size={30} />
        <strong>{siteName}</strong>
      </button>
      <div className="rail-scroll">
        {NAV.map((g) => {
          const items = g.items.filter((it) => !it.role || can(it.role));
          if (!items.length) return null;
          return (
            <div key={g.group} className="rail-group">
              <span className="rail-label">{g.group}</span>
              {items.map((it) => (
                <button
                  key={it.page}
                  type="button"
                  className="rail-item"
                  aria-current={page === it.page ? "page" : undefined}
                  onClick={() => go(it.page)}
                >
                  <Icon name={it.icon} />
                  <span>{it.label}</span>
                  {it.page === "inceleme" && pending > 0 && <b className="count">{pending}</b>}
                </button>
              ))}
            </div>
          );
        })}
      </div>
    </nav>
  );
}


function TopBar() {
  const warehouses = useStore((s) => s.warehouses);
  const warehouseId = useStore((s) => s.warehouseId);
  const loadWarehouse = useStore((s) => s.loadWarehouse);
  const conn = useStore((s) => s.conn);
  const robot = useStore((s) => s.robot);
  const mission = robot?.online ? robot.mission : null;

  // Bağlantı durumu ayrı bir "Canlı" yazısı olarak değil, robot durumunun içinde gösterilir
  // (önce "Canlı" ve "Hazır" yan yana yazıyordu).
  const robotText = conn !== "open"
    ? conn === "connecting"
      ? "Bağlanıyor…"
      : "Bağlantı koptu"
    : !robot?.online
    ? "Robot çevrimdışı"
    : mission && robot.mode !== "manual" && robot.mode !== "estop"
      ? `${MISSION_KIND[mission.kind].label} · ${
          mission.status === "paused"
            ? "duraklatıldı"
            : mission.reading
              ? `${(READ_STAGE[mission.reading.stage] ?? mission.reading.stage).toLocaleLowerCase("tr-TR")} (${Math.round(mission.reading.elapsed_s)} sn)`
              : (ROBOT_STATE[robot.state] ?? robot.state).toLocaleLowerCase("tr-TR")
        }`
      : robot.mode
        ? MODE[robot.mode]
        : (ROBOT_STATE[robot.state] ?? robot.state);
  const tone = conn !== "open"
    ? "warn"
    : !robot?.online
    ? "off"
    : robot.mode === "estop"
      ? "bad"
      : robot.mode === "offline"
        ? "off"
        : robot.safety?.level === "stop"
          ? "warn"
          : "ok";

  return (
    <header className="topbar">
      <div className="topbar-wh">
        {warehouses.length > 1 ? (
          <>
            <label className="sr-only" htmlFor="wh-select">
              Depo
            </label>
            <select
              id="wh-select"
              className="input select"
              value={warehouseId ?? ""}
              onChange={(e) => attempt(() => loadWarehouse(Number(e.target.value)))}
            >
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </>
        ) : (
          <span className="wh-name">{warehouses[0]?.name ?? "Depo yok"}</span>
        )}
      </div>

      <div className="status-cluster">
        {/* Yalnız durum: sürüş ve görev sol menüde (üstteki kısayollar kaldırıldı, 23 Kasım). */}
        <div className={`robot-pill tone-${tone}`} role="status">
          <i />
          <span>{robotText}</span>
          {robot?.online && Math.abs(robot.v ?? 0) > 0.01 && <b>{fmtNum(Math.abs(robot.v ?? 0), 2)} m/s</b>}
          {robot?.online && robot.safety && (robot.safety.level === "stop" || robot.safety.level === "slow") && (
            <em>engel {robot.safety.front_m != null ? `${fmtNum(robot.safety.front_m, 2)} m` : "yakın"}</em>
          )}
          {robot?.online && robot.battery_v != null && (
            <em className={robot.battery_low ? "bad" : undefined}>{fmtNum(robot.battery_v, 1)} V</em>
          )}
        </div>

        <EstopButton />
        <UserMenu />
      </div>

      {mission && (
        <div
          className="progress"
          role="progressbar"
          aria-label="Görev ilerlemesi"
          aria-valuenow={Math.round(mission.progress * 100)}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <i style={{ width: `${Math.max(2, mission.progress * 100)}%` }} />
        </div>
      )}
    </header>
  );
}

/**
 * Acil duruş: her sayfada üst çubukta aynı yerde, mantar düğme (sarı-siyah şeritli taban üstünde
 * kırmızı). Oturum açmış herkes basabilir; acil duruştayken yanında "Kaldır" çıkar (operatör).
 * Sürüş sayfasında Boşluk tuşu ve koldaki R2 de acil dur yapar.
 */
export function EstopButton() {
  const robot = useStore((s) => s.robot);
  const can = useStore((s) => s.can);
  const [busy, setBusy] = useState(false);
  const active = !!robot?.estop;
  const available = !!robot?.online && robot.mode !== undefined;

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    await attempt(fn);
    setBusy(false);
  };

  return (
    <div className="mantar is-ust">
      {active && (
        <div className="mantar-durum" role="alert">
          <b>ACİL DURUŞ</b>
          {robot?.estop_reason && <small>{robot.estop_reason}</small>}
        </div>
      )}
      {active && can("operator") && (
        <button type="button" className="mantar-kaldir" disabled={busy} onClick={() => run(() => api.estopReset())}>
          Kaldır
        </button>
      )}
      <button
        type="button"
        className={`mantar-dugme${active ? " is-basili" : ""}`}
        onClick={() => run(() => api.estop())}
        disabled={busy || (!available && !active)}
        aria-label="Acil dur"
        title={available ? "Robotu hemen durdurur ve kilitler" : "Robot çalışma zamanı kapalı"}
      >
        <span>STOP</span>
      </button>
    </div>
  );
}

function UserMenu() {
  const user = useStore((s) => s.user);
  const signOut = useStore((s) => s.signOut);
  const theme = useStore((s) => s.theme);
  const toggleTheme = useStore((s) => s.toggleTheme);
  const [open, setOpen] = useState(false);
  const [profile, setProfile] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  if (!user) return null;
  const display = user.full_name || user.username;
  const initials = display
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toLocaleUpperCase("tr");

  return (
    <div className="user-menu" ref={ref}>
      <button type="button" className="user-btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className="avatar" aria-hidden="true">
          {initials}
        </span>
        <span className="user-name">
          {display}
          <small>{ROLE[user.role].label}</small>
        </span>
      </button>
      {open && (
        <div className="menu" role="menu">
          <button type="button" role="menuitem" onClick={() => (setProfile(true), setOpen(false))}>
            <Icon name="user" /> Profil ve parola
          </button>
          <button type="button" role="menuitem" onClick={toggleTheme}>
            <Icon name={theme === "dark" ? "sun" : "moon"} /> {theme === "dark" ? "Aydınlık tema" : "Karanlık tema"}
          </button>
          <button type="button" role="menuitem" onClick={signOut}>
            <Icon name="logout" /> Oturumu kapat
          </button>
        </div>
      )}
      {profile && <ProfileModal onClose={() => setProfile(false)} />}
    </div>
  );
}

function ProfileModal({ onClose }: { onClose: () => void }) {
  const user = useStore((s) => s.user)!;
  const toast = useStore((s) => s.toast);
  const [tab, setTab] = useState<"profil" | "parola" | "oturumlar">("profil");
  const [name, setName] = useState(user.full_name);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sessions, setSessions] = useState<SessionInfo[] | null>(null);

  useEffect(() => {
    if (tab === "oturumlar") api.sessions().then(setSessions).catch(() => setSessions([]));
  }, [tab]);

  const saveName = async () => {
    setBusy(true);
    const updated = await attempt(() => api.updateProfile(name), "Profil güncellendi");
    if (updated) useStore.setState({ user: updated });
    setBusy(false);
  };

  const savePassword = async () => {
    if (next !== again) return setError("Yeni parolalar eşleşmiyor.");
    setBusy(true);
    setError(null);
    try {
      await api.changePassword(current, next);
      toast("ok", "Parola değiştirildi; diğer cihazlardaki oturumlar kapatıldı");
      setCurrent("");
      setNext("");
      setAgain("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={user.full_name || user.username} onClose={onClose}>
      <Tabs
        label="Hesap"
        value={tab}
        onChange={setTab}
        items={[
          { id: "profil", label: "Profil" },
          { id: "parola", label: "Parola" },
          { id: "oturumlar", label: "Oturumlar" },
        ]}
      />
      {tab === "profil" && (
        <div className="form">
          <dl className="kv">
            <div>
              <dt>Kullanıcı adı</dt>
              <dd>
                <code>{user.username}</code>
              </dd>
            </div>
            <div>
              <dt>Rol</dt>
              <dd>
                {ROLE[user.role].label} <span className="muted">· {ROLE[user.role].hint}</span>
              </dd>
            </div>
          </dl>
          <Field label="Ad soyad" wide>
            {(id) => <TextInput id={id} value={name} maxLength={128} onChange={(e) => setName(e.target.value)} />}
          </Field>
          <div className="form-actions">
            <Button variant="primary" busy={busy} disabled={name === user.full_name} onClick={saveName}>
              Kaydet
            </Button>
          </div>
        </div>
      )}
      {tab === "parola" && (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault();
            savePassword();
          }}
        >
          <Field label="Mevcut parola" wide>
            {(id) => (
              <TextInput id={id} type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
            )}
          </Field>
          <Field label="Yeni parola" wide>
            {(id) => (
              <TextInput id={id} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} required />
            )}
          </Field>
          <Field label="Yeni parola (yeniden)" wide error={error}>
            {(id) => (
              <TextInput id={id} type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} required />
            )}
          </Field>
          <div className="form-actions">
            <Button variant="primary" type="submit" busy={busy}>
              Parolayı değiştir
            </Button>
          </div>
        </form>
      )}
      {tab === "oturumlar" && (
        <ul className="rows">
          {sessions?.map((s) => (
            <li key={s.id}>
              <div>
                <b>{s.current ? "Bu cihaz" : (s.ip ?? "Bilinmeyen adres")}</b>
                <small className="muted">
                  {(s.user_agent ?? "").slice(0, 70)} · son işlem {fmtAgo(s.last_seen_at)}
                </small>
              </div>
              {!s.current && (
                <Button
                  size="sm"
                  onClick={async () => {
                    await attempt(() => api.revokeSession(s.id), "Oturum kapatıldı");
                    setSessions(await api.sessions());
                  }}
                >
                  Kapat
                </Button>
              )}
            </li>
          ))}
          {sessions?.length === 0 && <li className="muted">Açık oturum yok.</li>}
        </ul>
      )}
    </Modal>
  );
}
