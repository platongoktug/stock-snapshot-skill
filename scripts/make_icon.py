#!/usr/bin/env python3
"""Draws the app icon (assets/icon.png and assets/icon.ico) with the standard library only:
a blue rounded square with three rising white bars. Run it again after changing the design."""
import os
import struct
import zlib

BLUE = (37, 125, 224)
WHITE = (255, 255, 255)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets")


def _inside_round_rect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def draw(size, ss=4):
    """RGBA rows, 4x supersampled for smooth edges. Coordinates are on a 0-1 canvas."""
    bars = [(0.24, 0.56), (0.43, 0.42), (0.62, 0.27)]  # (left, top); all end at 0.76
    rows = []
    for py in range(size):
        row = bytearray()
        for px in range(size):
            bg = fg = 0
            for sy in range(ss):
                for sx in range(ss):
                    x = (px + (sx + 0.5) / ss) / size
                    y = (py + (sy + 0.5) / ss) / size
                    if _inside_round_rect(x, y, 0.04, 0.04, 0.96, 0.96, 0.2):
                        bg += 1
                        if any(_inside_round_rect(x, y, l, t, l + 0.14, 0.76, 0.035) for l, t in bars):
                            fg += 1
            n = ss * ss
            if not bg:
                row += bytes((0, 0, 0, 0))
                continue
            a = fg / bg
            rgb = [round(BLUE[i] * (1 - a) + WHITE[i] * a) for i in range(3)]
            row += bytes(rgb + [round(255 * bg / n)])
        rows.append(bytes(row))
    return rows


def png(rows, size):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def ico(images):
    """ICO file with PNG-compressed entries (supported since Windows Vista)."""
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data
    return header + entries + blobs


def main():
    os.makedirs(OUT, exist_ok=True)
    images = [(s, png(draw(s), s)) for s in (256, 64, 48, 32, 16)]
    with open(os.path.join(OUT, "icon.png"), "wb") as fh:
        fh.write(images[0][1])
    with open(os.path.join(OUT, "icon.ico"), "wb") as fh:
        fh.write(ico(images))
    print("wrote assets/icon.png and assets/icon.ico")


if __name__ == "__main__":
    main()
