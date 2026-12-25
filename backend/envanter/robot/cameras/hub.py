"""Kamera merkezi: farklı türdeki kameraları tek arayüzde toplar.

Yeni donanım düzeninde dört Arducam IMX519, her biri kendi Raspberry Pi 3'üne CSI ile
bağlıdır; Pi'ler Ethernet üzerinden (TP-Link yönlendirici) Jetson'la aynı ağdadır. Her Pi'de
küçük bir HTTP ajanı çalışır (`pi/depogoz_cam.py`); merkez ajandan önizleme ve tam çözünürlüklü
kare çeker. Kod çözme ve mutabakat Jetson'da yapılır.

Kamera türleri:
  pi          ağdaki Raspberry Pi ajanı (adres "auto" ise ağ duyurusundan bulunur)
  jetson_csi  Jetson'a takılı Arducam CamArray kanalı (eski düzen; hâlâ desteklenir)
  sim         simülasyon dünyasındaki sanal kamera (simülasyon kipinde bütün kameralar)

Ağ duyurusu: her ajan birkaç saniyede bir UDP 45454'e `{"svc":"depogoz-cam","id":"cam1",
"port":8080}` yayınlar. Böylece Pi'lerin adresi DHCP ile değişse de kameralar bulunur.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod

import httpx
from fastapi.concurrency import run_in_threadpool

from ...services.camera import CameraError, get_camera
from ...services.izdusum import Gorus, gorus_hesapla
from ...services.settings_store import CameraNode, store
from ..world import SimWorld

log = logging.getLogger("depogoz.kamera")

DISCOVERY_PORT = 45454
DISCOVERY_SERVICE = "depogoz-cam"
DISCOVERY_TTL_S = 12.0
STATUS_TTL_S = 2.0


class CameraUnavailable(RuntimeError):
    """Kamera yanıt vermiyor / tanımlı değil (API 503 döner)."""


def pi_timing(fetch_ms: float, headers) -> dict[str, float | None]:
    """Pi'den tam çekim süreleri. Ajan ≥ 1.3.0 `X-Capture-Ms` (ve parçaları) gönderir;
    eski ajanda yalnız toplam bilinir, kameradaki süre ile aktarım ayrılamaz."""

    def ms(name: str) -> float | None:
        try:
            return float(headers.get(name))
        except (TypeError, ValueError):
            return None

    camera = ms("X-Capture-Ms")
    return {
        "fetch_ms": fetch_ms,
        "camera_ms": camera,
        "sensor_ms": ms("X-Sensor-Ms"),
        "encode_ms": ms("X-Encode-Ms"),
        "transfer_ms": max(0.0, fetch_ms - camera) if camera is not None else None,
    }


class CameraDevice(ABC):
    kind = "?"

    def __init__(self, node: CameraNode) -> None:
        self.node = node
        self._preview: tuple[float, bytes] | None = None
        # Video çekimi sürerken canlı görüntünün genişliği (None: ayardaki).
        self.preview_w: int | None = None
        self._preview_lock = asyncio.Lock()
        # Son tam çekimin süreleri (ms): fetch = isteğin tamamı, camera = kameradaki çekim
        # (Pi bildirir), transfer = fetch − camera (ağ). Okuma süresini parçalara ayırmak için.
        self.last_timing: dict[str, float | None] = {}

    @property
    def id(self) -> str:
        return self.node.id

    def _local_timing(self, t0: float) -> None:
        """Kare bu cihazda alındı (simülasyon, CSI): aktarım yok."""
        ms = (time.monotonic() - t0) * 1000
        self.last_timing = {"fetch_ms": ms, "camera_ms": ms, "transfer_ms": 0.0}

    def base_status(self) -> dict:
        n = self.node
        return {
            "id": n.id,
            "name": n.name,
            "kind": self.kind,
            "enabled": n.enabled,
            "height_mm": n.height_mm,
            "side": n.side,
            "online": False,
            "error": None,
            "focus": {"supported": False},
        }

    @abstractmethod
    async def status(self) -> dict: ...

    @abstractmethod
    async def snapshot(self, full: bool = False) -> bytes:
        """JPEG kare. full=True: sensörün tam çözünürlüğü (kod okuma için)."""

    def gorus(self, pose: tuple[float, float, float], width: int, height: int) -> Gorus | None:
        """Son tam çekimin geometrisi: robotun depodaki yeri (`pose`) ve kameranın takılışından.
        Kodların hangi göze düştüğü bununla hesaplanır (services/izdusum.py)."""
        n = self.node
        return gorus_hesapla(
            pose,
            side=n.side,
            height_m=n.height_mm / 1000,
            vfov_deg=n.vfov_deg,
            width=width,
            height=height,
            lateral_m=max(0.0, store.safety.robot_width_m / 2 - n.edge_inset_m),
            forward_m=store.robot.mast_x_m,
            yaw_offset_deg=n.yaw_offset_deg,
        )

    def set_preview_width(self, width: int | None) -> None:
        """Eski boydaki önbellek karesi atılır: çekimin ilk karesi küçük kalmasın."""
        self.preview_w = width
        self._preview = None

    async def preview(self, max_age: float) -> bytes:
        """Canlı görüntü için küçük kare. Aynı anda izleyen herkes aynı kareyi paylaşır."""
        hit = self._preview
        if hit and time.monotonic() - hit[0] < max_age:
            return hit[1]
        async with self._preview_lock:
            hit = self._preview
            if hit and time.monotonic() - hit[0] < max_age:
                return hit[1]
            data = await self.snapshot(full=False)
            self._preview = (time.monotonic(), data)
            return data

    async def set_focus(self, position: float) -> dict:
        raise CameraUnavailable("Bu kamerada odak ayarı yok")

    async def autofocus(self) -> dict:
        raise CameraUnavailable("Bu kamerada otomatik odak yok")

    async def close(self) -> None:
        return None


class SimCamera(CameraDevice):
    kind = "sim"

    def __init__(self, node: CameraNode, world: SimWorld) -> None:
        super().__init__(node)
        self.world = world
        self._focus = 2.0
        self._view: Gorus | None = None  # son tam çekimin gerçek geometrisi

    async def status(self) -> dict:
        target = self.world.camera_target(self.node.side, self.node.height_mm)
        return {
            **self.base_status(),
            "online": True,
            "model": "Sanal kamera",
            "width": 1280,
            "height": 800,
            "fps": float(store.cameras.preview_fps),
            "focus": {
                "supported": True,
                "position": self._focus,
                "min": 0.0,
                "max": 10.0,
                "step": 0.1,
            },
            "looking_at": target.location,
        }

    async def snapshot(self, full: bool = False) -> bytes:
        max_w = None if full else (self.preview_w or store.cameras.preview_width)
        t0 = time.monotonic()
        data, _ = await run_in_threadpool(
            self.world.camera_jpeg, self.node.side, self.node.height_mm, max_w
        )
        if full:
            self._view = self.world.view_geometry(
                self.node.side, self.node.height_mm, store.scan.label_depth_m
            )
            self._local_timing(t0)
        return data

    def gorus(self, pose: tuple[float, float, float], width: int, height: int) -> Gorus | None:
        """Sanal kamera gözü tam karşıdan, gözü kare dolduracak biçimde çizer: geometrisi
        robotun yerinden değil çizimden gelir (bkz. SimWorld.view_geometry)."""
        v = self._view
        if v is None or (width, height) != (v.width, v.height):
            return v and Gorus(v.x, v.y, v.z, v.yaw, v.hfov, v.vfov, width, height)
        return v

    async def set_focus(self, position: float) -> dict:
        self._focus = max(0.0, min(10.0, float(position)))
        return {"position": self._focus}

    async def autofocus(self) -> dict:
        await asyncio.sleep(0.4)
        self._focus = 2.0
        return {"position": self._focus, "ok": True}


class PiCamera(CameraDevice):
    kind = "pi"

    def __init__(self, node: CameraNode, hub: CameraHub) -> None:
        super().__init__(node)
        self.hub = hub
        self._status: tuple[float, dict] | None = None
        self._applied: str | None = None  # ayarların gönderildiği ajan (yeniden başlarsa tekrar)
        self._apply_error: str | None = None

    def focus_distance(self) -> float | None:
        """Kilitlenecek odak uzaklığı (m): yana bakan kamerada hesaplanır (rafa uzaklık − merceğin
        robot ortasından yana uzaklığı + etiket derinliği), yoksa elle verilen; None: dokunma."""
        n = self.node
        if n.focus_auto and n.side in ("left", "right"):
            half = store.safety.robot_width_m / 2
            lateral = max(0.0, half - n.edge_inset_m)
            return round(
                max(0.2, store.scan.rack_distance_m - lateral + store.scan.label_depth_m), 3
            )
        return n.focus_m if n.focus_m > 0 else None

    def wanted_controls(self) -> tuple[float | None, dict]:
        """Pi'ye gönderilecek (mercek konumu diyoptri, kamera denetimleri)."""
        n = self.node
        d = self.focus_distance()
        lens = round(1.0 / d, 3) if d else None
        ctrl: dict = {}
        if n.exposure_us > 0:
            ctrl = {"AeEnable": False, "ExposureTime": int(n.exposure_us)}
            if n.gain > 0:
                ctrl["AnalogueGain"] = float(n.gain)
        return lens, ctrl

    async def _apply(self, data: dict) -> None:
        """Odak ve pozlama ayarlarını ajana bir kez gönderir (ajan yeniden başlarsa yine)."""
        # Ajanın açılış anı (yaklaşık): yeniden başlayınca değişir, ayarlar yine gönderilir.
        # (Sınırda bir kez fazladan gönderilebilir; zararsız.)
        started = round((time.time() - float(data.get("uptime_s") or 0)) / 60)
        lens, ctrl = self.wanted_controls()
        # Ayar ya da hesaplanan odak değişince de yeniden gönderilir.
        key = f"{data.get('id')}/{started}/{lens}/{sorted(ctrl.items())}"
        if self._applied == key:
            return
        problems = []
        try:
            if lens is not None:
                if (data.get("focus") or {}).get("supported"):
                    await self._call("POST", "/api/focus", json={"position": lens})
                else:
                    problems.append("odak kilitlenemedi (kamerada odak denetimi yok)")
            if ctrl:
                await self._call("POST", "/api/controls", json=ctrl)
        except CameraUnavailable as e:
            problems.append(str(e))
        self._applied = key
        self._apply_error = "; ".join(problems) or None
        if problems:
            log.warning("%s: ayarlar uygulanamadı: %s", self.node.name, self._apply_error)

    def _base(self) -> str:
        addr = self.node.address.strip()
        if addr and addr != "auto":
            return (addr if "://" in addr else f"http://{addr}").rstrip("/")
        found = self.hub.discovered.get(self.node.id)
        if not found or time.monotonic() - found["seen"] > DISCOVERY_TTL_S:
            raise CameraUnavailable(
                f"{self.node.name}: ağda bulunamadı (Pi açık ve ajan çalışıyor mu?)"
            )
        return f"http://{found['ip']}:{found['port']}"

    async def _call(self, method: str, path: str, *, timeout: float = 4.0, **kw) -> httpx.Response:
        try:
            r = await self.hub.http.request(method, self._base() + path, timeout=timeout, **kw)
        except httpx.HTTPError as e:
            raise CameraUnavailable(
                f"{self.node.name}: bağlantı kurulamadı ({type(e).__name__})"
            ) from e
        if r.status_code == 401:
            raise CameraUnavailable(f"{self.node.name}: anahtar reddedildi (Ayarlar → Kameralar)")
        if r.status_code >= 400:
            detail = r.text[:200]
            raise CameraUnavailable(f"{self.node.name}: {detail or r.status_code}")
        return r

    async def status(self) -> dict:
        hit = self._status
        if hit and time.monotonic() - hit[0] < STATUS_TTL_S:
            return hit[1]
        out = self.base_status()
        try:
            out["address"] = self._base()
            data = (await self._call("GET", "/api/status", timeout=1.5)).json()
            out.update(
                online=True,
                model=data.get("model"),
                width=(data.get("sensor") or [None, None])[0],
                height=(data.get("sensor") or [None, None])[1],
                fps=data.get("fps"),
                focus=data.get("focus") or {"supported": False},
                agent_id=data.get("id"),
                version=data.get("version"),
                temp_c=data.get("temp_c"),
                warning=data.get("warning"),
            )
            if data.get("id") and data["id"] != self.node.id:
                out["warning"] = f"Bu adresteki ajan kendini {data['id']} olarak tanıtıyor"
            await self._apply(data)
            if self._apply_error and not out.get("warning"):
                out["warning"] = self._apply_error
        except CameraUnavailable as e:
            out["error"] = str(e)
            self._applied = None  # yeniden bağlanınca ayarlar yine gönderilsin
        self._status = (time.monotonic(), out)
        return out

    async def snapshot(self, full: bool = False) -> bytes:
        params = {"full": "1"} if full else {"w": str(store.cameras.preview_width)}
        if not full and self.preview_w:
            params = {"w": str(self.preview_w), "q": "92"}
        t0 = time.monotonic()
        r = await self._call("GET", "/snapshot.jpg", params=params, timeout=12.0 if full else 3.0)
        if full:
            self.last_timing = pi_timing((time.monotonic() - t0) * 1000, r.headers)
        return r.content

    async def set_focus(self, position: float) -> dict:
        self._status = None
        return (await self._call("POST", "/api/focus", json={"position": position})).json()

    async def autofocus(self, timeout: float = 15.0) -> dict:
        self._status = None
        return (await self._call("POST", "/api/autofocus", timeout=timeout)).json()

    async def restore_focus(self) -> None:
        """Bir kerelik otomatik odaktan sonra hesaplanan sabit odağa döner."""
        lens, _ = self.wanted_controls()
        if lens is not None:
            await self.set_focus(lens)


