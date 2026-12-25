"""Arayüzden değiştirilen ayarlar: şema, varsayılanlar, doğrulama ve kalıcılık.

Her bölüm bir pydantic modelidir ve `settings` tablosunda tek satır (JSON) olarak durur.
Kayıtlı değer eksik ya da eski şemadan kalmaysa varsayılanlarla tamamlanır; bozuk bir alan
bütün bölümü düşürmez, yalnız o alan varsayılana döner.

Değişiklikler `subscribe()` ile dinlenir: robot çalışma zamanı ve kamera merkezi ilgili bölüm
değişince kendini yeniden kurar. Böylece ayar değiştirmek için sunucuyu yeniden başlatmak
gerekmez.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..config import get_settings, is_jetson
from ..db import SessionLocal
from ..models import Setting


class _Section(BaseModel):
    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class GeneralSettings(_Section):
    site_name: str = Field("DepoGöz", min_length=1, max_length=48)
    organization: str = Field("", max_length=96)
    # Robotun fiziksel olarak bulunduğu depo. None: listedeki ilk depo.
    warehouse_id: int | None = None


class PostSettings(_Section):
    """Gövdenin üstündeki dik profil (ör. 20 mm sigma). Üstündeki platformu ve direği taşır."""

    x_m: float = Field(0.0, ge=-2.0, le=2.0)  # dönme merkezinden ileri +
    y_m: float = Field(0.0, ge=-2.0, le=2.0)  # sol +
    height_m: float = Field(0.30, ge=0.01, le=2.0)  # üst plakadan yukarı
    size_m: float = Field(0.02, ge=0.005, le=0.2)  # profilin kesit kenarı


def _default_posts() -> list[PostSettings]:
    """Sağda 2, solda 2, arkada 1 profil (yerleri ölçülüp Robot sayfasından girilmeli)."""
    at = [(0.10, 0.17), (-0.10, 0.17), (0.10, -0.17), (-0.10, -0.17), (-0.22, 0.0)]
    return [PostSettings(x_m=x, y_m=y) for x, y in at]


class BatterySettings(_Section):
    """Robottaki batarya (Robot sayfasındaki model). Yeri, ortasının dönme merkezine göre yeridir."""

    name: str = Field("Batarya", min_length=1, max_length=32)
    x_m: float = Field(0.0, ge=-2.0, le=2.0)  # ortası, dönme merkezinden ileri +
    y_m: float = Field(0.0, ge=-2.0, le=2.0)  # sol +
    z_m: float = Field(0.0, ge=-1.0, le=2.0)  # altı, üst plakadan yukarı (gövde içindeyse eksi)
    length_m: float = Field(0.14, ge=0.01, le=1.0)
    width_m: float = Field(0.065, ge=0.01, le=1.0)
    height_m: float = Field(0.043, ge=0.005, le=1.0)
    across: bool = False  # boyu araca enine (sağ-sol) yatıyorsa
    cells: int = Field(6, ge=1, le=14)  # seri hücre sayısı (6S = 22,2 V anma)


def _default_batteries() -> list[BatterySettings]:
    """Ölçüleri 23 Kasım'da verilen iki 6S batarya; yerleri ölçülüp Robot sayfasından girilmeli."""
    return [
        BatterySettings(name="Batarya 1", y_m=0.07, length_m=0.14, width_m=0.065, height_m=0.043),
        BatterySettings(name="Batarya 2", y_m=-0.07, length_m=0.16, width_m=0.047, height_m=0.048),
    ]


class FrontBumperSettings(_Section):
    """Öndeki koruma: gövdeden öne iki çubuk, uçlarında lastikten lastiğe çubuk, önünde plaka.
    Yalnız çizimdir; engel koruması `safety.robot_length_m`'ye bakar (tampon dahil ölçülmeli)."""

    enabled: bool = True
    rod_offset_m: float = Field(0.045, ge=0.0, le=1.0)  # orta çizgiden sağa ve sola
    rod_length_m: float = Field(0.045, ge=0.0, le=1.0)  # gövdeden öne
    height_m: float = Field(0.12, ge=0.0, le=2.0)  # uzun çubuğun ortası, yerden
    bar_size_m: float = Field(0.02, ge=0.005, le=0.2)  # çubukların kalınlığı
    bar_length_m: float = Field(0.0, ge=0.0, le=3.0)  # 0: lastikten lastiğe
    plate_text: str = Field("34 FÇ 1911", max_length=16)  # boşsa plaka çizilmez
    plate_width_m: float = Field(0.26, ge=0.05, le=1.0)
    plate_height_m: float = Field(0.055, ge=0.01, le=0.5)


