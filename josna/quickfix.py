"""সাধারণ ভুল নিজে থেকে ঠিক করা (`josna ঠিক_করো`, এডিটরের "ঠিক করে দাও")।

কোনো এআই নেই, সব নিয়ম বাঁধা। প্রতিটি সমাধান দেওয়ার আগে যাচাই হয়:
  * নতুন কোডটি বাক্যগঠনে ঠিক, আর যে ভুলটার জন্য বদল, সেটা আর নেই;
  * নতুন কোনো সতর্কতা তৈরি হয়নি;
  * লেখা (string) আর মন্তব্য আগের মতোই আছে (শুধু উদ্ধৃতিচিহ্নের ভুল ঠিক করার সময় ছাড়া)।
তাই যেখানে নিশ্চিত হওয়া যায় না, সেখানে চুপ থাকাই ভালো। "sure": মিথ্যা মানে অনুমান —
সেটা `--লেখো` দিয়ে নিজে থেকে বসানো হয় না।
"""

from __future__ import annotations

import ast
import difflib
import json
import os
import re
import sys
import warnings
from dataclasses import dataclass, field

from . import colors
from .builtins_bn import BN_BUILTINS
from .checker import check_source
from .errors import bn_num
from .keywords import ALIASES, KEYWORDS, normalize_word
from .translator import _fexpr_end, translate_with_map
from .typing_fix import _block_starters, normalize

MAX_SOURCE = 200_000   # এর বড় ফাইলে চেষ্টা করা হয় না (প্রতিটি অনুমান পুরো ফাইল আবার পড়ে দেখে)
MAX_FIXES = 3
_BUDGET = 220          # একবারে সর্বোচ্চ কতগুলো অনুমান পরীক্ষা করা হবে
_STDLIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stdlib")

_NW = normalize_word
_BUILTINS = set(BN_BUILTINS)
_KEYWORD_WORDS = {k for k, v in KEYWORDS.items() if not v.startswith("@")}
_PY_KEYWORDS = {"if", "elif", "else", "for", "while", "def", "class", "return", "import", "from", "in", "and", "or",
                "not", "True", "False", "None", "try", "except", "finally", "break", "continue", "pass", "with",
                "as", "is", "global", "lambda", "raise", "del", "assert", "yield", "async", "await", "nonlocal"}
_KEYWORDS_ALL = _KEYWORD_WORDS | _PY_KEYWORDS
_HEADS = _block_starters()
_SIBLINGS = {_NW(w) for w in ("নাহলে", "অন্যথায়", "নাহলেযদি", "ধরো", "অবশেষে", "ক্ষেত্রে", "else", "elif",
                               "except", "finally", "case")}
_COND_HEADS = {_NW(w) for w in ("যদি", "নাহলেযদি", "যতক্ষণ", "if", "elif", "while", "নিশ্চিত", "assert")}
_FOR = {_NW("প্রতিটি"), "for"}
_IN = {_NW("মধ্যে"), "in"}
_DEF = {_NW("কাজ"), _NW("ফাংশন"), "def"}
_INPUT = {_NW("ইনপুট"), "input"}
_INT_CALLS = {_NW(w) for w in ("পূর্ণসংখ্যা", "দৈর্ঘ্য", "int", "len", "অক্ষরকোড", "ord")}
_FLOAT_CALLS = {_NW("দশমিক"), "float"}
_STR_CALLS = {_NW("লেখা"), "str"}
_RANGE = {_NW("পরিসর"), "range"}
_LEN = {_NW("দৈর্ঘ্য"), "len"}
_SHOW = {_NW("দেখাও"), "print"}
_CALLABLE_BARE = {_NW(w) for w in ("ইনপুট", "পরিসর", "দৈর্ঘ্য", "পূর্ণসংখ্যা", "দশমিক", "লেখা", "input", "range",
                                   "len", "int", "float", "str")}
_COMPARE = {"==", "!=", "<", ">", "<=", ">="}
_OPENERS, _CLOSERS = "([{", ")]}"
_PAIR = {"(": ")", "[": "]", "{": "}"}
_WORD = re.compile(r"[A-Za-z_ঀ-৥ৰ-৿‌‍][0-9A-Za-z_ঀ-৿‌‍]*")
_NUM = re.compile(r"[0-9০-৯][0-9A-Za-z_.০-৯]*")
_OPS = re.compile(r"===|!==|\*\*=|//=|==|!=|<=|>=|\+=|-=|\*=|/=|%=|&&|\|\||\+\+|--|=>|=<|=!|<>|->|:=|//|\*\*|\|>")
# অন্য ভাষার পরিচিত শব্দ → জোছনার শব্দ (অজানা নাম হিসেবে ধরা পড়লে)
_FOREIGN = {"true": "সত্য", "TRUE": "সত্য", "false": "মিথ্যা", "FALSE": "মিথ্যা", "null": "কিছুনা", "nil": "কিছুনা",
            "NULL": "কিছুনা", "println": "দেখাও", "printf": "দেখাও", "echo": "দেখাও", "puts": "দেখাও"}
# ভুল বানান যেগুলো অক্ষর মিলিয়ে ধরা যায় না
_MISSPELT = {_NW(k): v for k, v in {
    "যতখন": "যতক্ষণ", "প্রত্যেক": "প্রতিটি", "প্রতি": "প্রতিটি", "অন্যথা": "নাহলে", "যদিনা": "যদি না",
    "জন্য": "প্রতিটি", "রিটার্ন": "ফেরত", "ইমপোর্ট": "আমদানি", "ফর": "প্রতিটি", "ইফ": "যদি", "এলস": "নাহলে",
}.items()}
_PY_MODULES = ("math", "random", "time", "datetime", "os", "sys", "json", "re", "csv", "statistics", "turtle",
               "tkinter", "sqlite3", "string", "collections", "itertools")
_SHORT_IMPORTS = {"np": "আমদানি numpy হিসেবে np", "pd": "আমদানি pandas হিসেবে pd",
                  "plt": "আমদানি matplotlib.pyplot হিসেবে plt", "tk": "আমদানি tkinter হিসেবে tk"}


# ─────────────────────────── কোড পড়া: কোনটা কোড, কোনটা লেখা আর মন্তব্য ───────────────────────────
def _lex(text: str, out: list, lo: int, hi: int) -> None:
    """text[lo:hi] এর প্রতিটি অক্ষরে চিহ্ন: c (কোড), s (লেখা), # (মন্তব্য)।"""
    i = lo
    while i < hi:
        ch = text[i]
        if ch == "#":
            while i < hi and text[i] != "\n":
                out[i] = "#"
                i += 1
            continue
        if ch not in "\"'":
            i += 1
            continue
        delim = ch * 3 if text.startswith(ch * 3, i) else ch
        k = i
        while k > 0 and text[k - 1].isascii() and text[k - 1].isalpha():
            k -= 1
        is_f = "f" in text[k:i].lower() and i - k <= 2
        out[i:i + len(delim)] = "s" * len(delim)
        j = i + len(delim)
        while j < hi:
            c = text[j]
            if c == "\\":
                out[j:j + 2] = "s" * len(text[j:j + 2])
                j += 2
                continue
            if text.startswith(delim, j):
                out[j:j + len(delim)] = "s" * len(delim)
                j += len(delim)
                break
            if c == "\n" and len(delim) == 1:
                break
            out[j] = "s"
            if is_f and c == "{":
                if text.startswith("{{", j):
                    out[j + 1] = "s"
                    j += 2
                    continue
                end = min(_fexpr_end(text, j + 1), hi)
                _lex(text, out, j + 1, end)  # {…} এর ভিতরেরটা কোডই
                j = end
                continue
            j += 1
        i = j


