"""ত্রুটির বার্তা বাংলায় দেখানো।

পাইথনের traceback থেকে শুধু জোছনা ফাইলের (.jn) লাইনগুলো দেখানো হয়,
বার্তা বাংলায় অনুবাদ হয়, আর সম্ভব হলে একটি পরামর্শ দেওয়া হয়।
`--debug` দিলে পূর্ণ পাইথন traceback দেখা যায়।
"""

from __future__ import annotations

import difflib
import linecache
import os
import re
import traceback

from .builtins_bn import BN_BUILTINS
from .keywords import ALIASES, KEYWORDS

_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bn_num(n) -> str:
    return str(n).translate(_TO_BN)


_TYPE_NAMES = {
    "SyntaxError": "বাক্যগঠন-ত্রুটি",
    "IndentationError": "ইন্ডেন্টেশন-ত্রুটি",
    "TabError": "ট্যাব-ত্রুটি",
    "NameError": "নাম-ত্রুটি",
    "UnboundLocalError": "স্থানীয়-চলক-ত্রুটি",
    "TypeError": "ধরন-ত্রুটি",
    "ValueError": "মান-ত্রুটি",
    "IndexError": "সূচক-ত্রুটি",
    "KeyError": "চাবি-ত্রুটি",
    "ZeroDivisionError": "শূন্য-দিয়ে-ভাগ-ত্রুটি",
    "AttributeError": "বৈশিষ্ট্য-ত্রুটি",
    "ModuleNotFoundError": "মডিউল-পাওয়া-যায়নি",
    "ImportError": "আমদানি-ত্রুটি",
    "FileNotFoundError": "ফাইল-পাওয়া-যায়নি",
    "PermissionError": "অনুমতি-ত্রুটি",
    "RecursionError": "পুনরাবৃত্তি-সীমা-ত্রুটি",
    "AssertionError": "নিশ্চিতকরণ-ত্রুটি",
    "OverflowError": "সীমা-অতিক্রম-ত্রুটি",
    "MemoryError": "মেমরি-ত্রুটি",
    "RuntimeError": "রানটাইম-ত্রুটি",
    "NotImplementedError": "এখনও-বানানো-হয়নি",
    "StopIteration": "পুনরাবৃত্তি-শেষ",
    "UnicodeDecodeError": "ইউনিকোড-ত্রুটি",
    "Exception": "ত্রুটি",
}