class RobotSettings(_Section):
    """Şasi ve sürüş. Araç dört tekerden çekişli, direksiyonsuz (skid-steer): sol ve sağ
    taraf ayrı sürücülerdedir; dönüş iki tarafın hız farkıyla yapılır."""

    # Gerçek donanım yerine sanal robot. ENVANTER_SIMULATION ortam değişkeni bunu ezer.
    simulation: bool = Field(default_factory=lambda: not is_jetson())
    # Görünüm ölçüleri (Robot sayfasındaki model): hesaplara girmez, yalnız çizimi doğru yapar.
    wheelbase_m: float = Field(0.40, ge=0.05, le=3.0)  # ön ve arka teker merkezleri arası
    wheel_width_m: float = Field(0.09, ge=0.01, le=0.5)
    deck_height_m: float = Field(0.22, ge=0.02, le=2.0)  # gövde üst plakasının yerden yüksekliği
    # Kule iki dik profildir: öndeki LiDAR'ın arkasında, öteki onun biraz gerisinde.
    mast_x_m: float = Field(
        -0.05, ge=-2.0, le=2.0
    )  # öndeki profilin ortası, dönme merkezinden ileri +
    mast_gap_m: float = Field(
        0.1125, ge=0.0, le=1.0
    )  # arkadaki profil bunun kadar geride (ortadan ortaya)
    mast_size_m: float = Field(0.02, ge=0.005, le=0.2)  # profillerin kesit kenarı
    # Gövde üstündeki dik profiller. LiDAR'ın tarama düzlemini kesenlerin noktaları atılır.
    posts: list[PostSettings] = Field(default_factory=_default_posts, max_length=12)
    batteries: list[BatterySettings] = Field(default_factory=_default_batteries, max_length=6)
    front_bumper: FrontBumperSettings = Field(default_factory=FrontBumperSettings)
    # Sol ve sağ teker izleri arasındaki mesafe (m).
    track_width_m: float = Field(0.40, gt=0.05, le=2.0)
    wheel_diameter_m: float = Field(0.10, gt=0.01, le=1.0)
    # Tam güçte düz zemindeki hız (m/s). Ölçülüp girilmeli: konum tahmini buna dayanır.
    max_speed_mps: float = Field(0.60, gt=0.05, le=5.0)
    # Yerinde dönüşte tekerlerin kayması: 1 = kayma yok. Skid-steer için tipik 0,5–0,8.
    turn_efficiency: float = Field(0.65, gt=0.1, le=1.0)
    # Hız sınırları: elle sürüş ve otonom tarama için ayrı.
    manual_speed_mps: float = Field(0.35, gt=0.02, le=3.0)
    manual_turn_rps: float = Field(1.0, gt=0.05, le=6.0)
    # Elle sürüşte ileri + dönüş birlikteyken çizilen en dar yayın yarıçapı (tam ileri + tam
    # yan). Az yan verilince yay genişler; yalnız dönüşte robot yerinde döner.
    manual_arc_radius_m: float = Field(0.7, ge=0.2, le=5.0)
    auto_speed_mps: float = Field(0.20, gt=0.02, le=2.0)
    auto_turn_rps: float = Field(0.8, gt=0.05, le=6.0)
    # İvme sınırı: otonom sürüşte kalkış; fren bunun üç katıdır (engel karşısında da).
    accel_mps2: float = Field(0.6, gt=0.05, le=10.0)
    # Elle sürüşte kalkış (W / kol ileri) ve bırakınca duruş: robot şak diye değil yumuşakça durur.
    # Engel, acil duruş ve sürücü arızası bundan etkilenmez; onlarda fren sert kalır.
    manual_accel_mps2: float = Field(0.6, ge=0.1, le=10.0)
    release_decel_mps2: float = Field(1.0, ge=0.4, le=10.0)
    turn_accel_rps2: float = Field(2.5, gt=0.1, le=30.0)
    # Sürüş kartı (Arduino) seri portu. "auto": USB kimliğinden ve el sıkışmadan bulunur.
    drive_port: str = "auto"
    drive_baud: int = 115200
    invert_left: bool = False
    invert_right: bool = False
    swap_sides: bool = False
    # Motorun dönmeye başladığı en küçük PWM (0–255). Küçük hareketlerin gerçekleşmesi için
    # sürüş kartı komutu bu eşiğin üstüne taşır.
    min_pwm: int = Field(45, ge=0, le=200)
    # Motorlara verilen gücün üst sınırı (görev oranı, 0–1). Güç kaynağı akıma yetmezse
    # düşürülür; dönüşlerde eğrilik korunur, hız düşer. (19–20 Kasım'daki "%58'de kesme" güç
    # kaynağı değil, firmware'deki 16 bit taşmasıydı; 1.1.1'de düzeltildi.)
    max_duty: float = Field(1.0, ge=0.2, le=1.0)
    # Yerinde dönüşte her tarafa verilen en az güç (0–1). Kızaklı teker düşük güçte zemini
    # yenemez; otonom dönüşler istenen hızda bu sınırın altında kalır.
    spin_min_duty: float = Field(0.45, ge=0.0, le=1.0)
    # Bu kadar süre komut gelmezse motorlar durur (hem Jetson'da hem Arduino'da uygulanır).
    command_timeout_ms: int = Field(400, ge=100, le=2000)
    # Enkoder takılıysa: tekerin bir turundaki sayım (4× çözme sonrası). 0: enkoder yok.
    # Robotta ölçülen (23 Kasım): 1.269.350 (1024 CPT, dişli ~310:1).
    encoder_ticks_per_rev: int = Field(0, ge=0, le=10_000_000)
    # Sayımı kim yapıyor. pico: Raspberry Pi Pico (robottaki); drive: sürüş kartı (Arduino).
    encoder_source: Literal["pico", "drive"] = "pico"
    encoder_port: str = "auto"
    # İleri giderken sayım azalıyorsa. Robotta sağ motor aynalı durduğu için sağ ters (25 Kasım).
    encoder_invert_left: bool = False
    encoder_invert_right: bool = True
    # Batarya uyarı eşiği (V). 0: gerilim ölçümü yok.
    battery_low_v: float = Field(0.0, ge=0, le=60)
    # Kamera direğinin kaldırabildiği boy (m). 0: direk sabit (kameralar ayardaki yükseklikte).
    # Kapsama planı bununla her rafın hangi direk yüksekliklerinde okunacağını hesaplar.
    mast_travel_m: float = Field(0.0, ge=0, le=6.0)
    # Direk motorunun kartı (sürüş kartından ayrı Arduino, firmware/direk).
    mast_port: str = "auto"
    # Motorun kablo yönü. Robotta "Yukarı" direği indiriyordu, o yüzden açık (25 Aralık).
    mast_invert: bool = True


