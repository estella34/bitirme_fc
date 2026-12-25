#!/bin/zsh
# Mac'teki yeni kodu robota yükler (internet gerekmez; Mac, DepoGoz ağında olmalı).
#   araclar/jetsona_yukle.command
# Jetson'da elle değişiklik varsa ya da sürümler ayrıştıysa hiçbir şeyi ezmeden durur.
cd "${0:A:h}/.." || exit 1
ROBOT=${ROBOT:-depogoz_fc@depogoz.local}
SSH=(ssh -o ConnectTimeout=8)
dur() { echo "\nDURDU: $1"; exit 1 }

echo "1/4 Robota bağlanılıyor…"
eski=$($SSH $ROBOT 'git -C ~/bitirme rev-parse HEAD') || dur "Robota ulaşılamadı. Mac DepoGoz ağında mı, Jetson açık mı?"
yeni=$(git rev-parse HEAD)
git cat-file -e "$eski^{commit}" 2>/dev/null || dur "Robotta Mac'te olmayan bir sürüm var ($eski)."
git merge-base --is-ancestor $eski $yeni || dur "Robottaki sürüm bu daldan ayrılmış ($eski)."
[[ -f web/dist/index.html ]] || dur "web/dist yok; önce arayüz derlenmeli."

echo "2/4 Kod gönderiliyor…"
if [[ $eski != $yeni ]]; then
  paket=$(mktemp -d)/kod.bundle
  git bundle create $paket $eski..HEAD 2>/dev/null || dur "Paket hazırlanamadı."
  scp -q -o ConnectTimeout=8 $paket $ROBOT:/tmp/depogoz-kod.bundle || dur "Paket gönderilemedi."
  $SSH $ROBOT 'cd ~/bitirme && git fetch -q /tmp/depogoz-kod.bundle HEAD && git merge -q --ff-only FETCH_HEAD' || dur "Robotta kod güncellenemedi."
fi

echo "3/4 Arayüz gönderiliyor…"
rsync -a -e "$SSH" --exclude index.html web/dist/ $ROBOT:bitirme/web/dist/ &&
  rsync -a -e "$SSH" web/dist/index.html $ROBOT:bitirme/web/dist/ || dur "Arayüz gönderilemedi."

if git diff --quiet $eski $yeni -- backend; then
  echo "4/4 Sunucu kodu değişmemiş, yeniden başlatmak gerekmiyor."
else
  echo "4/4 Sunucu yeniden başlatılıyor (Jetson parolası istenir; robot dururken yapın)…"
  $SSH -t $ROBOT 'sudo systemctl restart depogoz' || dur "Sunucu yeniden başlatılamadı."
fi
echo "\nTamam: robotta $(git log -1 --format='%h %s'). Açık sayfaları yenileyin."