class _Src:
    """ফাইলের লাইনগুলো, সাথে প্রতিটি অক্ষর কোড কিনা তার হিসাব।"""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.split("\n")
        self.cr = [ln.endswith("\r") for ln in self.lines]
        self.lines = [ln[:-1] if cr else ln for ln, cr in zip(self.lines, self.cr)]
        plain = "\n".join(self.lines)
        norm = normalize(plain)[0]  # বাঁকা উদ্ধৃতিচিহ্ন, বিসর্গ … (এক অক্ষরে এক অক্ষর)
        marks = ["c"] * len(norm)
        _lex(norm, marks, 0, len(norm))
        self.norm = norm.split("\n")
        self.mask = []
        pos = 0
        for ln in self.norm:
            self.mask.append("".join(marks[pos:pos + len(ln)]))
            pos += len(ln) + 1
        # তিন-উদ্ধৃতির ভিতরে শুরু হওয়া লাইন: সেখানে বন্ধনী বা ইন্ডেন্ট গোনা যায় না
        starts, pos = [], 0
        for ln in self.norm:
            starts.append(pos)
            pos += len(ln) + 1
        self.in_string = [p > 0 and p - 1 < len(marks) and marks[p - 1] == "s" for p in starts]
        self._tokens = {}
        self._stmts = None

    def join(self, new: list) -> str:
        """নতুন লাইনের তালিকা থেকে পুরো কোড; যে লাইন বদলায়নি, সেটা হুবহু আগের মতো।"""
        crlf = any(self.cr)
        out = []
        matcher = difflib.SequenceMatcher(a=self.lines, b=new, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                out += [self.lines[i] + ("\r" if self.cr[i] else "") for i in range(i1, i2)]
            else:
                out += [new[j] + ("\r" if crlf else "") for j in range(j1, j2)]
        if out and not self.cr[-1] and out[-1].endswith("\r"):
            out[-1] = out[-1][:-1]
        return "\n".join(out)

    def replace(self, i: int, line: str) -> str:
        new = list(self.lines)
        new[i] = line
        return self.join(new)

    def splice(self, i: int, edits) -> str:
        """i নম্বর লাইনে একাধিক বদল [(শুরু, শেষ, নতুন লেখা)] — পিছন থেকে, যাতে অবস্থান না সরে।"""
        line = self.lines[i]
        for start, end, new in sorted(edits, reverse=True):
            line = line[:start] + new + line[end:]
        return self.replace(i, line)

    def code_end(self, i: int) -> int:
        """মন্তব্য আর শেষের ফাঁকা বাদ দিলে লাইনটা কোথায় শেষ।"""
        line, mask = self.norm[i], self.mask[i]
        j = len(line)
        while j > 0 and (mask[j - 1] == "#" or line[j - 1].isspace()):
            j -= 1
        return j

    def indent(self, i: int) -> int:
        line = self.norm[i]
        lead = line[:len(line) - len(line.lstrip(" \t"))]
        return len(lead.expandtabs(4))

    def tokens(self, i: int) -> list:
        """(ধরন, শুরু, শেষ, লেখা); ধরন: str, num, word, op। মন্তব্য আর ফাঁকা বাদ।"""
        found = self._tokens.get(i)
        if found is not None:
            return found
        line, mask = self.norm[i], self.mask[i]
        found, j, n = [], 0, len(line)
        while j < n:
            ch = line[j]
            if mask[j] == "#":
                break
            if mask[j] == "s":
                k = j
                while k < n and mask[k] == "s":
                    k += 1
                found.append(("str", j, k, line[j:k]))
            elif ch.isspace():
                j += 1
                continue
            else:
                word = _WORD.match(line, j)
                num = None if word and not ("০" <= ch <= "৯") else _NUM.match(line, j)
                if num:
                    k, kind = num.end(), "num"
                elif word:
                    k, kind = word.end(), "word"
                    if k < n and mask[k] == "s" and word.group().lower() in ("f", "r", "b", "fr", "rf", "br", "rb", "u"):
                        while k < n and mask[k] == "s":
                            k += 1
                        kind = "str"
                else:
                    op = _OPS.match(line, j)
                    k, kind = op.end() if op else j + 1, "op"
                found.append((kind, j, k, line[j:k]))
            j = k
        self._tokens[i] = found
        return found

    def word(self, token) -> str:
        return _NW(token[3].replace("‌", "").replace("‍", ""))

    def brackets(self):
        """(বাড়তি বা বেমানান বন্ধ-বন্ধনী, খোলা রয়ে যাওয়া বন্ধনী) — অবস্থান (লাইন, কলাম)।"""
        stack = []
        for i, line in enumerate(self.norm):
            for j, ch in enumerate(line):
                if self.mask[i][j] != "c":
                    continue
                if ch in _OPENERS:
                    stack.append((ch, i, j))
                elif ch in _CLOSERS:
                    if stack and _PAIR[stack[-1][0]] == ch:
                        stack.pop()
                    else:
                        return (ch, i, j, stack[-1] if stack else None), stack
        return None, stack

    def statements(self) -> list:
        """পূর্ণ বাক্যগুলো: (প্রথম লাইন, শেষ লাইন)। বন্ধনী বা `\\` দিয়ে কয়েক লাইনে ছড়াতে পারে।"""
        if self._stmts is None:
            out, depth, start, more = [], 0, None, False
            for i in range(len(self.norm)):
                toks = self.tokens(i)
                if start is None:
                    if not toks or self.in_string[i]:
                        continue
                    start = i
                for kind, _, _, text in toks:
                    if kind == "op" and text in _OPENERS:
                        depth += 1
                    elif kind == "op" and text in _CLOSERS:
                        depth = max(0, depth - 1)
                more = self.norm[i][:self.code_end(i)].endswith("\\")
                still_string = i + 1 < len(self.norm) and self.in_string[i + 1]
                if depth == 0 and not more and not still_string:
                    out.append((start, i))
                    start = None
            if start is not None:
                out.append((start, len(self.norm) - 1))
            self._stmts = out
        return self._stmts

    def first_word(self, i: int) -> str:
        toks = self.tokens(i)
        if toks and toks[0][0] == "word":
            return self.word(toks[0])
        return ""

    def is_header(self, i: int) -> bool:
        word = self.first_word(i)
        if word == _NW("না"):  # "না হলে" — কিন্তু `না পাওয়া` কোনো ব্লক নয়
            toks = self.tokens(i)
            return len(toks) > 1 and toks[1][0] == "word" and self.word(toks[1]) == _NW("হলে")
        return word in _HEADS

    def protected(self) -> tuple:
        """লেখা আর মন্তব্যগুলো — বদলের আগে-পরে মিলিয়ে দেখার জন্য।"""
        strings, comments = [], []
        for i in range(len(self.norm)):
            strings += [t[3] for t in self.tokens(i) if t[0] == "str"]
            j = self.mask[i].find("#")
            if j >= 0:
                comments.append(self.lines[i][j:].rstrip())
        return sorted(strings), sorted(comments)


# ─────────────────────────── যাচাই ───────────────────────────
@dataclass
class _Cand:
    rule: str
    text: str
    title: str
    line: int                  # ১ থেকে
    sure: bool = True
    priority: float = 1.0      # ছোট হলে আগে
    quotes: bool = False       # লেখা বা মন্তব্য বদলানো স্বাভাবিক (উদ্ধৃতিচিহ্নের ভুল ইত্যাদি)
    key: tuple = field(default_factory=tuple)


def _cand(src: _Src, rule: str, text: str, line: int, title: str, **kw) -> _Cand:
    return _Cand(rule, text, f"লাইন {bn_num(line + 1)}: {title}", line + 1, **kw)


def _parse_error(text: str):
    """বাক্যগঠনের প্রথম ভুল (SyntaxError), না থাকলে None।"""
    try:
        python, _ = translate_with_map(text)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # অর্ধেক-ঠিক অনুমানে পাইথনের ইংরেজি সতর্কতা দেখানোর দরকার নেই
            compile(ast.parse(python), "<জোছনা>", "exec", dont_inherit=True)
    except SyntaxError as e:
        return e
    except (ValueError, RecursionError, MemoryError) as e:
        return SyntaxError(str(e))
    return None


def _warnings(text: str, filename: str) -> list:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return check_source(text, filename or "<জোছনা>")


def _undefined(problems) -> dict:
    out = {}
    for p in problems:
        if p.code == "undefined-name":
            m = re.match(r"'(.+?)' নামে", p.message)
            if m:
                out[m.group(1)] = p
    return out


def _new_warnings(before, after) -> bool:
    """বদলের পরে কি আগে ছিল না এমন কোনো সতর্কতা এল?"""
    old = [(p.code, p.message.split(" — ")[0]) for p in before]
    for p in after:
        key = (p.code, p.message.split(" — ")[0])
        if key not in old:
            return True
        old.remove(key)
    return False


# ─────────────────────────── বাক্যগঠনের ভুলের অনুমান ───────────────────────────
def _fix_quotes(src: _Src):
    """বন্ধ না হওয়া লেখা: কোথায় উদ্ধৃতিচিহ্ন বসবে।"""
    for i, line in enumerate(src.norm):
        toks = src.tokens(i)
        if not toks or toks[-1][0] != "str" or (i + 1 < len(src.norm) and src.in_string[i + 1]):
            continue
        _, start, end, text = toks[-1]
        open_at = next((k for k, c in enumerate(text) if c in "\"'"), 0)
        quote = text[open_at]
        body = text[open_at + 1:]
        if text[open_at:].startswith(quote * 3):
            continue
        if len(body) and body.endswith(quote) and not body.endswith("\\" + quote):
            continue  # ঠিকঠাক বন্ধ হয়েছে
        raw = src.lines[i].rstrip()
        content = start + open_at + 1
        # ১. শেষে অন্য ধরনের চিহ্ন: "আম'  বা  "আম”
        m = re.search(r"([\"'“”‘’])([)\]}:,]*)\s*$", raw[content:])
        if m and m.group(1) != quote:
            at = content + m.start(1)
            yield _cand(src, "quote", src.splice(i, [(at, at + 1, quote)]), i, "উদ্ধৃতিচিহ্ন মিলিয়ে দিন",
                        quotes=True, priority=0.5)
            continue
        # ২. উদ্ধৃতিচিহ্ন দেওয়া হয়নি: মন্তব্যের মতো অংশ আর শেষের বন্ধনী কোথায় যাবে ঠিক করা
        rest = raw[content:]
        hash_at = re.search(r"\s+#", rest)
        bodies = [(rest[:hash_at.start()], rest[hash_at.start():], True)] if hash_at else []
        bodies.append((rest, "", not hash_at))
        before = src.norm[i][:start]
        need = [c for c in before if c in _OPENERS]
        for c in before:
            if c in _CLOSERS and need:
                need.pop()
        for body_text, tail, sure in bodies:
            colon = ":" if src.is_header(i) and body_text.rstrip().endswith(":") else ""
            if colon:
                body_text = body_text.rstrip()[:-1]
            body_text = body_text.rstrip()
            extra = 0  # লেখার ভিতরে যতগুলো বন্ধনী "বেশি" বন্ধ হয়েছে, সেগুলো আসলে কোডের
            depth = 0
            for c in body_text:
                if c in _OPENERS:
                    depth += 1
                elif c in _CLOSERS:
                    depth -= 1
                    if depth < 0:
                        extra, depth = extra + 1, 0
            cut = len(body_text)
            while extra and cut and body_text[cut - 1] in _CLOSERS + ",;":
                if body_text[cut - 1] in _CLOSERS:
                    extra -= 1
                cut -= 1
            closers = "".join(_PAIR[c] for c in reversed(need)) if cut == len(body_text) else ""
            fixed = raw[:content] + body_text[:cut] + quote + body_text[cut:] + closers + colon + tail
            yield _cand(src, "quote", src.replace(i, fixed), i, f"লেখা শেষে উদ্ধৃতিচিহ্ন ({quote}) দিন",
                        quotes=True, sure=sure, priority=0.6 if sure else 1.6)
        return


def _continuation_end(src: _Src, i: int) -> int:
    """খোলা বন্ধনীওয়ালা লাইন i এর বাক্যটা সম্ভবত কোন লাইন পর্যন্ত।"""
    last = i
    for k in range(i + 1, len(src.norm)):
        if not src.tokens(k):
            continue
        prev = src.norm[last][:src.code_end(last)]
        if src.indent(k) > src.indent(i) or prev.endswith((",", "(", "[", "{", "+", "-", "*", "/", "\\")):
            last = k
            continue
        break
    return last


def _close_at_end(src: _Src, k: int, closers: str) -> str:
    end = src.code_end(k)
    if end and src.norm[k][end - 1] == ":" and src.mask[k][end - 1] == "c":
        end -= 1
    elif end and src.norm[k][end - 1] in ";।":
        end -= 1
    return src.splice(k, [(end, end, closers)])


def _fix_brackets(src: _Src):
    bad, stack = src.brackets()
    if bad:
        ch, i, j, opener = bad
        at_end = j >= src.code_end(i) - 2
        if opener:
            yield _cand(src, "bracket", src.splice(i, [(j, j + 1, _PAIR[opener[0]])]), i,
                        f"'{ch}' এর জায়গায় '{_PAIR[opener[0]]}' দিন", priority=0.8, sure=at_end)
        yield _cand(src, "bracket", src.splice(i, [(j, j + 1, "")]), i, f"বাড়তি '{ch}' মুছে দিন",
                    priority=1.0, sure=at_end and not opener)
        if not opener:
            toks = src.tokens(i)
            for a, b in zip(toks, toks[1:]):  # দেখাও"আম")
                if a[0] == "word" and b[0] in ("str", "num", "word") and b[1] < j:
                    yield _cand(src, "bracket", src.splice(i, [(a[2], b[1], "(")]), i, "খোলা বন্ধনী '(' দিন",
                                priority=0.7)
        return
    if not stack:
        return
    _, i, j = stack[0]
    opened = [s for s in stack if s[1] >= i]
    closers = "".join(_PAIR[s[0]] for s in reversed(opened))
    # ক > ৫ এর মতো তুলনা থাকলে বন্ধনীটা তার আগেও বসতে পারে: দৈর্ঘ্য(ক) > ৫
    inner = opened[-1]
    toks = src.tokens(inner[1])
    name = next((src.word(a) for a, b in zip(toks, toks[1:]) if b[1] == inner[2] and a[0] == "word"), "")
    compare = next((t for t in toks if t[1] > inner[2] and t[3] in _COMPARE), None)
    if compare and name in _LEN | _INT_CALLS | _FLOAT_CALLS | {_NW("পরম"), "abs"}:
        at = len(src.norm[inner[1]][:compare[1]].rstrip())
        yield _cand(src, "bracket", src.splice(inner[1], [(at, at, ")")]), inner[1], "বন্ধনী ')' বন্ধ করুন",
                    priority=0.7, sure=False)
    last = _continuation_end(src, i)
    for k in dict.fromkeys((last, opened[-1][1], i)):
        yield _cand(src, "bracket", _close_at_end(src, k, closers), k, f"বন্ধনী '{closers}' বন্ধ করুন",
                    priority=1.0 if k == last else 1.4, sure=not compare or not name)


def _fix_colon(src: _Src):
    for first, last in src.statements():
        if not src.is_header(first):
            continue
        toks = src.tokens(last)
        if not toks or toks[-1][3] == ":":
            continue
        end = toks[-1][2]
        if toks[-1][3] in (";", "।", "{"):
            yield _cand(src, "colon", src.splice(last, [(toks[-1][1], end, ":")]), last,
                        f"শেষের '{toks[-1][3]}' এর জায়গায় কোলন (:) দিন", priority=0.4)
            continue
        if toks[-1][0] == "word" and src.word(toks[-1]) in (_NW("তাহলে"), "then", "do"):
            cut = len(src.norm[last][:toks[-1][1]].rstrip())
            yield _cand(src, "colon", src.splice(last, [(cut, end, ":")]), last,
                        f"'{toks[-1][3]}' এর জায়গায় কোলন (:) দিন", priority=0.3)
        yield _cand(src, "colon", src.splice(last, [(end, end, ":")]), last, "শেষে কোলন (:) বসান", priority=0.5)
        # এক লাইনে লেখা: যদি ক > ৫ দেখাও(ক)
        line = src.tokens(first)
        for a, b in zip(line, line[1:]):
            if a[2] < b[1] and b[0] == "word" and (src.word(b) in _SHOW or src.word(b) in (_NW("ফেরত"), "return")):
                yield _cand(src, "colon", src.splice(first, [(a[2], a[2], ":")]), first,
                            "শর্তের পরে কোলন (:) বসান", priority=1.5, sure=False)


def _fix_operators(src: _Src):
    """শর্তের ভিতরে = এর জায়গায় ==, আর উল্টো লেখা চিহ্ন।"""
    swaps = {"=<": "<=", "=>": ">=", "=!": "!=", "<>": "!=", "===": "==", "!==": "!="}
    for first, last in src.statements():
        cond = src.first_word(first) in _COND_HEADS or (src.first_word(first) == _NW("নাহলে")
                                                         and len(src.tokens(first)) > 2
                                                         and src.word(src.tokens(first)[1]) in _COND_HEADS)
        for i in range(first, last + 1):
            toks = src.tokens(i)
            wrong = [(t[1], t[2], swaps[t[3]]) for t in toks if t[0] == "op" and t[3] in swaps]
            if wrong:
                yield _cand(src, "equals", src.splice(i, wrong), i,
                            f"তুলনার চিহ্ন ঠিক করুন ({wrong[0][2]})", priority=0.5)
            if not cond:
                continue
            calls, equals = [], []
            for n, t in enumerate(toks):
                if t[3] in _OPENERS:  # কাজ ডাকার ভিতরের `নাম=মান` তুলনা নয়
                    calls.append(n > 0 and (toks[n - 1][0] == "word" and src.word(toks[n - 1]) not in _KEYWORDS_ALL
                                            or toks[n - 1][3] in (")", "]")))
                elif t[3] in _CLOSERS and calls:
                    calls.pop()
                elif t[3] == "=" and not any(calls):
                    equals.append((t[1], t[2], "=="))
            if equals:
                yield _cand(src, "equals", src.splice(i, equals), i, "তুলনার জন্য = এর জায়গায় == দিন", priority=0.4)


def _shift(src: _Src, first: int, last: int, delta: int) -> list:
    new = list(src.lines)
    for k in range(first, last + 1):
        line = new[k]
        body = line.lstrip(" \t")
        if body and not src.in_string[k]:
            new[k] = " " * max(0, len(line[:len(line) - len(body)].expandtabs(4)) + delta) + body
    return new


def _fix_tabs(src: _Src):
    rows = [i for i, ln in enumerate(src.lines)
            if not src.in_string[i] and "\t" in ln[:len(ln) - len(ln.lstrip(" \t"))] and ln.strip()]
    if not rows:
        return
    for size, sure in ((4, True), (8, False)):
        new = list(src.lines)
        for i in rows:
            body = new[i].lstrip(" \t")
            new[i] = new[i][:len(new[i]) - len(body)].expandtabs(size) + body
        yield _cand(src, "tab", src.join(new), rows[0], f"ট্যাবের বদলে {bn_num(size)}টি করে স্পেস দিন",
                    sure=sure, priority=0.5 if sure else 1.5)


def _fix_indent(src: _Src):
    stmts = src.statements()
    levels, header = [0], None
    popped = None  # (কোন বাক্যে ব্লক শেষ হলো, ব্লকের ফাঁকা)
    for n, (first, last) in enumerate(stmts):
        width = src.indent(first)
        if header is not None:
            if width <= levels[-1]:
                yield from _missing_block(src, stmts, n, header)
                return
            levels.append(width)
            popped = None
        elif width != levels[-1]:
            same = n
            while same + 1 < len(stmts) and src.indent(stmts[same + 1][0]) == width:
                same += 1
            end = stmts[same][1]
            if width > levels[-1]:
                previous = stmts[n - 1][0] if n else None
                if previous is not None and src.is_header(previous):
                    return  # আগের লাইনে কোলন নেই — সেটাই আসল ভুল
                slipped = popped is not None and popped[1] == width
                if slipped:  # ব্লকের মাঝের লাইনটাই বাঁয়ে সরে গেছে, এই লাইনটা হয়তো ঠিকই আছে
                    start = stmts[popped[0]][0]
                    yield _cand(src, "indent", src.join(_shift(src, start, stmts[n - 1][1], width - src.indent(start))),
                                start, f"সামনের ফাঁকা {bn_num(width)}টি করুন", priority=0.9, sure=False)
                yield _cand(src, "indent", src.join(_shift(src, first, end, levels[-1] - width)), first,
                            "বাড়তি ফাঁকা সরান", priority=1.0, sure=not slipped)
                return
            outer = [lv for lv in levels if lv <= width]
            if outer[-1] == width:
                popped = (n, levels[len(outer)])
                levels[:] = outer
            else:
                near = sorted(levels, key=lambda lv: (abs(lv - width), -lv))[:2]
                for rank, level in enumerate(near):
                    sure = rank == 0 and abs(level - width) <= 2 and (len(near) < 2 or abs(near[1] - width) > abs(level - width))
                    yield _cand(src, "indent", src.join(_shift(src, first, end, level - width)), first,
                                f"সামনের ফাঁকা {bn_num(level)}টি করুন", priority=1.0 + rank * 0.4, sure=sure)
                return
        header = first if src.norm[last][:src.code_end(last)].endswith(":") else None
    if header is not None:
        new = list(src.lines)
        at = stmts[-1][1] + 1
        new.insert(at, " " * (src.indent(header) + 4) + "পাস")
        yield _cand(src, "indent", src.join(new), at, "খালি ব্লকে 'পাস' লিখুন", sure=False, priority=2.0)


def _missing_block(src: _Src, stmts, n: int, header: int):
    base = src.indent(header)
    first, last = stmts[n]
    delta = base + 4 - src.indent(first)
    # পরে একই স্তরে নাহলে/ধরো থাকলে তার আগ পর্যন্ত সব লাইনই ব্লকের
    for k in range(n + 1, len(stmts)):
        f = stmts[k][0]
        if src.indent(f) < base:
            break
        if src.indent(f) == base and src.first_word(f) in _SIBLINGS:
            yield _cand(src, "indent", src.join(_shift(src, first, stmts[k - 1][1], delta)), first,
                        "ব্লকের লাইনগুলোর সামনে ৪টি ফাঁকা দিন", priority=0.9)
            break
    alone = n + 1 >= len(stmts) or src.indent(stmts[n + 1][0]) < src.indent(first) \
        or src.first_word(stmts[n + 1][0]) in _SIBLINGS
    yield _cand(src, "indent", src.join(_shift(src, first, last, delta)), first, "সামনে ৪টি ফাঁকা দিন",
                sure=alone, priority=1.0 if alone else 1.1)
    if not alone:
        end = n
        while end + 1 < len(stmts) and src.indent(stmts[end + 1][0]) >= src.indent(first) \
                and stmts[end + 1][0] == stmts[end][1] + 1:
            end += 1
        yield _cand(src, "indent", src.join(_shift(src, first, stmts[end][1], delta)), first,
                    f"পরের {bn_num(end - n + 1)}টি লাইন ব্লকের ভিতরে নিন", sure=False, priority=1.2)


def _fix_words(src: _Src):
    """অন্য ভাষার লেখার ধরন: else if, function, &&, ++, //, then …"""
    for i in range(len(src.norm)):
        toks = src.tokens(i)
        if not toks:
            continue
        line = src.norm[i]
        swaps = []
        for t in toks:
            if t[3] == "&&":
                swaps.append((t[1], t[2], "এবং"))
            elif t[3] == "||":
                swaps.append((t[1], t[2], "অথবা"))
            elif t[3] == "!":
                swaps.append((t[1], t[2], "না " if line[t[2]:t[2] + 1] != " " else "না"))
        if swaps:
            yield _cand(src, "word", src.splice(i, swaps), i, f"'{line[swaps[0][0]:swaps[0][1]]}' এর জায়গায় "
                        f"'{swaps[0][2].strip()}' লিখুন", priority=0.5)
        if len(toks) >= 2 and toks[-1][3] in ("++", "--", ";") and toks[-2][3] in ("++", "--"):
            toks = toks[:-1]
        if toks[-1][3] in ("++", "--") and len(toks) >= 2:
            t = toks[-1]
            yield _cand(src, "word", src.splice(i, [(t[1], t[2], f" {t[3][0]}= ১")]), i,
                        f"'{t[3]}' এর জায়গায় '{t[3][0]}= ১' লিখুন", priority=0.5)
        if toks[0][3] == "//" and line[:toks[0][1]].strip() == "":
            yield _cand(src, "word", src.splice(i, [(toks[0][1], toks[0][2], "#")]), i,
                        "মন্তব্য শুরু হয় # দিয়ে", priority=0.5, quotes=True)
        if toks[0][0] != "word":
            continue
        first = src.word(toks[0])
        second = src.word(toks[1]) if len(toks) > 1 and toks[1][0] == "word" else ""
        new = ""
        start, end = toks[0][1], toks[0][2]
        if second in ("if", _NW("যদি")) and first in ("else", _NW("অন্যথায়"), _NW("নাহলে")) and first != _NW("নাহলে"):
            new, end = ("elif" if second == "if" else "নাহলে যদি"), toks[1][2]
        elif first in ("elsif", "elseif", "elsef", _NW("অন্যথায়যদি")):
            new = "নাহলে যদি"
        elif first == _NW("নাহলে") and len(toks) > 2 and toks[-1][3] == ":" and second not in ("if", _NW("যদি")):
            new = "নাহলে যদি"
        elif first in ("function", "func", "fun", "fn") and second:
            new = "কাজ"
        elif first == "catch":
            new = "ধরো"
        elif first == "foreach":
            new = "প্রতিটি"
        elif first == "throw":
            new = "তোলো"
        if new:
            yield _cand(src, "word", src.splice(i, [(start, end, new)]), i,
                        f"'{line[start:end]}' এর জায়গায় '{new}' লিখুন", priority=0.4)


def _fix_braces(src: _Src):
    """অন্য ভাষার মতো { } দিয়ে ব্লক: { এর জায়গায় কোলন, আর আলাদা লাইনের } বাদ।"""
    new, opened, first = [], 0, None
    for i, raw in enumerate(src.lines):
        toks = src.tokens(i)
        closes = bool(toks) and toks[0][3] == "}" and opened > 0
        if closes:
            opened -= 1
            toks = toks[1:]
        opens = bool(toks) and toks[-1][3] == "{" and toks[0][0] == "word" and src.word(toks[0]) in _HEADS
        if opens:
            opened += 1
            first = i if first is None else first
            start = toks[0][1]
            body = raw[start:toks[-1][1]].rstrip()
            new.append(raw[:len(raw) - len(raw.lstrip(" \t"))] + body + ":" + raw[toks[-1][2]:])
        elif closes:
            if toks:
                new.append(raw.replace("}", "", 1))
        else:
            new.append(raw)
    if first is not None and not opened:
        yield _cand(src, "brace", src.join(new), first, "{ } এর জায়গায় কোলন (:) আর সামনের ফাঁকা ব্যবহার করুন",
                    priority=0.4)


def _fix_sibling(src: _Src):
    """নাহলে/ধরো যদি তার যদি/চেষ্টা এর চেয়ে ভিতরে লেখা হয়।"""
    stmts = src.statements()
    for n, (first, _) in enumerate(stmts):
        word = src.first_word(first)
        if word not in _SIBLINGS or word in (_NW("ক্ষেত্রে"), "case"):
            continue
        width = src.indent(first)
        if word in {_NW(w) for w in ("ধরো", "অবশেষে", "except", "finally")}:
            partners = {_NW("চেষ্টা"), "try"}
        else:
            partners = {_NW("যদি"), "if"}
        head = next((f for f, _ in reversed(stmts[:n]) if src.first_word(f) in partners and src.indent(f) <= width),
                    None)
        if head is None or src.indent(head) == width:
            continue
        end = n
        while end + 1 < len(stmts) and src.indent(stmts[end + 1][0]) > width:
            end += 1
        new = _shift(src, first, stmts[end][1], src.indent(head) - width)
        opener = src.lines[head].strip().split()[0]
        yield _cand(src, "indent", src.join(new), first,
                    f"'{src.lines[first].strip().rstrip(':').split()[0]}' কে '{opener}' এর সোজাসুজি আনুন", priority=0.5)
        return


def _fix_shapes(src: _Src):
    """বাদ পড়া বন্ধনী, কমা আর "মধ্যে"।"""
    own = _defined_words(src)
    for i in range(len(src.norm)):
        toks = src.tokens(i)
        if not toks:
            continue
        line = src.norm[i]
        first = src.first_word(i)
        # দেখাও "আম"
        if first in _SHOW and len(toks) > 1 and toks[1][0] in ("str", "num", "word") \
                and not (toks[1][0] == "word" and src.word(toks[1]) in _KEYWORDS_ALL - {"True", "False", "None"}
                         and src.word(toks[1]) != _NW("না")):
            start, end = toks[1][1], toks[-1][2]
            fixed = src.splice(i, [(toks[0][2], start, "("), (end, end, ")")])
            yield _cand(src, "paren", fixed, i, f"{toks[0][3]} এর পরে বন্ধনী ( ) দিন", priority=0.6)
        depth = 0
        for n in range(len(toks) - 1):
            a, b = toks[n], toks[n + 1]
            depth += 1 if a[3] in _OPENERS else -1 if a[3] in _CLOSERS else 0
            if a[2] >= b[1]:
                continue  # গায়ে লাগানো
            value_a = a[0] in ("str", "num") or a[3] in (")", "]") or (a[0] == "word" and src.word(a) not in _KEYWORDS_ALL)
            value_b = b[0] in ("str", "num") or (b[0] == "word" and src.word(b) not in _KEYWORDS_ALL)
            # নাম = ইনপুট "…" / পরিসর ৫
            if a[0] == "word" and src.word(a) in _CALLABLE_BARE and value_b:
                yield _cand(src, "paren", src.splice(i, [(a[2], b[1], "("), (b[2], b[2], ")")]), i,
                            f"{a[3]} এর পরে বন্ধনী ( ) দিন", priority=0.6)
            elif depth > 0 and value_a and value_b:
                joined = f"{a[3]}_{b[3]}"
                if a[0] == b[0] == "word" and _NW(joined) in own:  # দেখাও(মোট দাম)
                    yield _cand(src, "name", src.splice(i, [(a[2], b[1], "_")]), i,
                                f"নামটা একসাথে লিখুন: {joined}", priority=0.7)
                yield _cand(src, "comma", src.splice(i, [(a[2], a[2], ",")]), i, "দুটো মানের মাঝে কমা (,) দিন",
                            priority=1.2, sure=not (a[0] == b[0] == "word"))
        if first in _DEF and len(toks) >= 3 and toks[1][0] == "word" and toks[-1][3] == ":" and toks[2][3] != "(":
            name_end, colon = toks[1][2], toks[-1][1]
            params = line[name_end:colon].strip()
            yield _cand(src, "paren", src.splice(i, [(name_end, colon, f"({params})")]), i,
                        "কাজের নামের পরে বন্ধনী ( ) দিন", priority=0.6)
        if first in _FOR and len(toks) >= 3 and toks[1][0] == "word" and toks[2][0] in ("word", "str") \
                and src.word(toks[2]) not in _IN and toks[2][3] != ",":
            close = difflib.SequenceMatcher(None, src.word(toks[2]), _NW("মধ্যে")).ratio()
            if close < 0.6:
                word = "in" if first == "for" else "মধ্যে"
                yield _cand(src, "in", src.splice(i, [(toks[1][2], toks[1][2], " " + word)]), i,
                            f"'{word}' বাদ পড়েছে, যোগ করুন", priority=0.7)
        for t in toks:  # [১। ২]  বা  দেখাও("ক"।)
            if t[3] == "।":
                after = line[t[2]:].strip()[:1]
                new = "" if after in ")]}" or not after else ","
                yield _cand(src, "danda", src.splice(i, [(t[1], t[2], new)]), i,
                            "দাঁড়ি (।) সরান" if not new else "দাঁড়ি (।) এর জায়গায় কমা (,) দিন", priority=0.9)
                break


_PHONETIC = str.maketrans({"ণ": "ন", "ষ": "শ", "স": "শ", "ী": "ি", "ূ": "ু", "ঈ": "ই", "ঊ": "উ", "ৎ": "ত",
                           "ঁ": None, "়": None, "‌": None, "‍": None})


def _sounds(word: str) -> str:
    """বাংলার সাধারণ বানান-গোলমাল (ণ/ন, ি/ী, ক্ষ/খ …) এক করে দেখা।"""
    return word.replace("ড়", "র").replace("ক্ষ", "খ").translate(_PHONETIC).lower()


def _score(a: str, b: str) -> float:
    raw = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    sound = difflib.SequenceMatcher(None, _sounds(a), _sounds(b), autojunk=False).ratio()
    return max(raw, sound * 0.97)


def _close(word: str, choices, limit: int = 3) -> list:
    """[(মিল, শব্দ)] — ভালো মিল আগে। ছোট শব্দে মিল খুব ভালো না হলে বাদ।"""
    cutoff = 0.8 if len(word) <= 2 else 0.6
    found = [(_score(word, c), c) for c in choices if c != word and abs(len(c) - len(word)) <= 4]
    return sorted((x for x in found if x[0] >= cutoff), key=lambda x: (-x[0], x[1]))[:limit]


def _defined_words(src: _Src) -> set:
    """কোড ভাঙা থাকলেও মোটামুটি কোন কোন নাম এই ফাইলে বানানো হয়েছে।"""
    names = set()
    for i in range(len(src.norm)):
        toks = src.tokens(i)
        for n, t in enumerate(toks):
            if t[0] != "word":
                continue
            before = src.word(toks[n - 1]) if n and toks[n - 1][0] == "word" else ""
            after = toks[n + 1][3] if n + 1 < len(toks) else ""
            if after in ("=", "+=", "-=", ",") or before in _DEF | _FOR | {_NW("শ্রেণী"), "class",
                                                                             _NW("হিসেবে"), "as"}:
                names.add(src.word(t))
    return names


def _fix_keywords(src: _Src, line: int):
    """ভুল বানানের কিওয়ার্ড: যদ → যদি, নাহল → নাহলে।"""
    own = _defined_words(src)
    known = _KEYWORDS_ALL | _BUILTINS | set(ALIASES) | own
    seen = 0
    for first, last in src.statements():
        for i in range(first, last + 1):
            toks = src.tokens(i)
            near = abs(i + 1 - line) <= 2
            for n, t in enumerate(toks):
                if t[0] != "word" or not (near or (n == 0 and src.norm[last][:src.code_end(last)].endswith(":"))):
                    continue
                word = src.word(t)
                if word in known or (n and toks[n - 1][3] == "."):
                    continue
                found = [(1.0, _MISSPELT[word])] if word in _MISSPELT else _close(word, _KEYWORDS_ALL)
                for rank, (score, new) in enumerate(found):
                    seen += 1
                    if seen > 40:
                        return
                    yield _cand(src, "spelling", src.splice(i, [(t[1], t[2], new)]), i,
                                f"'{t[3]}' এর জায়গায় '{new}' লিখুন",
                                priority=1.3 + (1 - score) + rank * 0.1 + (0 if i + 1 == line else 0.2),
                                sure=score >= 0.75)


def _syntax_candidates(src: _Src, error):
    line = error.lineno or len(src.norm)
    yield from _fix_quotes(src)
    yield from _fix_tabs(src)
    yield from _fix_braces(src)
    yield from _fix_brackets(src)
    yield from _fix_words(src)
    yield from _fix_colon(src)
    yield from _fix_operators(src)
    yield from _fix_sibling(src)
    yield from _fix_indent(src)
    yield from _fix_shapes(src)
    yield from _fix_keywords(src, line)


def _syntax_fixes(src: _Src, error, filename: str) -> list:
    """এক থেকে তিন ধাপে কোডটাকে বাক্যগঠনে ঠিক করার চেষ্টা। একাধিক ভুল থাকলে সবগুলো একটাই সমাধান।"""
    queue = [(src, error, [])]
    seen = {src.text}
    old_words = {src.word(t) for i in range(len(src.norm)) for t in src.tokens(i) if t[0] == "word"}
    budget = _BUDGET
    found = []
    for _ in range(3):
        later = []
        for doc, err, chain in queue:
            for c in _syntax_candidates(doc, err):
                if budget <= 0:
                    break
                if c.text in seen:
                    continue
                seen.add(c.text)
                budget -= 1
                new = _Src(c.text)
                if not c.quotes and doc.protected() != new.protected():
                    continue
                after = _parse_error(c.text)
                if after is None:
                    unknown = _undefined(_warnings(c.text, filename))
                    # বদলে আনা শব্দটাই যদি অচেনা হয়, অনুমানটা ভুল
                    if not any(name in unknown and name not in old_words
                               for name in (new.word(t) for i in range(len(new.norm)) for t in new.tokens(i)
                                            if t[0] == "word")):
                        found.append(chain + [c])
                elif (after.lineno or 0) >= c.line:
                    later.append((new, after, chain + [c]))
        if found:
            break
        later.sort(key=lambda x: (-(x[1].lineno or 0), sum(c.priority for c in x[2])))
        queue = later[:10]
    found.sort(key=lambda chain: sum(c.priority for c in chain))
    return found


# ─────────────────────────── চলার সময়ের ভুল আর যুক্তির ভুল (বাক্যগঠন ঠিক আছে) ───────────────────────────
class _Code:
    """বাক্যগঠন ঠিক থাকা ফাইল: পাইথনের গাছ, আর গাছের জায়গা থেকে জোছনা কোডের জায়গা।"""

    def __init__(self, src: _Src, filename: str):
        self.src = src
        self.filename = filename
        python, self.smap = translate_with_map("\n".join(src.lines))
        self.tree = ast.parse(python)
        self.nodes = list(ast.walk(self.tree))
        self.parents = {child: node for node in self.nodes for child in ast.iter_child_nodes(node)}
        self.types = self._infer_all()

    def span(self, node):
        """(লাইন সূচক, শুরু, শেষ) জোছনা কোডে; কয়েক লাইনের হলে None।"""
        if node.lineno != node.end_lineno:
            return None
        smap = self.smap
        a = smap.byte_col_to_char(node.lineno, node.col_offset)
        b = smap.byte_col_to_char(node.lineno, node.end_col_offset)
        _, start = smap.to_source(node.lineno, a)
        _, end = smap.to_source(node.lineno, max(a, b - 1))
        i = node.lineno - 1
        end += 1
        for t in self.src.tokens(i):  # শেষটা কোনো শব্দের মাঝখানে পড়লে পুরো শব্দ
            if t[1] < end < t[2]:
                end = t[2]
        return i, start, end

    def text_of(self, node) -> str:
        where = self.span(node)
        return self.src.lines[where[0]][where[1]:where[2]] if where else ""

    def scope(self, node):
        while node in self.parents:
            node = self.parents[node]
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                return node
        return self.tree

    def _infer_all(self) -> dict:
        """(পরিসর, নাম) → মানের ধরন: str, int, float, input, list; একাধিক ধরন হলে None।"""
        found = {}
        assigns = []
        for node in self.nodes:
            if isinstance(node, ast.Assign):
                assigns += [(t, node.value) for t in node.targets]
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                assigns.append((node.target, node.value))
            elif isinstance(node, ast.arg):
                found.setdefault((self.scope(node), node.arg), set()).add(None)
            elif isinstance(node, (ast.For, ast.comprehension)):
                it = node.iter
                kind = "int" if isinstance(it, ast.Call) and getattr(it.func, "id", "") in _RANGE else None
                for t in ast.walk(node.target):
                    if isinstance(t, ast.Name):
                        found.setdefault((self.scope(t), t.id), set()).add(kind)
        for _ in range(3):  # ক = ইনপুট(); খ = ক — দুই-তিন ধাপ পর্যন্ত
            fresh = {k: set(v) for k, v in found.items()}
            for target, value in assigns:
                if isinstance(target, ast.Name):
                    fresh.setdefault((self.scope(target), target.id), set()).add(self._type(value, found))
                else:
                    for t in ast.walk(target):
                        if isinstance(t, ast.Name):
                            fresh.setdefault((self.scope(t), t.id), set()).add(None)
            if fresh == found:
                break
            found = fresh
        return found

    def _type(self, node, found):
        if isinstance(node, ast.Constant):
            return {str: "str", int: "int", float: "float"}.get(type(node.value))
        if isinstance(node, ast.JoinedStr):
            return "str"
        if isinstance(node, (ast.List, ast.ListComp)):
            return "list"
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", "")
            if name in _INPUT:
                return "input"
            if name in _INT_CALLS:
                return "int"
            if name in _FLOAT_CALLS:
                return "float"
            return "str" if name in _STR_CALLS else None
        if isinstance(node, ast.Name):
            kinds = found.get((self.scope(node), node.id)) or found.get((self.tree, node.id))
            return next(iter(kinds)) if kinds and len(kinds) == 1 else None
        if isinstance(node, ast.BinOp):
            a, b = self._type(node.left, found), self._type(node.right, found)
            if a in ("str", "input") or b in ("str", "input"):
                return "str" if isinstance(node.op, (ast.Add, ast.Mod, ast.Mult)) else None
            if a in ("int", "float") and b in ("int", "float"):
                return "float" if "float" in (a, b) or isinstance(node.op, ast.Div) else "int"
        if isinstance(node, ast.UnaryOp) and not isinstance(node.op, ast.Not):
            return self._type(node.operand, found)
        return None

    def type_of(self, node):
        return self._type(node, self.types)


@dataclass
class _Issue:
    kind: str
    key: tuple                # বদলের পরে এটা আর পাওয়া গেলে সমাধানটা বাতিল
    line: int                 # ১ থেকে
    cands: list = field(default_factory=list)


def _wrap(code: _Code, nodes, func: str) -> str:
    """একই লাইনের কয়েকটা অংশকে func(…) এর ভিতরে ঢোকানো।"""
    spans = [code.span(n) for n in nodes]
    edits = []
    for _, start, end in spans:
        edits += [(start, start, func + "("), (end, end, ")")]
    return code.src.splice(spans[0][0], edits)


def _add_parts(node) -> list:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _add_parts(node.left) + _add_parts(node.right)
    return [node]


def _f_text(code: _Code, node):
    """"মোট: " + মোট → f"মোট: {মোট}" (সহজ হলে তবেই)।"""
    where = code.span(node)
    parts = _add_parts(node)
    if not where or not any(isinstance(p, ast.Constant) and isinstance(p.value, str) for p in parts):
        return None
    quote, out = "", []
    for p in parts:
        text = code.text_of(p)
        if isinstance(p, ast.Constant) and isinstance(p.value, str):
            if len(text) < 2 or text[0] not in "\"'" or text[-1] != text[0] or text.startswith(text[0] * 3):
                return None
            quote = quote or text[0]
            body = text[1:-1]
            if quote in body:
                return None
            out.append(body.replace("{", "{{").replace("}", "}}"))
        else:
            if not text or any(c in text for c in "\"'\\{}:#!"):
                return None
            out.append("{" + text + "}")
    return code.src.splice(where[0], [(where[1], where[2], f"f{quote}{''.join(out)}{quote}")])


def _text_plus_number(code: _Code, error_line: int, error: str):
    """"বয়স: " + ১০ — সংখ্যাটাকে লেখা(…) করতে হবে।"""
    src = code.src
    runtime = "concatenate str" in error or ("unsupported operand" in error and "+" in error and "'str'" in error)
    for node in code.nodes:
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
            continue
        parent = code.parents.get(node)
        if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Add):
            continue  # পুরো শিকলটা একবারে
        parts = _add_parts(node)
        if code.span(node) is None:
            continue
        kinds = [code.type_of(p) for p in parts]
        has_text = any(k in ("str", "input") for k in kinds)
        numbers = [p for p, k in zip(parts, kinds) if k in ("int", "float")]
        sure = True
        if has_text and numbers:
            inputs = [p for p, k in zip(parts, kinds) if k == "input"]
            if inputs and not any(isinstance(p, ast.Constant) and isinstance(p.value, str) for p in parts):
                sure = False  # ইনপুট + সংখ্যা: সম্ভবত যোগ করতে চেয়েছিল, সেটা আলাদা নিয়ম
        elif runtime and node.lineno == error_line and "concatenate str" in error and numbers \
                and not has_text:
            # অজানা মানটা আসলে লেখা (যেমন তালিকা থেকে "৫") — সংখ্যা বানাতে চেয়েছিল হয়তো
            unknown = [p for p, k in zip(parts, kinds) if k is None]
            if len(unknown) == 1 and parts[0] is unknown[0]:
                issue = _Issue("text-value", ("text-value", node.lineno), node.lineno)
                issue.cands.append(_cand(src, "input-number", _wrap(code, unknown, "পূর্ণসংখ্যা"), node.lineno - 1,
                                         "লেখাটিকে পূর্ণসংখ্যা(…) দিয়ে সংখ্যা বানান", sure=False, priority=1.0))
                yield issue
            continue
        elif runtime and node.lineno == error_line:
            numbers = [p for p, k in zip(parts, kinds) if k is None]
            sure = has_text and len(numbers) == 1
            if not numbers:
                continue
        else:
            continue
        issue = _Issue("text-number", ("text-number", node.lineno), node.lineno)
        line = node.lineno - 1
        issue.cands.append(_cand(src, "text-number", _wrap(code, numbers, "লেখা"), line,
                                 "সংখ্যাটিকে লেখা(…) দিয়ে লেখায় বদলান", sure=sure, priority=1.0))
        joined = _f_text(code, node)
        if joined:
            issue.cands.append(_cand(src, "f-text", joined, line, "f-লেখা (f\"…{মান}\") ব্যবহার করুন",
                                     sure=False, priority=1.5, quotes=True))
        yield issue