_MESSAGES = [
    (r"name '(.+?)' is not defined", "'{0}' নামে কিছু সংজ্ঞায়িত করা হয়নি"),
    (r"cannot access local variable '(.+?)'", "স্থানীয় চলক '{0}' এ মান দেওয়ার আগেই ব্যবহার করা হয়েছে"),
    (r"local variable '(.+?)' referenced before assignment", "স্থানীয় চলক '{0}' এ মান দেওয়ার আগেই ব্যবহার করা হয়েছে"),
    (r".*by zero", "শূন্য দিয়ে ভাগ করা যায় না"),
    (r"list index out of range", "তালিকার সূচক সীমার বাইরে"),
    (r"string index out of range", "লেখার (স্ট্রিং) সূচক সীমার বাইরে"),
    (r"tuple index out of range", "টাপলের সূচক সীমার বাইরে"),
    (r"pop from empty list", "খালি তালিকা থেকে কিছু তোলা যায় না"),
    (r"unsupported operand type\(s\) for (.+?): '(.+?)' and '(.+?)'",
     "'{1}' আর '{2}' ধরনের মানের মধ্যে '{0}' চালানো যায় না"),
    (r'can only concatenate str \(not "(.+?)"\) to str',
     "লেখার (str) সাথে শুধু লেখাই জোড়া যায়, '{0}' নয় — লেখা() দিয়ে রূপান্তর করুন"),
    (r"invalid literal for int\(\) with base 10: (.+)", "{0} কে পূর্ণসংখ্যায় রূপান্তর করা যায় না"),
    (r"could not convert string to float: (.+)", "{0} কে দশমিক সংখ্যায় রূপান্তর করা যায় না"),
    (r"module '(.+?)' has no attribute '(.+?)'", "'{0}' মডিউলে '{1}' নামে কিছু নেই"),
    (r"'(.+?)' object has no attribute '(.+?)'", "'{0}' ধরনের মানের '{1}' নামে কোনো বৈশিষ্ট্য নেই"),
    (r"No module named '(.+?)'", "'{0}' নামে কোনো মডিউল পাওয়া যায়নি"),
    (r"'(.+?)' object is not callable", "'{0}' ধরনের মানকে কাজ (ফাংশন) হিসেবে ডাকা যায় না"),
    (r"'(.+?)' object is not subscriptable", "'{0}' ধরনের মানে [] দিয়ে সূচক ব্যবহার করা যায় না"),
    (r"'(.+?)' object is not iterable", "'{0}' ধরনের মানের উপর লুপ চালানো যায় না"),
    (r"maximum recursion depth exceeded", "পুনরাবৃত্তির (recursion) সর্বোচ্চ গভীরতা পেরিয়ে গেছে"),
    (r"(.+?)\(\) missing (\d+) required positional arguments?: (.+)",
     "{0}() কাজে {1}টি প্রয়োজনীয় আর্গুমেন্ট দেওয়া হয়নি: {2}"),
    (r"(.+?)\(\) takes (\d+) positional arguments? but (\d+) (?:was|were) given",
     "{0}() কাজ {1}টি আর্গুমেন্ট নেয়, কিন্তু {2}টি দেওয়া হয়েছে"),
    (r"(.+?)\(\) got an unexpected keyword argument '(.+?)'", "{0}() কাজে '{1}' নামে কোনো আর্গুমেন্ট নেই"),
    (r"(.+?)\(\) got multiple values for argument '(.+?)'", "{0}() কাজে '{1}' আর্গুমেন্ট দুবার দেওয়া হয়েছে"),
    (r"list\.remove\(x\): x not in list", "মানটি তালিকায় নেই, তাই সরানো যায়নি"),
    (r"(.+?) is not in list", "{0} তালিকায় নেই"),
    (r"substring not found", "লেখার ভিতরে খোঁজা অংশটি পাওয়া যায়নি"),
    (r"unhashable type: '(.+?)'", "'{0}' ধরনের মানকে অভিধানের চাবি বা সেটের উপাদান করা যায় না"),
    (r"'(.+?)' object does not support item assignment", "'{0}' ধরনের মানের ভিতরের উপাদান বদলানো যায় না"),
    (r"'(.+?)' not supported between instances of '(.+?)' and '(.+?)'",
     "'{1}' আর '{2}' ধরনের মানের মধ্যে '{0}' দিয়ে তুলনা করা যায় না"),
    (r"can't multiply sequence by non-int of type '(.+?)'",
     "তালিকা বা লেখাকে শুধু পূর্ণসংখ্যা দিয়ে গুণ করা যায়, '{0}' দিয়ে নয়"),
    (r"bad operand type for unary (.+?): '(.+?)'", "'{1}' ধরনের মানের আগে '{0}' বসানো যায় না"),
    (r"too many values to unpack \(expected (\d+)", "ভাগ করে রাখার জন্য মান বেশি হয়ে গেছে (দরকার ছিল {0}টি)"),
    (r"not enough values to unpack \(expected (\d+), got (\d+)\)",
     "ভাগ করে রাখার জন্য মান কম পড়েছে (দরকার {0}টি, পাওয়া গেছে {1}টি)"),
    (r"cannot unpack non-iterable (.+?) object", "'{0}' ধরনের মানকে ভাগ করে একাধিক চলকে রাখা যায় না"),
    (r"math domain error", "গণিতের সীমার বাইরের মান (যেমন ঋণাত্মক সংখ্যার বর্গমূল বা ০ এর লগ)"),
    (r"dictionary changed size during iteration", "লুপ চলার সময় অভিধানে কিছু যোগ বা বাদ দেওয়া যায় না"),
    (r"Set changed size during iteration", "লুপ চলার সময় সেটে কিছু যোগ বা বাদ দেওয়া যায় না"),
    (r"(.+?) argument must be a string or a (?:real )?number, not '(.+?)'",
     "{0} এ লেখা বা সংখ্যা দিতে হবে, '{1}' নয়"),
    (r"\[Errno 2\] No such file or directory: (.+)", "ফাইল বা ফোল্ডার পাওয়া যায়নি: {0}"),
    (r"\[Errno 13\] Permission denied: (.+)", "এই ফাইলে কাজ করার অনুমতি নেই: {0}"),
    (r"\[Errno 21\] Is a directory: (.+)", "এটি ফাইল নয়, ফোল্ডার: {0}"),
]

# বার্তার ভিতরের পাইথন ধরনের নাম বাংলায়
_TYPE_WORDS = {
    "int": "পূর্ণসংখ্যা",
    "float": "দশমিক",
    "str": "লেখা",
    "bool": "বুলিয়ান",
    "list": "তালিকা",
    "dict": "অভিধান",
    "tuple": "টাপল",
    "set": "সেট",
    "NoneType": "কিছুনা",
    "function": "কাজ",
    "builtin_function_or_method": "বিল্ট-ইন কাজ",
    "method": "মেথড",
    "module": "মডিউল",
    "type": "ধরন",
    "range": "পরিসর",
}