class SafetySettings(_Section):
    """Engel koruması. LiDAR ve derinlik kamerası gidiş yönündeki en yakın engele bakar."""

    enabled: bool = True
    # Bu mesafeden yakında engel varsa o yöne hareket kesilir.
    stop_distance_m: float = Field(0.35, ge=0.05, le=3.0)
    # Hıza bağlı koruma alanı (ISO 3691-4): durma mesafesi en az
    #   hız × tepki süresi + hız² / (2 × fren ivmesi) + pay
    # olur; düşük hızda `stop_distance_m` geçerli kalır. Tepki: LiDAR iki tur + yazılım + sürücü.
    response_time_s: float = Field(0.15, ge=0.0, le=2.0)
    brake_decel_mps2: float = Field(0.5, ge=0.1, le=5.0)
    field_margin_m: float = Field(0.20, ge=0.0, le=2.0)
    # Bu mesafeden itibaren hız orantılı düşürülür.
    slow_distance_m: float = Field(0.90, ge=0.1, le=6.0)
    # Sensörlerin görmediği yöne (öndeki LiDAR ile geri gidiş) izin verilen en yüksek hız.
    blind_speed_mps: float = Field(0.15, ge=0.02, le=1.0)
    # Koruma koridoru: robotun genişliği + iki yandan pay.
    robot_width_m: float = Field(0.50, gt=0.1, le=2.0)
    robot_length_m: float = Field(0.65, gt=0.1, le=3.0)
    side_margin_m: float = Field(0.08, ge=0, le=1.0)
    # Otonom görevler canlı LiDAR verisi olmadan başlamaz.
    lidar_required_for_auto: bool = True
    # Elle sürüşte de engel koruması uygulansın mı? (Kapatılırsa yalnız uyarı verilir.)
    protect_manual: bool = True

    @field_validator("slow_distance_m")
    @classmethod
    def _slow_after_stop(cls, v: float, info) -> float:
        stop = info.data.get("stop_distance_m", 0.0)
        return max(v, stop + 0.05)


class LidarSettings(_Section):
    # "auto": takılı cihaza göre Hokuyo (SCIP 2.0) ya da RPLIDAR denenir.
    driver: Literal["auto", "hokuyo", "rplidar", "off"] = "auto"
    # "auto", bir seri port (/dev/ttyACM0) ya da ağ adresi (tcp://192.168.0.10:10940).
    port: str = "auto"
    # Robot eksenindeki montaj konumu (x ileri, y sol; m) ve yönü (°, saat yönünün tersi).
    x_m: float = Field(0.25, ge=-2, le=2)
    y_m: float = Field(0.0, ge=-2, le=2)
    z_m: float = Field(0.25, ge=0, le=3)
    yaw_deg: float = Field(0.0, ge=-180, le=180)
    upside_down: bool = False
    # Varsayılanlar robottaki Hokuyo UTM-30LX'e göredir (270°, 0,1–30 m). Sensör daha dar ya
    # da kısa menzilliyse (ör. URG-04LX: 240°, 5,6 m) kendi sınırları zaten uygulanır.
    min_range_m: float = Field(0.10, ge=0.0, le=2.0)
    max_range_m: float = Field(30.0, gt=0.5, le=60.0)
    # Sensörün kendi ekseninde kullanılacak açı aralığı (robot gövdesini görmesin diye).
    # 300° ve üstünde LiDAR arkayı da görüyor sayılır; altında geri gidiş "kör"dür (yavaş).
    fov_deg: float = Field(270.0, gt=10, le=360)
    # Noktalar dijital ikizdeki kalıcı haritaya eklensin mi? Konum tahmini kaydığında harita
    # bulanır; o durumda kapatın (anlık tarama yine görünür) ve haritayı sıfırlayın.
    build_map: bool = True


