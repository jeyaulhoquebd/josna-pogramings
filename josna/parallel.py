"""জোছনার ফাইল থেকে আলাদা প্রক্রিয়ায় (multiprocessing) কাজ চালানোর ব্যবস্থা।

Windows আর macOS এ নতুন প্রক্রিয়া শুরু হয় একদম খালি অবস্থায় ("spawn"): পাইথন তখন
মূল ফাইলটা আবার পড়ে কাজগুলো খুঁজে নেয়। কিন্তু মূল ফাইল .jn — পাইথন সেটা পড়তে পারে না।
তাই এখানে পাইথনকে একটা ছোট সহায়ক .py দেওয়া হয়, যেটা জোছনা চালু করে মূল .jn এর
শুধু সংজ্ঞাগুলো (কাজ, শ্রেণী, আমদানি, সরল মান) নেয় — উপরের স্তরের বাকি কোড আবার চলে না,
তাই "যদি __নাম__ == '__main__'" লেখার দরকার নেই।
"""

from __future__ import annotations

import ast
import atexit
import builtins
import os
import shutil
import sys
import tempfile

_PKG_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_patched = False

_SHIM = """# জোছনা: আলাদা প্রক্রিয়ায় মূল .jn ফাইলের সংজ্ঞাগুলো আনা (স্বয়ংক্রিয়ভাবে বানানো)
import sys
sys.path.insert(0, {parent!r})
from josna.parallel import definitions as _josna_definitions
globals().update(_josna_definitions({path!r}))
"""


def _safe_value(node) -> bool:
    """সরল মান কিনা (সংখ্যা, লেখা, আর এগুলোর তালিকা/অভিধান) — এগুলো আবার চালানো নিরাপদ।"""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_safe_value(e) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(k is not None and _safe_value(k) for k in node.keys) and all(_safe_value(v) for v in node.values)
    if isinstance(node, ast.UnaryOp):
        return _safe_value(node.operand)
    return False


def definitions(path: str) -> dict:
    """একটি .jn ফাইলের কাজ, শ্রেণী, আমদানি আর সরল মানগুলো চালিয়ে namespace ফেরত দেয়।"""
    from .runtime import setup
    from .translator import to_python_tree

    setup()
    with open(path, encoding="utf-8-sig") as fh:
        source = fh.read()
    python, tree = to_python_tree(source, path)
    tree = tree if tree is not None else ast.parse(python, path)
    keep = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            keep.append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None and _safe_value(node.value):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if all(isinstance(t, ast.Name) for t in targets):
                keep.append(node)
    tree.body = keep
    folder = os.path.dirname(os.path.abspath(path))
    if folder not in sys.path:
        sys.path.insert(0, folder)
    namespace = {"__name__": "__mp_main__", "__file__": path, "__builtins__": builtins}
    exec(compile(tree, path, "exec"), namespace)
    namespace.pop("__builtins__", None)
    return namespace


def _main_jn():
    main = sys.modules.get("__main__")
    path = getattr(main, "__file__", "") or ""
    return path if path.endswith(".jn") and os.path.isfile(path) else None


def prepare_process_pool(fn=None) -> None:
    """নতুন প্রক্রিয়াগুলো যেন মূল .jn ফাইলের কাজগুলো খুঁজে পায় (spawn পদ্ধতিতে)।"""
    global _patched
    path = _main_jn()
    if _patched or not path:
        return
    import multiprocessing.spawn as spawn

    # প্রতিবার নতুন, শুধু নিজের পড়া-লেখার ফোল্ডার (mkdtemp → 0700)। আগে সবার জানা নামের
    # /tmp/josna-mp ব্যবহার হতো — একই কম্পিউটারের অন্য ব্যবহারকারী সেখানে নিজের ফাইল বসিয়ে
    # রাখলে নতুন প্রক্রিয়াগুলো সেটাই চালাত।
    shim_dir = tempfile.mkdtemp(prefix="josna-mp-")
    atexit.register(shutil.rmtree, shim_dir, ignore_errors=True)
    shim = os.path.join(shim_dir, "main.py")
    with open(shim, "w", encoding="utf-8") as fh:
        fh.write(_SHIM.format(parent=_PKG_PARENT, path=path))
    original = spawn.get_preparation_data

    def get_preparation_data(name):
        data = original(name)
        data.pop("init_main_from_name", None)
        data["init_main_from_path"] = shim
        return data

    spawn.get_preparation_data = get_preparation_data
    _patched = True
