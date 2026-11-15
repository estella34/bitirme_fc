#!/usr/bin/env bash
# surus.ino'yu bilgisayarda çalışacak şekilde derler (kartsız firmware testi için).
# Kullanım: ./build.sh <çıktı dosyası> [-DDRIVER_STYLE=2 -DMOTOR_CHANNELS=4 ...]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:?çıktı dosyası gerekli}"
shift || true
"${CXX:-c++}" -std=c++17 -O1 -Wall -Wextra -Wno-unused-function \
    -I "$here" -I "$here/../surus" \
    -DFIRMWARE_SKETCH="\"$here/../surus/surus.ino\"" \
    "$@" -x c++ "$here/main.cpp" -o "$out"