class DepthSettings(_Section):
    """Öndeki Intel RealSense (D435): alçak/yüksek engeller ve 3B harita."""

    enabled: bool = True
    serial: str = ""  # boş: ilk bulunan cihaz
    width: int = Field(424, ge=160, le=1280)
    height: int = Field(240, ge=120, le=720)
    # D435 renkli 848x480 ve derinlik 424x240'ta 30 kare/sn verir; engel için nokta bulutu yine
    # ~6 Hz üretilir (depth.PROCESS_PERIOD_S), artan yalnız ön görüşün akıcılığıdır.
    fps: int = Field(30, ge=5, le=60)
    color: bool = True  # sürüş ekranındaki ön görüş için renkli akış
    # Renkli akışın çözünürlüğü. D435'in desteklediği 16:9 kiplerinden biri olmalı; hepsi aynı
    # görüş açısını verir (yol çizgileri değişmez). Yüksek çözünürlük ağı ve işlemciyi biraz yorar.
    color_res: Literal["424x240", "640x360", "848x480", "1280x720"] = "848x480"
    x_m: float = Field(0.30, ge=-2, le=2)
    y_m: float = Field(0.0, ge=-2, le=2)
    z_m: float = Field(0.20, ge=0, le=3)
    pitch_deg: float = Field(0.0, ge=-60, le=60)  # + aşağı bakar
    max_range_m: float = Field(4.0, gt=0.3, le=10.0)
    use_for_safety: bool = True
    use_for_map: bool = True


class CameraNode(_Section):
    id: str = Field(min_length=1, max_length=16, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=48)
    # pi: ağdaki Raspberry Pi kamera düğümü · jetson_csi: Jetson'daki CamArray kanalı
    kind: Literal["pi", "jetson_csi"] = "pi"
    # pi → "auto" (ağ duyurusundan bulunur) ya da http://adres:8080
    # jetson_csi → kanal numarası "1".."4"
    address: str = "auto"
    enabled: bool = True
    # Merceğin yerden yüksekliği (mm). Direk teleskopik olunca en alt konumdaki değer.
    height_mm: float = Field(500, ge=0, le=8000)
    # Robotun hangi yanına bakıyor.
    side: Literal["left", "right", "front"] = "left"
    rotation: Literal[0, 90, 180, 270] = 0
    # Görüntünün dikey açısı (derece, döndürme uygulandıktan sonra yukarı-aşağı). Kapsama planı
    # bununla kameranın rafın hangi yükseklik aralığını gördüğünü hesaplar. Ölçülüp girilmeli.
    vfov_deg: float = Field(49.5, ge=5, le=170)  # IMX519 stok 4,28 mm lens: 66° × 49,5°
    # Odak bu uzaklığa kilitlenir (m; mercek = 1/uzaklık diyoptri). 0: Pi kendi bilir (açılışta
    # bir kez otomatik odak ya da DEPOGOZ_FOCUS). Taramada sürekli otomatik odak hiç açılmaz:
    # hareket hâlinde odak arayan kamera kareyi bulandırır. Rafa uzaklığın biraz altı önerilir.
    focus_m: float = Field(0.0, ge=0, le=20)
    # Odağı sistem hesaplasın (yana bakan kamerada): rafa uzaklık (robotun ortasından) − (gövde
    # yarı genişliği − `edge_inset_m`) + etiketlerin ortalama derinliği (Tarama). Kapalıysa
    # `focus_m` kullanılır.
    focus_auto: bool = True
    # Merceğin, baktığı yandaki gövde kenarından içeride olduğu uzaklık (m). Kenardaysa 0.
    edge_inset_m: float = Field(0.0, ge=0, le=1.0)
    # Pozlama süresi (µs). 0: otomatik. Hareket hâlinde okumak için kısa tutulur (~1000–2000);
    # ışık yetmezse kazanç artırılır ya da LED aydınlatma eklenir.
    exposure_us: int = Field(0, ge=0, le=200_000)
    # Analog kazanç (pozlama elle verildiğinde). 0: Pi'nin son değeri.
    gain: float = Field(0.0, ge=0, le=16)
    # Kameranın yana bakıştan sapması (derece, + sola). Kodun hangi göze düştüğü bununla
    # hesaplanır (services/izdusum.py); rafa dik bakıyorsa 0. Ölçülüp girilmeli.
    yaw_offset_deg: float = Field(0.0, ge=-45, le=45)


def _default_cameras() -> list[CameraNode]:
    return [
        CameraNode(id=f"cam{i}", name=f"Kamera {i}", height_mm=h)
        for i, h in enumerate((250, 750, 1250, 1750), start=1)
    ]


