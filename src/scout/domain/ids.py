"""Prefixed, sortable ULID-like identifiers."""

from __future__ import annotations

import secrets
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode(value: int, length: int) -> str:
    chars: list[str] = []
    for _ in range(length):
        chars.append(_ALPHABET[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def ulid() -> str:
    """26-character Crockford-base32 ULID (millisecond time + randomness)."""

    millis = int(time.time() * 1000)
    random_part = secrets.randbits(80)
    return _encode(millis, 10) + _encode(random_part, 16)


def new_id(prefix: str) -> str:
    cleaned = "".join(ch for ch in prefix.lower() if ch.isalnum() or ch == "_") or "id"
    return f"{cleaned}_{ulid()}"


def demo_id(prefix: str, name: str) -> str:
    return f"demo_{prefix}_{name}"
