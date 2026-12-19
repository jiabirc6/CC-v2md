import base64
import hashlib
import hmac
import ipaddress
from pathlib import Path
import secrets
import socket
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