class CameraSettings(_Section):
    nodes: list[CameraNode] = Field(default_factory=_default_cameras, max_length=12)
    # Pi düğümleriyle paylaşılan anahtar (düğümde DEPOGOZ_KEY). Boş: doğrulama yok.
    shared_key: str = Field("", max_length=128)
    discovery: bool = True
    preview_width: int = Field(960, ge=320, le=1920)
    preview_fps: int = Field(8, ge=1, le=30)

    @field_validator("nodes")
    @classmethod
    def _unique_ids(cls, nodes: list[CameraNode]) -> list[CameraNode]:
        ids = [n.id for n in nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("Kamera kimlikleri benzersiz olmalı")
        return nodes


# Okunabilecek barkod/kod türleri (zxing-cpp `BarcodeFormat` adları). Arayüzdeki seçenekler bunlar.
BARCODE_FORMATS = (
    "Code128",
    "QRCode",
    "EAN13",
    "EAN8",
    "UPCA",
    "UPCE",
    "ITF",
    "Code39",
    "Code93",
    "Codabar",
    "DataMatrix",
    "Aztec",
    "PDF417",
    "DataBar",
)


class ScanSettings(_Section):
    """Tarama: görüntü alma, kod çözme ve okunan kodun raf gözüne bağlanması."""

    # Etiketlerin raf ön kenarından ortalama ne kadar içeride olduğu (m): otomatik odak hesabı.
    label_depth_m: float = Field(0.10, ge=0, le=1.5)
    # Bir gözde hiç kod okunamazsa kamera bir kez otomatik odaklanıp yeniden çeker (içeride ya da
    # taşmış koli), sonra hesaplanan sabit odağa döner. Boş gözde ~1–2 sn kaybettirir.
    refocus_on_miss: bool = True

    # Okunacak kod türleri (K-022). Boş liste: bütün türler (zxing-cpp'nin varsayılanı). Yalnız
    # kendi etiketlerimizin türü açılırsa kolideki üretici barkodları (EAN-13, ITF-14) koli kodu
    # sanılmaz ve çözücü öteki türler için kareyi baştan taramaz. Raf adres etiketlerinin türü
    # de listede olmalı.
    barcode_formats: list[str] = Field(default_factory=list, max_length=len(BARCODE_FORMATS))
    # Kodun hangi göze ait olduğu nasıl bulunur:
    #   labels: aynı karede görülen raf adres etiketi (ör. A01-2-3 yazan QR)
    #   stock:  kodun stok listesinde kayıtlı olduğu göz
    #   auto:   önce etiket, yoksa stok listesi
    association: Literal["auto", "labels", "stock"] = "auto"
    # Adres etiketlerindeki önek (ör. "LOC:"). Boş: etiket doğrudan göz kodudur.
    location_label_prefix: str = Field("", max_length=16)
    # Koli kodu biçimi (düzenli ifade, kodun tamamı uymalı). Uymayan kodlar (kargo barkodu,
    # üretici barkodu, başka QR) koli sayılmaz: stokla karşılaştırılmaz, göze "yok sayıldı"
    # diye ayrı yazılır. Raf adres etiketleri bundan etkilenmez. Boş: her kod koli sayılır.
    item_code_pattern: str = Field(r"KL-\d+", max_length=128)
    # Aynı kodun iki okuması raf yüzünde bundan yakına düşerse aynı koli sayılır (m). KL numarası
    # ürünü gösterir (K-026): aynı üründen yan yana iki koli en az bir koli genişliği aralıklıdır.
    same_box_m: float = Field(0.15, ge=0.02, le=1.0)
    robust_decode: bool = True
    # Bundan bulanık kareler yeniden çekilir (Laplace varyansı). 0: denetim yok.
    min_sharpness: float = Field(0.0, ge=0, le=10000)
    retries: int = Field(1, ge=0, le=5)
    # Elle taramada kameraların çekim aralığı (sn).
    manual_interval_s: float = Field(2.0, ge=0.5, le=60)
    # Koridor taraması: rafın ön yüzüne hedef mesafe, adım boyu ve bekleme.
    rack_distance_m: float = Field(0.90, ge=0.3, le=3.0)
    # targeted: robot yavaşça ilerlerken kameraların önizlemesinde kod arar; yeni kod görünce
    #           durup tam çözünürlükte çeker (kod yoksa durmaz, kod kaçmaz).
    # step:     her `step_m` metrede bir durup çeker (eski kip).
    aisle_mode: Literal["targeted", "step"] = "targeted"
    step_m: float = Field(0.60, ge=0.1, le=3.0)
    settle_ms: int = Field(600, ge=0, le=5000)
    # Hedefli kip: arama hızı; bir önizleme sonucu gelmeden en çok bu kadar yol gidilir (kamera
    # takılırsa robot kör ilerlemesin); kod görülmese de en çok bu aralıkla bir çekim yapılır.
    creep_speed_mps: float = Field(0.15, ge=0.03, le=0.6)
    detect_max_travel_m: float = Field(0.12, ge=0.02, le=1.0)
    max_gap_m: float = Field(2.0, ge=0.3, le=20.0)
    max_aisle_length_m: float = Field(40.0, gt=1, le=500)
    # Tam tur (kayıtlı haritayla):
    # sweep:   rafın başına bir kez gider, sonra rafın önünden düz akar; her gözde (ve önizlemede
    #          yeni kod görünce) çeker. Hız `read_speed_mps` 0 ise kısa durur, değilse durmaz.
    # precise: her göze ayrı ayrı hassas yaklaşır (2 cm), durup çeker (yavaş, eski kip).
    tour_mode: Literal["sweep", "precise"] = "sweep"
    # Hareket halinde kodların hâlâ okunduğu en yüksek hız (m/s). 0: her gözde durup çeker.
    # Hız ölçümü görevi bulur; robotta ölçülmeden elle büyütülmemeli.
    read_speed_mps: float = Field(0.0, ge=0, le=0.6)
    # Akarak taramada gözün ortasına bu kadar yakınken çekilir (m).
    bay_tol_m: float = Field(0.05, ge=0.01, le=0.3)
    # Simülasyonda görünen koli sayısı sanal dünyadan alınır (ileride koli tespit modeli verecek).
    sim_box_count: bool = True

    @field_validator("item_code_pattern")
    @classmethod
    def _valid_pattern(cls, value: str) -> str:
        value = value.strip()
        try:
            re.compile(value)
        except re.error as e:
            raise ValueError(f"Koli kodu biçimi geçersiz: {e}") from e
        return value

    @field_validator("barcode_formats")
    @classmethod
    def _known_formats(cls, value: list[str]) -> list[str]:
        unknown = [f for f in value if f not in BARCODE_FORMATS]
        if unknown:
            raise ValueError(
                f"Bilinmeyen kod türü: {', '.join(unknown)} (geçerli: {', '.join(BARCODE_FORMATS)})"
            )
        return list(dict.fromkeys(value))  # tekrarları at, sırayı koru


# Robottaki kolun atanabilir tuşları (çubukların basılması L3/R3; çubuk hareketi ayrıdır) ve
# tuşlara atanabilen işler. Ok tuşları sürüş içindir, atanamaz.
PAD_BUTTONS = (
    "cross", "circle", "square", "triangle", "l1", "r1", "l2", "r2",
    "share", "options", "ps", "l3", "r3",
)  # fmt: skip
PAD_ACTIONS = (
    "deadman",  # basılı tutulunca hareket izni (ölü adam anahtarı) — zorunlu
    "estop",  # acil dur — zorunlu
    "estop_reset",  # acil duruşu kaldır
    "reset_modifier",  # basılıyken acil dur tuşu acil duruşu kaldırır (R1 + R2)
    "gear_up",  # yön seçici ileri yönde (GERİ → N → İLERİ)
    "gear_down",  # yön seçici geri yönde
    "speed_up",  # hız kademesi bir üst (Hassas → Normal → Hızlı)
    "speed_down",
    "view_toggle",  # ön görüntü renkli ↔ derinlik
)
DEFAULT_PAD_BINDINGS = {
    "deadman": "l1", "estop": "r2", "estop_reset": "options", "reset_modifier": "r1",
    "gear_up": "circle", "gear_down": "square", "speed_up": "triangle", "speed_down": "cross",
    "view_toggle": "l2",
}  # fmt: skip


class GamepadSettings(_Section):
    """Jetson'a bağlı oyun kolu (PS4 DualShock 4). Tarayıcıdaki kol ayrı çalışır."""

    enabled: bool = True
    device: str = "auto"  # ya da /dev/input/eventN
    # ds4: Linux oyun kolu düzeni (hid-sony / hid-playstation; Xbox kolları da buna uyar)
    # ds4_generic: özel sürücü yokken (hid-generic) DualShock 4'ün ham düzeni
    # auto: kolu okuyan çekirdek sürücüsüne göre seçilir (Jetson'da genelde ds4_generic)
    profile: Literal["auto", "ds4", "ds4_generic"] = "auto"
    deadzone: float = Field(0.12, ge=0, le=0.5)
    # 0: doğrusal, 1: tamamen kübik. Küçük hareketlerde hassasiyet için.
    expo: float = Field(0.45, ge=0, le=1)
    # Hareket için L1 basılı tutulmalı (ölü adam anahtarı).
    require_deadman: bool = True
    # L2 basılıyken hız bu orana düşer (hassas kip).
    precision_scale: float = Field(0.3, ge=0.05, le=1)
    # Hangi çubuk sürer (ileri-geri + dönüş). Öbür çubuğun hareketi kullanılmaz; çubuklara
    # basmak (L3/R3) tuş gibi atanabilir.
    drive_stick: Literal["left", "right"] = "left"
    # Ok tuşları klavyedeki W/A/S/D gibi sürer.
    dpad_drive: bool = True
    # İş → tuş. "" atanmamış demektir. Eksik işler varsayılanını alır (eski kayıtlar bozulmasın).
    bindings: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_PAD_BINDINGS))

    @field_validator("bindings")
    @classmethod
    def _check_bindings(cls, value: dict[str, str]) -> dict[str, str]:
        unknown = set(value) - set(PAD_ACTIONS)
        if unknown:
            raise ValueError(f"Bilinmeyen iş: {', '.join(sorted(unknown))}")
        out = {**DEFAULT_PAD_BINDINGS, **value}
        for button in out.values():
            if button and button not in PAD_BUTTONS:
                raise ValueError(f"Bilinmeyen tuş: {button}")
        for action in ("deadman", "estop"):
            if not out[action]:
                raise ValueError("Ölü adam tuşu ve acil dur bir tuşa atanmış olmalı.")
        used = [b for b in out.values() if b]
        if len(used) != len(set(used)):
            raise ValueError("Bir tuş yalnız bir işe atanabilir.")
        return out


