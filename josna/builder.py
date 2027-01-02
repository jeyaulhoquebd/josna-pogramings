"""`josna build`: একটি জোছনা প্রোজেক্টকে সাধারণ পাইথন প্রোজেক্টে রূপান্তর।

প্রতিটি .jn ফাইল .py হয়ে যায়, অন্য ফাইলগুলো (ছবি, ডেটা ...) হুবহু কপি হয়।
তৈরি হওয়া কোড চালাতে শুধু `pip install josna` লাগে। তাই সার্ভার, Docker
বা যেকোনো পাইথন টুলের (pytest, PyInstaller ...) সাথে সরাসরি ব্যবহার করা যায়।
"""

from __future__ import annotations

import ast
import os
import re
import shutil
import unicodedata

from .errors import bn_num, syntax_message
from .files import SKIP_DIRS, display_path, read_source
from .translator import compile_source, translate

HEADER = "import josna.auto  # জোছনা রানটাইম: বাংলা বিল্ট-ইন ও .jn আমদানি চালু করে\n"


def to_python(source: str) -> str:
    """জোছনা সোর্স থেকে একা চলতে পারে এমন পাইথন সোর্স।"""
    from .translator import to_python_source
    text = to_python_source(source)
    # শুধু \n এ ভাগ (পার্সারের লাইন গোনার মতো): splitlines() লেখার ভিতরের \x0c, U+2028 এও ভাগ করে
    lines = [part for part in re.split(r"(?<=\n)", text) if part]
    insert_at = 1 if lines and lines[0].startswith("#!") else 0
    # ফাইলের শুরুর ব্যাখ্যা-লেখা (docstring) আর `from __future__` এর পরে বসে। আগে বসালে docstring আর
    # docstring থাকে না (__doc__ হারিয়ে যায়), আর __future__ সবার আগে না থাকলে পাইথন ফাইলটা চালায়ই না।
    try:
        body = ast.parse(text).body
    except SyntaxError:
        body = []
    for i, node in enumerate(body):
        is_doc = (i == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                  and isinstance(node.value.value, str))
        is_future = isinstance(node, ast.ImportFrom) and node.module == "__future__"
        if not (is_doc or is_future):
            break
        insert_at = max(insert_at, node.end_lineno)
    if 0 < insert_at <= len(lines) and not lines[insert_at - 1].endswith("\n"):
        lines[insert_at - 1] += "\n"
    lines.insert(insert_at, HEADER)
    return "".join(lines)


def _py_name(name: str) -> str:
    stem = os.path.splitext(name)[0]
    # পাইথন আমদানির সময় নাম NFKC করে খোঁজে, তাই ফাইলের নামও NFKC রাখি
    return unicodedata.normalize("NFKC", stem) + ".py"


def build(src: str, out: str) -> int:
    src = os.path.abspath(src)
    out = os.path.abspath(out)
    if not os.path.isdir(src):
        print(f"ত্রুটি: '{src}' ফোল্ডারটি পাওয়া যায়নি।")
        return 2
    if out == src:
        print("ত্রুটি: উৎস আর গন্তব্য ফোল্ডার একই হতে পারে না।")
        return 2
    converted = copied = 0
    failures = []
    for root, dirs, names in os.walk(src):
        # গন্তব্য ফোল্ডারটি উৎসের ভিতরে থাকলে সেটা বাদ দিই
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")
                         and os.path.abspath(os.path.join(root, d)) != out)
        rel = os.path.relpath(root, src)
        target_dir = os.path.normpath(os.path.join(out, rel))
        os.makedirs(target_dir, exist_ok=True)
        for name in sorted(names):
            source_path = os.path.join(root, name)
            if name.endswith(".jn"):
                source = read_source(source_path)
                try:
                    compile_source(source, source_path)
                except SyntaxError as e:
                    failures.append(f"  {display_path(source_path)}, লাইন {bn_num(e.lineno or 1)}: {syntax_message(e)}")
                    continue
                with open(os.path.join(target_dir, _py_name(name)), "w", encoding="utf-8", newline="\n") as f:
                    f.write(to_python(source))
                converted += 1
            elif not name.endswith((".pyc", ".pyo")):
                shutil.copy2(source_path, os.path.join(target_dir, name))
                copied += 1

    if failures:
        print("এই ফাইলগুলোতে ভুল থাকায় রূপান্তর হয়নি:")
        print("\n".join(failures))
        return 1
    print(f"সম্পন্ন: {bn_num(converted)}টি .jn ফাইল পাইথনে রূপান্তর হয়েছে, {bn_num(copied)}টি অন্য ফাইল কপি হয়েছে।")
    print(f"ফলাফল: {display_path(out)}")
    return 0