_SYNTAX_MESSAGES = [
    (r"invalid syntax\. Perhaps you forgot a comma\?", "অবৈধ বাক্যগঠন — কমা (,) দিতে ভুলে গেছেন কি?"),
    (r"invalid syntax\. Maybe you meant '==' or ':=' instead of '='\?",
     "অবৈধ বাক্যগঠন — তুলনার জন্য '==' লিখুন, '=' নয়"),
    (r"invalid syntax", "অবৈধ বাক্যগঠন — লাইনটি ভালো করে দেখুন"),
    (r"expected ':'", "এখানে কোলন (:) প্রয়োজন"),
    (r"expected an indented block", "এর পরের লাইনে ইন্ডেন্ট করা (সামনে ফাঁকা দেওয়া) ব্লক প্রয়োজন"),
    (r"expected 'except' or 'finally' block", "চেষ্টা (try) এর পরে ধরো বা অবশেষে ব্লক প্রয়োজন"),
    (r"unexpected indent", "অপ্রত্যাশিত ইন্ডেন্ট — লাইনের শুরুতে অতিরিক্ত ফাঁকা আছে"),
    (r"unindent does not match any outer indentation level", "ইন্ডেন্টেশন আগের কোনো লাইনের সাথে মিলছে না"),
    (r"inconsistent use of tabs and spaces", "ইন্ডেন্টেশনে ট্যাব আর স্পেস মিশিয়ে ফেলা হয়েছে"),
    (r"unterminated triple-quoted string", "তিন-উদ্ধৃতির লেখা বন্ধ করা হয়নি"),
    (r"unterminated string literal", "লেখা (স্ট্রিং) বন্ধ করা হয়নি — শেষে উদ্ধৃতিচিহ্ন দিন"),
    (r"EOL while scanning string literal", "লেখা (স্ট্রিং) বন্ধ করা হয়নি — শেষে উদ্ধৃতিচিহ্ন দিন"),
    (r"'(.)' was never closed", "'{0}' খোলা হয়েছে কিন্তু বন্ধ করা হয়নি"),
    (r"unmatched '(.)'", "'{0}' এর সাথে মিলানো খোলা বন্ধনী নেই"),
    (r"closing parenthesis '(.)' does not match opening parenthesis '(.)'",
     "বন্ধ বন্ধনী '{0}' খোলা বন্ধনী '{1}' এর সাথে মিলছে না"),
    (r"'return' outside function", "ফেরত শুধু কাজের (ফাংশনের) ভিতরে লেখা যায়"),
    (r"'break' outside loop", "থামো শুধু লুপের ভিতরে লেখা যায়"),
    (r"'continue' not properly in loop", "চালিয়েযাও শুধু লুপের ভিতরে লেখা যায়"),
    (r"invalid character '(.)' \(U\+([0-9A-Fa-f]+)\)", "অবৈধ অক্ষর '{0}' (U+{1}) — কোডে এই চিহ্ন ব্যবহার করা যায় না"),
    (r"invalid non-printable character (U\+[0-9A-Fa-f]+)", "অদৃশ্য অবৈধ অক্ষর ({0}) আছে — লাইনটি মুছে আবার টাইপ করুন"),
    (r"invalid decimal literal", "অবৈধ সংখ্যা — সংখ্যার ঠিক পরে অক্ষর লেখা যায় না"),
    (r"expected '\('", "এখানে বন্ধনী '(' প্রয়োজন"),
    (r"positional argument follows keyword argument", "নাম দেওয়া আর্গুমেন্টের (ক=১) পরে নামহীন আর্গুমেন্ট দেওয়া যায় না"),
    (r"cannot assign to function call", "কাজ ডাকার ফলে মান রাখা যায় না — '=' এর বাম দিকে চলকের নাম দিন"),
    (r"cannot assign to literal", "সংখ্যা বা লেখায় মান রাখা যায় না — '=' এর বাম দিকে চলকের নাম দিন"),
    (r"cannot assign to expression", "এক্সপ্রেশনে মান রাখা যায় না — '=' এর বাম দিকে চলকের নাম দিন"),
    (r"expression cannot contain assignment", "এখানে '=' দেওয়া যায় না — তুলনার জন্য '==' লিখুন"),
    (r"unexpected EOF while parsing", "কোড হঠাৎ শেষ হয়ে গেছে — কোনো বন্ধনী বা ব্লক অসম্পূর্ণ"),
    (r"f-string: (.+)", "f-লেখায় (f-string) ভুল: {0}"),
    (r"Missing parentheses in call to '(.+?)'", "'{0}' এর পরে বন্ধনী () দিন"),
]