class LocalizationSettings(_Section):
    """Konumlama: robotun depodaki yerini bilmesi. Gerçek robotta tam tur buna dayanır.

    Karar (K-013): konumlama ve gezinme ROS 2 ile yapılır (AMCL + Nav2; `robot/ros.py` ve
    `ros2/depogoz_ros`). Sunucunun içindeki parçacık süzgeci (`robot/localization.py`) ROS'un
    kurulu olmadığı geliştirme bilgisayarlarında denemek için yedek olarak durur."""

    # ros: map→odom dönüşümü ROS 2'den (AMCL) gelir; tam turda yolu Nav2 sürer.
    # builtin: sunucunun içindeki parçacık süzgeci (yedek; ROS gerekmez, Nav2 yok).
    # off: konum yalnız odometriden tahmin edilir (kayar).
    mode: Literal["ros", "builtin", "off"] = "ros"
    # Deponun genişlik × uzunluk dikdörtgeni dış duvar olarak haritaya katılsın mı? Girilen
    # ölçüler gerçek duvarlara karşılık gelmiyorsa (rafların durduğu alan odadan küçükse) kapatın.
    use_walls: bool = True
    # Aşağıdaki süzgeç ayarları yalnız "builtin" kipinde kullanılır.
    particles: int = Field(400, ge=100, le=3000)
    # Her turdan kullanılan ışın sayısı (eşit aralıklı).
    beams: int = Field(72, ge=16, le=360)
    # Ölçüm ile harita arasında hoş görülen sapma (m): düzenin giriş hatası + sensör gürültüsü.
    hit_sigma_m: float = Field(0.08, ge=0.02, le=0.5)
    # Bir tarama noktası haritadaki yüzeye bundan yakınsa "uyuyor" sayılır.
    match_distance_m: float = Field(0.15, ge=0.03, le=1.0)
    # Konumun güvenilir sayılması için noktaların en az bu oranı haritaya uymalı.
    min_match: float = Field(0.5, ge=0.1, le=0.95)
    # Güvenilir sayılan en büyük belirsizlik (her iki kipte: AMCL'nin bildirdiği ya da
    # süzgecin parçacık dağılımı).
    max_sigma_xy_m: float = Field(0.25, ge=0.02, le=2.0)
    max_sigma_yaw_deg: float = Field(8.0, ge=0.5, le=45)
    # Tarama haritayla (ya da AMCL'nin belirsizliği eşikle) bu kadar süre tutmazsa konum
    # güvenilmez sayılır. Kısa süreli sapmalar (dönüş anları) görevi durdurmasın diye.
    lost_after_s: float = Field(2.0, ge=0.2, le=30)
    # Haritayla eşleşen tarama olmadan (açık alan) en çok bu kadar yol gidilir.
    max_blind_m: float = Field(2.0, ge=0.2, le=20)
    # Başlangıç konumunun (son kayıt ya da "Konumu ayarla") çevresindeki arama genişliği.
    init_sigma_xy_m: float = Field(0.30, ge=0.02, le=2.0)
    init_sigma_yaw_deg: float = Field(10.0, ge=0.5, le=60)
    # Gerçek robotta tam tur. Konumlama sahada doğrulanana kadar kapalı kalmalı.
    allow_real_tour: bool = False
    # Simülasyonda da gerçek konumu kullanma: sanal robotun tekerleri kayar, konum gerçek
    # robottaki gibi komuttan tahmin edilip LiDAR ile düzeltilir (konumlamayı denemek için).
    sim_realistic: bool = False


