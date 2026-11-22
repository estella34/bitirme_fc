#!/usr/bin/env bash
# DepoGöz kamera düğümünü bir Raspberry Pi'ye kurar (Raspberry Pi OS Bookworm ya da Bullseye).
#
# Kullanım (Pi üzerinde, bu klasörde):
#   sudo ./kur.sh cam1                 # kimliği cam1 olan düğümü kur ve başlat
#   sudo ./kur.sh cam2 --key GIZLI     # Jetson'la paylaşılan anahtarı da ayarla
#   sudo ./kur.sh cam3 --overlay       # config.txt'ye IMX519 satırlarını da ekle (yeniden başlatma ister)
#   sudo ./kur.sh cam4 --hostname      # bilgisayar adını depogoz-cam4 yap
#   sudo ./kur.sh cam1 --hat-kanal 2   # kamera CamArray HAT'in RX2 girişinde (B0388 kiti)
#                                      # (--hat-yok: HAT ayarını kaldırır)
#
# Ne yapar:
#   1. python3-picamera2 paketini kurar
#   2. depogoz_cam.py dosyasını /opt/depogoz-cam altına koyar
#   3. /etc/default/depogoz-cam dosyasına kamera kimliğini (ve anahtarı) yazar
#   4. depogoz-cam servisini kurar ve açılışta başlayacak şekilde etkinleştirir
#   5. IMX519 için otomatik odaklı kamera ayar dosyasını (imx519_af.json) kurar: sistemin
#      kendi imx519.json'unda odak algoritması yok, mercek hiç oynamıyordu (22 Kasım)
#   6. Servis kullanıcısına yalnız `systemctl poweroff` için parolasız sudo izni verir:
#      Jetson kapanırken Pi'yi de düzgünce kapatır (/api/shutdown, Jetson'da depogoz pi-kapat)
#
# Ne YAPMAZ: Arducam'ın paketlerini kurmaz, sistemin libcamera dosyalarını değiştirmez,
# ağ ayarlarına dokunmaz. Birden fazla kez çalıştırılabilir.

set -euo pipefail

usage() { sed -n '2,23p' "$0"; exit "${1:-0}"; }

CAM_ID=""
KEY=""
HAT=""
OVERLAY=0
SET_HOSTNAME=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        cam[0-9]*) CAM_ID="$1" ;;
        --key) KEY="${2:?--key bir değer ister}"; shift ;;
        --hat-kanal)
            HAT="${2:?--hat-kanal 0..3 ister}"; shift
            [[ "$HAT" =~ ^[0-3]$ ]] || { echo "--hat-kanal 0, 1, 2 ya da 3 olmalı" >&2; exit 1; } ;;
        --hat-yok) HAT="-" ;;
        --overlay) OVERLAY=1 ;;
        --hostname) SET_HOSTNAME=1 ;;
        -h|--help) usage ;;
        *) echo "Bilinmeyen seçenek: $1" >&2; usage 1 ;;
    esac
    shift
done

[[ -n "$CAM_ID" ]] || { echo "Kamera kimliği gerekli (cam1, cam2, ...)." >&2; usage 1; }
[[ $EUID -eq 0 ]] || { echo "sudo ile çalıştırın: sudo ./kur.sh $CAM_ID" >&2; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"
RUN_USER="${SUDO_USER:-pi}"
id "$RUN_USER" >/dev/null 2>&1 || { echo "Kullanıcı bulunamadı: $RUN_USER (sudo ile kendi kullanıcınızdan çalıştırın)" >&2; exit 1; }
log() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }

if python3 -c "import picamera2, PIL" 2>/dev/null; then
    log "Paketler zaten kurulu (python3-picamera2, python3-pil)"
else
    log "Paketler kuruluyor (python3-picamera2)"
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-picamera2 python3-pil
fi

log "Ajan /opt/depogoz-cam altına kopyalanıyor"
install -D -m 755 "$HERE/depogoz_cam.py" /opt/depogoz-cam/depogoz_cam.py

# Otomatik odak: libcamera, LIBCAMERA_IPA_CONFIG_PATH'teki klasörde <ipa>/<sensör>.json'u
# sistemdekinden önce arar. Ortam değişkeniyle dosya vermek (LIBCAMERA_RPI_TUNING_FILE,
# LIBCAMERA_RPI_VC4_TUNING_FILE) libcamera 0.7'de işe yaramadı. Pi 5'te klasör rpi/pisp olur;
# bu dosya yalnız Pi 3/4 (vc4) için ölçüldü.
AF_DIR=/opt/depogoz-cam/ipa
if [[ -f "$HERE/imx519_af.json" ]]; then
    log "Otomatik odaklı IMX519 ayar dosyası: $AF_DIR/rpi/vc4/imx519.json"
    install -D -m 644 "$HERE/imx519_af.json" "$AF_DIR/rpi/vc4/imx519.json"
