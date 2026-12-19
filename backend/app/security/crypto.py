import base64
import binascii
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_SIZE = 32
NONCE_SIZE = 12


class DecryptionError(Exception):
    pass


def load_or_create_master_key(data_dir: Path) -> bytes:
    path = Path(data_dir) / "master.key"
    if path.exists():
        key = path.read_bytes()
        if len(key) != KEY_SIZE:
            raise RuntimeError("master.key geçersiz boyutta")
        return key
    key = os.urandom(KEY_SIZE)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    os.chmod(path, 0o600)
    return key


def encrypt(key: bytes, plaintext: str) -> str:
    nonce = os.urandom(NONCE_SIZE)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ct).decode("ascii")


def decrypt(key: bytes, token: str) -> str:
    try:
        raw = base64.b64decode(token, validate=True)
        if len(raw) <= NONCE_SIZE:
            raise DecryptionError("token çok kısa")
        return AESGCM(key).decrypt(raw[:NONCE_SIZE], raw[NONCE_SIZE:], None).decode("utf-8")
    except DecryptionError:
        raise
    except (InvalidTag, binascii.Error, ValueError, UnicodeDecodeError) as e:
        raise DecryptionError("çözülemedi") from e


def mask_secret(value: str) -> str:
    if len(value) >= 8:
        return "••••" + value[-4:]
    return "••••"