_PIP_NAMES = {
    "sklearn": "scikit-learn",
    "cv2": "opencv-python",
    "PIL": "pillow",
    "yaml": "pyyaml",
    "bs4": "beautifulsoup4",
}


def _is_user_file(filename) -> bool:
    if not filename:
        return False
    return (
        filename.endswith(".jn")
        or filename.startswith("<জোছনা")
        or filename.startswith("<ipython-input")  # IPython সেল
        or "ipykernel_" in filename               # Jupyter নোটবুকের সেল
    )


def _display_path(filename: str) -> str:
    if "ipykernel_" in filename or filename.startswith("<ipython-input"):
        return "নোটবুকের সেল"
    if filename.startswith("<"):
        return filename
    try:
        rel = os.path.relpath(filename)
    except ValueError:  # উইন্ডোজে ভিন্ন ড্রাইভ
        return filename
    return filename if rel.startswith("..") else rel


def _match(message: str, table):
    for pattern, template in table:
        m = re.match(pattern, message)
        if m:
            groups = [_TYPE_WORDS.get(g, g) if g else "" for g in m.groups()]
            return template.format(*groups)
    return None


def _type_label(exc) -> str:
    name = type(exc).__name__
    bn = _TYPE_NAMES.get(name)
    return f"{bn} ({name})" if bn else name


def _last_frame(tb):
    frame = None
    while tb is not None:
        frame = tb.tb_frame
        tb = tb.tb_next
    return frame


def _hint(exc, tb):
    if isinstance(exc, NameError):
        name = getattr(exc, "name", None)
        if not name:
            m = re.match(r"name '(.+?)' is not defined", str(exc))
            name = m.group(1) if m else None
        if name:
            candidates = set(KEYWORDS) | set(ALIASES) | set(BN_BUILTINS)
            frame = _last_frame(tb)
            if frame is not None:
                candidates |= set(frame.f_locals) | set(frame.f_globals)
            candidates = sorted(c for c in candidates if c != name and not c.startswith("__"))
            close = difflib.get_close_matches(name, candidates, n=1, cutoff=0.6)
            if close:
                return f"আপনি কি '{close[0]}' লিখতে চেয়েছেন?"
    if isinstance(exc, ModuleNotFoundError) and getattr(exc, "name", None):
        top = exc.name.split(".")[0]
        if top.isascii():
            return f"লাইব্রেরিটি ইনস্টল করুন:  pip install {_PIP_NAMES.get(top, top)}"
        return f"একই ফোল্ডারে '{top}.jn' ফাইলটি আছে কিনা দেখুন।"
    if isinstance(exc, RecursionError):
        return "পুনরাবৃত্ত কাজে থামার শর্ত (base case) ঠিক আছে কিনা দেখুন।"
    return None


def syntax_message(exc: SyntaxError) -> str:
    """বাক্যগঠন-ত্রুটির বার্তা বাংলায় (অনুবাদ না থাকলে মূল বার্তা)।"""
    raw = exc.msg or ""
    return _match(raw, _SYNTAX_MESSAGES) or raw


def format_error(exc, tb=None, debug: bool = False) -> str:
    """একটি ত্রুটিকে বাংলায় সাজানো বার্তায় রূপান্তর করে।"""
    if tb is None:
        tb = exc.__traceback__
    if debug:
        return "".join(traceback.format_exception(type(exc), exc, tb))

    lines = []
    if isinstance(exc, SyntaxError):
        lines.append("ভুল পাওয়া গেছে:")
        if exc.filename and exc.lineno:
            lines.append(f'  ফাইল "{_display_path(exc.filename)}", লাইন {bn_num(exc.lineno)}')
            source_line = linecache.getline(exc.filename, exc.lineno).strip()
            if source_line:
                lines.append(f"      {source_line}")
        raw = exc.msg or ""
        bn = _match(raw, _SYNTAX_MESSAGES)
        lines.append(f"{_type_label(exc)}: {bn or raw}")
        if bn:
            lines.append(f"  (মূল বার্তা: {raw})")
        return "\n".join(lines) + "\n"

    frames = [f for f in traceback.extract_tb(tb) if _is_user_file(f.filename)]
    if frames:
        lines.append("ভুল পাওয়া গেছে (সবশেষের লাইনটিতে ত্রুটি ঘটেছে):")
        for f in frames:
            where = "মূল অংশে" if f.name == "<module>" else f"কাজ '{f.name}' এর ভিতরে"
            lines.append(f'  ফাইল "{_display_path(f.filename)}", লাইন {bn_num(f.lineno)}, {where}')
            if f.line:
                lines.append(f"      {f.line.strip()}")

    raw = str(exc)
    if isinstance(exc, KeyError) and exc.args:
        bn = f"চাবি {raw} পাওয়া যায়নি"
    else:
        bn = _match(raw, _MESSAGES)
    lines.append(f"{_type_label(exc)}: {bn or raw}")
    if bn and bn != raw:
        lines.append(f"  (মূল বার্তা: {raw})")
    hint = _hint(exc, tb)
    if hint:
        lines.append(f"পরামর্শ: {hint}")
    return "\n".join(lines) + "\n"