class CsiCamera(CameraDevice):
    """Jetson'daki CamArray (2×2 birleşik kare) kanallarından biri."""

    kind = "jetson_csi"

    def _view(self) -> int:
        try:
            return max(1, min(4, int(self.node.address)))
        except ValueError:
            return 1

    def _cam(self):
        cam = get_camera()
        if cam is None:
            raise CameraUnavailable(f"{self.node.name}: Jetson CSI kamerası bu cihazda yok")
        return cam

    async def status(self) -> dict:
        out = self.base_status()
        cam = get_camera()
        if cam is None:
            out["error"] = "Jetson CSI kamerası bu cihazda yok"
            return out
        st = cam.status()
        out.update(
            online=st["error"] is None,
            error=st["error"],
            model="IMX519 (CamArray)",
            width=(st["width"] or 0) // 2 or None,
            height=(st["height"] or 0) // 2 or None,
            fps=st["fps"],
            focus={
                "supported": True,
                "position": st["focus"],
                "min": 0,
                "max": st["focus_max"],
                "step": 16,
            },
        )
        return out

    async def snapshot(self, full: bool = False) -> bytes:
        cam = self._cam()
        try:
            await run_in_threadpool(cam.start)
            w = 4656 if full else store.cameras.preview_width
            t0 = time.monotonic()
            data, _ = await run_in_threadpool(cam.jpeg, self._view(), w, 0, 92 if full else 75)
            if full:
                self._local_timing(t0)
            return data
        except CameraError as e:
            raise CameraUnavailable(str(e)) from e

    async def set_focus(self, position: float) -> dict:
        cam = self._cam()
        await run_in_threadpool(cam.start)
        return {"position": cam.set_focus(int(position))}

    async def autofocus(self) -> dict:
        try:
            return await run_in_threadpool(self._cam().autofocus, self._view())
        except CameraError as e:
            raise CameraUnavailable(str(e)) from e


