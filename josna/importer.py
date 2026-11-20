"""`.jn` ফাইলকে পাইথন মডিউলের মতো আমদানি (import) করার ব্যবস্থা।

`আমদানি আমার_মডিউল` লিখলে sys.path এর ফোল্ডারগুলোতে `আমার_মডিউল.jn`
(অথবা `আমার_মডিউল/__init__.jn`) খোঁজা হয়। পাইথনের নিজস্ব ফাইন্ডার
আগে চেষ্টা করে, তাই .py মডিউল ও pip লাইব্রেরি আগের মতোই কাজ করে।
"""

from __future__ import annotations

import importlib.abc
import importlib.util
import os
import sys
import unicodedata

from .cache import load_code
from .keywords import normalize_word

EXT = ".jn"


def _locate(base: str, name: str):
    """base ফোল্ডারে name মডিউলটি খোঁজে। (ফাইলের পথ, প্যাকেজ কিনা) ফেরত দেয়।"""
    pkg_init = os.path.join(base, name, "__init__" + EXT)
    if os.path.isfile(pkg_init):
        return pkg_init, True
    file = os.path.join(base, name + EXT)
    if os.path.isfile(file):
        return file, False
    if name.isascii():
        return None
    # বাংলা নাম ভিন্নভাবে টাইপ করা থাকতে পারে (যেমন "য়" দুইভাবে লেখা যায়),
    # তাই নরমালাইজ করে মিলিয়ে দেখি।
    try:
        entries = os.listdir(base)
    except OSError:
        return None
    for entry in entries:
        stem, ext = os.path.splitext(entry)
        if normalize_word(stem) != name:
            continue
        full = os.path.join(base, entry)
        if ext == EXT and os.path.isfile(full):
            return full, False
        init = os.path.join(full, "__init__" + EXT)
        if ext == "" and os.path.isfile(init):
            return init, True
    return None


class JosnaLoader(importlib.abc.Loader):
    def __init__(self, fullname: str, path: str):
        self.fullname = fullname
        self.path = path

    def create_module(self, spec):
        return None  # সাধারণ মডিউল বস্তুই যথেষ্ট

    def get_source(self, fullname):
        with open(self.path, encoding="utf-8-sig") as f:
            return f.read()

    def exec_module(self, module):
        exec(load_code(self.path), module.__dict__)


class JosnaFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        name = fullname.rpartition(".")[2]
        for entry in (path if path is not None else sys.path):
            if not isinstance(entry, str):
                continue
            base = entry or os.getcwd()
            if not os.path.isdir(base):
                continue
            hit = _locate(base, name)
            if hit is None:
                continue
            file, is_pkg = hit
            return importlib.util.spec_from_file_location(
                fullname,
                file,
                loader=JosnaLoader(fullname, file),
                submodule_search_locations=[os.path.dirname(file)] if is_pkg else None,
            )
        # কোনো .jn নেই, কিন্তু অনুবাদ-তালিকা আছে (josna/maps/<নাম>.json) — যেমন আমদানি পরিসংখ্যান
        if path is None and not name.isascii():
            from . import libmap
            if libmap.load_map(name):
                return importlib.util.spec_from_loader(fullname, _MapLoader(name))
        return None


class _MapLoader(importlib.abc.Loader):
    def __init__(self, name: str):
        self.name = name

    def create_module(self, spec):
        from . import libmap
        return libmap.make_module(self.name)

    def exec_module(self, module):
        pass


def install():
    if not any(isinstance(f, JosnaFinder) for f in sys.meta_path):
        sys.meta_path.append(JosnaFinder())
