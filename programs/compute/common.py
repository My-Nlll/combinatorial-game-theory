"""Paths and order-matrix primitives used by the enumeration."""
from __future__ import annotations
import json
import struct
from pathlib import Path
from typing import Any, Iterable

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
ROOT = PACKAGE_ROOT if (PACKAGE_ROOT / "data/storage/inputs/g3_order.bin").is_file() else PACKAGE_ROOT.parent
DATA = ROOT / "data" if ROOT == PACKAGE_ROOT else ROOT / "evidence/data"
INTERFACE, INFO, STORAGE = DATA / "interface", DATA / "info", DATA / "storage"
N = 1474
RELATIONS_WITH_DIAGONAL = 654647


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def iter_bits(mask: int) -> Iterable[int]:
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def read_order(path: Path) -> tuple[list[int], list[int]]:
    raw = path.read_bytes()
    if raw[:8] != b"UB9ORD01":
        raise ValueError(f"bad order magic: {path}")
    n, row_bytes = struct.unpack_from("<II", raw, 8)
    if n != N or row_bytes != (n + 7) // 8:
        raise ValueError("unexpected order dimensions")
    if len(raw) != 16 + n * row_bytes:
        raise ValueError("unexpected order byte length")
    down = [
        int.from_bytes(raw[16 + q * row_bytes : 16 + (q + 1) * row_bytes], "little")
        for q in range(n)
    ]
    if sum(mask.bit_count() for mask in down) != RELATIONS_WITH_DIAGONAL:
        raise ValueError("order relation census mismatch")
    if any(not (mask >> q) & 1 for q, mask in enumerate(down)):
        raise ValueError("order diagonal missing")
    up = [0] * n
    for upper, mask in enumerate(down):
        for lower in iter_bits(mask):
            up[lower] |= 1 << upper
    return down, up
