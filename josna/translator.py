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

import ast
import linecache
import re
import unicodedata

from .keywords import ALIASES, KEYWORDS, PHRASE_HEADS, PHRASE_MAX, PHRASES, normalize_word

_ZERO_WIDTH = {"‌", "‍"}  # ZWNJ, ZWJ — বাংলা টাইপিংয়ে প্রায়ই আসে
_DIGITS = set("0123456789০১২৩৪৫৬৭৮৯")
_BN_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_STRING_PREFIXES = {"r", "u", "b", "f", "br", "rb", "fr", "rf"}
_QUOTES = "'\""
# উপনামের পাইথন নামগুলো (index, copy, get …) — `josna check` এ নামের সংঘর্ষ ধরার জন্য
_ALIAS_TARGETS = frozenset(ALIASES.values())


def _is_ident_start(ch: str) -> bool:
    return ch == "_" or unicodedata.category(ch).startswith("L")


def _is_ident_part(ch: str) -> bool:
    if ch == "_" or ch in _ZERO_WIDTH:
        return True
    cat = unicodedata.category(ch)
    return cat[0] == "L" or cat in ("Mn", "Mc", "Nd", "Nl", "Pc")


def _clean(word: str) -> str:
    """শূন্য-প্রস্থ অক্ষর বাদ দিয়ে NFKC নরমালাইজ করে (চন্দ্রবিন্দুর জায়গাও এক নিয়মে)।"""
    return normalize_word("".join(c for c in word if c not in _ZERO_WIDTH))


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


_SELF_DOC = re.compile(r"[^=!<>]=\s*$")  # {মান=} — শেষের একা `=`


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
            # rf"\{ক}" — ব্যাকস্ল্যাশটা লেখা, কিন্তু তার পরের {…} কোডই
            size = 1 if is_f and src.startswith("{", j + 1) else 2
            parts.append(src[j:j + size])
            j += size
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
            inner = src[j + 1:end]
            sub = _Translator(inner, fexpr=True)
            code = sub.run()
            if sub.marked and _SELF_DOC.search(inner) and not any(c in inner for c in "\"'\\{}"):
                # {ক |> চ=} নিজের লেখাটাও দেখায় — সেখানে ভিতরের চিহ্ন নয়, যা লেখা হয়েছিল সেটাই দেখানো
                parts.append(inner + "{" + code.rstrip()[:-1] + "!r")
            else:
                parts.append("{" + code)
            j = end  # '}' টি পরের ধাপে সাধারণভাবে কপি হবে
            continue
        parts.append(c)
        j += 1
    return "".join(parts), j


# |> এর জায়গায় বসা নাম-চিহ্ন: `ক |> চ` → `ক |__josna_pipe__| চ` (transform.py এটাকে চ(ক) বানায়)।
# সাধারণ কোডে |> কে অবস্থান দিয়ে চেনা হয়; f-লেখার {…} এর ভিতরে আর নোটবুকের সেলে অবস্থান মেলানো
# যায় না, তাই সেখানে এই চিহ্ন।
PIPE_MARK = "__josna_pipe__"