def _number_uses(code: _Code, scope, name: str, error_line: int, error: str):
    """নামটা কোথায় সংখ্যা হিসেবে ব্যবহার হয়েছে: [(নোড, float লাগবে কিনা, নিশ্চিত কিনা)]।"""
    numeric = ("int", "float")
    for node in code.nodes:
        if not (isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load)
                and code.scope(node) is scope):
            continue
        parent = code.parents.get(node)
        here = node.lineno == error_line and "TypeError" in error
        if isinstance(parent, ast.BinOp):
            other = parent.right if parent.left is node else parent.left
            kind = code.type_of(other)
            if isinstance(parent.op, (ast.Sub, ast.Div, ast.FloorDiv, ast.Pow)) or (
                    isinstance(parent.op, ast.Mod) and parent.left is node):
                yield node, kind == "float", True
            elif isinstance(parent.op, ast.Add) and kind in numeric:
                yield node, kind == "float", True
            elif isinstance(parent.op, ast.Mult) and (kind in numeric or here):
                # "-" * ৩ ইচ্ছা করেও লেখা হতে পারে; কিন্তু লেখা * ১.৫ চলবেই না
                yield node, kind == "float", here or kind == "float"
            elif here:
                yield node, kind == "float", True
        elif isinstance(parent, ast.Compare):
            others = [x for x in [parent.left] + parent.comparators if x is not node]
            kinds = [code.type_of(x) for x in others]
            ordered = any(isinstance(op, (ast.Lt, ast.Gt, ast.LtE, ast.GtE)) for op in parent.ops)
            if any(k in numeric for k in kinds):
                yield node, "float" in kinds, True
            elif ordered and here:
                yield node, False, True
        elif isinstance(parent, ast.Call) and getattr(parent.func, "id", "") in _RANGE:
            yield node, False, True


