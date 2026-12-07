"""Draws the PrepPilot app icons (192 and 512 px PNG) with plain Python: no image libraries needed.

    python scripts/make_icons.py backend/app/static/m
"""
import math
import struct
import sys
import zlib
from pathlib import Path

BG = (14, 22, 33)
TEAL = (47, 191, 155)
INK = (232, 238, 244)


def inside_p(x: float, y: float) -> bool:
    """A bold letter P on a 0..1 square: a stem plus a bowl."""
    stem = 0.34 <= x <= 0.47 and 0.24 <= y <= 0.78
    cx, cy, ro, ri = 0.50, 0.42, 0.185, 0.085
    d = math.hypot(x - cx, y - cy)
    bowl = x >= cx and ri <= d <= ro
    cap = 0.47 <= x <= cx and (0.24 <= y <= 0.24 + (ro - ri) or 0.60 - (ro - ri) <= y <= 0.60) 
    return stem or bowl or cap


def pixel(x: float, y: float) -> tuple[int, int, int]:
    d = math.hypot(x - 0.5, y - 0.5)
    if inside_p(x, y):
        return INK
    if 0.40 <= d <= 0.45:  # teal ring
        return TEAL
    return BG


def png(size: int) -> bytes:
    rows = []
    ss = 3  # supersampling for smooth edges
    for j in range(size):
        row = bytearray([0])
        for i in range(size):
            acc = [0, 0, 0]
            for sj in range(ss):
                for si in range(ss):
                    c = pixel((i + (si + 0.5) / ss) / size, (j + (sj + 0.5) / ss) / size)
                    for k in range(3):
                        acc[k] += c[k]
            row += bytes(v // (ss * ss) for v in acc)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    for size in (192, 512):
        (out / f"icon-{size}.png").write_bytes(png(size))
        print("wrote", out / f"icon-{size}.png")