class _Translator:
    def __init__(self, src: str, track: bool = False, fexpr: bool = False, mark_pipes: bool = False):
        # বাংলা কিবোর্ডের বাঁকা উদ্ধৃতিচিহ্ন, লাইনের শেষের বিসর্গ, ×, ÷ … (এক অক্ষরে এক অক্ষর, তাই অবস্থান একই)
        from .typing_fix import normalize
        src, self.typing_fixes = normalize(src)
        self.src = src
        self.n = len(src)
        self.i = 0
        self.out: list[str] = []
        # track=True হলে প্রতিটি আউটপুট অংশ মূল কোডের কোথা থেকে এসেছে তা মনে রাখে
        # (এডিটরে ভুলের নিচে ঠিক জায়গায় লাল দাগ দেওয়ার জন্য)
        self.spans: list[tuple[int, int]] | None = [] if track else None
        self.out_len = 0
        self.pipes: list[int] = []  # |> এর জায়গায় বসানো | এর অবস্থান (আউটপুটে)
        self.fexpr = fexpr            # f-লেখার {…} এর ভিতরের কোড
        self.mark_pipes = mark_pipes  # সব |> কে নাম-চিহ্ন দিয়ে লেখা (নোটবুক)
        self._depth = 0               # fexpr: বন্ধনীর গভীরতা
        self._in_spec = False         # fexpr: `:` এর পরের ফরম্যাট-অংশে আছি ({ক:|>১০})
        self.marked = False           # কোনো |> নাম-চিহ্ন হিসেবে লেখা হয়েছে
        # track=True হলে: উপনামের ব্যবহার (বাংলা শব্দ, পাইথন নাম, অবস্থান, ডটের পরে কিনা) আর
        # একই পাইথন নাম সরাসরি ইংরেজিতে লেখা হয়েছে কোথায় — দুটো একসাথে থাকলে সংঘর্ষ হয়
        self.alias_uses: list[tuple[str, str, int, bool]] = []
        self.plain_uses: dict[str, int] = {}

    def emit(self, text: str, start: int, end: int):
        self.out.append(text)
        self.out_len += len(text)
        if self.spans is not None:
            self.spans.append((start, end))

    def run(self) -> str:
        src, n = self.src, self.n
        while self.i < n:
            ch = src[self.i]
            start = self.i
            if self._in_spec and self._depth == 0 and ch != "{":
                # {এখন:%d তারিখ এবং %m মাস} — ফরম্যাটের লেখা, কোড নয়: শুধু অঙ্ক বদলায় ({ক:>১০})
                self.emit(ch.translate(_BN_TO_ASCII), start, start + 1)
                self.i += 1
            elif ch == "#":
                end = src.find("\n", self.i)
                end = n if end == -1 else end
                self.emit(src[self.i:end], start, end)
                self.i = end
            elif ch in _QUOTES:
                text, self.i = _scan_string(src, self.i, "")
                self.emit(text, start, self.i)
            elif ch in _DIGITS:
                self._number()
            elif _is_ident_start(ch):
                self._word()
            elif ch == "|" and src.startswith("|>", self.i):
                # পাইপলাইন: ক |> চ  →  চ(ক)   (transform.py তে আসল রূপ)
                if self.fexpr or self.mark_pipes:
                    self.marked = True
                    self.emit("|" + PIPE_MARK + "|", start, start + 2)
                else:
                    self.pipes.append(self.out_len)
                    self.emit("|", start, start + 2)
                self.i += 2
            elif ch == "।":
                self.emit(";", start, start + 1)
                self.i += 1
            elif ch in _ZERO_WIDTH or ch == "﻿":  # BOM: পাইপ করা ইনপুটে আসতে পারে
                self.i += 1
            else:
                if self.fexpr:
                    if ch in "([{":
                        self._depth += 1
                    elif ch in ")]}":
                        self._depth -= 1
                    elif ch == ":" and self._depth == 0:
                        self._in_spec = True
                self.emit(ch, start, start + 1)
                self.i += 1
        return "".join(self.out)

    def _number(self):
        src, j = self.src, self.i
        while j < self.n and (
            src[j] in _DIGITS or src[j] in "._" or (src[j].isascii() and src[j].isalnum())
        ):
            j += 1
        self.emit(src[self.i:j].translate(_BN_TO_ASCII), self.i, j)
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
            self.emit(text, start, self.i)
            return

        word = _clean(raw)
        self.i = end

        if word in ALIASES:
            if self.spans is not None:
                self.alias_uses.append((word, ALIASES[word], start, start > 0 and src[start - 1] == "."))
            self.emit(ALIASES[word], start, end)
            return

        # ডটের ঠিক পরে থাকলে এটি কোনো বৈশিষ্ট্যের নাম, কিওয়ার্ড নয়
        if start > 0 and src[start - 1] == ".":
            self.emit(word, start, end)
            return

        if word in PHRASE_HEADS:
            matched = self._phrase(word, start, end)
            if matched:
                return

        if self.spans is not None and word in _ALIAS_TARGETS:
            self.plain_uses.setdefault(word, start)
        self.emit(KEYWORDS.get(word, word), start, end)

    def _phrase(self, first: str, start: int, end: int) -> bool:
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
                self.i = words[length - 1][1]
                self.emit(PHRASES[key], start, self.i)
                return True
        return False


def translate(source: str) -> str:
    """জোছনা সোর্স কোডকে পাইথন সোর্স কোডে রূপান্তর করে।"""
    return _Translator(source).run()


def _line_starts(text: str) -> list:
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