def _input_as_number(code: _Code, error_line: int, error: str):
    """ইনপুট() সবসময় লেখা দেয়; সংখ্যা চাইলে পূর্ণসংখ্যা(ইনপুট(…))।"""
    src = code.src
    assigns = {}
    for node in code.nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigns.setdefault((code.scope(node.targets[0]), node.targets[0].id), []).append(node.value)
    for (scope, name), values in assigns.items():
        calls = [v for v in values if isinstance(v, ast.Call) and getattr(v.func, "id", "") in _INPUT]
        if not calls or code.types.get((scope, name)) != {"input"} or len(calls) != len(values):
            continue
        uses = list(_number_uses(code, scope, name, error_line, error))
        if not uses or any(code.span(v) is None for v in calls):
            continue
        func = "দশমিক" if any(u[1] for u in uses) else "পূর্ণসংখ্যা"
        sure = any(u[2] for u in uses)
        # আগে ব্যবহারের জায়গাগুলোতে লেখা(…), তারপর ইনপুট — দুটোই এক সমাধানে
        spots = {}
        for call in calls:
            where = code.span(call)
            spots.setdefault(where[0], []).append((where[1], where[2], func))
        for node in code.nodes:
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                parts = _add_parts(node)
                if any(isinstance(p, ast.Constant) and isinstance(p.value, str) for p in parts):
                    for p in parts:
                        where = code.span(p)
                        if isinstance(p, ast.Name) and p.id == name and code.scope(p) is scope and where:
                            spot = (where[1], where[2], "লেখা")
                            if spot not in spots.setdefault(where[0], []):
                                spots[where[0]].append(spot)
        new = list(src.lines)
        for i, edits in spots.items():
            line = new[i]
            for start, end, wrapper in sorted(edits, reverse=True):
                line = f"{line[:start]}{wrapper}({line[start:end]}){line[end:]}"
            new[i] = line
        first = calls[0].lineno - 1
        issue = _Issue("input-number", ("input-number", name), uses[0][0].lineno)
        issue.cands.append(_cand(src, "input-number", src.join(new), first,
                                 f"ইনপুট() এর উত্তরকে {func}(…) দিয়ে সংখ্যা বানান", sure=sure, priority=0.8))
        yield issue
    # সরাসরি: ইনপুট("…") + ১
    for node in code.nodes:
        if isinstance(node, (ast.BinOp, ast.Compare)):
            operands = [node.left, node.right] if isinstance(node, ast.BinOp) else [node.left] + node.comparators
            kinds = [code.type_of(x) for x in operands]
            for value in operands:
                if isinstance(value, ast.Call) and getattr(value.func, "id", "") in _INPUT and code.span(value) \
                        and any(k in ("int", "float") for k in kinds) \
                        and not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)):
                    func = "দশমিক" if "float" in kinds else "পূর্ণসংখ্যা"
                    issue = _Issue("input-number", ("input-inline", value.lineno), value.lineno)
                    issue.cands.append(_cand(src, "input-number", _wrap(code, [value], func), value.lineno - 1,
                                             f"ইনপুট() এর উত্তরকে {func}(…) দিয়ে সংখ্যা বানান", priority=0.8))
                    yield issue


