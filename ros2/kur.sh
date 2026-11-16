#!/usr/bin/env bash
# ROS 2 Humble + Nav2 + slam_toolbox kurulumu (Ubuntu 22.04: Jetson JetPack 6.x ya da WSL).
#
# Ne yapar:
#   1. ROS 2 apt deposunu ekler (anahtar ve kaynak listesi).
#   2. ros-base, Nav2'nin kullandığımız parçaları ve slam_toolbox'ı kurar (masaüstü, RViz ve
#      Gazebo KURULMAZ: Jetson'da yer ve bellek harcamasın).
#   3. colcon'u kurar.
#
# Ne YAPMAZ: çalışma alanını derlemez (bkz. ros2/README.md), servis kurmaz, .bashrc'ye yazmaz.
# Birden fazla kez çalıştırılabilir.
#
# Kullanım:
#   sudo bash ros2/kur.sh
#   sudo bash ros2/kur.sh --rviz     # + RViz (ekranı olan geliştirme bilgisayarı için)
set -euo pipefail

RVIZ=0
for arg in "$@"; do
    case "$arg" in
        --rviz) RVIZ=1 ;;
        -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
        *) echo "Bilinmeyen seçenek: $arg" >&2; exit 1 ;;
    esac
done

if [[ $(id -u) -ne 0 ]]; then
    echo "sudo ile çalıştırın." >&2
    exit 1
fi
. /etc/os-release
if [[ "${VERSION_CODENAME:-}" != "jammy" ]]; then
    echo "Bu betik Ubuntu 22.04 (jammy) içindir; ROS 2 Humble başka sürümde apt ile kurulmaz." >&2
    exit 1
fi

export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C  # Türkçe yerelde "i/İ" dönüşümü kurulum betiklerini bozabiliyor

apt-get update
apt-get install -y --no-install-recommends ca-certificates curl gnupg locales software-properties-common
locale-gen en_US.UTF-8 >/dev/null
add-apt-repository -y universe >/dev/null

KEY=/usr/share/keyrings/ros-archive-keyring.gpg
if [[ ! -s "$KEY" ]]; then
    curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o "$KEY"
fi
echo "deb [arch=$(dpkg --print-architecture) signed-by=$KEY] http://packages.ros.org/ros2/ubuntu jammy main" \
    > /etc/apt/sources.list.d/ros2.list
apt-get update

PKGS=(
    ros-humble-ros-base
    ros-humble-tf2-ros
    ros-humble-nav2-amcl
    ros-humble-nav2-map-server
    ros-humble-nav2-lifecycle-manager
    ros-humble-nav2-planner
    ros-humble-nav2-navfn-planner
    ros-humble-nav2-controller
    ros-humble-nav2-regulated-pure-pursuit-controller
    ros-humble-nav2-behaviors
    ros-humble-nav2-bt-navigator
    ros-humble-nav2-costmap-2d
    ros-humble-nav2-msgs
    ros-humble-slam-toolbox
    python3-colcon-common-extensions
)
if [[ $RVIZ -eq 1 ]]; then
    PKGS+=(ros-humble-rviz2 ros-humble-nav2-rviz-plugins)
fi
apt-get install -y --no-install-recommends "${PKGS[@]}"

echo
echo "Kuruldu. Sonraki adım (ros2/README.md):"
echo "  source /opt/ros/humble/setup.bash && cd ros2 && colcon build --symlink-install"