class SourceMap:
    """রূপান্তরিত পাইথন কোডের অবস্থান থেকে মূল জোছনা কোডের অবস্থান বের করে।

    লাইন নম্বর সবসময় একই থাকে, কিন্তু কলাম বদলায় (যেমন `যদি` → `if`)।
    লাইন ১ থেকে, কলাম ০ থেকে গোনা হয় (অক্ষর হিসেবে, বাইট নয়)।
    """

    def __init__(self, source: str, python: str, spans, pieces):
        self.source = source
        self.python = python
        self._src_starts = _line_starts(source)
        self._py_starts = _line_starts(python)
        # প্রতিটি পাইথন অক্ষরের জন্য মূল কোডের অবস্থান
        pos = []
        for text, (start, end) in zip(pieces, spans):
            if len(text) == end - start:
                pos.extend(range(start, end))
            else:
                last = max(start, end - 1)
                pos.extend(min(start + k, last) for k in range(len(text)))
        pos.append(len(source))
        self._pos = pos

    def source_line(self, line: int) -> str:
        lines = self.source.splitlines()
        return lines[line - 1] if 0 < line <= len(lines) else ""

    def source_pos(self, offset: int):
        """মূল কোডের অক্ষর-অবস্থান → (লাইন, কলাম)।"""
        import bisect
        lo = max(0, bisect.bisect_right(self._src_starts, offset) - 1)
        return lo + 1, offset - self._src_starts[lo]

    def python_line(self, line: int) -> str:
        lines = self.python.splitlines()
        return lines[line - 1] if 0 < line <= len(lines) else ""

    def to_source(self, line: int, col: int):
        """(পাইথন লাইন, কলাম) → (জোছনা লাইন, কলাম)।"""
        if not self._py_starts:
            return line, col
        line = max(1, min(line, len(self._py_starts)))
        offset = self._py_starts[line - 1] + max(0, col)
        offset = min(offset, len(self._pos) - 1)
        src = self._pos[offset]
        # src কোন লাইনে পড়ে
        lo, hi = 0, len(self._src_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self._src_starts[mid] <= src:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1, src - self._src_starts[lo]

    def to_python(self, line: int, col: int):
        """(জোছনা লাইন, কলাম) → (পাইথন লাইন, কলাম)। এডিটরের কার্সর অনুবাদের জন্য।"""
        import bisect
        line = max(1, min(line, len(self._src_starts)))
        offset = self._src_starts[line - 1] + max(0, col)
        p = bisect.bisect_left(self._pos, offset)
        p = min(p, len(self.python))
        lo = bisect.bisect_right(self._py_starts, p) - 1
        return lo + 1, p - self._py_starts[lo]

    def byte_col_to_char(self, line: int, byte_col: int) -> int:
        """পাইথনের ast কলাম (UTF-8 বাইট) কে অক্ষরের কলামে রূপান্তর।"""
        text = self.python_line(line)
        return len(text.encode("utf-8")[:byte_col].decode("utf-8", errors="ignore"))


def translate_with_map(source: str):
    """রূপান্তর করে (পাইথন কোড, SourceMap) ফেরত দেয়।"""
    if source.startswith("﻿"):
        source = source[1:]
    t = _Translator(source, track=True)
    python = t.run()
    smap = SourceMap(source, python, t.spans, t.out)
    smap.alias_uses, smap.plain_uses = t.alias_uses, t.plain_uses
    return python, smap


def to_python_tree(source: str, filename: str = "<জোছনা>", mode: str = "exec"):
    """জোছনা কোড → (পাইথন লেখা, AST বা None)। জোছনার নিজস্ব নিয়ম (|>, সমান্তরালে, কঠোর ধরন)
    থাকলে AST বদলানো থাকে; না থাকলে None (সরাসরি লেখাটাই চালানো যায়)।"""
    from . import transform
    t = _Translator(source)
    python = t.run()
    if not transform.needs_transform(source, t.pipes) and PIPE_MARK not in python:
        return python, None
    tree = ast.parse(python, filename, mode)
    pipes = transform._pipe_positions(python, t.pipes)
    return python, transform.transform(tree, pipes, transform.wants_strict(source), filename, python)


def translate_marked(source: str) -> str:
    """পাইথন লেখা, যেখানে প্রতিটি |> নাম-চিহ্ন (PIPE_MARK) দিয়ে লেখা। লাইন আর মন্তব্য হুবহু থাকে;
    পরে গাছে transform.transform(tree, set(), …) চালালে আসল রূপ হয় (নোটবুকের জন্য)।"""
    if source.startswith("\ufeff"):
        source = source[1:]
    return _Translator(source, mark_pipes=True).run()


def to_python_source(source: str) -> str:
    """চালানোর মতো পাইথন লেখা (josna build, --python, Jupyter এর জন্য)।"""
    if source.startswith("﻿"):
        source = source[1:]
    python, tree = to_python_tree(source)
    return python if tree is None else ast.unparse(tree) + "\n"


def compile_source(source: str, filename: str = "<জোছনা>", mode: str = "exec"):
    """জোছনা কোড রূপান্তর করে পাইথন code object বানায়।

    মূল জোছনা কোড linecache এ রাখা হয়, যাতে ত্রুটির বার্তায়
    রূপান্তরিত পাইথন নয়, মূল জোছনা লাইনটি দেখানো যায়।
    """
    if source.startswith("﻿"):
        source = source[1:]
    linecache.cache[filename] = (len(source), None, source.splitlines(True), filename)
    python, tree = to_python_tree(source, filename, mode)
    return compile(python if tree is None else tree, filename, mode, dont_inherit=True)
