"""পাইথন কোডকে জোছনায় রূপান্তর (`josna convert`)।

ইন্টারনেটের যেকোনো পাইথন কোড বা টিউটোরিয়াল এক কমান্ডে বাংলা কোডে আনা যায়।

নিয়ম:
* কিওয়ার্ড → বাংলা (if → যদি, elif → নাহলে যদি, def → কাজ ...)
* বিল্ট-ইন → বাংলা (print → দেখাও, len → দৈর্ঘ্য ...), যদি ফাইলটি নিজে ওই নামে
  কিছু সংজ্ঞায়িত না করে
* মেথড ডাকা → বাংলা (.append( → .যোগকরো( ...), চাইলে বন্ধ করা যায়
* __init__ → __শুরু__, super → অভিভাবক
* লেখা (string), মন্তব্য, ফাঁকা জায়গা আর লাইন যেমন ছিল তেমনই থাকে

নিরাপত্তা: রূপান্তরের পর ফলটি আবার পাইথনে ফিরিয়ে মূল কোডের সাথে মিলিয়ে দেখা হয়
(ast তুলনা)। না মিললে রূপান্তর বাতিল হয়।
"""

from __future__ import annotations

import ast
import builtins
import io
import keyword
import re
import tokenize

from .builtins_bn import BN_BUILTINS
from .keywords import ALIASES

KEYWORD_TO_BN = {
    "if": "যদি", "elif": "নাহলে যদি", "else": "নাহলে", "while": "যতক্ষণ", "for": "প্রতিটি",
    "in": "মধ্যে", "break": "থামো", "continue": "চালিয়েযাও", "pass": "পাস", "def": "কাজ",
    "return": "ফেরত", "lambda": "লাম্বডা", "yield": "ফলন", "class": "শ্রেণী", "global": "বৈশ্বিক",
    "nonlocal": "অস্থানীয়", "import": "আমদানি", "from": "থেকে", "as": "হিসেবে", "and": "এবং",
    "or": "অথবা", "not": "না", "is": "হলো", "True": "সত্য", "False": "মিথ্যা", "None": "কিছুনা",
    "try": "চেষ্টা", "except": "ধরো", "finally": "অবশেষে", "raise": "তোলো", "assert": "নিশ্চিত",
    "with": "সাথে", "del": "মুছো", "async": "অসমলয়", "await": "অপেক্ষা",
}
SOFT_KEYWORDS = {"match": "মিলাও", "case": "ক্ষেত্রে"}

# বিল্ট-ইন নাম → বাংলা (print → দেখাও আলাদা করে, কারণ দেখাও নিজেই একটি কাজ)
BUILTIN_TO_BN = {"print": "দেখাও", "input": "ইনপুট"}
for _bn, _obj in BN_BUILTINS.items():
    _name = getattr(_obj, "__name__", None)
    if _name and getattr(builtins, _name, None) is _obj and _name not in BUILTIN_TO_BN:
        BUILTIN_TO_BN[_name] = _bn
BUILTIN_TO_BN["exit"] = "প্রস্থান"
BN_TO_BUILTIN = {bn: en for en, bn in BUILTIN_TO_BN.items()}

METHOD_TO_BN, DUNDER_TO_BN = {}, {}
for _bn, _en in ALIASES.items():
    if _en.startswith("__"):
        DUNDER_TO_BN[_en] = _bn
    elif _bn == "অভিভাবক":
        DUNDER_TO_BN["super"] = _bn
    else:
        METHOD_TO_BN.setdefault(_en, _bn)

_TO_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


class ConvertError(Exception):
    """রূপান্তর করা যায়নি (বার্তা বাংলায়)।"""


def _bound_names(tree) -> set:
    """ফাইলে যে নামগুলো নিজে সংজ্ঞায়িত হয় (সেগুলোর বাংলা করা যাবে না)।"""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            names.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif type(node).__name__ in ("MatchAs", "MatchStar", "TypeVar", "ParamSpec", "TypeVarTuple") and node.name:
            names.add(node.name)
        elif type(node).__name__ == "MatchMapping" and node.rest:
            names.add(node.rest)
    return names


def _keyword_arg_positions(tree) -> set:
    """f(range=১) এর মতো কিওয়ার্ড-আর্গুমেন্টের নামের অবস্থান (বদলানো যাবে না)।"""
    spots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg and hasattr(node, "lineno"):
            spots.add((node.lineno, node.arg))
    return spots