def _decimal_input(code: _Code, error_line: int, error: str):
    """পূর্ণসংখ্যা(ইনপুট()) এ "২.৫" লেখা হলে।"""
    if "invalid literal for int()" not in error or "." not in error.split("base 10:")[-1]:
        return
    for node in code.nodes:
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") in (_NW("পূর্ণসংখ্যা"), "int") \
                and node.lineno == error_line and code.span(node.func):
            i, start, end = code.span(node.func)
            issue = _Issue("decimal", ("decimal", error_line), error_line)
            issue.cands.append(_cand(code.src, "input-number", code.src.splice(i, [(start, end, "দশমিক")]), i,
                                     "দশমিক সংখ্যা নিতে দশমিক(…) ব্যবহার করুন", sure=False, priority=1.0))
            yield issue


def _off_by_one(code: _Code, error_line: int, error: str):
    """সূচক সীমার বাইরে: শুধু ইঙ্গিত (কোনটা চেয়েছিল, কোড দেখে নিশ্চিত হওয়া যায় না)।"""
    src = code.src
    runtime = "index out of range" in error

    def is_len(node):
        return isinstance(node, ast.Call) and getattr(node.func, "id", "") in _LEN and len(node.args) == 1

    def offer(node, new, title):
        issue = _Issue("index", ("index", node.lineno), node.lineno)
        issue.cands.append(_cand(src, "index", new, node.lineno - 1, title, sure=False, priority=1.0))
        return issue

    if runtime:  # প্রতিটি i মধ্যে পরিসর(৪): ত[i]  যেখানে ত তে তিনটা মান
        for loop in code.nodes:
            if not (isinstance(loop, ast.For) and isinstance(loop.target, ast.Name) and isinstance(loop.iter, ast.Call)
                    and getattr(loop.iter.func, "id", "") in _RANGE and len(loop.iter.args) == 1
                    and isinstance(loop.iter.args[0], ast.Constant) and code.span(loop.iter.args[0])):
                continue
            for node in ast.walk(loop):
                if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) \
                        and getattr(node.slice, "id", None) == loop.target.id and node.lineno == error_line:
                    i, start, end = code.span(loop.iter.args[0])
                    text = f"দৈর্ঘ্য({code.text_of(node.value)})"
                    yield offer(loop.iter, src.splice(i, [(start, end, text)]), f"পরিসরে {text} ব্যবহার করুন")
    lengths = {}
    for node in code.nodes:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List) and isinstance(node.targets[0], ast.Name):
            lengths[node.targets[0].id] = len(node.value.elts)
    for node in code.nodes:
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and code.span(node.slice):
            i, start, end = code.span(node.slice)
            index = node.slice
            if is_len(index) and code.text_of(index.args[0]) == code.text_of(node.value):
                yield offer(index, src.splice(i, [(end, end, " - ১")]), "সূচক ১ কমান (শেষ সূচক = দৈর্ঘ্য - ১)")
            elif runtime and node.lineno == error_line and isinstance(index, ast.Constant) \
                    and index.value == lengths.get(node.value.id):
                new = str(index.value - 1).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
                if code.text_of(index).isascii():
                    new = str(index.value - 1)
                yield offer(index, src.splice(i, [(start, end, new)]), "সূচক ১ কমান (গোনা শুরু ০ থেকে)")
        elif runtime and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and is_len(node.left) \
                and isinstance(node.right, ast.Constant) and node.right.value == 1 and code.span(node) \
                and code.span(node.left):
            i, start, end = code.span(node)
            yield offer(node, src.splice(i, [(code.span(node.left)[2], end, "")]), "পরিসরের '+ ১' সরান")
        elif runtime and isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.LtE) \
                and is_len(node.comparators[0]) and code.span(node):
            i, start, end = code.span(node)
            op = next((t for t in src.tokens(i) if t[3] == "<=" and start <= t[1] < end), None)
            if op:
                yield offer(node, src.splice(i, [(op[1], op[2], "<")]), "'<=' এর জায়গায় '<' দিন")


