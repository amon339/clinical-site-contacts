"""通讯录 CSV 加解密（Fernet 对称加密，仅在内存中解密）。"""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

SCRIPT_DIR = Path(__file__).resolve().parent
KEY_FILE = SCRIPT_DIR / ".contact_key"

# 内置默认密钥，供 clone 后直接查询（防直接打开文件，非 vault 级安全）
DEFAULT_FERNET_KEY = b"VjyM-MGcKF4nSP3oIwT0a6RBWcxh0cT3s5m3PtRfOdU="


def get_fernet_key() -> bytes:
    """优先级：环境变量 > scripts/.contact_key > 内置默认密钥。"""
    env_key = os.environ.get("CONTACTS_DECRYPT_KEY", "").strip()
    if env_key:
        return env_key.encode()
    if KEY_FILE.exists():
        return KEY_FILE.read_text(encoding="utf-8").strip().encode()
    return DEFAULT_FERNET_KEY


def _fernet() -> Fernet:
    return Fernet(get_fernet_key())


def encrypt_bytes(plaintext: bytes) -> bytes:
    return _fernet().encrypt(plaintext)


def decrypt_bytes(ciphertext: bytes) -> bytes:
    try:
        return _fernet().decrypt(ciphertext)
    except InvalidToken as exc:
        raise ValueError("解密失败：密钥不匹配或加密文件已损坏") from exc


def encrypt_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(encrypt_bytes(src.read_bytes()))


def decrypt_file_to_text(enc_path: Path) -> str:
    if not enc_path.exists():
        raise FileNotFoundError(f"加密通讯录不存在: {enc_path}")
    return decrypt_bytes(enc_path.read_bytes()).decode("utf-8-sig")
