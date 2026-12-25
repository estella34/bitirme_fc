import { useEffect, useState } from "react";
import { api } from "../api";
import { fmtNum } from "../format";
import { attempt, useStore } from "../store";
import type { Device, DevicesInfo } from "../types";
import { MastPanel } from "./MastPanel";
import { Badge, Button, Card, PageHead, useInterval, type IconName, Icon } from "../ui";

const STATE: Record<Device["state"], { label: string; tone: "ok" | "sim" | "bad" | "neutral" }> = {
  ok: { label: "Bağlı", tone: "ok" },
  sim: { label: "Sanal", tone: "sim" },
  offline: { label: "Bağlı değil", tone: "bad" },
  disabled: { label: "Kapalı", tone: "neutral" },
};

const ICON: Record<string, IconName> = { drive: "bolt", lidar: "radar", depth: "depth", gamepad: "gamepad" };

/** Neye bakılacağı: cihaz bağlı değilken sahada ilk denenecek şeyler. */
const HELP: Record<string, string> = {
  drive:
    "Arduino'nun USB kablosu Jetson'a takılı mı? Kartta DepoGöz firmware'i yüklü mü (firmware/surus)? Başka bir program (Arduino IDE Seri Monitör) portu tutuyor olabilir.",
  lidar:
    "LiDAR'ın USB kablosu ve (gerekiyorsa) ayrı beslemesi takılı mı? Model Ayarlar → LiDAR'da “otomatik” kalabilir; Hokuyo ve RPLIDAR denenir.",
  depth:
    "RealSense Jetson'ın mavi USB-A (USB 3) girişine, USB 3 kablosuyla takılmalı. pyrealsense2 kurulu olmalı: pip install -e \".[realsense]\".",
  gamepad:
    "PS4 kolunu Jetson'a USB ile ya da Bluetooth ile bağlayın (PS + SHARE basılı tutup eşleştirin). Kol, arayüzü açan bilgisayara da bağlanabilir.",
  camera:
    "Raspberry Pi açık mı, ağ kablosu yönlendiriciye takılı mı? Pi'de depogoz-cam servisi çalışıyor olmalı: sudo systemctl status depogoz-cam",
};

