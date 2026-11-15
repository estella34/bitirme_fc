#!/usr/bin/env bash
# Test IP'sini Ethernet'e yazar. Geri alınabilir; mevcut bağlantı profillerine dokunmaz.
# Varsayılan ağ geçidi eklemez, Wi-Fi yönetim bağlantısı ve internet olduğu gibi kalır.
#
# Kullanım:
#   sudo bash ag_kur.sh pi1 tek_ag          # pi1'e tek_ag profilinin IP'sini ver
#   sudo bash ag_kur.sh pi4 nat             # profil değiştirmek için de aynısı
#   sudo bash ag_kur.sh geri                # test ayarını kaldır
#   bash ag_kur.sh --kuru pi1 tek_ag        # uygulamadan, yapılacakları göster
#   ... --arayuz eth0                       # arayüzü elle seç
set -euo pipefail

BURASI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BAGLANTI="depogoz-test"
ISARET="# depogoz-ag-testi"
DHCPCD_DOSYA="${DHCPCD_DOSYA:-/etc/dhcpcd.conf}"
KURU=0
ARAYUZ=""
ARG=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --kuru) KURU=1 ;;
        --arayuz) ARAYUZ="$2"; shift ;;
        -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
        *) ARG+=("$1") ;;
    esac
    shift
done

yap() {
    echo "+ $*"
    if [[ $KURU -eq 0 ]]; then "$@"; fi
}

if [[ $KURU -eq 0 && $(id -u) -ne 0 ]]; then
    echo "sudo ile çalıştırın (ya da --kuru ile önizleyin)." >&2
    exit 1
fi

ethernet_bul() {
    local yol
    for yol in /sys/class/net/*; do
        [[ -e "$yol/device" && ! -e "$yol/wireless" ]] || continue
        [[ "$(cat "$yol/type" 2>/dev/null)" == "1" ]] || continue
        basename "$yol"
        return 0
    done
    return 1
}

nm_var() {
    command -v nmcli >/dev/null && [[ "$(nmcli -t -f RUNNING general 2>/dev/null)" == "running" ]]
}

baglanti_var() {
    nmcli -t -f NAME connection show | grep -qx "$BAGLANTI"
}

dhcpcd_temizle() {
    if [[ -f "$DHCPCD_DOSYA" ]] && grep -q "$ISARET" "$DHCPCD_DOSYA"; then
        yap sed -i "/$ISARET baslangic/,/$ISARET bitis/d" "$DHCPCD_DOSYA"
    fi
}

if [[ "${ARG[0]:-}" == "geri" ]]; then
    if nm_var; then
        if baglanti_var; then
            yap nmcli connection delete "$BAGLANTI"
        else
            echo "Silinecek '$BAGLANTI' bağlantısı yok."
        fi
    else
        dhcpcd_temizle
        yap systemctl restart dhcpcd
    fi
    exit 0
fi

if [[ ${#ARG[@]} -ne 2 ]]; then
    sed -n '2,10p' "$0" >&2
    exit 1
fi
CIHAZ="${ARG[0]}"
PROFIL="${ARG[1]}"

mapfile -t VERI < <(python3 - "$BURASI/ag_ayar.json" "$PROFIL" "$CIHAZ" <<'PY'
import json, sys
ayar = json.load(open(sys.argv[1], encoding="utf-8"))
p = ayar["profiller"].get(sys.argv[2])
if not p:
    sys.exit("Profil yok: " + sys.argv[2] + " (seçenekler: " + ", ".join(ayar["profiller"]) + ")")
if sys.argv[3] not in p["cihazlar"]:
    sys.exit("Cihaz yok: " + sys.argv[3] + " (seçenekler: " + ", ".join(p["cihazlar"]) + ")")
print(p["cihazlar"][sys.argv[3]])
for r in p["rotalar"].get(sys.argv[3], []):
    print(r)
PY
)
[[ ${#VERI[@]} -ge 1 ]] || exit 1
IP="${VERI[0]}"
ROTALAR=("${VERI[@]:1}")

[[ -n "$ARAYUZ" ]] || ARAYUZ="$(ethernet_bul)" || { echo "Ethernet bulunamadı; --arayuz verin." >&2; exit 1; }
ROTA_METNI="$(IFS=,; echo "${ROTALAR[*]:-}")"
echo "Cihaz=$CIHAZ profil=$PROFIL arayüz=$ARAYUZ ip=$IP/24 rota=${ROTA_METNI:-yok}"

if nm_var; then
    if baglanti_var; then
        yap nmcli connection delete "$BAGLANTI"
    fi
    yap nmcli connection add type ethernet con-name "$BAGLANTI" ifname "$ARAYUZ" \
        ipv4.method manual ipv4.addresses "$IP/24" ipv4.never-default yes \
        ipv4.routes "$ROTA_METNI" ipv6.method disabled \
        connection.autoconnect yes connection.autoconnect-priority 100
    yap nmcli connection up "$BAGLANTI"
else
    dhcpcd_temizle
    BLOK="$ISARET baslangic
interface $ARAYUZ
static ip_address=$IP/24
nogateway
$ISARET bitis"
    echo "+ $DHCPCD_DOSYA dosyasına eklenecek:"
    echo "$BLOK"
    if [[ $KURU -eq 0 ]]; then echo "$BLOK" >> "$DHCPCD_DOSYA"; fi
    yap systemctl restart dhcpcd
    for r in "${ROTALAR[@]:-}"; do
        [[ -n "$r" ]] || continue
        set -- $r
        yap ip route replace "$1" via "$2" dev "$ARAYUZ"
        echo "Not: bu rota yeniden başlatınca silinir (dhcpcd)."
    done
fi
echo "Tamam. Kontrol: ip -4 addr show $ARAYUZ"
