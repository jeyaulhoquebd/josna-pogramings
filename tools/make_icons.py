"""জোছনার লোগো তৈরি: রাতের আকাশে সোনালি চাঁদ আর একটি তারা।

চালান:  python tools/make_icons.py
তৈরি হয়:
  editors/vscode/images/icon.png          এক্সটেনশনের আইকন (১২৮×১২৮)
  editors/vscode/images/josna-dark.svg    .jn ফাইলের আইকন (ডার্ক থিম)
  editors/vscode/images/josna-light.svg   .jn ফাইলের আইকন (লাইট থিম)
  docs/logo.svg, docs/logo.png            README ও অন্যান্য জায়গার জন্য (২৫৬×২৫৬)

কোনো বাইরের লাইব্রেরি লাগে না: PNG টি সরাসরি zlib দিয়ে লেখা হয়।
"""

from __future__ import annotations

import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "editors", "vscode", "images")
DOCS = os.path.join(ROOT, "docs")

# নকশা ১২৮×১২৮ মাপে; অন্য মাপে আনুপাতিক
SKY_TOP = (12, 22, 54)
SKY_BOTTOM = (34, 58, 120)
GOLD_LIGHT = (255, 223, 120)
GOLD_DARK = (240, 168, 40)
MOON = ((60.0, 66.0), 40.0)          # পূর্ণ চাঁদের বৃত্ত
CUT = ((80.0, 50.0), 33.0)           # যে বৃত্ত কেটে বাঁকা চাঁদ হয়
STAR = ((88.0, 44.0), 15.0)          # ঝিকিমিকি তারা
SMALL_STARS = [((26, 26), 1.6), ((44, 16), 1.1), ((104, 86), 1.4), ((96, 108), 1.0),
               ((20, 98), 1.2), ((110, 22), 1.3), ((70, 112), 0.9)]
RADIUS = 26.0                        # কোণের গোলাই


