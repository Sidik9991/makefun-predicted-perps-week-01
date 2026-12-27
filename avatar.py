#!/usr/bin/env python3
"""Generate avatar.png (512x512) with the stdlib only.

Motif: a fast strait current — deep indigo field, three bright current
arrows sweeping right and up (long momentum) over a counter-current band
(short momentum), one white foam dot. Deterministic pixels.
"""
import math
import struct
import zlib
from pathlib import Path

W = H = 512


def pixel(x: int, y: int) -> tuple[int, int, int]:
    t = y / H
    r, g, b = int(8 + 10 * t), int(16 + 26 * t), int(46 + 40 * t)
    # counter-current band near the bottom, sweeping left
    band = 430 + 16 * math.sin((x / W) * 6.28 * 1.5)
    if abs(y - band) < 7:
        return (255, 110, 90)
    # three current arrows: rising sine strokes with arrowheads
    for i, base in enumerate((150, 235, 320)):
        wave = base - 46 * (x / W) + 18 * math.sin((x / W) * 6.28 * 2 + i * 2.1)
        if 50 < x < 430 and abs(y - wave) < 8:
            return (64, 224, 208) if i != 1 else (255, 193, 37)
        head_y = base - 46 * (430 / W) + 18 * math.sin(6.28 * 2 * (430 / W) + i * 2.1)
        if 430 <= x < 472 and abs(y - head_y) < (472 - x) * 0.55:
            return (64, 224, 208) if i != 1 else (255, 193, 37)
    # foam dot riding the middle current
    if (x - 128) ** 2 + (y - 208) ** 2 < 17 ** 2:
        return (240, 248, 255)
    if (x * 73856093 ^ y * 19349663) % 991 < 2 and y < 130:
        return (180, 210, 255)
    return (r, g, b)


def chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def main() -> int:
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            raw.extend(pixel(x, y))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    out = Path(__file__).resolve().parent / "avatar.png"
    out.write_bytes(png)
    print(f"wrote {out.name} {len(png)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
