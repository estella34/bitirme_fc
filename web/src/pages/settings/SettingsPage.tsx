import { api } from "../../api";
import { useStore } from "../../store";
import { Icon, useLoad, type IconName } from "../../ui";
import { AuditSection, SystemSection } from "./AdminSections";
import { CamerasSection } from "./CamerasSection";
import { GamepadMap } from "./GamepadMap";
import { LayoutSection } from "./LayoutSection";
import { SectionForm } from "./SectionForm";
import { SECTIONS } from "./sections";
import { ApiKeysSection, UsersSection } from "./UsersSection";

interface Entry {
  id: string;
  label: string;
  icon: IconName;
  admin?: boolean;
}

const MENU: { group: string; items: Entry[] }[] = [
  {
    group: "Kurulum",
    items: [
      { id: "genel", label: "Genel", icon: "info" },
      { id: "depo", label: "Depo düzeni", icon: "layout" },
    ],
  },
  {
    group: "Robot",
    items: [
      { id: "robot", label: "Robot ve sürüş", icon: "drive" },
      { id: "koruma", label: "Engel koruması", icon: "shield" },
      { id: "lidar", label: "LiDAR", icon: "radar" },
      { id: "derinlik", label: "Derinlik kamerası", icon: "depth" },
      { id: "kameralar", label: "Kameralar", icon: "camera" },
      { id: "kol", label: "Oyun kolu", icon: "gamepad" },
      { id: "tarama", label: "Tarama", icon: "scans" },
    ],
  },
  {
    group: "Erişim",
    items: [
      { id: "kullanicilar", label: "Kullanıcılar", icon: "users", admin: true },
      { id: "anahtarlar", label: "API anahtarları", icon: "key", admin: true },
      { id: "oturum", label: "Oturum güvenliği", icon: "shield" },
      { id: "denetim", label: "Denetim kaydı", icon: "history", admin: true },
    ],
  },
  { group: "Sunucu", items: [{ id: "sistem", label: "Sistem", icon: "server" }] },
];

export function SettingsPage() {
  const arg = useStore((s) => s.route.arg);
  const go = useStore((s) => s.go);
  const can = useStore((s) => s.can);
  const admin = can("admin");
  const { data: bundle, error, reload } = useLoad(() => api.settings(), []);
  const current = arg ?? "genel";
  const def = SECTIONS.find((s) => s.id === current);

  const changed = () => {
    reload();
    // Sistem adı ve simülasyon kipi üst çubukta ve giriş ekranında da görünür.
    api.authStatus().then((authStatus) => useStore.setState({ authStatus }));
  };

  return (
    <div className="settings">
      <nav className="settings-nav" aria-label="Ayar bölümleri">
        {MENU.map((g) => {
          const items = g.items.filter((it) => !it.admin || admin);
          if (!items.length) return null;
          return (
            <div key={g.group}>
              <span className="rail-label">{g.group}</span>
              {items.map((it) => (
                <button key={it.id} type="button" aria-current={current === it.id ? "page" : undefined} onClick={() => go("ayarlar", it.id)}>
                  <Icon name={it.icon} size={16} />
                  {it.label}
                </button>
              ))}
            </div>
          );
        })}
      </nav>
      <main className="settings-body">
        {error && <p className="error">Ayarlar alınamadı: {error}</p>}
        {!bundle && !error && <p className="muted">Yükleniyor…</p>}
        {bundle && def && <SectionForm def={def} bundle={bundle} onChanged={changed} readOnly={!admin} />}
        {bundle && current === "kol" && <GamepadMap bundle={bundle} onChanged={changed} readOnly={!admin} />}
        {bundle && current === "kameralar" && <CamerasSection bundle={bundle} onChanged={changed} readOnly={!admin} />}
        {current === "depo" && <LayoutSection readOnly={!admin} />}
        {current === "kullanicilar" && admin && <UsersSection />}
        {current === "anahtarlar" && admin && <ApiKeysSection />}
        {current === "denetim" && admin && <AuditSection />}
        {current === "sistem" && <SystemSection admin={admin} />}
      </main>
    </div>
  );
}
