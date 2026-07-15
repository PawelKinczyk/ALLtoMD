"""Lightweight API key encryption using XOR + base64 (stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import platform


def _machine_key() -> bytes:
    """Derive a 32-byte key from machine identity."""
    raw = platform.node() or "alltomd"
    return hashlib.sha256(raw.encode()).digest()


def encrypt_api_key(plain: str) -> str:
    """Encrypt API key with XOR + base64. Returns 'v1:<base64>'."""
    key = _machine_key()
    plain_bytes = plain.encode("utf-8")
    encrypted = bytes(p ^ key[i % len(key)] for i, p in enumerate(plain_bytes))
    return "v1:" + base64.urlsafe_b64encode(encrypted).decode()


def decrypt_api_key(encrypted: str) -> str:
    """Decrypt API key. Handles legacy plaintext (no 'v1:' prefix)."""
    if not encrypted.startswith("v1:"):
        return encrypted  # legacy plain text — backward compatible
    encrypted_bytes = base64.urlsafe_b64decode(encrypted[3:])
    key = _machine_key()
    decrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(encrypted_bytes))
    return decrypted.decode("utf-8")
