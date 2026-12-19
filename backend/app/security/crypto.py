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


class MasterKeyError(RuntimeError):
    """master.key has the wrong size."""


def _read_key(path: Path) -> bytes:
    key = path.read_bytes()
    if len(key) != KEY_SIZE:
        raise MasterKeyError("master.key geçersiz boyutta")
    return key


def load_or_create_master_key(data_dir: Path) -> bytes:
    """Return the master key, creating it on first use.

    Multi-process safe: the key is fully written to a private temp file and then
    hard-linked to master.key (atomic, fails if it exists), so a reader never
    sees a partial file and concurrent creators converge on a single key.
    """
    path = Path(data_dir) / "master.key"
    if path.exists():
        return _read_key(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".master.key.{os.getpid()}.{os.urandom(6).hex()}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(os.urandom(KEY_SIZE))
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError:
            pass  # another process won the race; use its key
        return _read_key(path)
    finally:
        tmp.unlink(missing_ok=True)


def _check_key(key: bytes) -> None:
    if len(key) != KEY_SIZE:
        raise ValueError(f"anahtar {KEY_SIZE} bayt olmalı")


def encrypt(key: bytes, plaintext: str) -> str:
    _check_key(key)
    nonce = os.urandom(NONCE_SIZE)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ct).decode("ascii")


def decrypt(key: bytes, token: str) -> str:
    _check_key(key)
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
