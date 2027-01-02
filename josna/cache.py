"""`.jn` মডিউলের বাইটকোড ক্যাশ — দ্বিতীয়বার থেকে আমদানি দ্রুত হয়।

পাইথনের মতোই `__pycache__` ফোল্ডারে রাখা হয়:
    __pycache__/গণিত.josna-0.2.0.cpython-313.pyc

ফাইলের হেডারে থাকে জোছনার সংস্করণ, পাইথনের ম্যাজিক নম্বর, আর সোর্স
ফাইলের পরিবর্তনের সময় ও আকার। এর কোনোটা বদলালে ক্যাশ বাতিল হয়ে আবার
কম্পাইল হয়। ক্যাশ লেখা না গেলে (যেমন read-only ফোল্ডার) চুপচাপ বাদ যায়।
বন্ধ করতে: পরিবেশ চলক JOSNA_NO_CACHE=1, অথবা python -B।
"""

from __future__ import annotations

import importlib.util
import marshal
import os
import struct
import sys

from ._version import __version__
from .translator import compile_source

_MAGIC = b"JSNC" + __version__.encode("ascii") + b"\0" + importlib.util.MAGIC_NUMBER


def cache_path(source_path: str) -> str:
    folder = os.path.join(os.path.dirname(source_path), "__pycache__")
    stem = os.path.splitext(os.path.basename(source_path))[0]
    tag = sys.implementation.cache_tag or "python"
    # কঠোর ধরনের আলাদা ফাইল: নইলে দুই অবস্থায় পালা করে চালালে প্রতিবার আবার কম্পাইল হতো
    mode = ".strict" if os.environ.get("JOSNA_STRICT_TYPES") else ""
    return os.path.join(folder, f"{stem}.josna-{__version__}{mode}.{tag}.pyc")


def _enabled() -> bool:
    return not os.environ.get("JOSNA_NO_CACHE")


def _read_source(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _with_path(code, path: str):
    """ফোল্ডার সরালে বা কপি করলে ক্যাশের ভিতরে পুরনো পথ থেকে যায় — ত্রুটির বার্তা আর ডিবাগার ভুল ফাইল দেখাত।"""
    old = code.co_filename
    if old == path:
        return code

    def fix(c):
        if c.co_filename != old:
            return c
        return c.replace(co_filename=path, co_consts=tuple(fix(k) if isinstance(k, type(c)) else k for k in c.co_consts))
    return fix(code)


def load_code(path: str):
    """path এর .jn ফাইলের code object — ক্যাশ থেকে, নাহলে কম্পাইল করে।"""
    st = os.stat(path)
    # কঠোর ধরন (josna --কঠোর / JOSNA_STRICT_TYPES) চালু থাকলে কম্পাইল করা কোডে বাড়তি যাচাই থাকে।
    # এটা চাবিতে না থাকলে কঠোর ছাড়া বানানো ক্যাশ কঠোর অবস্থায়ও চলত — যাচাই চুপচাপ বাদ পড়ত।
    strict = b"S" if os.environ.get("JOSNA_STRICT_TYPES") else b"-"
    header = _MAGIC + strict + struct.pack("<qq", st.st_mtime_ns, st.st_size)
    cpath = cache_path(path)

    if _enabled():
        try:
            with open(cpath, "rb") as f:
                data = f.read()
            if data.startswith(header):
                return _with_path(marshal.loads(data[len(header):]), path)
        except (OSError, ValueError, EOFError, TypeError):
            pass

    code = compile_source(_read_source(path), path)

    if _enabled() and not sys.dont_write_bytecode:
        try:
            os.makedirs(os.path.dirname(cpath), exist_ok=True)
            tmp = f"{cpath}.{os.getpid()}.tmp"
            with open(tmp, "wb") as f:
                f.write(header + marshal.dumps(code))
            os.replace(tmp, cpath)  # একসাথে কয়েকটি প্রসেস লিখলেও নষ্ট হয় না
        except OSError:
            pass
    return code