export function DevicesPage() {
  const can = useStore((s) => s.can);
  const [data, setData] = useState<DevicesInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () =>
    api
      .devices()
      .then((d) => (setData(d), setError(null)))
      .catch((e) => setError((e as Error).message));
  useEffect(() => void load(), []);
  const pad = data?.devices.find((d) => d.id === "gamepad");
  // Kol bağlıyken Kol testi canlı görünsün diye sık sorulur; yoksa seyrek.
  const padLive = pad != null && pad.state !== "offline" && pad.state !== "disabled";
  useInterval(load, padLive ? 150 : 1500);

  const offline = data?.devices.filter((d) => d.state === "offline").length ?? 0;

  return (
    <main className="page page-wide">
      <PageHead
        title="Cihazlar"
        lead={
          !data ? (
            "Robotun donanımı ve bağlantı durumu."
          ) : offline === 0 ? (
            "Bütün cihazlar bağlı."
          ) : (
            <>
              <b className="bad">{offline} cihaz</b> bağlı değil. Kartların altındaki ipuçlarına bakın.
            </>
          )
        }
        actions={
          can("operator") &&
          data?.robot_enabled && (
            <Button
              icon="refresh"
              busy={busy}
              onClick={async () => {
                setBusy(true);
                await attempt(() => api.restartRobot(), "Cihazlar yeniden bağlanıyor");
                setBusy(false);
              }}
            >
              Yeniden bağlan
            </Button>
          )
        }
      />
      {error && <p className="error">Cihaz bilgisi alınamadı: {error}</p>}
      {data && !data.robot_enabled && (
        <p className="note warn">Robot çalışma zamanı kapalı (ENVANTER_ROBOT_ENABLED=false): yalnız kameralar listelenir.</p>
      )}

      {data?.robot_enabled && can("operator") && <MastPanel />}

      <div className="device-grid">
        {data?.devices.map((d) => (
          <DeviceCard key={d.id} device={d} />
        ))}
      </div>

      {pad && pad.state !== "disabled" && <PadTester device={pad} />}

      {data && !data.simulation && (
        <div className="detail-grid">
          <Card title="USB seri portlar">
            {data.ports.length === 0 ? (
              <p className="muted">USB seri aygıt görünmüyor.</p>
            ) : (
              <div className="table-wrap flat">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Port</th>
                      <th scope="col">USB kimliği</th>
                      <th scope="col">Açıklama</th>
                      <th scope="col">Kullanan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.ports.map((p) => (
                      <tr key={p.device}>
                        <td>
                          <code>{p.device}</code>
                        </td>
                        <td>
                          <code>{p.usb_id}</code>
                        </td>
                        <td className="wrap">{p.description}</td>
                        <td>{p.owner === "drive" ? "Sürüş kartı" : p.owner === "lidar" ? "LiDAR" : p.owner === "mast" ? "Direk kartı" : <span className="muted">—</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
          <Card title="Ağda bulunan kamera düğümleri">
            {data.discovered.length === 0 ? (
              <p className="muted">Henüz duyuru alınmadı. Pi'ler açılınca birkaç saniyede burada görünür.</p>
            ) : (
              <ul className="rows">
                {data.discovered.map((f) => (
                  <li key={f.id}>
                    <div>
                      <b>{f.id}</b>
                      <small className="muted">
                        {f.ip}:{f.port} · sürüm {f.version} · {fmtNum(f.age_s, 0)} sn önce
                      </small>
                    </div>
                    <Badge tone={f.configured ? "ok" : "warn"}>{f.configured ? "Tanımlı" : "Ayarlarda yok"}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}
    </main>
  );
}

function DeviceCard({ device }: { device: Device }) {
  const kind = device.id.startsWith("camera:") ? "camera" : device.id;
  const info = device.info;
  const facts: [string, string][] = [];
  const add = (label: string, value: unknown, unit = "") => {
    if (value !== null && value !== undefined && value !== "" && value !== false) facts.push([label, `${value}${unit}`]);
  };
  if (kind === "drive") {
    add("Port", info.port);
    add("Firmware", info.firmware);
    add("Batarya", typeof info.battery_v === "number" ? fmtNum(info.battery_v, 1) : null, " V");
    if (info.watchdog) add("Bekçi", "tetiklendi");
    if (info.estop_input) add("Acil stop girişi", "etkin");
    if (info.fault) add("Sürücü", "arıza");
  } else if (kind === "encoder") {
    add("Port", info.port);
    add("Yazılım", info.firmware);
    const c = info.encoders as number[] | undefined;
    if (c) {
      add("Sol sayım", c[0].toLocaleString("tr-TR"));
      add("Sağ sayım", c[1].toLocaleString("tr-TR"));
    }
    add("Veri hızı", info.hz, " Hz");
    if (info.bad_lines) add("Bozuk satır", info.bad_lines);
  } else if (kind === "lidar") {
    add("Model", info.model);
    add("Port", info.port);
    add("Tarama hızı", info.hz, " Hz");
    add("Nokta", info.points);
    add("Seri no", info.serial);
  } else if (kind === "depth") {
    add("Model", info.model);
    add("Kare hızı", info.fps, " kare/s");
    add("Nokta", info.points);
    add("USB", info.usb);
  } else if (kind === "gamepad") {
    add("Ad", info.name);
    add("Aygıt", info.device);
    if (info.heartbeat) add("Bağlantı izleme", "açık");
  } else {
    add("Model", info.model);
    add("Adres", info.address);
    add("Çözünürlük", info.width ? `${info.width}×${info.height}` : null);
    add("Yükseklik", typeof info.height_mm === "number" ? Math.round(info.height_mm / 10) : null, " cm");
    add("Baktığı göz", info.looking_at);
    add("Sıcaklık", typeof info.temp_c === "number" ? fmtNum(info.temp_c, 0) : null, " °C");
    add("Ajan", info.version);
  }
  return (
    <section className={`device device-${STATE[device.state].tone}`}>
      <header>
        <Icon name={ICON[kind] ?? "camera"} size={20} />
        <h2>{device.name}</h2>
        <Badge tone={STATE[device.state].tone}>{STATE[device.state].label}</Badge>
      </header>
      {device.detail && <p className={device.state === "offline" ? "device-detail bad" : "device-detail"}>{device.detail}</p>}
      {facts.length > 0 && (
        <dl className="kv">
          {facts.map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      )}
      {device.state === "offline" && <p className="device-help">{HELP[kind]}</p>}
    </section>
  );
}

/** Kol testi: tuş ve çubukların doğru eşlendiğini sahada doğrulamak için canlı görünüm. */
function PadTester({ device }: { device: Device }) {
  const info = device.info as {
    available?: boolean;
    axes?: Record<string, number>;
    buttons?: string[];
    raw_axes?: Record<string, number>;
    raw_buttons?: number[];
  };
  if (info.available === false) {
    return (
      <Card title="Kol testi">
        <p className="muted">
          Robota bağlı kol yalnız Jetson'da (Linux) okunur. Bu bilgisayarda kolu tarayıcı üzerinden, Sürüş ve görev
          ekranında kullanabilirsiniz.
        </p>
      </Card>
    );
  }
  const names: [string, string][] = [
    ["ly", "Sol çubuk ↕ (ileri-geri, yukarı +)"],
    ["lx", "Sol çubuk ↔ (dönüş)"],
    ["hat_y", "Ok tuşları ↕ (ileri-geri, yukarı +)"],
    ["hat_x", "Ok tuşları ↔ (dönüş)"],
    ["rx", "Sağ çubuk ↔ (kullanılmıyor)"],
    ["ry", "Sağ çubuk ↕ (kullanılmıyor)"],
    ["l2", "L2 (hassas kip)"],
    ["r2", "R2"],
  ];
  const LABEL: Record<string, string> = {
    l1: "L1 · hareket izni",
    l2: "L2 · ön görüntü",
    r1: "R1 · (R2 ile) acil duruşu kaldır",
    r2: "R2 · acil dur",
    circle: "○ · yön ileri",
    square: "□ · yön geri",
    triangle: "△ · hız kademesi yukarı",
    cross: "✕ · hız kademesi aşağı",
    options: "OPTIONS · acil duruşu kaldır",
  };
  return (
    <Card
      title="Kol testi"
      aside={<span className="muted">Çubukları oynatın, tuşlara basın: karşılıkları burada yanmalı.</span>}
    >
      {device.state === "offline" ? (
        <p className="muted">Kol bağlanınca eksenler ve tuşlar burada canlı görünür.</p>
      ) : (
        <div className="pad-test">
          <div className="pad-axes">
            {names.map(([key, label]) => {
              // Kollar yukarıyı eksi bildirir; ekranda yukarı = artı gösterilir (sürüşte de öyle yorumlanır).
              const raw = info.axes?.[key] ?? 0;
              const v = key === "ly" || key === "ry" || key === "hat_y" ? -raw : raw;
              return (
                <div key={key} className="axis">
                  <span>{label}</span>
                  <div className="axis-bar">
                    <i style={{ left: `${50 + v * 50}%` }} />
                  </div>
                  <code>{fmtNum(v, 2)}</code>
                </div>
              );
            })}
          </div>
          <div>
            <p className="eyebrow">Basılı tuşlar</p>
            <p className="pad-buttons">
              {(info.buttons ?? []).length === 0 && <span className="muted">yok</span>}
              {(info.buttons ?? []).map((b) => (
                <Badge key={b} tone="info">
                  {LABEL[b] ?? b}
                </Badge>
              ))}
            </p>
            <p className="meta">
              Ham kodlar: {(info.raw_buttons ?? []).map((c) => `0x${c.toString(16)}`).join(", ") || "—"}. Tuşlar yanlış
              eşleniyorsa Ayarlar → Oyun kolu → “Tuş düzeni”ni değiştirin.
            </p>
          </div>
        </div>
      )}
    </Card>
  );
}
