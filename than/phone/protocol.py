"""How the PC and the phone talk. The Android side is android/app/src/main/java/.../link/Protocol.kt.

Both hold a 32-byte key that only ever travels as a QR code from screen to camera. Every message is
AES-256-GCM: [12-byte nonce][ciphertext and tag]. Over TCP a 4-byte big-endian length comes first.

The phone asks {"n": random, "after": id of the last news, "seen": the Claude state it knows, "wait": seconds}.
A waiting question is answered as soon as there is news or Claude's state differs from "seen". The answer
repeats "n", so an old answer can't be passed off as a new one. Anyone without the key gets no reply at all.
"""

from __future__ import annotations

import base64
import json
import os
from typing import Any
from urllib.parse import quote, urlencode

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PORT = 47821
KEY_BYTES = 32
NONCE_BYTES = 12
MAX_REQUEST = 1024
ASK, ANSWER, FIND, FOUND = b"than1 ask", b"than1 answer", b"than1 find", b"than1 found"


def new_key() -> bytes:
    return os.urandom(KEY_BYTES)


def seal(key: bytes, purpose: bytes, message: dict[str, Any]) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    text = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode()
    return nonce + AESGCM(key).encrypt(nonce, text, purpose)


def unseal(key: bytes, purpose: bytes, data: bytes) -> dict[str, Any] | None:
    """None for anything not sealed with this key for this purpose."""
    try:
        text = AESGCM(key).decrypt(data[:NONCE_BYTES], data[NONCE_BYTES:], purpose)
        message = json.loads(text)
    except (InvalidTag, ValueError, RecursionError):
        return None
    return message if isinstance(message, dict) else None


def pair_link(key: bytes, hosts: list[str], port: int, name: str) -> str:
    """What the QR code holds."""
    secret = base64.urlsafe_b64encode(key).decode().rstrip("=")
    query = {"k": secret, "h": ",".join(hosts), "p": port, "n": name}
    return f"than://pair?{urlencode(query, quote_via=quote)}"