def _summary(exc, tb) -> str:
    """এক লাইনে ত্রুটির বাংলা বার্তা (এডিটরে লাল দাগের উপর দেখানোর জন্য)।"""
    raw = exc.msg if isinstance(exc, SyntaxError) else str(exc)
    raw = raw or ""
    if isinstance(exc, SyntaxError):
        bn = _match(raw, _SYNTAX_MESSAGES)
    elif isinstance(exc, KeyError) and exc.args:
        bn = f"চাবি {raw} পাওয়া যায়নি"
    else:
        bn = _match(raw, _MESSAGES)
    text = f"{_type_label(exc)}: {bn or raw}"
    hint = None if isinstance(exc, SyntaxError) else _hint(exc, tb)
    if hint:
        text += f"\nপরামর্শ: {hint}"
    return text


def error_location(exc, tb=None):
    """ত্রুটিটি কোন .jn ফাইলের কোন লাইন ও কলামে, তা একটি dict এ।

    ফেরত: {"path", "line", "col", "end_col", "message"} (কলাম ০ থেকে),
    অথবা None যদি ত্রুটিটি কোনো জোছনা ফাইলে না ঘটে থাকে।
    """
    from .translator import translate_with_map

    if tb is None:
        tb = exc.__traceback__
    if isinstance(exc, SyntaxError):
        path, line = exc.filename, exc.lineno
        if not path or not line or not _is_user_file(path):
            return None
        source = "".join(linecache.getlines(path))
        if source:
            from .checker import check_source
            for p in check_source(source, path):
                if p.severity == "error":
                    return {"path": os.path.abspath(path), "line": p.line, "col": p.col,
                            "end_col": p.end_col, "message": _summary(exc, tb)}
        return {"path": os.path.abspath(path), "line": line, "col": 0, "end_col": 0,
                "message": _summary(exc, tb)}

    frames = [f for f in traceback.extract_tb(tb) if _is_user_file(f.filename)]
    if not frames:
        return None
    f = frames[-1]
    col = end_col = 0
    colno = getattr(f, "colno", None)  # পাইথন ৩.১১+, UTF-8 বাইট হিসেবে
    end_colno = getattr(f, "end_colno", None)
    source = "".join(linecache.getlines(f.filename))
    if source and colno is not None and getattr(f, "end_lineno", f.lineno) == f.lineno:
        _, smap = translate_with_map(source)
        py_col = smap.byte_col_to_char(f.lineno, colno)
        _, col = smap.to_source(f.lineno, py_col)
        if end_colno is not None:
            py_end = smap.byte_col_to_char(f.lineno, end_colno)
            _, end_col = smap.to_source(f.lineno, max(py_end - 1, py_col))
            end_col += 1
    if end_col <= col:  # পুরো লাইন
        text = linecache.getline(f.filename, f.lineno)
        col = len(text) - len(text.lstrip())
        end_col = len(text.rstrip())
    path = f.filename if f.filename.startswith("<") else os.path.abspath(f.filename)
    return {"path": path, "line": f.lineno, "col": col, "end_col": end_col,
            "message": _summary(exc, tb)}


def write_error_file(exc, tb=None) -> None:
    """JOSNA_ERROR_FILE এ ত্রুটির অবস্থান JSON হিসেবে লেখে (VS Code এক্সটেনশনের জন্য)।"""
    target = os.environ.get("JOSNA_ERROR_FILE")
    if not target:
        return
    try:
        import json
        loc = error_location(exc, tb)
        if loc is None:
            return
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(loc, fh, ensure_ascii=False)
    except Exception:  # noqa: BLE001 — এটা না পারলেও প্রোগ্রামের ত্রুটি-বার্তা দেখানো চলবে
        pass
