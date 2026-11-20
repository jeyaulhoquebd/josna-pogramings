"""জোছনা কোড চালানোর ব্যবস্থা।"""

from __future__ import annotations

import builtins
import os
import sys

from . import builtins_bn, importer
from .translator import compile_source

STDLIB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stdlib")

_ready = False


def setup():
    """বাংলা বিল্ট-ইন, .jn আমদানি এবং জোছনা স্ট্যান্ডার্ড লাইব্রেরি চালু করে।"""
    global _ready
    if _ready:
        return
    builtins_bn.install()
    importer.install()
    if STDLIB_DIR not in sys.path:
        sys.path.append(STDLIB_DIR)
    from .packages import add_to_path
    add_to_path()  # josna install দিয়ে বসানো প্যাকেজ
    _ready = True


def run_source(source: str, filename: str = "<জোছনা>", namespace: dict | None = None) -> dict:
    """জোছনা কোড চালায় এবং চলকগুলোর (variables) অভিধান ফেরত দেয়।"""
    setup()
    code = compile_source(source, filename)
    if namespace is None:
        namespace = {"__name__": "__main__", "__builtins__": builtins}
    exec(code, namespace)
    return namespace


def run_file(path: str, argv=None) -> dict:
    """একটি .jn ফাইল চালায়।"""
    setup()
    path = os.path.abspath(path)
    with open(path, encoding="utf-8-sig") as f:
        source = f.read()
    sys.argv = [path] + list(argv or [])
    script_dir = os.path.dirname(path)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)  # একই ফোল্ডারের .jn মডিউল আমদানির জন্য
    # আসল __main__ মডিউল হিসেবে চালানো, যাতে pickle আর সমান্তরাল প্রক্রিয়া কাজগুলো খুঁজে পায়
    import types
    module = types.ModuleType("__main__")
    module.__file__ = path
    module.__builtins__ = builtins
    sys.modules["__main__"] = module
    return run_source(source, path, module.__dict__)