class _Discovery(asyncio.DatagramProtocol):
    def __init__(self, hub: CameraHub) -> None:
        self.hub = hub

    def datagram_received(self, data: bytes, addr) -> None:
        try:
            msg = json.loads(data.decode("utf-8"))
            if msg.get("svc") != DISCOVERY_SERVICE:
                return
            cam_id = str(msg["id"])[:16]
            self.hub.discovered[cam_id] = {
                "id": cam_id,
                "ip": addr[0],
                "port": int(msg.get("port", 8080)),
                "version": str(msg.get("v", ""))[:16],
                "model": str(msg.get("model", ""))[:32],
                "seen": time.monotonic(),
            }
        except (ValueError, KeyError, TypeError):
            pass


class CameraHub:
    def __init__(self, world_getter=lambda: None) -> None:
        self._world = world_getter
        self.devices: dict[str, CameraDevice] = {}
        self.discovered: dict[str, dict] = {}
        self.http = httpx.AsyncClient()
        self._transport: asyncio.DatagramTransport | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    @property
    def loop(self) -> asyncio.AbstractEventLoop | None:
        return self._loop

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        await self.reload()

    async def reload(self) -> None:
        """Ayarlardaki kamera listesinden aygıtları yeniden kurar."""
        cfg = store.cameras
        for dev in self.devices.values():
            await dev.close()
        await self.http.aclose()
        headers = {"X-DepoGoz-Key": cfg.shared_key} if cfg.shared_key else {}
        self.http = httpx.AsyncClient(
            headers=headers, limits=httpx.Limits(max_keepalive_connections=8)
        )
        simulation = store.simulation
        world = self._world() if simulation else None
        devices: dict[str, CameraDevice] = {}
        for node in cfg.nodes:
            if not node.enabled:
                continue
            if simulation and world is None:
                continue  # sanal dünya henüz kurulmadı; çalışma zamanı kurunca yeniden yükler
            if world is not None:
                devices[node.id] = SimCamera(node, world)
            elif node.kind == "pi":
                devices[node.id] = PiCamera(node, self)
            else:
                devices[node.id] = CsiCamera(node)
        self.devices = devices
        want_discovery = (
            cfg.discovery and world is None and any(d.kind == "pi" for d in devices.values())
        )
        if want_discovery and self._transport is None:
            try:
                self._transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                    lambda: _Discovery(self),
                    local_addr=("0.0.0.0", DISCOVERY_PORT),
                    reuse_port=True,
                )
            except (OSError, ValueError) as e:
                log.warning("Kamera ağ duyurusu dinlenemiyor (UDP %s): %s", DISCOVERY_PORT, e)
        elif not want_discovery and self._transport is not None:
            self._transport.close()
            self._transport = None

    async def stop(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None
        for dev in self.devices.values():
            await dev.close()
        await self.http.aclose()

    def get(self, cam_id: str) -> CameraDevice:
        dev = self.devices.get(cam_id)
        if dev is None:
            raise LookupError(f"Kamera bulunamadı: {cam_id}")
        return dev

    async def statuses(self) -> list[dict]:
        if not self.devices:
            return []
        return list(await asyncio.gather(*(d.status() for d in self.devices.values())))

    def found(self) -> list[dict]:
        """Ağda duyurusu görülen ajanlar (ayarlarda tanımlı olsun olmasın)."""
        now = time.monotonic()
        known = set(self.devices)
        return [
            {
                **{k: v for k, v in d.items() if k != "seen"},
                "age_s": round(now - d["seen"], 1),
                "configured": d["id"] in known,
            }
            for d in self.discovered.values()
            if now - d["seen"] < DISCOVERY_TTL_S * 5
        ]

    async def capture_all(
        self, ids: list[str] | None = None, full: bool = True
    ) -> dict[str, bytes | Exception]:
        """Seçilen (yoksa bütün) kameralardan aynı anda kare alır. Hata veren kameranın
        değeri istisnadır; diğerleri etkilenmez."""
        devs = (
            [self.devices[i] for i in ids if i in self.devices]
            if ids
            else list(self.devices.values())
        )
        results = await asyncio.gather(*(d.snapshot(full) for d in devs), return_exceptions=True)
        return {d.id: r for d, r in zip(devs, results, strict=True)}


_hub: CameraHub | None = None


def get_hub() -> CameraHub:
    if _hub is None:
        raise RuntimeError("Kamera merkezi başlatılmadı")
    return _hub


def set_hub(hub: CameraHub | None) -> None:
    global _hub
    _hub = hub
