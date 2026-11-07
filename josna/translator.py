"""জোছনা ট্রান্সপাইলার: জোছনা সোর্স কোডকে পাইথন সোর্স কোডে রূপান্তর করে।

মূল নীতি: রূপান্তরের সময় নতুন লাইন কখনও যোগ বা বাদ হয় না। তাই পাইথন
যে লাইন নম্বরে ত্রুটি দেখায়, জোছনা ফাইলেও ঠিক সেই লাইনেই ত্রুটি।

যা রূপান্তর হয়:
* বাংলা কিওয়ার্ড (যদি → if, কাজ → def ...)
* বাংলা সংখ্যা (১২৩ → 123), শুধু সংখ্যার ভিতরে, লেখা (string) এর ভিতরে নয়
* দাঁড়ি (।) → ;   (বাক্যের শেষে ঐচ্ছিক)
* f-string এর {} এর ভিতরের কোড

যা অপরিবর্তিত থাকে: লেখা (string), মন্তব্য (comment), ইংরেজি পাইথন কোড।
"""

from __future__ import annotations

import linecache
import unicodedata

from .keywords import ALIASES, KEYWORDS, PHRASE_HEADS, PHRASE_MAX, PHRASES

_ZERO_WIDTH = {"‌", "‍"}  # ZWNJ, ZWJ — বাংলা টাইপিংয়ে প্রায়ই আসে
_DIGITS = set("0123456789০১২৩৪৫৬৭৮৯")
_BN_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_STRING_PREFIXES = {"r", "u", "b", "f", "br", "rb", "fr", "rf"}
_QUOTES = "'\""


def _is_ident_start(ch: str) -> bool:
    return ch == "_" or unicodedata.category(ch).startswith("L")


def _is_ident_part(ch: str) -> bool:
    if ch == "_" or ch in _ZERO_WIDTH:
        return True
    cat = unicodedata.category(ch)
    return cat[0] == "L" or cat in ("Mn", "Mc", "Nd", "Nl", "Pc")


def _clean(word: str) -> str:
    """শূন্য-প্রস্থ অক্ষর বাদ দিয়ে NFKC নরমালাইজ করে।"""
    return unicodedata.normalize("NFKC", "".join(c for c in word if c not in _ZERO_WIDTH))


def _string_end(src: str, i: int) -> int:
    """i অবস্থানের উদ্ধৃতিচিহ্ন থেকে শুরু হওয়া লেখার শেষের পরের অবস্থান।"""
    n = len(src)
    q = src[i]
    delim = q * 3 if src.startswith(q * 3, i) else q
    j = i + len(delim)
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if src.startswith(delim, j):
            return j + len(delim)
        if c == "\n" and len(delim) == 1:
            return j
        j += 1
    return n