def _loop_over_number(code: _Code, error_line: int, error: str):
    """প্রতিটি ক মধ্যে ৫: — পরিসর(৫) বাদ পড়েছে।"""
    for node in code.nodes:
        if isinstance(node, (ast.For, ast.comprehension)):
            it = node.iter
            is_len = isinstance(it, ast.Call) and getattr(it.func, "id", "") in _LEN
            if (code.type_of(it) == "int" or is_len) and code.span(it):
                issue = _Issue("range", ("range", it.lineno), it.lineno)
                issue.cands.append(_cand(code.src, "range", _wrap(code, [it], "পরিসর"), it.lineno - 1,
                                         f"{code.text_of(it)} এর জায়গায় পরিসর({code.text_of(it)}) লিখুন",
                                         priority=0.8))
                yield issue


def _missing_global(code: _Code, error_line: int, error: str):
    """কাজের ভিতরে বাইরের চলকে += করলে `বৈশ্বিক` লাগে।"""
    src = code.src
    top = {t.id for n in code.tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))
           for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name)}
    for fn in code.nodes:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        own = [n for n in ast.walk(fn) if code.scope(n) is fn]
        declared = {x for n in own if isinstance(n, (ast.Global, ast.Nonlocal)) for x in n.names}
        params = {n.arg for n in ast.walk(fn.args) if isinstance(n, ast.arg)}
        plain = {t.id for n in own if isinstance(n, (ast.Assign, ast.AnnAssign, ast.For))
                 for x in (n.targets if isinstance(n, ast.Assign) else [n.target])
                 for t in ast.walk(x) if isinstance(t, ast.Name)}
        names = {n.target.id for n in own if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name)} - plain
        unbound = re.search(r"local variable '(.+?)'", error)  # মোট = মোট + ১
        if unbound and any(isinstance(n, ast.Name) and n.id == unbound.group(1) for n in own):
            names.add(unbound.group(1))
        names = sorted(names & top - declared - params)
        if not names:
            continue
        body = fn.body[0]
        if isinstance(body, ast.Expr) and isinstance(body.value, ast.Constant) and len(fn.body) > 1:
            body = fn.body[1]  # ব্যাখ্যার লেখার পরে
        at = body.lineno - 1
        if body.lineno == fn.lineno:
            continue
        lead = src.lines[at][:len(src.lines[at]) - len(src.lines[at].lstrip(" \t"))]
        new = list(src.lines)
        new.insert(at, f"{lead}বৈশ্বিক {', '.join(names)}")
        issue = _Issue("global", ("global", fn.name, tuple(names)), fn.lineno)
        issue.cands.append(_cand(src, "global", src.join(new), at,
                                 f"কাজের ভিতরে 'বৈশ্বিক {', '.join(names)}' লিখুন", priority=0.8))
        yield issue


