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


_block_words = None


def _block_starters() -> frozenset:
    """যেসব শব্দে শুরু হওয়া লাইনের শেষে কোলন বসে (যদি, নাহলে, প্রতিটি, কাজ, শ্রেণী …)।"""
    global _block_words
    if _block_words is None:
        from .keywords import KEYWORDS, PHRASES
        english = {"if", "elif", "else", "for", "while", "def", "class", "try", "except", "finally",
                   "with", "match", "case", "async"}
        words = set(english)
        words.update(bn for bn, en in KEYWORDS.items() if en in english)
        words.update(phrase[0] for phrase, en in PHRASES.items() if en in english)  # "না হলে" এর "না"
        _block_words = frozenset(words)
    return _block_words


def _continued(src: str, i: int) -> bool:
    """i অবস্থানের নতুন-লাইনের ঠিক আগে `\\` আছে কিনা (বাক্য পরের লাইনে চলছে)।"""
    k = i - 1
    while k >= 0 and src[k] in " \t\r":
        k -= 1
    return k >= 0 and src[k] == "\\"


def _visarga_is_colon(src: str, i: int, start: int | None = None) -> bool:
    """লাইনের শেষের বিসর্গ (পরে শুধু ফাঁকা বা মন্তব্য) যা আসলে কোলন — যেমন "যদি ক > ৫ঃ", "নাহলেঃ"।

    বিসর্গ বাংলা শব্দেরও শেষ অক্ষর হতে পারে (ক্রমশঃ, প্রায়শঃ)। তাই নামের গায়ে লাগা বিসর্গ শুধু তখনই
    কোলন, যখন লাইনটা ব্লক শুরু করে (যদি/নাহলে/প্রতিটি/কাজ …); নইলে `ফল = ক্রমশঃ` নষ্ট হয়ে যেত।
    start: বাক্যটা যেখানে শুরু (বন্ধনী বা `\\` দিয়ে কয়েক লাইনে ছড়ালে আগের লাইনে); না দিলে এই লাইনের শুরু।
    """
    j = i + 1
    n = len(src)
    while j < n and src[j] in " \t":
        j += 1
    if not (j >= n or src[j] in "\n\r#"):
        return False
    from .translator import _clean, _is_ident_part, _is_ident_start
    k = i
    while k > 0 and _is_ident_part(src[k - 1]):
        k -= 1
    if k == i or not _is_ident_start(src[k]):
        return True  # বন্ধনী, সংখ্যা বা ফাঁকার পরে: নামের অংশ হতে পারে না
    if start is None:
        start = src.rfind("\n", 0, i) + 1
    head = src[start:i].lstrip(" \t\r\n")
    m = 0
    while m < len(head) and _is_ident_part(head[m]):
        m += 1
    return _clean(head[:m]) in _block_starters()


def normalize(src: str):
    """(ঠিক করা কোড, [(অবস্থান, আগের, পরের), …])। কিছু না বদলালে মূল লেখাই ফেরত।"""
    if not any(c in src for c in DOUBLE + SINGLE + VISARGA + "".join(_SIMPLE)):
        return src, []
    out = list(src)
    fixes = []
    i, n = 0, len(src)
    depth = 0   # খোলা বন্ধনীর সংখ্যা
    lstart = 0  # এখনকার বাক্য (logical line) কোথায় শুরু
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
                end = i + 3
                while end < n and not src.startswith(straight * 3, end):
                    end += 2 if src[end] == "\\" else 1  # \\""" লেখার শেষ নয়
                i = min(n, end + 3)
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
            i = j if j < n and src[j] == "\n" else j + 1  # বন্ধ না হওয়া লেখা: নতুন-লাইনটা নিচে ধরা হবে
            continue
        if ch in _SIMPLE:
            out[i] = _SIMPLE[ch]
            fixes.append((i, ch, _SIMPLE[ch]))
        elif ch == VISARGA and _visarga_is_colon(src, i, lstart):
            out[i] = ":"
            fixes.append((i, ch, ":"))
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "\n" and depth == 0 and not _continued(src, i):
            lstart = i + 1
        i += 1
    return ("".join(out), fixes) if fixes else (src, [])


def describe(fixes) -> str:
    """এডিটরে দেখানোর মতো ছোট বার্তা।"""
    names = {"“": "বাঁকা উদ্ধৃতিচিহ্ন", "”": "বাঁকা উদ্ধৃতিচিহ্ন", "‘": "বাঁকা উদ্ধৃতিচিহ্ন", "’": "বাঁকা উদ্ধৃতিচিহ্ন",
             "ঃ": "বিসর্গকে কোলন", "×": "গুণের চিহ্ন", "÷": "ভাগের চিহ্ন", "–": "লম্বা ড্যাশ", "—": "লম্বা ড্যাশ"}
    kinds = sorted({names.get(a, "বিশেষ চিহ্ন") for _, a, _ in fixes})
    return "ঠিক করা হলো: " + ", ".join(kinds)
