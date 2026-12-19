import base64
import os
import stat

import pytest

from app.security.crypto import (
    DecryptionError,
    decrypt,
    encrypt,
    load_or_create_master_key,
    mask_secret,
)


def test_master_key_created_once(tmp_path):
    k1 = load_or_create_master_key(tmp_path)
    k2 = load_or_create_master_key(tmp_path)
    assert len(k1) == 32
    assert k1 == k2
    path = tmp_path / "master.key"
    assert path.exists()
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_master_key_wrong_size_raises(tmp_path):
    (tmp_path / "master.key").write_bytes(b"short")
    with pytest.raises(RuntimeError):
        load_or_create_master_key(tmp_path)


def test_roundtrip(tmp_path):
    k = load_or_create_master_key(tmp_path)
    t1 = encrypt(k, "sk-ant-abc123")
    t2 = encrypt(k, "sk-ant-abc123")
    assert decrypt(k, t1) == "sk-ant-abc123"
    assert t1 != t2


def test_wrong_key_raises(tmp_path):
    k = load_or_create_master_key(tmp_path)
    token = encrypt(k, "gizli")
    with pytest.raises(DecryptionError):
        decrypt(os.urandom(32), token)


def test_tampered_token_raises(tmp_path):
    k = load_or_create_master_key(tmp_path)
    raw = bytearray(base64.b64decode(encrypt(k, "gizli")))
    raw[-1] ^= 0x01
    with pytest.raises(DecryptionError):
        decrypt(k, base64.b64encode(bytes(raw)).decode())


def test_garbage_token_raises(tmp_path):
    k = load_or_create_master_key(tmp_path)
    with pytest.raises(DecryptionError):
        decrypt(k, "not base64!!")


def test_mask_secret():
    assert mask_secret("sk-ant-api03-a3F9") == "••••a3F9"
    assert mask_secret("kisa") == "••••"


def test_master_key_concurrent_creation_single_winner(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=8) as ex:
        keys = list(ex.map(lambda _: load_or_create_master_key(tmp_path), range(16)))
    assert len(set(keys)) == 1
    assert (tmp_path / "master.key").read_bytes() == keys[0]
    assert [p.name for p in tmp_path.iterdir()] == ["master.key"]  # no temp files left


def test_master_key_never_partially_visible(tmp_path, monkeypatch):
    # The final path must appear only via an atomic link of a fully written file.
    seen = []
    real_link = os.link

    def spy(src, dst, *a, **kw):
        seen.append(len(open(src, "rb").read()))
        return real_link(src, dst, *a, **kw)

    monkeypatch.setattr(os, "link", spy)
    load_or_create_master_key(tmp_path)
    assert seen == [32]


def test_encrypt_decrypt_reject_wrong_size_key():
    with pytest.raises(ValueError, match="32"):
        encrypt(b"short", "x")
    with pytest.raises(ValueError, match="32"):
        decrypt(b"short", "AAAAAAAAAAAAAAAAAAAAAAAAAAAA")