def _fexpr_end(src: str, i: int) -> int:
    """f-string এর {…} এর ভিতরের কোড কোথায় শেষ (মিলে যাওয়া '}' এর অবস্থান)।"""
    n = len(src)
    depth = 0
    while i < n:
        c = src[i]
        if c in _QUOTES:
            i = _string_end(src, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        i += 1
    return n


def _scan_string(src: str, i: int, prefix: str):
    """লেখা (string) পড়ে (রূপান্তরিত লেখা, শেষের অবস্থান) ফেরত দেয়।"""
    n = len(src)
    q = src[i]
    delim = q * 3 if src.startswith(q * 3, i) else q
    is_f = "f" in prefix.lower()
    parts = [prefix, delim]
    j = i + len(delim)
    while j < n:
        c = src[j]
        if c == "\\":
            parts.append(src[j:j + 2])
            j += 2
            continue
        if src.startswith(delim, j):
            parts.append(delim)
            return "".join(parts), j + len(delim)
        if c == "\n" and len(delim) == 1:
            break  # লেখা বন্ধ হয়নি — পাইথন নিজেই ত্রুটি দেখাবে
        if is_f and c == "{":
            if src.startswith("{{", j):
                parts.append("{{")
                j += 2
                continue
            end = _fexpr_end(src, j + 1)
            parts.append("{" + translate(src[j + 1:end]))
            j = end  # '}' টি পরের ধাপে সাধারণভাবে কপি হবে
            continue
        parts.append(c)
        j += 1
    return "".join(parts), j


class _Translator:
    def __init__(self, src: str):
        self.src = src
        self.n = len(src)
        self.i = 0
        self.out: list[str] = []

    def run(self) -> str:
        src, n = self.src, self.n
        while self.i < n:
            ch = src[self.i]
            if ch == "#":
                end = src.find("\n", self.i)
                end = n if end == -1 else end
                self.out.append(src[self.i:end])
                self.i = end
            elif ch in _QUOTES:
                text, self.i = _scan_string(src, self.i, "")
                self.out.append(text)
            elif ch in _DIGITS:
                self._number()
            elif _is_ident_start(ch):
                self._word()
            elif ch == "।":
                self.out.append(";")
                self.i += 1
            elif ch in _ZERO_WIDTH or ch == "﻿":  # BOM: পাইপ করা ইনপুটে আসতে পারে
                self.i += 1
            else:
                self.out.append(ch)
                self.i += 1
        return "".join(self.out)

    def _number(self):
        src, j = self.src, self.i
        while j < self.n and (
            src[j] in _DIGITS or src[j] in "._" or (src[j].isascii() and src[j].isalnum())
        ):
            j += 1
        self.out.append(src[self.i:j].translate(_BN_TO_ASCII))
        self.i = j

    def _read_word(self, start: int) -> int:
        j = start
        while j < self.n and _is_ident_part(self.src[j]):
            j += 1
        return j

    def _word(self):
        src = self.src
        start = self.i
        end = self._read_word(start)
        raw = src[start:end]

        # লেখার উপসর্গ, যেমন f"..." বা r'...'
        if end < self.n and src[end] in _QUOTES and raw.lower() in _STRING_PREFIXES:
            text, self.i = _scan_string(src, end, raw)
            self.out.append(text)
            return

        word = _clean(raw)
        self.i = end

        if word in ALIASES:
            self.out.append(ALIASES[word])
            return

        # ডটের ঠিক পরে থাকলে এটি কোনো বৈশিষ্ট্যের নাম, কিওয়ার্ড নয়
        if start > 0 and src[start - 1] == ".":
            self.out.append(word)
            return

        if word in PHRASE_HEADS:
            matched = self._phrase(word, end)
            if matched:
                return

        self.out.append(KEYWORDS.get(word, word))

    def _phrase(self, first: str, end: int) -> bool:
        src = self.src
        words = [(first, end)]
        pos = end
        for _ in range(PHRASE_MAX - 1):
            k = pos
            while k < self.n and src[k] in " \t":
                k += 1
            if k == pos or k >= self.n or not _is_ident_start(src[k]):
                break
            m = self._read_word(k)
            words.append((_clean(src[k:m]), m))
            pos = m
        for length in range(len(words), 1, -1):
            key = tuple(w for w, _ in words[:length])
            if key in PHRASES:
                self.out.append(PHRASES[key])
                self.i = words[length - 1][1]
                return True
        return False


def translate(source: str) -> str:
    """জোছনা সোর্স কোডকে পাইথন সোর্স কোডে রূপান্তর করে।"""
    return _Translator(source).run()


def compile_source(source: str, filename: str = "<জোছনা>", mode: str = "exec"):
    """জোছনা কোড রূপান্তর করে পাইথন code object বানায়।

    মূল জোছনা কোড linecache এ রাখা হয়, যাতে ত্রুটির বার্তায়
    রূপান্তরিত পাইথন নয়, মূল জোছনা লাইনটি দেখানো যায়।
    """
    if source.startswith("﻿"):
        source = source[1:]
    linecache.cache[filename] = (len(source), None, source.splitlines(True), filename)
    return compile(translate(source), filename, mode, dont_inherit=True)
