"""OMEGA Forums logosunu 'Forums' yazısı olmadan 1024x1024 anti-aliased PNG olarak üretir."""

from __future__ import annotations

import math
import struct
import sys
import zlib
from pathlib import Path


def dist_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    denom = dx * dx + dy * dy
    if denom == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / denom))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def rounded_rect_sdf(px: float, py: float, cx: float, cy: float, hx: float, hy: float, r: float) -> float:
    qx = abs(px - cx) - (hx - r)
    qy = abs(py - cy) - (hy - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + chunk_type + data + struct.pack("!I", crc)


def render_omega_icon(out_path: Path, size: int = 1024) -> None:
    scale = 1000.0 / size
    # omega-forums-logo-white.svg geometrisi (FORUMS yazısı kaldırılıp dikeyde +90 ortalanmıştır)
    segments = [
        # Yatay ufuk çizgileri (stroke 16 -> yarı kalınlık 8)
        (40.0, 505.0, 215.0, 505.0, 8.0),
        (785.0, 505.0, 960.0, 505.0, 8.0),
        # Ana kum saati / kelebek geometrisi (stroke 24 -> yarı kalınlık 12)
        (325.0, 365.0, 325.0, 635.0, 12.0),
        (325.0, 635.0, 675.0, 365.0, 12.0),
        (675.0, 365.0, 675.0, 635.0, 12.0),
        (675.0, 635.0, 325.0, 365.0, 12.0),
        # İç alt çatı (chevron, stroke 22 -> yarı kalınlık 11)
        (434.0, 634.0, 500.0, 568.0, 11.0),
        (500.0, 568.0, 566.0, 634.0, 11.0),
    ]
    circles = [
        (268.0, 505.0, 22.0),
        (732.0, 505.0, 22.0),
    ]

    rows = bytearray()
    for y in range(size):
        rows.append(0)
        py = (y + 0.5) * scale
        for x in range(size):
            px = (x + 0.5) * scale

            # macOS yuvarlatılmış beyaz ikon tabanı (40..960, r=210)
            bg_d = rounded_rect_sdf(px, py, 500.0, 500.0, 460.0, 460.0, 210.0)
            if bg_d >= 1.5:
                rows.extend((0, 0, 0, 0))
                continue

            alpha_bg = max(0.0, min(1.0, 0.5 - bg_d / 1.5))

            # Siyah OMEGA sembolü SDF
            d_min = 9999.0
            for x1, y1, x2, y2, hw in segments:
                d = dist_segment(px, py, x1, y1, x2, y2) - hw
                if d < d_min:
                    d_min = d
            for cx, cy, rad in circles:
                d = math.hypot(px - cx, py - cy) - rad
                if d < d_min:
                    d_min = d

            ink = max(0.0, min(1.0, 0.5 - d_min / 1.4))
            val = int(round(255.0 * (1.0 - ink)))
            a = int(round(255.0 * alpha_bg))
            rows.extend((val, val, val, a))

    ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=6)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", idat)
        + png_chunk(b"IEND", b"")
    )
    out_path.write_bytes(png_bytes)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("omega_icon_1024.png")
    render_omega_icon(target)
