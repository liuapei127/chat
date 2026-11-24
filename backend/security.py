import base64
import hashlib
import hmac
import ipaddress
import os
import socket
from urllib.parse import urlparse

from cryptography.fernet import Fernet

from . import config


def _cipher():
    path = config.DATA / "encryption.key"
    try:
        with path.open("xb") as f:
            f.write(Fernet.generate_key())
        if os.name != "nt":
            path.chmod(0o600)
    except FileExistsError:
        pass
    return Fernet(path.read_bytes().strip())


CIPHER = _cipher()


def encrypt(value):
    return CIPHER.encrypt(value.encode()).decode() if value else ""


def decrypt(value):
    return CIPHER.decrypt(value.encode()).decode() if value else ""


def hash_password(value):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", value.encode(), salt, 600_000)
    return base64.b64encode(salt + digest).decode()


def verify_password(value, saved):
    try:
        raw = base64.b64decode(saved)
        actual = hashlib.pbkdf2_hmac("sha256", value.encode(), raw[:16], 600_000)
        return hmac.compare_digest(actual, raw[16:])
    except (ValueError, TypeError):
        return False


def validate_provider(value):
    parsed = urlparse(value)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("请输入完整的模型 API 地址，例如 https://api.example.com/v1")
    if config.ALLOW_PRIVATE:
        return value.rstrip("/")
    if parsed.scheme != "https":
        raise ValueError("云端模型地址需要使用 HTTPS")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("无法解析模型地址，请检查域名") from exc
    if any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("此服务未开放访问内网模型；本地使用可在 .env 中开启")
    return value.rstrip("/")