def _in_round_rect(x, y, size, r):
    cx = min(max(x, r), size - r)
    cy = min(max(y, r), size - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _in_circle(x, y, c):
    (cx, cy), r = c
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _in_sparkle(x, y, c):
    (cx, cy), r = c
    dx, dy = abs(x - cx), abs(y - cy)
    return math.sqrt(dx) + math.sqrt(dy) <= math.sqrt(r)


def _mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _over(dst, src, alpha):
    """dst (r,g,b,a) এর উপর src রঙ alpha পরিমাণে বসাও।"""
    r, g, b, a = dst
    out_a = alpha + a * (1 - alpha)
    if out_a == 0:
        return (0, 0, 0, 0)
    mix = lambda s, d: (s * alpha + d * a * (1 - alpha)) / out_a  # noqa: E731
    return (mix(src[0], r), mix(src[1], g), mix(src[2], b), out_a)


def render(size: int, background: bool = True, ss: int = 4) -> list:
    scale = 128.0 / size
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    x = (px + (sx + 0.5) / ss) * scale
                    y = (py + (sy + 0.5) / ss) * scale
                    col = (0.0, 0.0, 0.0, 0.0)
                    if background and _in_round_rect(x, y, 128, RADIUS):
                        col = (*_mix(SKY_TOP, SKY_BOTTOM, y / 128), 1.0)
                        # চাঁদের চারপাশে হালকা আলো
                        d = math.hypot(x - MOON[0][0], y - MOON[0][1])
                        glow = max(0.0, 1 - (d - MOON[1]) / 26) if d > MOON[1] - 4 else 0.0
                        if glow:
                            col = _over(col, GOLD_LIGHT, 0.22 * glow * glow)
                        for c in SMALL_STARS:
                            if _in_circle(x, y, c):
                                col = _over(col, (255, 255, 255), 0.85)
                    if _in_circle(x, y, MOON) and not _in_circle(x, y, CUT):
                        t = min(1.0, max(0.0, (x + y - 40) / 140))
                        col = _over(col, _mix(GOLD_LIGHT, GOLD_DARK, t), 1.0)
                    if _in_sparkle(x, y, STAR):
                        col = _over(col, (255, 246, 214), 1.0)
                    a = col[3]
                    acc[0] += col[0] * a
                    acc[1] += col[1] * a
                    acc[2] += col[2] * a
                    acc[3] += a
            n = ss * ss
            alpha = acc[3] / n
            if alpha > 0:
                rgb = [acc[i] / acc[3] for i in range(3)]
            else:
                rgb = [0, 0, 0]
            row.append((*[int(round(v)) for v in rgb], int(round(alpha * 255))))
        rows.append(row)
    return rows


def write_png(path: str, rows) -> None:
    height, width = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in rows)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def png_bytes(rows) -> bytes:
    height, width = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in rows)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def write_ico(path: str, sizes=(16, 24, 32, 48, 64, 128, 256)) -> None:
    """উইন্ডোজের .ico ফাইল: প্রতিটি মাপের ছবি PNG হিসেবে ভিতরে (Windows Vista থেকে সমর্থিত)।"""
    images = [png_bytes(render(s, ss=6 if s <= 32 else 4)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for size, data in zip(sizes, images):
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as fh:
        fh.write(header + entries + b"".join(images))


def _sparkle_path(c, k=1.0):
    (cx, cy), r = c
    cx, cy, r = cx * k, cy * k, r * k
    return (f"M{cx:.2f} {cy - r:.2f} Q{cx:.2f} {cy:.2f} {cx + r:.2f} {cy:.2f} "
            f"Q{cx:.2f} {cy:.2f} {cx:.2f} {cy + r:.2f} Q{cx:.2f} {cy:.2f} {cx - r:.2f} {cy:.2f} "
            f"Q{cx:.2f} {cy:.2f} {cx:.2f} {cy - r:.2f}Z")


def logo_svg() -> str:
    stars = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" opacity=".85"/>' for (x, y), r in SMALL_STARS)
    (mx, my), mr = MOON
    (cx, cy), cr = CUT
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="256" height="256">
<title>জোছনা</title>
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="rgb{SKY_TOP}"/><stop offset="1" stop-color="rgb{SKY_BOTTOM}"/>
  </linearGradient>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0.15" stop-color="rgb{GOLD_LIGHT}"/><stop offset="1" stop-color="rgb{GOLD_DARK}"/>
  </linearGradient>
  <radialGradient id="glow" cx="{mx}" cy="{my}" r="{mr + 26}" gradientUnits="userSpaceOnUse">
    <stop offset="{(mr - 4) / (mr + 26):.3f}" stop-color="rgb{GOLD_LIGHT}" stop-opacity=".22"/>
    <stop offset="1" stop-color="rgb{GOLD_LIGHT}" stop-opacity="0"/>
  </radialGradient>
  <mask id="cut"><rect width="128" height="128" fill="#fff"/><circle cx="{cx}" cy="{cy}" r="{cr}" fill="#000"/></mask>
  <clipPath id="box"><rect width="128" height="128" rx="{RADIUS}"/></clipPath>
</defs>
<g clip-path="url(#box)">
  <rect width="128" height="128" fill="url(#sky)"/>
  <circle cx="{mx}" cy="{my}" r="{mr + 26}" fill="url(#glow)"/>
  {stars}
</g>
<circle cx="{mx}" cy="{my}" r="{mr}" fill="url(#gold)" mask="url(#cut)"/>
<path d="{_sparkle_path(STAR)}" fill="#fff6d6"/>
</svg>
"""


def file_icon_svg(moon: str, star: str) -> str:
    """ছোট ফাইল-আইকন: শুধু বাঁকা চাঁদ আর তারা, পটভূমি ছাড়া (১৬px এ পরিষ্কার দেখানোর জন্য)।"""
    k = 32 / 128
    # ছোট মাপে চাঁদটা একটু মোটা দেখাতে কাটার বৃত্ত সামান্য সরানো
    (mx, my), mr = (58.0, 68.0), 50.0
    (cx, cy), cr = (86.0, 44.0), 40.0
    spark = ((96.0, 34.0), 22.0)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="32" height="32">
<defs><mask id="c"><rect width="32" height="32" fill="#fff"/><circle cx="{cx * k:.2f}" cy="{cy * k:.2f}" r="{cr * k:.2f}" fill="#000"/></mask></defs>
<circle cx="{mx * k:.2f}" cy="{my * k:.2f}" r="{mr * k:.2f}" fill="{moon}" mask="url(#c)"/>
<path d="{_sparkle_path(spark, k)}" fill="{star}"/>
</svg>
"""


def main():
    os.makedirs(IMAGES, exist_ok=True)
    os.makedirs(DOCS, exist_ok=True)
    write_png(os.path.join(IMAGES, "icon.png"), render(128))
    write_png(os.path.join(DOCS, "logo.png"), render(256))
    with open(os.path.join(DOCS, "logo.svg"), "w", encoding="utf-8") as fh:
        fh.write(logo_svg())
    with open(os.path.join(IMAGES, "josna-dark.svg"), "w", encoding="utf-8") as fh:
        fh.write(file_icon_svg("#FFC93C", "#FFF1C2"))
    with open(os.path.join(IMAGES, "josna-light.svg"), "w", encoding="utf-8") as fh:
        fh.write(file_icon_svg("#D98E04", "#B86E00"))
    installer = os.path.join(ROOT, "installer")
    os.makedirs(installer, exist_ok=True)
    write_ico(os.path.join(installer, "josna.ico"))
    print("লোগো তৈরি হয়েছে:", IMAGES, DOCS, installer)


if __name__ == "__main__":
    main()
