#!/bin/zsh
# Çift tıklayın: robotun arayüzünü video kaydı yapılabilen adreste (localhost) açar.
# Bu pencere açık kaldıkça bağlantı sürer; robotun ağı koparsa kendisi yeniden bağlanır.
ROBOT=depogoz_fc@depogoz.local
echo "Robota bağlanılıyor… (Mac, DepoGoz ağında olmalı)"
acildi=
while true; do
  ssh -N -o ExitOnForwardFailure=yes -o ConnectTimeout=6 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 -L 8000:localhost:8000 $ROBOT &
  p=$!
  trap 'kill $p 2>/dev/null; exit' INT TERM HUP
  for i in {1..12}; do
    curl -s -m 1 -o /dev/null http://localhost:8000/api/health && break
    kill -0 $p 2>/dev/null || break
    sleep 0.5
  done
  if curl -s -m 2 -o /dev/null http://localhost:8000/api/health; then
    echo "Bağlandı: http://localhost:8000   Bu pencereyi kapatmayın."
    [[ -z $acildi ]] && open -a "Google Chrome" http://localhost:8000 && acildi=1
  fi
  wait $p
  echo "Bağlantı yok, yeniden deneniyor…"
  sleep 2
done