def _libraries() -> set:
    names = set()
    for folder, ext in ((_STDLIB, ".jn"), (os.path.join(os.path.dirname(_STDLIB), "maps"), ".json")):
        try:
            names |= {_NW(f[:-len(ext)]) for f in os.listdir(folder) if f.endswith(ext)}
        except OSError:
            pass
    return names


def _local_modules(filename: str) -> set:
    if not filename or filename.startswith("<"):
        return set()
    try:
        here = os.listdir(os.path.dirname(os.path.abspath(filename)))
    except OSError:
        return set()
    me = os.path.basename(filename)
    return {_NW(os.path.splitext(f)[0]) for f in here if f.endswith((".jn", ".py")) and f != me}


def _import_line(code: _Code, statement: str) -> str:
    """আমদানির নতুন লাইন: উপরের মন্তব্য, ব্যাখ্যা আর আগের আমদানির পরে।"""
    src = code.src
    at = 0
    body = code.tree.body
    for n, node in enumerate(body):
        doc = n == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        if isinstance(node, (ast.Import, ast.ImportFrom)) or doc:
            at = node.end_lineno
        else:
            break
    if not at:
        while at < len(src.lines) and (src.lines[at].startswith("#") or not src.lines[at].strip()):
            at += 1
    new = list(src.lines)
    new.insert(at, statement)
    return src.join(new)


