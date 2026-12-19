import base64
import hashlib
import hmac
import ipaddress
from pathlib import Path
import re
import secrets
import socket
import time
from urllib.parse import urlparse


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32
    )
    return (
        f"scrypt$"
        f"{base64.urlsafe_b64encode(salt).decode('ascii')}$"
        f"{base64.urlsafe_b64encode(dk).decode('ascii')}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = base64.urlsafe_b64decode(parts[1].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    except Exception:
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected)
    )
    return hmac.compare_digest(actual, expected)


def new_session_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hex_hash)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_session_token(raw)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def load_or_create_secret_key(configured_key: str, data_dir: Path) -> bytes:
    if configured_key and configured_key.strip():
        return hashlib.sha256(configured_key.strip().encode("utf-8")).digest()
    key_file = data_dir / ".secret_key"
    data_dir.mkdir(parents=True, exist_ok=True)
    if key_file.is_file():
        raw = key_file.read_text(encoding="utf-8").strip()
        if raw:
            return hashlib.sha256(raw.encode("utf-8")).digest()
    generated = secrets.token_urlsafe(48)
    key_file.write_text(generated, encoding="utf-8")
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    return hashlib.sha256(generated.encode("utf-8")).digest()


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


class SecretBox:
    """Encrypt-then-MAC wrapper using Python stdlib (SHA256-CTR + HMAC-SHA256)."""

    def __init__(self, master_key: bytes) -> None:
        self._enc_key = hashlib.sha256(b"cc-v2md:enc:" + master_key).digest()
        self._mac_key = hashlib.sha256(b"cc-v2md:mac:" + master_key).digest()

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        data = plaintext.encode("utf-8")
        nonce = secrets.token_bytes(16)
        stream = _keystream(self._enc_key, nonce, len(data))
        ciphertext = bytes(a ^ b for a, b in zip(data, stream))
        tag = hmac.new(self._mac_key, nonce + ciphertext, hashlib.sha256).digest()
        payload = nonce + tag + ciphertext
        return "v1:" + base64.urlsafe_b64encode(payload).decode("ascii")

    def decrypt(self, token: str) -> str:
        if not token:
            return ""
        if not token.startswith("v1:"):
            return ""
        try:
            payload = base64.urlsafe_b64decode(token[3:].encode("ascii"))
        except Exception:
            return ""
        if len(payload) < 48:
            return ""
        nonce = payload[:16]
        tag = payload[16:48]
        ciphertext = payload[48:]
        expected = hmac.new(self._mac_key, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return ""
        stream = _keystream(self._enc_key, nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
        return plaintext.decode("utf-8", errors="ignore")


def mask_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}****{api_key[-4:]}"


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_base_url(url: str) -> str:
    cleaned = (url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Base URL 必须以 http:// 或 https:// 开头")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("Base URL 缺少有效域名")
    if host in ("localhost",) or host.endswith((".local", ".localhost", ".internal")):
        raise ValueError("不允许使用内网或本地地址作为 Base URL")

    try:
        ip_obj = ipaddress.ip_address(host)
        if _is_forbidden_ip(ip_obj):
            raise ValueError("不允许使用内网或本地 IP 作为 Base URL")
        return cleaned
    except ValueError as exc:
        if "不允许" in str(exc):
            raise

    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr = info[4][0]
            ip_obj = ipaddress.ip_address(addr)
            if _is_forbidden_ip(ip_obj):
                raise ValueError("Base URL 解析到了内网或保留 IP，已拒绝")
    except socket.gaierror:
        pass
    return cleaned


def parse_invite_codes(raw: str) -> frozenset[str]:
    return frozenset(code.strip() for code in (raw or "").split(",") if code.strip())


def validate_password_strength(password: str) -> None:
    """Require >= 8 chars with both uppercase and lowercase ASCII letters."""
    pw = password or ""
    if len(pw) < 8:
        raise ValueError("密码长度至少 8 位")
    if not re.search(r"[A-Z]", pw) or not re.search(r"[a-z]", pw):
        raise ValueError("密码必须同时包含大写字母和小写字母")


class CaptchaStore:
    """In-memory single-use SVG captcha store with TTL."""

    _ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    _COLORS = ("#b5382a", "#3d6478", "#4a6b4e", "#5b4a3a", "#8c2f24")

    def __init__(self, ttl_seconds: int = 300, max_items: int = 500) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_items = max_items
        self._items: dict[str, tuple[str, float]] = {}

    def _prune(self, now: float) -> None:
        expired = [k for k, (_, exp) in self._items.items() if exp < now]
        for k in expired:
            self._items.pop(k, None)
        if len(self._items) > self.max_items:
            oldest = sorted(self._items.items(), key=lambda kv: kv[1][1])[
                : len(self._items) - self.max_items
            ]
            for k, _ in oldest:
                self._items.pop(k, None)

    def create(self) -> tuple[str, str, str]:
        """Return (captcha_id, code, svg_markup)."""
        now = time.time()
        self._prune(now)
        captcha_id = secrets.token_urlsafe(12)
        code = "".join(secrets.choice(self._ALPHABET) for _ in range(4))
        self._items[captcha_id] = (code, now + self.ttl_seconds)
        return captcha_id, code, self._render_svg(code)

    def verify_and_consume(self, captcha_id: str, user_code: str) -> bool:
        cid = (captcha_id or "").strip()
        guess = (user_code or "").strip().upper()
        if not cid or not guess:
            return False
        now = time.time()
        self._prune(now)
        entry = self._items.pop(cid, None)
        if not entry:
            return False
        expected, exp = entry
        if exp < now:
            return False
        return hmac.compare_digest(guess, expected)

    def _render_svg(self, code: str) -> str:
        lines = []
        for _ in range(4):
            x1 = secrets.randbelow(110)
            y1 = secrets.randbelow(38)
            x2 = secrets.randbelow(110)
            y2 = secrets.randbelow(38)
            lines.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                f'stroke="#b5382a" stroke-opacity="0.24" stroke-width="1.2"/>'
            )
        dots = []
        for _ in range(14):
            cx = secrets.randbelow(106) + 2
            cy = secrets.randbelow(34) + 2
            dots.append(
                f'<circle cx="{cx}" cy="{cy}" r="1" fill="#635e54" opacity="0.32"/>'
            )
        chars = []
        for idx, ch in enumerate(code):
            x = 16 + idx * 23 + secrets.randbelow(4) - 2
            y = 26 + secrets.randbelow(5) - 2
            rot = secrets.randbelow(28) - 14
            color = self._COLORS[secrets.randbelow(len(self._COLORS))]
            chars.append(
                f'<text x="{x}" y="{y}" fill="{color}" '
                f'font-family="ui-monospace,Consolas,monospace" '
                f'font-size="22" font-weight="700" '
                f'transform="rotate({rot} {x} {y})">{ch}</text>'
            )
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="110" height="38" viewBox="0 0 110 38">'
            '<rect width="110" height="38" rx="6" fill="#f2ece0"/>'
            f'{"".join(lines)}{"".join(dots)}{"".join(chars)}'
            "</svg>"
        )
