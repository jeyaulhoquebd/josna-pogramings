"""বাংলা নাম → ইংরেজি অক্ষরের নাম (যেখানে শুধু ASCII চলে: MicroPython, এআই টুলের নাম)।

    to_ascii("যোগফল")       → "jogphol"
    to_ascii("মৌলিক_কিনা")  → "moulik_kina"

পুরো নিয়ম মেনে উচ্চারণ নয় — উদ্দেশ্য হলো পড়া যায় এমন, পাইথনে বৈধ, আর একই নামের জন্য
সবসময় একই ফল। পাশাপাশি দুটো আলাদা নাম একই হয়ে গেলে Names দিয়ে শেষে সংখ্যা জোড়া হয়।
"""

from __future__ import annotations

import keyword
import re
import unicodedata

_VOWELS = {"অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u", "ঋ": "ri", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou"}
_SIGNS = {"া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ৃ": "ri", "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou"}
_CONS = {
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng", "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh", "ঞ": "n",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n", "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "ph", "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
    "স": "s", "হ": "h", "ড়": "r", "ঢ়": "rh", "য়": "y", "ৎ": "t",
}
_OTHER = {"ং": "ng", "ঃ": "h", "ঁ": "", "্": "", "়": "", "‌": "", "‍": ""}
_DIGITS = {c: str(i) for i, c in enumerate("০১২৩৪৫৬৭৮৯")}


def to_ascii(name: str) -> str:
    text = unicodedata.normalize("NFC", name)
    out = []
    chars = list(text)
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _CONS:
            prev = chars[i - 1] if i else ""
            # য-ফলা (্য) → y, ব-ফলা (্ব) → w
            out.append("y" if ch == "য" and prev == "্" else "w" if ch == "ব" and prev == "্" else _CONS[ch])
            # ব্যঞ্জনের পরে কার, হসন্ত বা শব্দের শেষ না থাকলে সহজাত "অ" ধ্বনি
            if nxt and (nxt in _CONS or nxt in ("ং", "ঃ")):
                out.append("o")
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
        elif ch in _SIGNS:
            out.append(_SIGNS[ch])
        elif ch in _OTHER:
            out.append(_OTHER[ch])
        elif ch in _DIGITS:
            out.append(_DIGITS[ch])
        elif ch.isascii() and (ch.isalnum() or ch == "_"):
            out.append(ch)
        elif ch.isspace() or ch in "-.":
            out.append("_")
        else:
            out.append(f"u{ord(ch):x}")
    result = re.sub(r"_+", "_", "".join(out)) if out else "x"
    if not result or result[0].isdigit():
        result = "n" + result
    if keyword.iskeyword(result):
        result += "_"
    return result


class Names:
    """একই নথির ভিতরে প্রতিটি বাংলা নামকে আলাদা ASCII নাম দেয় (ধারাবাহিকভাবে)।"""

    def __init__(self, reserved=()):
        self.map: dict[str, str] = {}
        self.used = set(reserved)

    def get(self, name: str) -> str:
        if name.isascii():
            return name
        if name in self.map:
            return self.map[name]
        base = to_ascii(name)
        cand, n = base, 2
        while cand in self.used:
            cand = f"{base}{n}"
            n += 1
        self.used.add(cand)
        self.map[name] = cand
        return cand