def _name_issues(code: _Code, problems, error: str):
    """অচেনা নাম: আমদানি বাদ পড়েছে, নাকি বানান ভুল।"""
    src = code.src
    undefined = _undefined(problems)
    if not undefined:
        return
    libraries = _libraries()
    local = _local_modules(code.filename)
    own = set()
    for node in code.nodes:
        if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            own.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            own.add(node.name)
        elif isinstance(node, ast.arg):
            own.add(node.arg)
        elif isinstance(node, ast.alias):
            own.add((node.asname or node.name).split(".")[0])
    dotted = {n.value.id for n in code.nodes if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    python_builtins = {"print", "input", "len", "range", "str", "int", "float", "list", "dict", "set", "max",
                       "min", "sum", "abs", "round", "sorted", "True", "False", "None", "open", "type", "bool"}
    for name, problem in undefined.items():
        issue = _Issue("name", ("name", name), problem.line)
        line = problem.line - 1
        if name in dotted and (name in libraries or name in local or name in _PY_MODULES or name in _SHORT_IMPORTS) \
                and not _close(name, own, 1):
            statement = _SHORT_IMPORTS.get(name, f"আমদানি {name}")
            new = _import_line(code, statement)
            cand = _cand(src, "import", new, 0, "", priority=0.5)
            cand.title = f"'{statement}' যোগ করুন"  # "লাইন ১:" ছাড়া
            issue.cands.append(cand)
            yield issue
            continue
        if name in _FOREIGN:
            found = [(1.0, _FOREIGN[name])]
        else:
            # নিজের নামের দিকে একটু ঝোঁক: বানান ভুল সাধারণত নিজের চলকেই হয়
            mine = [(min(1.0, s + 0.03), w) for s, w in _close(name, own)]
            other = _close(name, (_BUILTINS | _KEYWORD_WORDS | python_builtins) - own)
            found = sorted(mine + other, key=lambda x: (-x[0], x[1]))[:3]
        if not found:
            continue
        spots = {}
        for i in range(len(src.norm)):
            toks = src.tokens(i)
            for n, t in enumerate(toks):
                if t[0] == "word" and src.word(t) == name and not (n and toks[n - 1][3] == "."):
                    spots.setdefault(i, []).append((t[1], t[2]))
        if not spots:
            continue
        best = found[0][0]
        for rank, (score, new_name) in enumerate(found):
            if score < best - 0.12:
                break
            new = list(src.lines)
            for i, places in spots.items():
                for start, end in sorted(places, reverse=True):
                    new[i] = new[i][:start] + new_name + new[i][end:]
            digits = re.sub(r"[0-9০-৯]", "", name) == re.sub(r"[0-9০-৯]", "", new_name)
            sure = (rank == 0 and score >= 0.8 and len(name) >= 3 and not digits
                    and (len(found) < 2 or found[1][0] <= score - 0.08))
            issue.cands.append(_cand(src, "spelling", src.join(new), min(spots),
                                     f"'{name}' এর জায়গায় '{new_name}' লিখুন", sure=sure,
                                     priority=1.0 + (1 - score) + rank * 0.1))
        yield issue


def _module_names(module: str) -> set:
    """জোছনার লাইব্রেরিতে কী কী আছে — ফাইল পড়ে (চালানো হয় না)।"""
    names = set()
    try:
        with open(os.path.join(_STDLIB, module + ".jn"), encoding="utf-8") as fh:
            python, _ = translate_with_map(fh.read())
        for node in ast.parse(python).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    except (OSError, SyntaxError, ValueError):
        pass
    try:
        with open(os.path.join(os.path.dirname(_STDLIB), "maps", module + ".json"), encoding="utf-8") as fh:
            names |= {_NW(v[0]) for v in json.load(fh)["নামগুলো"].values()}
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return {n for n in names if not n.startswith("_")}


def _attribute_issues(code: _Code, error_line: int, error: str):
    """তালিকা.যোগকর() বা গণিত.বর্গমুল() — ত্রুটিতে নামটা জানা যায়।"""
    m = re.search(r"(?:module '(.+?)'|'(\w+)' object) has no attribute '(.+?)'", error)
    if not m:
        return
    module, kind, name = m.groups()
    name = _NW(name)
    if module:
        choices = _module_names(module)
    else:
        target = {"list": list, "str": str, "dict": dict, "set": set, "tuple": tuple}.get(kind)
        if target is None:
            return
        real = {a for a in dir(target) if not a.startswith("_")}
        choices = {bn for bn, en in ALIASES.items() if en in real} | real
    found = _close(name, choices, 2)
    src = code.src
    issue = _Issue("attribute", ("attribute", name), error_line)
    for i in range(len(src.norm)):
        toks = src.tokens(i)
        spots = [(t[1], t[2]) for a, t in zip(toks, toks[1:]) if a[3] == "." and t[0] == "word" and src.word(t) == name]
        if spots and (not error_line or i + 1 == error_line):
            for rank, (score, new) in enumerate(found):
                sure = rank == 0 and score >= 0.8 and (len(found) < 2 or found[1][0] <= score - 0.08)
                issue.cands.append(_cand(src, "spelling", src.splice(i, [(a, b, new) for a, b in spots]), i,
                                         f"'.{name}' এর জায়গায় '.{new}' লিখুন", sure=sure, priority=1.0 + rank * 0.2))
            break
    if issue.cands:
        yield issue


def _import_spelling(code: _Code, error_line: int, error: str):
    """আমদানি গনিত → আমদানি গণিত"""
    libraries = _libraries()
    local = _local_modules(code.filename)
    missing = re.search(r"No module named '(.+?)'", error)
    src = code.src
    for node in code.nodes:
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names = [node.module]
        else:
            continue
        for name in names:
            top = name.split(".")[0]
            if top in libraries or top in local or top in _PY_MODULES:
                continue
            if top.isascii() and not (missing and missing.group(1).split(".")[0] == top):
                continue  # ইংরেজি লাইব্রেরি বসানো আছে কিনা না চালিয়ে বলা যায় না
            found = _close(top, libraries | local | set(_PY_MODULES), 2)
            i = node.lineno - 1
            spot = next((t for t in src.tokens(i) if t[0] == "word" and src.word(t) == top), None)
            if not found or not spot:
                continue
            issue = _Issue("import", ("import", top), node.lineno)
            whole = isinstance(node, ast.Import)  # আমদানি গনিত → পরের গনিত.পাই ও বদলাতে হবে
            for rank, (score, new) in enumerate(found):
                lines = list(src.lines)
                for k in range(len(lines)):
                    places = [(t[1], t[2]) for n, t in enumerate(src.tokens(k))
                              if t[0] == "word" and src.word(t) == top and not (n and src.tokens(k)[n - 1][3] == ".")
                              and (whole or k == i)]
                    for start, end in sorted(places if whole or k != i else [(spot[1], spot[2])], reverse=True):
                        lines[k] = lines[k][:start] + new + lines[k][end:]
                issue.cands.append(_cand(src, "import", src.join(lines), i,
                                         f"'{top}' এর জায়গায় '{new}' লিখুন", sure=rank == 0 and score >= 0.85,
                                         priority=0.8 + rank * 0.2))
            yield issue


def _semantic_issues(code: _Code, problems, error: str, error_line: int):
    """ত্রুটির বার্তা থাকলে শুধু সেই ধরনের নিয়ম; না থাকলে যেগুলো চালালে নিশ্চিত আটকাবে।"""
    kind = re.search(r"\b(\w+(?:Error|Exception))\b", error)
    kind = kind.group(1) if kind else ""
    yield_all = not kind
    if yield_all or kind in ("NameError", "AttributeError"):
        yield from _name_issues(code, problems, error)
    if yield_all or kind == "TypeError":
        yield from _input_as_number(code, error_line, error)
        yield from _text_plus_number(code, error_line, error)
        yield from _loop_over_number(code, error_line, error)
    if kind == "ValueError":
        yield from _decimal_input(code, error_line, error)
    if yield_all or kind == "IndexError":
        yield from _off_by_one(code, error_line, error)
    if yield_all or kind == "UnboundLocalError":
        yield from _missing_global(code, error_line, error)
    if kind == "AttributeError":
        yield from _attribute_issues(code, error_line, error)
    if yield_all or kind in ("ModuleNotFoundError", "ImportError"):
        yield from _import_spelling(code, error_line, error)


def _semantic_fixes(src: _Src, filename: str, error: str, error_line: int) -> list:
    code = _Code(src, filename)
    problems = _warnings(src.text, filename)
    found, taken = [], set()
    budget = 60
    for issue in _semantic_issues(code, problems, error, error_line):
        for c in issue.cands:
            if budget <= 0 or c.text in taken:
                continue
            budget -= 1
            if _parse_error(c.text) is not None:
                continue
            new = _Src(c.text)
            if not c.quotes and src.protected() != new.protected():
                continue
            after = _warnings(c.text, filename)
            if _new_warnings(problems, after):
                continue
            if issue.kind == "name" and issue.key[1] in _undefined(after):
                continue
            # একই নিয়ম নতুন কোডেও একই জায়গা ধরলে সমাধানটা কাজ করেনি (সূচকের ইঙ্গিত বাদে)
            if issue.kind in ("text-number", "input-number", "range", "global") and any(
                    again.key == issue.key for again in _semantic_issues(_Code(new, filename), after, error, error_line)):
                continue
            taken.add(c.text)
            c.key = (issue.line != error_line, not c.sure, c.priority, issue.line)
            found.append(c)
    found.sort(key=lambda c: c.key)
    return found


# ─────────────────────────── বাইরের দরজা ───────────────────────────
def _changes(old: list, new: list):
    """বদলের একটানা অংশ: (প্রথম লাইন, আগের লাইনগুলো, নতুন লাইনগুলো)।

    অর্থাৎ আগের কোডের line নম্বর থেকে before এর লাইনগুলোর জায়গায় after বসালেই new_source।
    before খালি মানে line এর আগে নতুন লাইন যোগ, after খালি মানে লাইন মুছে ফেলা।
    """
    head = 0
    while head < min(len(old), len(new)) and old[head] == new[head]:
        head += 1
    tail = 0
    while tail < min(len(old), len(new)) - head and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    return head + 1, "\n".join(old[head:len(old) - tail]), "\n".join(new[head:len(new) - tail])


def _record(src: _Src, rule: str, title: str, text: str, sure: bool, bom: str) -> dict:
    line, before, after = _changes(src.lines, _Src(text).lines)
    return {"id": f"{rule}:{line}", "title": title, "line": line, "before": before, "after": after,
            "new_source": bom + text, "sure": sure}


def _error_line(error: str, line) -> int:
    if line:
        return int(line)
    found = re.findall(r"লাইন ([0-9০-৯]+)", error)
    return int(found[-1]) if found else 0


def suggest(source: str, filename: str = "", error=None, line=None) -> list:
    """source এর সম্ভাব্য সমাধান (সবচেয়ে ভালোটা আগে, সর্বোচ্চ তিনটা)।

    error: চলার সময় দেখানো ত্রুটির লেখা (বা ব্যতিক্রম); line: যে লাইনে ত্রুটি (১ থেকে)।
    প্রতিটি সমাধান: id, title, line, before, after, new_source, sure।
    """
    try:
        return _suggest(source, filename, error, line)
    except Exception:  # noqa: BLE001 — সাহায্য করতে গিয়ে যেন নিজেই না ভাঙে
        if os.environ.get("JOSNA_DEBUG"):
            raise
        return []


def _suggest(source, filename, error, line) -> list:
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_SOURCE or "\0" in source:
        return []
    bom = "﻿" if source.startswith("﻿") else ""
    src = _Src(source[len(bom):])
    if isinstance(error, BaseException):
        error = f"({type(error).__name__}) {error}"
    error = str(error or "")[:20000]
    broken = _parse_error(src.text)
    out = []
    if broken is not None:
        chains = _syntax_fixes(src, broken, filename)
        if not chains:
            return []
        best = sum(c.priority for c in chains[0])
        texts = []
        for chain in chains:
            total = sum(c.priority for c in chain)
            if len(out) >= MAX_FIXES or total > best + 1.0 * len(chain):
                break
            final = chain[-1].text
            if final in texts:
                continue
            texts.append(final)
            titles = list(dict.fromkeys(c.title for c in chain))
            title = "; ".join(titles) if len(titles) < 3 else f"{bn_num(len(titles))}টি ভুল একসাথে ঠিক করুন"
            tied = any(other[-1].text != final and abs(sum(c.priority for c in other) - total) < 0.05
                       for other in chains)
            sure = all(c.sure for c in chain) and not tied and not out
            out.append(_record(src, chain[0].rule, title, final, sure, bom))
    else:
        for c in _semantic_fixes(src, filename, error, _error_line(error, line))[:MAX_FIXES]:
            out.append(_record(src, c.rule, c.title, c.text, c.sure, bom))
    seen = {}
    for fix in out:
        seen[fix["id"]] = seen.get(fix["id"], 0) + 1
        if seen[fix["id"]] > 1:
            fix["id"] += f":{seen[fix['id']]}"
    return out


# ─────────────────────────── কমান্ড: josna ঠিক_করো ───────────────────────────
_USAGE = """ব্যবহার:  josna ঠিক_করো ফাইল.jn [--লেখো]
  --লেখো  (--write)   নিশ্চিত সমাধানগুলো ফাইলে বসায় (আগের ফাইল .bak নামে থাকবে)
  --json              ফল JSON আকারে
  --stdin             কোড ইনপুট থেকে পড়ো (ফাইলের নাম শুধু চেনার জন্য)
  --লাইন N (--line)    যে লাইনে ভুল দেখা গেছে"""


def apply_sure(source: str, filename: str = "", line=None):
    """নিশ্চিত সমাধানগুলো একটার পর একটা বসিয়ে (নতুন কোড, [কোন কোন বদল])।"""
    done = []
    for _ in range(20):
        fix = next((f for f in suggest(source, filename, line=line) if f["sure"]), None)
        if not fix or fix["new_source"] == source:
            break
        source = fix["new_source"]
        done.append(fix)
        line = None
    return source, done


def _show(fix: dict, number: int) -> None:
    print(f"\n{bn_num(number)}) {fix['title']}" + ("" if fix["sure"] else "   (অনুমান — দেখে নিন)"))
    old = fix["before"].split("\n") if fix["before"] else []
    new = fix["after"].split("\n") if fix["after"] else []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue  # মাঝের অপরিবর্তিত লাইন দেখানোর দরকার নেই
        for mark, style, rows, start, stop in (("-", "red", old, i1, i2), ("+", "hint", new, j1, j2)):
            for k in range(start, stop):
                print("   " + colors.paint(f"{mark} {bn_num(fix['line'] + k)} | {rows[k]}", style))


def _write_with_backup(path: str, data: bytes) -> str:
    """আগের ফাইল .bak নামে রেখে (আগের কোনো .bak মুছে নয়) নতুনটা একবারে বসানো।"""
    backup, n = path + ".bak", 1
    while os.path.exists(backup):
        n += 1
        backup = f"{path}.bak{n}"
    with open(path, "rb") as fh:
        old = fh.read()
    with open(backup, "xb") as fh:
        fh.write(old)
    tmp = f"{path}.{os.getpid()}.josna-tmp"
    try:
        with open(tmp, "xb") as fh:
            fh.write(data)
        os.chmod(tmp, os.stat(path).st_mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return backup


def _take(args: list, *names):
    for name in names:
        if name in args:
            i = args.index(name)
            value = args[i + 1] if i + 1 < len(args) else ""
            del args[i:i + 2]
            return value
    return None


def main(args) -> int:
    args = list(args)
    line = _take(args, "--line", "--লাইন")
    flags = {a for a in args if a.startswith("--")}
    args = [a for a in args if not a.startswith("--")]
    write = bool(flags & {"--write", "--লেখো"})
    stdin = "--stdin" in flags
    unknown = flags - {"--write", "--লেখো", "--json", "--stdin"}
    if unknown or len(args) > 1 or (not args and not stdin) or (write and stdin):
        sys.stderr.write((f"ত্রুটি: অচেনা বিকল্প {', '.join(sorted(unknown))}\n" if unknown else "") + _USAGE + "\n")
        return 2
    if line is not None:
        try:
            line = int(line)
        except ValueError:
            sys.stderr.write("ত্রুটি: --লাইন এর পরে একটি সংখ্যা দিন।\n")
            return 2
    path = args[0] if args else ""
    try:
        if stdin:
            source = sys.stdin.buffer.read(MAX_SOURCE * 4 + 1).decode("utf-8-sig").replace("\r\n", "\n")
            bom = ""
        else:
            with open(path, "rb") as fh:
                raw = fh.read(MAX_SOURCE * 4 + 1)
            bom = "﻿" if raw.startswith(b"\xef\xbb\xbf") else ""
            source = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        sys.stderr.write("ত্রুটি: ফাইলটি UTF-8 এ লেখা নয়।\n")
        return 2
    except OSError:
        sys.stderr.write(f"ত্রুটি: '{path}' ফাইলটি পাওয়া যায়নি বা পড়া যায়নি।\n")
        return 2
    if write:
        new, done = apply_sure(source, path, line)
        if not done:
            fixes = suggest(source, path, line=line)
        else:
            try:
                backup = _write_with_backup(path, (bom + new).encode("utf-8"))
            except OSError as e:
                sys.stderr.write(f"ত্রুটি: ফাইলে লেখা যায়নি: {e}\n")
                return 1
            fixes = done
        if "--json" in flags:
            print(json.dumps({"fixes": fixes, "written": bool(done)}, ensure_ascii=False))
            return 0
        if done:
            for n, fix in enumerate(done, 1):
                _show(fix, n)
            print(f"\n{bn_num(len(done))}টি সমাধান বসানো হলো: {path}")
            print(f"আগের কোড রাখা আছে: {backup}")
            return 0
    else:
        fixes = suggest(source, path, line=line)
        if "--json" in flags:
            print(json.dumps({"fixes": fixes}, ensure_ascii=False))
            return 0
    return _report(source, path, fixes, write)


def _report(source: str, path: str, fixes: list, write: bool) -> int:
    if fixes:
        if write:
            print("নিশ্চিত হওয়ার মতো সমাধান নেই, তাই ফাইল বদলানো হয়নি। নিচের অনুমানগুলো দেখে নিজে ঠিক করুন।")
        for n, fix in enumerate(fixes, 1):
            _show(fix, n)
        if not write and any(f["sure"] for f in fixes):
            print(f"\nফাইলে বসাতে লিখুন:  josna ঠিক_করো {path} --লেখো")
        return 0
    problems = _warnings(source, path)
    if not problems:
        print("ঠিক করার মতো কিছু পাওয়া যায়নি।")
        return 0
    print("নিজে থেকে নিরাপদে ঠিক করার মতো কিছু পাওয়া যায়নি। সমস্যাগুলো:")
    for p in problems[:5]:
        print(f"  লাইন {bn_num(p.line)}: {p.message}")
    print(f"বুঝিয়ে নিতে লিখুন:  josna সহকারী \"{path} ফাইলের ভুলটা বুঝিয়ে বলো\"")
    return 0