class SecuritySettings(_Section):
    session_idle_minutes: int = Field(720, ge=5, le=60 * 24 * 30)
    session_max_days: int = Field(30, ge=1, le=365)
    password_min_length: int = Field(8, ge=6, le=64)
    login_max_attempts: int = Field(5, ge=2, le=50)
    lockout_seconds: int = Field(60, ge=5, le=3600)


SECTIONS: dict[str, type[_Section]] = {
    "general": GeneralSettings,
    "robot": RobotSettings,
    "safety": SafetySettings,
    "lidar": LidarSettings,
    "depth": DepthSettings,
    "cameras": CameraSettings,
    "scan": ScanSettings,
    "gamepad": GamepadSettings,
    "localization": LocalizationSettings,
    "security": SecuritySettings,
}

# Yanıtta maskelenen alanlar (yönetici olmayanlara gösterilmez).
SECRET_FIELDS: dict[str, set[str]] = {"cameras": {"shared_key"}}

Listener = Callable[[str], None]


def _tolerant(model: type[_Section], data: dict[str, Any]) -> _Section:
    """Geçersiz alanları atıp varsayılanla doldurarak modeli kurar."""
    data = dict(data)
    for _ in range(len(data) + 1):
        try:
            return model.model_validate(data)
        except ValidationError as e:
            bad = {str(err["loc"][0]) for err in e.errors() if err["loc"]}
            if not bad & set(data):
                break
            for k in bad:
                data.pop(k, None)
    return model()


class SettingsStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cache: dict[str, _Section] = {}
        self._listeners: list[Listener] = []

    # --- okuma ---------------------------------------------------------------------------

    def get(self, section: str) -> _Section:
        model = SECTIONS[section]
        with self._lock:
            hit = self._cache.get(section)
            if hit is not None:
                return hit
            with SessionLocal() as session:
                row = session.get(Setting, section)
            value = _tolerant(model, row.value) if row is not None else model()
            self._cache[section] = value
            return value

    @property
    def general(self) -> GeneralSettings:
        return self.get("general")  # type: ignore[return-value]

    @property
    def robot(self) -> RobotSettings:
        return self.get("robot")  # type: ignore[return-value]

    @property
    def safety(self) -> SafetySettings:
        return self.get("safety")  # type: ignore[return-value]

    @property
    def lidar(self) -> LidarSettings:
        return self.get("lidar")  # type: ignore[return-value]

    @property
    def depth(self) -> DepthSettings:
        return self.get("depth")  # type: ignore[return-value]

    @property
    def cameras(self) -> CameraSettings:
        return self.get("cameras")  # type: ignore[return-value]

    @property
    def scan(self) -> ScanSettings:
        return self.get("scan")  # type: ignore[return-value]

    @property
    def gamepad(self) -> GamepadSettings:
        return self.get("gamepad")  # type: ignore[return-value]

    @property
    def localization(self) -> LocalizationSettings:
        return self.get("localization")  # type: ignore[return-value]

    @property
    def security(self) -> SecuritySettings:
        return self.get("security")  # type: ignore[return-value]

    @property
    def simulation(self) -> bool:
        """Etkin kip: ortam değişkeni verilmişse o, yoksa arayüzdeki ayar."""
        forced = get_settings().simulation
        return self.robot.simulation if forced is None else forced

    @property
    def simulation_locked(self) -> bool:
        return get_settings().simulation is not None

    def dump(self, *, reveal_secrets: bool = False) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for name in SECTIONS:
            data = self.get(name).model_dump(mode="json")
            if not reveal_secrets:
                for field in SECRET_FIELDS.get(name, ()):
                    if data.get(field):
                        data[field] = "••••••"
            out[name] = data
        return out

    def defaults(self, section: str) -> dict[str, Any]:
        return SECTIONS[section]().model_dump(mode="json")

    # --- yazma ---------------------------------------------------------------------------

    def update(self, section: str, patch: dict[str, Any], actor: str | None = None) -> dict:
        """Bölümü `patch` ile günceller. Geçersizse pydantic.ValidationError yükselir.

        Dönüş: değişen alanlar `{alan: [eski, yeni]}` (denetim kaydı için).
        """
        model = SECTIONS[section]
        with self._lock:
            current = self.get(section).model_dump(mode="json")
            merged = {**current, **patch}
            for field in SECRET_FIELDS.get(section, ()):  # maskeli değer geri geldiyse dokunma
                if isinstance(patch.get(field), str) and set(patch[field]) == {"•"}:
                    merged[field] = current.get(field, "")
            value = model.model_validate(merged)
            new = value.model_dump(mode="json")
            changes = {k: [current.get(k), v] for k, v in new.items() if current.get(k) != v}
            if not changes:
                return {}
            with SessionLocal() as session:
                row = session.get(Setting, section)
                if row is None:
                    row = Setting(key=section, value=new)
                    session.add(row)
                row.value = new
                row.updated_at = datetime.now(timezone.utc)
                row.updated_by = actor
                session.commit()
            self._cache[section] = value
            listeners = list(self._listeners)
        for fn in listeners:
            fn(section)
        for field in SECRET_FIELDS.get(section, ()):
            if field in changes:
                changes[field] = ["•", "•"]
        return changes

    def reset(self, section: str, actor: str | None = None) -> dict:
        return self.update(section, self.defaults(section), actor)

    def invalidate(self) -> None:
        with self._lock:
            self._cache.clear()

    def subscribe(self, fn: Listener) -> None:
        with self._lock:
            if fn not in self._listeners:
                self._listeners.append(fn)

    def unsubscribe(self, fn: Listener) -> None:
        with self._lock:
            if fn in self._listeners:
                self._listeners.remove(fn)


store = SettingsStore()