fi

log "Ayar dosyası: /etc/default/depogoz-cam"
CONF=/etc/default/depogoz-cam
touch "$CONF"
chmod 640 "$CONF"            # anahtar içerebilir: yalnız root ve servis kullanıcısı okusun
chgrp "$RUN_USER" "$CONF" 2>/dev/null || true
set_conf() {  # set_conf ANAHTAR DEĞER: satır varsa değiştir, yoksa ekle (değer olduğu gibi yazılır)
    local rest
    rest="$(grep -v "^$1=" "$CONF" || true)"
    { [[ -n "$rest" ]] && printf '%s\n' "$rest"; printf '%s=%s\n' "$1" "$2"; } > "$CONF"
}
set_conf DEPOGOZ_CAM_ID "$CAM_ID"
[[ -n "$KEY" ]] && set_conf DEPOGOZ_KEY "$KEY"
grep -q "^DEPOGOZ_PORT=" "$CONF" || echo "DEPOGOZ_PORT=8080" >> "$CONF"
[[ -f "$AF_DIR/rpi/vc4/imx519.json" ]] && set_conf LIBCAMERA_IPA_CONFIG_PATH "$AF_DIR"
if [[ "$HAT" == "-" ]]; then
    set_conf DEPOGOZ_HAT_CHANNEL ""
elif [[ -n "$HAT" ]]; then
    set_conf DEPOGOZ_HAT_CHANNEL "$HAT"
fi

log "Kapatma izni: $RUN_USER yalnız 'systemctl poweroff' için parolasız sudo"
SUDOERS=/etc/sudoers.d/depogoz-cam
printf '# DepoGöz kamera düğümü: Jetson kapanırken Pi de kapansın (pi/kur.sh)\n%s ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff\n' "$RUN_USER" > "$SUDOERS.yeni"
chmod 440 "$SUDOERS.yeni"
if visudo -cf "$SUDOERS.yeni" >/dev/null; then
    mv "$SUDOERS.yeni" "$SUDOERS"
else
    rm -f "$SUDOERS.yeni"
    echo "Uyarı: sudoers denetimi başarısız, kapatma izni verilmedi" >&2
fi

log "Servis kuruluyor (kullanıcı: $RUN_USER)"
sed "s/^User=.*/User=$RUN_USER/" "$HERE/depogoz-cam.service" > /etc/systemd/system/depogoz-cam.service
usermod -aG video,i2c "$RUN_USER"
systemctl daemon-reload
systemctl enable depogoz-cam

if [[ $SET_HOSTNAME -eq 1 ]]; then
    log "Bilgisayar adı: depogoz-$CAM_ID"
    hostnamectl set-hostname "depogoz-$CAM_ID"
fi

REBOOT=0
if [[ $OVERLAY -eq 1 ]]; then
    BOOT=/boot/firmware/config.txt
    [[ -f "$BOOT" ]] || BOOT=/boot/config.txt
    log "Kamera ayarı: $BOOT (yedek: $BOOT.depogoz-yedek)"
    [[ -f "$BOOT.depogoz-yedek" ]] || cp "$BOOT" "$BOOT.depogoz-yedek"
    if grep -q "^camera_auto_detect=" "$BOOT"; then
        sed -i "s/^camera_auto_detect=.*/camera_auto_detect=0/" "$BOOT"
    else
        echo "camera_auto_detect=0" >> "$BOOT"
    fi
    if ! grep -q "^dtoverlay=imx519" "$BOOT"; then
        grep -q "^\[all\]" "$BOOT" || echo "[all]" >> "$BOOT"
        echo "dtoverlay=imx519" >> "$BOOT"
    fi
    REBOOT=1
fi

if [[ $REBOOT -eq 1 ]]; then
    log "Bitti. Kamera ayarının etkinleşmesi için yeniden başlatın: sudo reboot"
else
    systemctl restart depogoz-cam
    sleep 3
    systemctl --no-pager --lines=5 status depogoz-cam || true
    IP="$(hostname -I | awk '{print $1}')"
    log "Bitti. Denetim: tarayıcıda http://$IP:8080  ·  DepoGöz'de Cihazlar sayfasında $CAM_ID görünmeli"
fi
