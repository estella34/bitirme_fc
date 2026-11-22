"""Parola özeti, oturum belirteçleri ve giriş denemesi sınırlaması.

Bilinçli olarak yalnız standart kütüphane kullanılır (scrypt `hashlib` içinde): Jetson'da ek
derlenmiş paket gerekmez. Parametreler OWASP "Password Storage" önerisiyle uyumludur
(N=2^15, r=8, p=3). Özetin içinde parametreler de saklanır; maliyet artırılırsa eski özetler
bir sonraki başarılı girişte kendiliğinden yenilenir (`needs_rehash`).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time

from .config import get_settings

_R = 8
_P = 3
_DKLEN = 32
SESSION_COOKIE = "depogoz_oturum"
API_KEY_PREFIX = "dg_"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=_DKLEN,
        maxmem=256 * n * r + 1024 * 1024,  # OpenSSL'in varsayılan 32 MiB sınırı N=2^15'e yetmez
    )


def hash_password(password: str) -> str:
    n = get_settings().password_hash_n
    salt = secrets.token_bytes(16)
    return f"scrypt${n}${_R}${_P}${_b64(salt)}${_b64(_scrypt(password, salt, n, _R, _P))}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        calc = _scrypt(password, _unb64(salt), int(n), int(r), int(p))
        return hmac.compare_digest(calc, _unb64(digest))
    except (ValueError, TypeError):
        return False


def needs_rehash(stored: str) -> bool:
    try:
        _, n, r, p, _, _ = stored.split("$")
        return (int(n), int(r), int(p)) != (get_settings().password_hash_n, _R, _P)
    except ValueError:
        return True


# Kullanıcı yokken de aynı süre harcansın diye (zamanlamadan kullanıcı adı sızmasın).
_DUMMY_HASH: str | None = None


def burn_password_check(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(12))
    verify_password(password, _DUMMY_HASH)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_api_key() -> str:
    return API_KEY_PREFIX + secrets.token_urlsafe(30)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def canonical_username(raw: str) -> str:
    """Kullanıcı adının karşılaştırma biçimi: boşluklar kırpılır, küçük harfe çevrilir. Türkçe
    "İ" önce "i" yapılır (Python "İ".lower() → "i̇" verir ve "YENİ" ile "yeni" eşleşmezdi)."""
    return raw.strip().replace("İ", "i").lower()


def password_problem(password: str, username: str, min_length: int) -> str | None:
    """Parola kabul edilemiyorsa nedenini döndürür (Türkçe, kullanıcıya gösterilir).
    Tek kural uzunluk (Ayarlar → Güvenlik → En kısa parola, varsayılan 8); içerik serbest."""
    if len(password) < min_length:
        return f"Parola en az {min_length} karakter olmalı."
    if len(password) > 256:
        return "Parola en fazla 256 karakter olabilir."
    return None


class LoginThrottle:
    """Başarısız girişleri (kullanıcı adı + adres) sayar; sınır aşılınca geçici olarak kilitler.

    Kilit süresi her yeni hatada ikiye katlanır (en çok 15 dk). Süreç içi tutulur: sunucu
    yeniden başlarsa sıfırlanır; tek süreçli bu kurulum için yeterlidir.
    """

    MAX_LOCK_S = 900.0

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: dict[str, tuple[int, float]] = {}

    def locked_for(self, key: str) -> float:
        with self._lock:
            _, until = self._state.get(key, (0, 0.0))
        return max(0.0, until - time.monotonic())

    def fail(self, key: str, max_attempts: int, lock_s: float) -> float:
        """Hatalı girişi kaydeder; kilitlendiyse kalan süreyi (sn) döndürür."""
        with self._lock:
            count, _ = self._state.get(key, (0, 0.0))
            count += 1
            until = 0.0
            if count >= max_attempts:
                wait = min(self.MAX_LOCK_S, lock_s * 2 ** (count - max_attempts))
                until = time.monotonic() + wait
            self._state[key] = (count, until)
            if len(self._state) > 5000:  # bellek sınırı: en eski yarıyı at
                for k in list(self._state)[:2500]:
                    self._state.pop(k, None)
        return max(0.0, until - time.monotonic())

    def success(self, key: str) -> None:
        with self._lock:
            self._state.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._state.clear()


login_throttle = LoginThrottle()