def python_to_josna(source: str, bangla_digits: bool = False, methods: bool = True,
                    builtin_names: bool = True, verify: bool = True) -> str:
    """পাইথন কোড → জোছনা কোড।"""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise ConvertError(f"পাইথন কোডে বাক্যগঠনের ভুল আছে (লাইন {e.lineno}): {e.msg}") from e
    bound = _bound_names(tree)
    kwarg_spots = _keyword_arg_positions(tree)
    # `from numpy import *` এর পরে sum, max, print … আর বিল্ট-ইন নাও হতে পারে; বাংলা নাম দিলে সেটা
    # সবসময় বিল্ট-ইনটাকেই বোঝাত — প্রোগ্রামের অর্থ চুপচাপ বদলে যেত। তাই তখন নামগুলো যেমন আছে থাকে।
    if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
        builtin_names = False
    # `builtins.len = …` বা patch("builtins.open", …) এ বিল্ট-ইনটাই বদলায়; বাংলা নামটা আসলটাকেই ধরে রাখত
    if re.search(r"\bbuiltins\b", source):
        builtin_names = False

    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    replacements = []  # (লাইন, শুরু, শেষ, নতুন লেখা)
    significant = [t for t in tokens if t.type not in (tokenize.NL, tokenize.COMMENT, tokenize.INDENT,
                                                        tokenize.DEDENT, tokenize.ENCODING)]
    line_first = {}
    line_last = {}
    for t in significant:
        if t.type == tokenize.NEWLINE:
            continue
        line_first.setdefault(t.start[0], t)
        line_last[t.start[0]] = t

    for idx, tok in enumerate(significant):
        prev = significant[idx - 1] if idx > 0 else None
        nxt = significant[idx + 1] if idx + 1 < len(significant) else None
        after_dot = prev is not None and prev.type == tokenize.OP and prev.string == "."
        new = None
        if tok.type == tokenize.NAME:
            word = tok.string
            if word in DUNDER_TO_BN and not (word == "super" and word in bound):
                new = DUNDER_TO_BN[word]
            elif after_dot:
                if methods and word in METHOD_TO_BN and nxt is not None and nxt.string == "(":
                    new = METHOD_TO_BN[word]
            elif keyword.iskeyword(word) and word in KEYWORD_TO_BN:
                new = KEYWORD_TO_BN[word]
            elif word in SOFT_KEYWORDS:
                first = line_first.get(tok.start[0])
                last = line_last.get(tok.start[0])
                if first is tok and last is not None and last.string == ":" and nxt is not None \
                        and nxt.string not in ("=", ".", ",", ")", ":"):
                    new = SOFT_KEYWORDS[word]
            elif builtin_names and word in BUILTIN_TO_BN and word not in bound:
                is_kwarg = nxt is not None and nxt.string == "=" and (tok.start[0], word) in kwarg_spots
                if not is_kwarg:
                    new = BUILTIN_TO_BN[word]
        elif tok.type == tokenize.NUMBER and bangla_digits:
            if not tok.string.lower().startswith(("0x", "0o", "0b")):
                new = tok.string.translate(_TO_BN_DIGITS)
        if new is not None and new != tok.string:
            replacements.append((tok.start, tok.end, new))

    lines = re.split(r"(?<=\n)", source)  # টোকেনাইজারের মতো শুধু \n এ (splitlines \x0c, U+2028 এও ভাগ করে)
    for (srow, scol), (erow, ecol), new in sorted(replacements, reverse=True):
        if srow != erow:
            continue
        line = lines[srow - 1]
        lines[srow - 1] = line[:scol] + new + line[ecol:]
    result = "".join(lines)

    if verify:
        problem = check_equivalent(source, result)
        if problem and builtin_names:
            # যেমন f"{len(x)=}" নিজের লেখাটাও দেখায়: নাম বদলালে আউটপুট বদলাত। ইংরেজি নাম রেখে আবার চেষ্টা
            return python_to_josna(source, bangla_digits, methods, False, verify)
        if problem:
            raise ConvertError(f"রূপান্তর যাচাইয়ে মেলেনি, তাই বাতিল করা হলো: {problem}")
    return result


class _Normalize(ast.NodeTransformer):
    """জোছনা থেকে ফেরা কোডে বাংলা বিল্ট-ইন নামকে ইংরেজিতে ফিরিয়ে তুলনা করার জন্য।"""

    def visit_Name(self, node):
        if node.id in BN_TO_BUILTIN:
            node.id = BN_TO_BUILTIN[node.id]
        return node


def check_equivalent(python_source: str, josna_source: str):
    """জোছনা কোডটি মূল পাইথনের মতো একই প্রোগ্রাম কিনা। মিললে কিছুনা, নইলে কারণ।"""
    from .translator import translate
    try:
        back = ast.parse(translate(josna_source))
    except SyntaxError as e:
        return f"রূপান্তরিত কোড পার্স হয়নি (লাইন {e.lineno}): {e.msg}"
    original = ast.dump(ast.parse(python_source))
    again = ast.dump(_Normalize().visit(back))
    if original != again:
        return "ফেরত আনা কোড মূল কোডের সাথে এক নয়"
    return None


# ───────────── পেস্ট করা কোড পাইথন কিনা ─────────────
_PY_HINTS = ("def ", "class ", "import ", "from ", "print(", "return", "for ", "while ", "if ", "elif ", "else:",
             "try:", "except", "with ", "lambda", "True", "False", "None", "len(", "range(", "input(")


def looks_like_python(text: str) -> bool:
    """এডিটরে পেস্ট করা লেখা কি পাইথন কোড (জোছনা নয়)? সন্দেহ থাকলে মিথ্যা।"""
    import textwrap
    from .keywords import KEYWORDS
    stripped = textwrap.dedent(text).strip()
    if len(stripped) < 6 or "\n" not in stripped and not any(h in stripped for h in ("print(", "import ", "def ")):
        return False
    if any(word in stripped for word in KEYWORDS if len(word) > 2 and not word.isascii()):
        return False  # বাংলা কিওয়ার্ড আছে — এটা জোছনাই
    hits = sum(1 for h in _PY_HINTS if h in stripped)
    if hits < 1:
        return False
    try:
        ast.parse(stripped)
    except SyntaxError:
        return False
    return True


def convert_pasted(text: str, bangla_digits: bool = False):
    """(পাইথন_কিনা, রূপান্তরিত লেখা)। পাইথন না হলে বা রূপান্তর না হলে (মিথ্যা, মূল লেখা)।"""
    if not looks_like_python(text):
        return False, text
    import textwrap
    indent = text[:len(text) - len(text.lstrip(" \t"))] if text.strip() else ""
    body = textwrap.dedent(text)
    try:
        converted = python_to_josna(body, bangla_digits=bangla_digits)
    except ConvertError:
        return False, text
    if indent and "\n" not in text.strip():
        converted = indent + converted.lstrip()
    if not text.endswith("\n"):
        converted = converted.rstrip("\n")
    return True, converted
