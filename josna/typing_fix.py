"""বাংলা কিবোর্ডে টাইপ করার সাধারণ "ভুল" নিজে থেকে ঠিক করা।

অভ্র, বিজয়, মোবাইল কিবোর্ড বা Word থেকে কপি করলে এমন চিহ্ন আসে, যা দেখতে ঠিক কিন্তু
পাইথন চেনে না:

    দেখাও(”আমি”)          বাঁকা উদ্ধৃতিচিহ্ন “ ” „ ‟ ‘ ’   → " আর '
    যদি ক > ৫ঃ              লাইনের শেষে বিসর্গ (ঃ)          → :
    ফল = ক × খ ÷ ২         গুণ আর ভাগের চিহ্ন               → * আর /
    ক – খ                   লম্বা ড্যাশ – — −                → -
    (অদৃশ্য ফাঁকা)           নন-ব্রেকিং স্পেস                  → সাধারণ ফাঁকা

প্রতিটি বদল এক অক্ষরের বদলে এক অক্ষর, তাই লাইন আর কলাম নম্বর একই থাকে।
লেখার (স্ট্রিং) ভিতর আর মন্তব্যের ভিতর কিছুই বদলায় না।
"""

from __future__ import annotations

DOUBLE = "“”„‟〝〞＂"
SINGLE = "‘’‚‛＇"
_SIMPLE = {"×": "*", "÷": "/", "–": "-", "—": "-", "−": "-", " ": " ", " ": " ", " ": " "}
VISARGA = "ঃ"


def _visarga_is_colon(src: str, i: int) -> bool:
    """লাইনের শেষের বিসর্গ (পরে শুধু ফাঁকা বা মন্তব্য) — যেমন "যদি ক > ৫ঃ"।"""
    j = i + 1
    n = len(src)
    while j < n and src[j] in " \t":
        j += 1
    return j >= n or src[j] in "\n\r#"


def normalize(src: str):
    """(ঠিক করা কোড, [(অবস্থান, আগের, পরের), …])। কিছু না বদলালে মূল লেখাই ফেরত।"""
    if not any(c in src for c in DOUBLE + SINGLE + VISARGA + "".join(_SIMPLE)):
        return src, []
    out = list(src)
    fixes = []
    i, n = 0, len(src)
    while i < n:
        ch = src[i]
        if ch == "#":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if ch in "\"'" or ch in DOUBLE or ch in SINGLE:
            straight = '"' if ch in DOUBLE or ch == '"' else "'"
            family = DOUBLE + '"' if straight == '"' else SINGLE + "'"
            if ch != straight:
                out[i] = straight
                fixes.append((i, ch, straight))
            # তিন-উদ্ধৃতি (শুধু সোজা চিহ্নে)
            if ch == straight and src.startswith(straight * 3, i):
                end = src.find(straight * 3, i + 3)
                i = n if end < 0 else end + 3
                continue
            j = i + 1
            while j < n:
                c = src[j]
                if c == "\\":
                    j += 2
                    continue
                if c == "\n":
                    break
                # বাঁকা চিহ্নে শুরু হলে বাঁকা বা সোজা যেকোনোটায় শেষ; সোজায় শুরু হলে শুধু সোজায়
                if (ch == straight and c == straight) or (ch != straight and c in family):
                    if c != straight:
                        out[j] = straight
                        fixes.append((j, c, straight))
                    break
                j += 1
            i = j + 1
            continue
        if ch in _SIMPLE:
            out[i] = _SIMPLE[ch]
            fixes.append((i, ch, _SIMPLE[ch]))
        elif ch == VISARGA and _visarga_is_colon(src, i):
            out[i] = ":"
            fixes.append((i, ch, ":"))
        i += 1
    return ("".join(out), fixes) if fixes else (src, [])


def describe(fixes) -> str:
    """এডিটরে দেখানোর মতো ছোট বার্তা।"""
    names = {"“": "বাঁকা উদ্ধৃতিচিহ্ন", "”": "বাঁকা উদ্ধৃতিচিহ্ন", "‘": "বাঁকা উদ্ধৃতিচিহ্ন", "’": "বাঁকা উদ্ধৃতিচিহ্ন",
             "ঃ": "বিসর্গকে কোলন", "×": "গুণের চিহ্ন", "÷": "ভাগের চিহ্ন", "–": "লম্বা ড্যাশ", "—": "লম্বা ড্যাশ"}
    kinds = sorted({names.get(a, "বিশেষ চিহ্ন") for _, a, _ in fixes})
    return "ঠিক করা হলো: " + ", ".join(kinds)
