"""শিক্ষকের ক্লাস: ফাইল আদান-প্রদান করে কাজ দেওয়া, জমা নেওয়া আর যাচাই। সার্ভার বা অ্যাকাউন্ট লাগে না।

শিক্ষক একটি কাজের ফাইল (.jnclass) পাঠান, ছাত্র একটি জমা ফাইল (.jnsubmit) ফেরত পাঠায়
(মেসেঞ্জার, পেনড্রাইভ বা ইমেইলে)।

    josna ক্লাস কাজ_বানাও [--নাম "..." --শ্রেণি "..." --শেষ "..." --অনুশীলন ১,৩ --আইসিটি ১২
                          --কোর্স ৯ --নিজের কাজ.json --ফোল্ডার পথ]
    josna ক্লাস খোলো ফাইল.jnclass                  (ছাত্র) নাম ও রোল দিয়ে কাজের ফোল্ডার বানায়
    josna ক্লাস যাচাই [ফোল্ডার]                     (ছাত্র) নিজে যাচাই
    josna ক্লাস জমা_ফাইল_বানাও [ফোল্ডার]             (ছাত্র) জমা_<রোল>_<নাম>.jnsubmit
    josna ক্লাস দেখো ফোল্ডার [--কাজ f.jnclass] [--হ্যাঁ] [--দেখাও জমা] [--তবু জমা,জমা]   (শিক্ষক)

নিরাপত্তা: অন্যের লেখা কোড চালানো ঝুঁকির কাজ। এখানে কয়েকটি বাধা আছে: ফাইল, নেটওয়ার্ক,
সিস্টেম ইত্যাদি ব্যবহার করে এমন কোড আগে থেকে পড়ে আটকানো (শিক্ষক কোড দেখে অনুমতি না দিলে
চলে না), প্রতিটি চালানো খালি অস্থায়ী ফোল্ডারে, সময়, আউটপুট ও মেমরির সীমা, চাবি বা
JOSNA_HOME ছাড়া ছোট পরিবেশ, python -I, আর Windows এ নতুন প্রসেস খোলা বন্ধ। তবু এটি আসল
স্যান্ডবক্স নয়: কোড পড়ে ধরার পদ্ধতি সব কৌশল ধরতে পারে না, আর চলমান প্রোগ্রাম আপনার
অ্যাকাউন্টের অধিকারেই চলে। অচেনা কারও ফাইল চালাবেন না।
"""

from __future__ import annotations

import ast
import csv
import hashlib
import html
import io
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from . import course, ict, practice
from .errors import bn_num
from .keywords import normalize_word
from .translator import to_python_tree

CLASS_FORMAT, SUB_FORMAT, VERSION = "josna-class", "josna-submission", 1
MAX_CLASS_BYTES = 256 * 1024
MAX_SUBMIT_BYTES = 1024 * 1024
MAX_TASKS, MAX_TESTS, MAX_SUBMISSIONS = 20, 30, 200
MAX_CODE, MAX_PROMPT, MAX_TITLE = 30000, 4000, 120
TIME_LIMIT = 10                 # সেকেন্ড, প্রতিটি চালানো (ধীর কম্পিউটারে চালু হতেই কয়েক সেকেন্ড লাগতে পারে)
MAX_OUTPUT = 200 * 1024         # বাইট
WORK_FILE = "ক্লাস.json"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WARNING = ("ছাত্রদের কোড আপনার কম্পিউটারেই চলবে। সন্দেহজনক কোড আগে থেকে আটকে রাখা হয় আর সময়ের সীমা থাকে, "
           "তবু এটি পুরোপুরি নিরাপদ স্যান্ডবক্স নয়। শুধু চেনা ছাত্রদের জমা চালান।")


class ClassError(ValueError):
    """ব্যবহারকারীকে দেখানোর মতো বাংলা ভুল।"""


# ─────────── কোড না চালিয়ে পড়ে দেখা ───────────
SAFE_MODULES = {normalize_word(m) for m in (
    "গণিত", "এলোমেলো", "বাংলা", "তারিখ", "পঞ্জিকা", "বাংলাদেশ", "অ্যালগরিদম", "ডেটাকাঠামো",
    "math", "random", "collections", "functools", "itertools", "heapq", "bisect", "string", "decimal",
    "fractions", "datetime", "statistics", "re", "copy", "time")}
_NAMES = {
    "খোলো": "ফাইল খোলে", "open": "ফাইল খোলে",
    "eval": "লেখা থেকে কোড চালায়", "exec": "লেখা থেকে কোড চালায়", "compile": "লেখা থেকে কোড চালায়",
    "__import__": "লুকিয়ে আমদানি করে", "getattr": "নাম ঘুরিয়ে ভিতরের জিনিস ধরে",
    "setattr": "নাম ঘুরিয়ে ভিতরের জিনিস বদলায়", "delattr": "নাম ঘুরিয়ে ভিতরের জিনিস মোছে",
    "globals": "প্রোগ্রামের ভিতরের তালিকা ঘাঁটে", "locals": "প্রোগ্রামের ভিতরের তালিকা ঘাঁটে",
    "vars": "প্রোগ্রামের ভিতরের তালিকা ঘাঁটে", "breakpoint": "ডিবাগার খোলে", "help": "সাহায্য ব্যবস্থা খোলে",
    "সাহায্য": "সাহায্য ব্যবস্থা খোলে", "দ্রুত": "কম্পাইলার চালায়",
    # নিচেরগুলো "আমদানি *" দিয়ে খালি নাম হয়ে আসতে পারে
    "update_wrapper": "নাম-লেখা দিয়ে বৈশিষ্ট্য কপি করে", "wraps": "নাম-লেখা দিয়ে বৈশিষ্ট্য কপি করে",
    "singledispatch": "লেখা থেকে কোড চালাতে পারে", "singledispatchmethod": "লেখা থেকে কোড চালাতে পারে",
    "Formatter": "ছাঁচ দিয়ে ভিতরের জিনিস ধরে", "dsviz": "ভিতরের মডিউল ধরে",
    "তালিকা_থেকে_যোগ": "নাম-লেখা দিয়ে বৈশিষ্ট্য বদলায়",
}
DANGEROUS_NAMES = {normalize_word(k): v for k, v in _NAMES.items()}
DENY_ATTRS = {normalize_word(a) for a in (
    "os", "sys", "subprocess", "socket", "shutil", "builtins", "bltns", "importlib", "ctypes", "pathlib", "posix",
    "nt", "multiprocessing", "webbrowser", "inspect", "types", "operator", "attrgetter", "methodcaller", "copyreg",
    "linecache", "tokenize", "codecs", "dsviz", "system", "popen", "Formatter", "get_field", "modules",
    "তালিকা_থেকে_যোগ", "update_wrapper", "wraps", "singledispatch", "singledispatchmethod")}
SAFE_DUNDERS = {f"__{n}__" for n in (
    "init new name main doc str repr format len eq ne lt gt le ge hash bool int float round index iter next reversed "
    "contains getitem setitem delitem call enter exit post_init neg pos abs invert add sub mul truediv floordiv mod "
    "pow matmul and or xor lshift rshift radd rsub rmul rtruediv rfloordiv rmod rpow iadd isub imul itruediv").split()}
# অবস্থান ধরে "ধরন মেলানো" (case int(x)) শুধু এই ধরনগুলোতে; অন্যগুলোতে __match_args__ থেকে যেকোনো বৈশিষ্ট্য পড়ে
_PLAIN_TYPES = {normalize_word(n) for n in (
    "int float str bool bytes list tuple set frozenset dict পূর্ণসংখ্যা দশমিক লেখা বুলিয়ান তালিকা টাপল সেট অভিধান").split()}
_FRAME_PREFIXES = ("f_", "gi_", "cr_", "ag_", "tb_", "co_", "func_")


def _tree_of(source: str):
    python, tree = to_python_tree(source, "<ক্লাস>")
    return tree if tree is not None else ast.parse(python, "<ক্লাস>")


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")


def _bound_names(node) -> list:
    """যেসব নাম সাধারণ লেখা হিসেবে গাছে থাকে: কাজ/ধরনের নাম, "হিসেবে", প্যারামিটার, কিওয়ার্ড, ধরন-মেলানোর নাম।"""
    keys = {ast.FunctionDef: ("name",), ast.AsyncFunctionDef: ("name",), ast.ClassDef: ("name",),
            ast.alias: ("asname",), ast.ExceptHandler: ("name",), ast.arg: ("arg",), ast.keyword: ("arg",)}
    wanted = keys.get(type(node)) or {"MatchAs": ("name",), "MatchStar": ("name",),
                                      "MatchMapping": ("rest",)}.get(type(node).__name__, ())
    out = [getattr(node, key) for key in wanted]
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        out = node.names
    return [name for name in out if name]


def risks(source: str) -> tuple:
    """(ঝুঁকির কারণগুলো, বাক্যগঠনের ভুল)। কোড চালানো হয় না; শুধু গঠন পড়ে দেখা হয়।"""
    try:
        tree = _tree_of(source)
    except (SyntaxError, ValueError) as e:
        return [], f"কোডে বাক্যগঠনের ভুল আছে (লাইন {bn_num(getattr(e, 'lineno', 0) or 0)})"
    except (RecursionError, MemoryError):
        return ["কোডটি এত জটিল যে পড়ে দেখা গেল না"], ""
    own = set()  # নিজের বানানো বৈশিষ্ট্য ও পদ্ধতির নাম (যেমন self._ব্যালেন্স)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            own.add(node.attr)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            own.add(node.name)
        elif isinstance(node, ast.ClassDef):
            own.update(t.id for s in node.body if isinstance(s, ast.Assign) for t in s.targets
                       if isinstance(t, ast.Name))
    assigned = {normalize_word(n.id) for n in ast.walk(tree)
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    assigned |= {normalize_word(x) for n in ast.walk(tree) for x in _bound_names(n)}
    found = []

    def flag(text):
        if text not in found:
            found.append(text)

    def attribute(name):
        name = normalize_word(name)
        if _is_dunder(name):
            if name not in SAFE_DUNDERS:
                flag(f"ভিতরের বিশেষ নাম ব্যবহার করেছে ({name})")
        elif name in DENY_ATTRS or name.startswith(_FRAME_PREFIXES) or "__" in name.strip("_") \
                or (name.startswith("_") and (name not in own or name.lstrip("_") in DENY_ATTRS)):
            flag(f"'.{name}' ব্যবহার করেছে")

    def module(name):
        if normalize_word(name.split(".")[0]) not in SAFE_MODULES:
            flag(f"'{name}' আমদানি করেছে (ফাইল, নেটওয়ার্ক বা সিস্টেম ব্যবহার হতে পারে)")
        for part in name.split(".")[1:]:
            attribute(part)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                flag("পাশের ফাইল থেকে আমদানি করেছে")
            else:
                module(node.module or "")
            for alias in node.names:
                if alias.name != "*":
                    attribute(alias.name)
        elif isinstance(node, ast.Name):
            name = normalize_word(node.id)
            if name.startswith("__josna_check_"):
                continue
            if name.startswith("__josna_"):
                flag("সমান্তরাল প্রক্রিয়া চালায়")
            elif name in DANGEROUS_NAMES:
                flag(f"{DANGEROUS_NAMES[name]} ({name})")
            elif _is_dunder(name) and name not in SAFE_DUNDERS:
                flag(f"ভিতরের বিশেষ নাম ব্যবহার করেছে ({name})")
        elif isinstance(node, ast.Attribute):
            attribute(node.attr)
        elif type(node).__name__ == "MatchClass":
            for name in node.kwd_attrs:
                attribute(name)
            kind = normalize_word(node.cls.id) if isinstance(node.cls, ast.Name) else ""
            if node.patterns and (kind not in _PLAIN_TYPES or kind in assigned):
                flag("ধরন মেলানোয় অবস্থান দিয়ে বৈশিষ্ট্য পড়ছে")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if "__" in node.value and node.value not in SAFE_DUNDERS:
                flag("লেখার ভিতরে __ আছে (ভিতরের নাম ধরার কৌশল হতে পারে)")
        for name in _bound_names(node):  # কাজ, ধরন, "হিসেবে" ইত্যাদির নাম Name নোড নয়
            name = normalize_word(name)
            if _is_dunder(name) and name not in SAFE_DUNDERS:
                flag(f"ভিতরের বিশেষ নাম ব্যবহার করেছে ({name})")
    return found[:8], ""


# ─────────── ফাইল পড়া ও যাচাই (বাইরের ফাইল: কিছুই বিশ্বাস করা হয় না) ───────────
def read_json(path: str, limit: int) -> dict:
    try:
        if not os.path.isfile(path):
            raise ClassError("ফাইলটি পাওয়া যায়নি।")
        with open(path, "rb") as fh:
            raw = fh.read(limit + 1)
    except OSError as e:
        raise ClassError(f"ফাইলটি পড়া যায়নি: {e}") from None
    if len(raw) > limit:
        raise ClassError(f"ফাইলটি অনেক বড় ({bn_num(limit // 1024)} KB এর বেশি)।")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ClassError("ফাইলটি পড়া যায়নি: এটি ঠিক JSON নয়। পাঠানোর সময় নষ্ট হয়ে থাকতে পারে।") from None
    if not isinstance(data, dict):
        raise ClassError("ফাইলের গঠন ঠিক নয়।")
    return data


def _text(data: dict, key: str, limit: int, required: bool = False) -> str:
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit or "\0" in value:
        raise ClassError(f"ফাইলের '{key}' অংশটি ঠিক নয় বা অনেক বড়।")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ClassError(f"ফাইলের '{key}' অংশে ভাঙা অক্ষর আছে।") from None
    if required and not value.strip():
        raise ClassError(f"'{key}' ফাঁকা রাখা যাবে না।")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _list(data: dict, key: str, limit: int) -> list:
    value = data.get(key)
    if not isinstance(value, list) or not 1 <= len(value) <= limit or not all(isinstance(x, dict) for x in value):
        raise ClassError(f"ফাইলের '{key}' অংশে ১ থেকে {bn_num(limit)}টি জিনিস থাকতে হবে।")
    return value


def _header(data: dict, fmt: str, what: str) -> None:
    if data.get("format") != fmt:
        raise ClassError(f"এটি জোছনার {what} ফাইল নয়।")
    if data.get("version") != VERSION:
        raise ClassError("ফাইলটি জোছনার অন্য সংস্করণে বানানো। দুজনের জোছনা হালনাগাদ করুন।")


def _safe_code(text: str, where: str) -> str:
    """কাজের ফাইলের ভিতরের কোড ছাত্রের কম্পিউটারে চলে, তাই ঝুঁকির কিছু থাকলে পুরো ফাইল বাতিল।"""
    reasons, syntax = risks(text)
    if reasons:
        raise ClassError(f"{where}: {reasons[0]}। নিরাপত্তার জন্য এই কাজ নেওয়া যাবে না।")
    if syntax:
        raise ClassError(f"{where}: {syntax}।")
    return text


def _test(test: dict, where: str) -> dict:
    if "output" in test:
        return {"input": _text(test, "input", MAX_PROMPT), "output": _text(test, "output", MAX_PROMPT, required=True)}
    out = {"call": _safe_code(_text(test, "call", 500, required=True), where)}
    if test.get("raises"):
        out["raises"] = _text(test, "raises", 60)
        if not out["raises"].isidentifier():
            raise ClassError(f"{where}: পরীক্ষার ত্রুটির নাম ঠিক নয়।")
    else:
        out["expect"] = _safe_code(_text(test, "expect", 2000, required=True), where)
    if test.get("setup"):
        out["setup"] = _safe_code(_text(test, "setup", 2000), where)
    return out


def validate_class(data: dict) -> dict:
    _header(data, CLASS_FORMAT, "কাজের (.jnclass)")
    ident = _text(data, "id", 32, required=True)
    if not re.fullmatch(r"[0-9a-f]{8,32}", ident):
        raise ClassError("কাজের ফাইলের পরিচয়-সংখ্যা ঠিক নয়।")
    tasks = []
    for no, task in enumerate(_list(data, "tasks", MAX_TASKS), 1):
        where = f"কাজ {bn_num(no)}"
        tasks.append({"title": _text(task, "title", MAX_TITLE, required=True),
                      "prompt": _text(task, "prompt", MAX_PROMPT),
                      "starter": _safe_code(_text(task, "starter", MAX_CODE), where),
                      "tests": [_test(t, where) for t in _list(task, "tests", MAX_TESTS)],
                      "source": _text(task, "source", 40)})
    return {"format": CLASS_FORMAT, "version": VERSION, "id": ident,
            "title": _text(data, "title", MAX_TITLE, required=True), "class_name": _text(data, "class_name", 60),
            "deadline": _text(data, "deadline", 60), "created": _text(data, "created", 40), "tasks": tasks}


def load_class(path: str) -> dict:
    return validate_class(read_json(path, MAX_CLASS_BYTES))


def clean_person(name, roll) -> tuple:
    def clean(value, limit, label):
        text = " ".join(unicodedata.normalize("NFC", str(value or "")).split())
        text = "".join(c for c in text if c in "\u200c\u200d" or unicodedata.category(c)[0] != "C")
        if not text:
            raise ClassError(f"{label} লিখুন।")
        if len(text) > limit:
            raise ClassError(f"{label} {bn_num(limit)} অক্ষরের বেশি হতে পারবে না।")
        return text
    return clean(name, 60, "নাম"), clean(roll, 20, "রোল")


def load_submission(path: str) -> dict:
    data = read_json(path, MAX_SUBMIT_BYTES)
    _header(data, SUB_FORMAT, "জমা (.jnsubmit)")
    name, roll = clean_person(_text(data, "name", 100), _text(data, "roll", 40))
    answers = {}
    for item in _list(data, "answers", MAX_TASKS):
        no = item.get("no")
        if type(no) is not int or not 1 <= no <= MAX_TASKS or no in answers:
            raise ClassError("জমার কাজের নম্বরগুলো ঠিক নয়।")
        answers[no] = _text(item, "source", MAX_CODE).lstrip("\ufeff")
    # ছাত্রের নিজের হিসাব (passed/total) পড়া হয় না: শিক্ষকের কম্পিউটারে আবার পরীক্ষা হয়
    return {"class_id": _text(data, "class_id", 32, required=True), "name": name, "roll": roll,
            "time": _text(data, "time", 40), "answers": answers}


# ─────────── কাজের ফাইল বানানো (শিক্ষক) ───────────
def _source_tasks() -> dict:
    """অনুশীলন, আইসিটি আর কোর্স থেকে যেগুলো ক্লাসে দেওয়া যায় (ফাইল বা সিস্টেম লাগে না এমন)।"""
    found = {"practice": {}, "ict": {}, "course": {}}
    for ex in practice.load():
        found["practice"][ex["id"]] = (ex, ex["prompt"])
    for q in ict.load():
        if q["type"] == "code":
            prompt = q["task"] + (f"\n\nসি প্রোগ্রাম:\n{q['c']}" if q.get("c") else "")
            found["ict"][q["id"]] = (q, prompt)
    for step in course.all_steps():
        if step["kind"] == "code":
            found["course"][step["id"]] = (step, step["task"])
    for items in found.values():
        for number, (item, _) in list(items.items()):
            if risks(item.get("solution", ""))[0]:
                del items[number]
    return found


def sources() -> dict:
    return {kind: [{"id": n, "title": item["title"]} for n, (item, _) in items.items()]
            for kind, items in _source_tasks().items()}


def make_class(title: str, class_name: str = "", deadline: str = "", picks=(), own=()) -> dict:
    """picks: [(ধরন, নম্বর)]; own: [{"title", "prompt", "starter", "tests"}]"""
    available = _source_tasks()
    names = {"practice": "অনুশীলন", "ict": "আইসিটি প্রশ্ন", "course": "কোর্সের ধাপ"}
    tasks = []
    for kind, number in picks:
        if kind not in available or number not in available[kind]:
            raise ClassError(f"{names.get(kind, kind)} {bn_num(number)} ক্লাসের কাজে নেওয়া যায় না বা নেই।")
        item, prompt = available[kind][number]
        tasks.append({"title": item["title"], "prompt": prompt, "starter": item.get("starter", ""),
                      "tests": item["tests"], "source": f"{kind}:{number}"})
    for task in own:
        if not isinstance(task, dict):
            raise ClassError("নিজের কাজের গঠন ঠিক নয়।")
        tasks.append({"title": task.get("title", ""), "prompt": task.get("prompt", ""),
                      "starter": task.get("starter", ""), "tests": task.get("tests"), "source": "own"})
    if not str(title).strip():
        raise ClassError("কাজের একটি শিরোনাম দিন।")
    if not tasks:
        raise ClassError("অন্তত একটি কাজ বেছে নিন বা নিজে লিখুন।")
    return validate_class({"format": CLASS_FORMAT, "version": VERSION, "id": secrets.token_hex(8), "title": title,
                           "class_name": class_name, "deadline": deadline,
                           "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "tasks": tasks})


def write_class(data: dict, folder: str) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if len(text.encode("utf-8")) > MAX_CLASS_BYTES:
        raise ClassError("কাজের ফাইলটি অনেক বড় হয়ে যাচ্ছে। কাজ বা পরীক্ষা কমান।")
    os.makedirs(folder, exist_ok=True)
    return course.write_new(folder, course.safe_name(data["title"], "কাজ"), ".jnclass", text)


# ─────────── আলাদা করে কোড চালানো ───────────
_CHILD = r'''
import sys
root, path, mode = sys.argv[1:4]
sys.path.insert(0, root)

def limit():
    # যা পারা যায়: মেমরির সীমা, আর Windows এ নতুন প্রসেস খোলা বন্ধ
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        class Basic(ctypes.Structure):
            _fields_ = [("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                        ("w1", ctypes.c_size_t), ("w2", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("Scheduling", wintypes.DWORD)]
        class Info(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("Io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("p1", ctypes.c_size_t), ("p2", ctypes.c_size_t)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        job = k.CreateJobObjectW(None, None)
        info = Info()
        info.Basic.LimitFlags = 0x8 | 0x100          # ACTIVE_PROCESS, PROCESS_MEMORY
        info.Basic.ActiveProcessLimit = 1
        info.ProcessMemoryLimit = 512 * 1024 * 1024
        k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        k.AssignProcessToJobObject(job, k.GetCurrentProcess())
    else:
        import resource
        for what, value in ((resource.RLIMIT_AS, 1 << 30), (resource.RLIMIT_FSIZE, 1 << 20), (resource.RLIMIT_CPU, 30)):
            try:
                resource.setrlimit(what, (value, value))
            except (ValueError, OSError):
                pass
        if sys.platform == "darwin":  # ম্যাক RLIMIT_AS মানে না, তাই আলাদা থ্রেড মেমরি দেখে
            import os, threading, time
            def watch():
                while resource.getrusage(resource.RUSAGE_SELF).ru_maxrss < 1 << 30:  # ম্যাকে বাইটে
                    time.sleep(0.05)
                os.write(2, "MemoryError: অনেক বেশি মেমরি নিচ্ছে, তাই থামানো হলো।\n".encode("utf-8"))
                os._exit(1)
            threading.Thread(target=watch, daemon=True).start()

try:
    limit()
except Exception:
    pass

import builtins, io, json, os
from josna.errors import _summary, format_error
from josna.output import format_value
from josna.runtime import run_file, run_source, setup
from josna.translator import translate
setup()

def short(value):
    return format_value(value, True)[:600]

if mode == "output":
    def read(*prompt):  # প্রশ্ন ছাপা হয় না, তাই আউটপুট হুবহু মেলানো যায়
        line = sys.stdin.readline()
        if not line:
            raise EOFError("EOF when reading a line")
        return line.rstrip("\n")
    builtins.input = read
    try:
        run_file(path)
    except SystemExit:
        raise
    except BaseException as e:
        sys.stderr.write(format_error(e, e.__traceback__))
        sys.exit(1)
    sys.exit(0)

data = json.loads(sys.stdin.read())
real = sys.stdout

def report(obj):
    real.write("\n" + data["nonce"] + json.dumps(obj, ensure_ascii=False) + "\n")
    real.flush()
    os._exit(0)

class Sink(io.TextIOBase):
    def write(self, text):
        return len(text)

def no_input(*prompt):
    raise EOFError("EOF when reading a line")

def plain(value, depth=0):
    if type(value) in (int, float, complex, str, bytes, bool, type(None)):
        return True
    if depth > 20:
        return False
    if type(value) in (list, tuple, set, frozenset):
        return all(plain(x, depth + 1) for x in value)
    if type(value).__name__ in ("dict", "Counter", "OrderedDict", "defaultdict") and isinstance(value, dict):
        return all(plain(k, depth + 1) and plain(v, depth + 1) for k, v in value.items())
    return False

sys.stdout = Sink()
builtins.input = no_input
ns = {"__name__": "__josna_class__", "__file__": path, "__builtins__": builtins}
try:
    with open(path, encoding="utf-8") as fh:
        run_source(fh.read(), path, ns)
except BaseException as e:
    report({"load_error": format_error(e, e.__traceback__)[:2000]})
results = []
for t in data["tests"]:
    try:
        local = dict(ns)
        if t.get("setup"):
            exec(compile(translate(t["setup"]), "<পরীক্ষা>", "exec"), local)
        want = None if t.get("raises") else eval(translate(t["expect"]), local)
        got = eval(translate(t["call"]), local)
        if t.get("raises"):
            r = {"ok": False, "why": t["raises"] + " ত্রুটি হওয়ার কথা ছিল, কিন্তু হয়নি", "got": short(got)}
        else:
            # ছাত্রের বানানো বস্তু নিজে "সমান" বলে দাবি করলেও চলবে না
            ok = not (plain(want) and not plain(got)) and bool(got == want)
            if not ok and type(got) in (int, float) and type(want) in (int, float):
                ok = abs(got - want) < 1e-6
            r = {"ok": ok, "got": short(got), "want": short(want)}
    except BaseException as e:
        if t.get("raises") and type(e).__name__ == t["raises"]:
            r = {"ok": True}
        else:
            r = {"ok": False, "why": "চালাতে গিয়ে ত্রুটি: " + _summary(e, e.__traceback__)[:600]}
    results.append(r)
report({"results": results})
'''


def _python() -> str:
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        console = os.path.join(os.path.dirname(exe), "python.exe")
        exe = console if os.path.isfile(console) else exe
    return exe


def _env(folder: str) -> dict:
    """চাবি, টোকেন বা JOSNA_HOME ছাড়া ছোট পরিবেশ; "হোম" ফোল্ডারও সেই খালি অস্থায়ী ফোল্ডার।"""
    env = {"JOSNA_NO_BROWSER": "1", "JOSNA_NO_CACHE": "1", "JOSNA_NO_EXAMPLES": "1", "JOSNA_COLOR": "0"}
    env.update({k: folder for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR")})
    for key in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "LD_LIBRARY_PATH"):  # পাইথন চালু হতে লাগে
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _kill(proc) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           creationflags=0x08000000)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        proc.kill()
    except OSError:
        pass


def _spawn(args: list, data: bytes, folder: str, timeout: float) -> tuple:
    """(অবস্থা, প্রস্থান-কোড, আউটপুট, ভুল)। অবস্থা: ok, timeout বা toobig।"""
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(args, cwd=folder, env=_env(folder), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, **extra)
    out, err, too_big = bytearray(), bytearray(), threading.Event()

    def pump(stream, buf):
        for chunk in iter(lambda: stream.read1(65536), b""):
            if len(buf) + len(chunk) > MAX_OUTPUT:
                too_big.set()
                _kill(proc)
                break
            buf.extend(chunk)

    def feed():
        try:
            proc.stdin.write(data)
            proc.stdin.close()
        except (OSError, ValueError):
            pass

    threads = [threading.Thread(target=pump, args=(proc.stdout, out), daemon=True),
               threading.Thread(target=pump, args=(proc.stderr, err), daemon=True),
               threading.Thread(target=feed, daemon=True)]
    for t in threads:
        t.start()
    status = "ok"
    try:
        proc.wait(timeout)
    except subprocess.TimeoutExpired:
        status = "timeout"
        _kill(proc)
        proc.wait(10)
    for t in threads:
        t.join(3)
    for stream in (proc.stdout, proc.stderr):
        stream.close()
    if too_big.is_set():
        status = "toobig"
    text = [bytes(b).decode("utf-8", "replace").replace("\r\n", "\n") for b in (out, err)]
    return status, proc.returncode, text[0], text[1]


def _run_once(source: str, mode: str, data: bytes, timeout: float) -> tuple:
    folder = tempfile.mkdtemp(prefix="josna-class-")
    try:
        path = os.path.join(folder, "কাজ.jn")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(source)
        args = [_python(), "-I", "-B", "-S", "-X", "utf8", "-c", _CHILD, ROOT, path, mode]
        return _spawn(args, data, folder, timeout)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _stopped(status: str, timeout: float) -> str:
    if status == "timeout":
        return f"{bn_num(timeout)} সেকেন্ডেও শেষ হয়নি। অসীম লুপ আছে কি?"
    return "অনেক বেশি লেখা ছাপছে, তাই থামানো হলো।"


def grade_source(source: str, tests: list, timeout: float = TIME_LIMIT) -> list:
    """প্রতিটি পরীক্ষার ফল: [{"ok", "label", "why"?, "want"?, "got"?}]"""
    results = [None] * len(tests)
    calls = [(i, t) for i, t in enumerate(tests) if "call" in t]
    if calls:
        nonce = "@" + secrets.token_hex(16)
        payload = json.dumps({"nonce": nonce, "tests": [t for _, t in calls]}).encode("utf-8")
        status, _, out, err = _run_once(source, "call", payload, timeout)
        line = next((ln for ln in out.splitlines() if ln.startswith(nonce)), "")
        try:
            data = json.loads(line[len(nonce):])
        except ValueError:
            data = {"load_error": _stopped(status, timeout) if status != "ok" else (err.strip()[-800:] or "চালানো যায়নি")}
        answers = data.get("results") or [{"ok": False, "why": data.get("load_error", "চালানো যায়নি").strip()}] * len(calls)
        for (i, t), r in zip(calls, answers):
            results[i] = dict(r, label=t["call"])
    slow = 0
    for i, t in enumerate(tests):
        if "output" not in t:
            continue
        given = t.get("input", "").strip().replace("\n", ", ")
        label = f"ইনপুট: {given}" if given else "ইনপুট ছাড়া"
        if slow >= 2:  # বারবার আটকে গেলে বাকিগুলোতে সময় নষ্ট না করা
            results[i] = {"ok": False, "label": label, "why": _stopped("timeout", timeout)}
            continue
        status, code, out, err = _run_once(source, "output", t.get("input", "").encode("utf-8"), timeout)
        if status != "ok":
            slow += status == "timeout"
            r = {"ok": False, "why": _stopped(status, timeout)}
        elif code != 0:
            r = {"ok": False, "why": "প্রোগ্রাম ভুলের কারণে থেমে গেছে:\n" + err.strip()[-800:]}
        elif practice._normalize(out) == practice._normalize(t["output"]):
            r = {"ok": True}
        else:
            r = {"ok": False, "why": "আউটপুট মেলেনি।", "want": t["output"], "got": out.strip()[:600]}
        results[i] = dict(r, label=label)
    return results


def _parallel(jobs: list) -> list:
    """jobs: [(কোড, পরীক্ষা)] → ফলের তালিকা, কয়েকটি করে একসাথে।"""
    if not jobs:
        return []
    with ThreadPoolExecutor(max_workers=max(2, min(8, os.cpu_count() or 2))) as pool:
        return list(pool.map(lambda job: grade_source(*job), jobs))


# ─────────── ছাত্রের দিক ───────────
def task_name(no: int) -> str:
    return f"কাজ_{bn_num(str(no).zfill(2))}.jn"


def task_text(task: dict, no: int) -> str:
    lines = [f"# ক্লাসের কাজ {bn_num(no)}: {' '.join(task['title'].split())}", "#"]
    for part in task["prompt"].splitlines():
        lines += course.comment_lines(part) or ["#"]
    return "\n".join([*lines, "", ""]) + task["starter"]


def load_work(folder: str) -> dict:
    path = os.path.join(folder, WORK_FILE)
    if not os.path.isfile(path):
        raise ClassError("এটি ক্লাসের কাজের ফোল্ডার নয়। আগে কাজের ফাইল (.jnclass) খুলুন।")
    data = read_json(path, MAX_CLASS_BYTES + 4096)
    if not isinstance(data.get("class"), dict):
        raise ClassError("ক্লাস.json ফাইলটি নষ্ট। কাজের ফাইলটি আবার খুলুন।")
    name, roll = clean_person(data.get("name"), data.get("roll"))
    return {"class": validate_class(data["class"]), "name": name, "roll": roll}


def open_class(class_path: str, name: str, roll: str, dest: str) -> dict:
    data = load_class(class_path)
    name, roll = clean_person(name, roll)
    stem = f"ক্লাস_{course.safe_name(data['title'], 'কাজ', 30)}_{course.safe_name(roll, 'রোল', 20)}"
    for n in range(1, 100):
        folder = os.path.join(dest, stem if n == 1 else f"{stem}_{bn_num(n)}")
        if not os.path.exists(folder):
            break
        try:
            work = load_work(folder)
        except ClassError:
            continue
        if (work["class"]["id"], work["name"], work["roll"]) == (data["id"], name, roll):
            break
    else:
        raise ClassError("একই নামে অনেক ফোল্ডার আছে। পুরনোগুলো সরিয়ে আবার চেষ্টা করুন।")
    os.makedirs(folder, exist_ok=True)
    state = {"format": "josna-class-work", "version": VERSION, "class": data, "name": name, "roll": roll}
    course.atomic_write(os.path.join(folder, WORK_FILE), json.dumps(state, ensure_ascii=False, indent=1))
    files = []
    for no, task in enumerate(data["tasks"], 1):
        course.create_if_missing(os.path.join(folder, task_name(no)), task_text(task, no))  # আগের লেখা থাকে
        files.append(task_name(no))
    return {"folder": folder, "files": files, "class": data, "name": name, "roll": roll}


def _read_task(folder: str, no: int):
    path = os.path.join(folder, task_name(no))
    try:
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read(MAX_CODE + 1)
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as e:
        raise ClassError(f"{task_name(no)} পড়া যায়নি: {e}") from None
    if len(text) > MAX_CODE:
        raise ClassError(f"{task_name(no)} অনেক বড় হয়ে গেছে। কোড ছোট করুন।")
    return text


def self_check(folder: str, only: int | None = None) -> dict:
    work = load_work(folder)
    picked = [(no, task, _read_task(folder, no)) for no, task in enumerate(work["class"]["tasks"], 1)
              if only in (None, no)]
    graded = iter(_parallel([(src, task["tests"]) for _, task, src in picked if src is not None]))
    tasks = []
    for no, task, source in picked:
        results = next(graded) if source is not None else []
        tasks.append({"no": no, "title": task["title"], "file": task_name(no), "missing": source is None,
                      "passed": sum(r["ok"] for r in results), "total": len(task["tests"]), "results": results,
                      "risks": risks(source)[0] if source is not None else []})
    cls = work["class"]
    return {"title": cls["title"], "deadline": cls["deadline"], "name": work["name"], "roll": work["roll"],
            "tasks": tasks}


def work_info(folder: str) -> dict:
    work = load_work(folder)
    cls = work["class"]
    return {"title": cls["title"], "class_name": cls["class_name"], "deadline": cls["deadline"],
            "name": work["name"], "roll": work["roll"],
            "tasks": [{"no": no, "title": t["title"], "file": task_name(no), "total": len(t["tests"])}
                      for no, t in enumerate(cls["tasks"], 1)]}


def submit(folder: str) -> dict:
    work = load_work(folder)
    checked = self_check(folder)
    answers = [{"no": t["no"], "source": _read_task(folder, t["no"]), "passed": t["passed"], "total": t["total"]}
               for t in checked["tasks"] if not t["missing"]]
    if not answers:
        raise ClassError("ফোল্ডারে কোনো কাজের ফাইল নেই। আগে কাজগুলো লিখুন।")
    data = {"format": SUB_FORMAT, "version": VERSION, "class_id": work["class"]["id"],
            "class_title": work["class"]["title"], "name": work["name"], "roll": work["roll"],
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "answers": answers}
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if len(text.encode("utf-8")) > MAX_SUBMIT_BYTES:
        raise ClassError("জমা ফাইলটি অনেক বড় হয়ে যাচ্ছে। কোড ছোট করুন।")
    stem = f"জমা_{course.safe_name(work['roll'], 'রোল', 20)}_{course.safe_name(work['name'], 'ছাত্র', 30)}"
    return {"path": course.write_new(folder, stem, ".jnsubmit", text), "check": checked}


# ─────────── শিক্ষকের দিক ───────────
def _files(folder: str, ext: str) -> list:
    """ফোল্ডারের সরাসরি ভিতরের ফাইল; লিংক (symlink) নেওয়া হয় না, যাতে বাইরের কিছু না পড়ে।"""
    try:
        with os.scandir(folder) as it:
            return sorted(e.path for e in it
                          if e.name.lower().endswith(ext) and e.is_file(follow_symlinks=False))
    except OSError as e:
        raise ClassError(f"ফোল্ডারটি পড়া যায়নি: {e}") from None


def approval_key(file: str, no: int, source: str) -> str:
    """অনুমতি ঠিক যে কোডটি দেখা হয়েছে তার জন্য; ফাইল বদলালে অনুমতি আর খাটে না।"""
    return hashlib.sha256(f"{file}\0{no}\0{source}".encode("utf-8")).hexdigest()[:20]


def _roll_order(sub: dict):
    digits = re.findall(r"\d+", sub["roll"].translate(practice._BN_DIGITS))
    return (0, int(digits[0][:12]), sub["name"]) if digits else (1, 0, sub["roll"] + sub["name"])


def collect(folder: str, class_path: str | None = None) -> dict:
    """জমাগুলো পড়া ও কোড দেখে নেওয়া। কিছুই চালানো হয় না।"""
    paths = _files(folder, ".jnsubmit")
    if not paths:
        raise ClassError("এই ফোল্ডারে কোনো জমা (.jnsubmit) ফাইল নেই।")
    if len(paths) > MAX_SUBMISSIONS:
        raise ClassError(f"একসাথে সর্বোচ্চ {bn_num(MAX_SUBMISSIONS)}টি জমা দেখা যায়। কয়েকটি ফোল্ডারে ভাগ করুন।")
    subs, bad, notes, versions = [], [], [], {}
    for path in paths:
        try:
            subs.append(dict(load_submission(path), file=os.path.basename(path)))
        except ClassError as e:
            bad.append({"file": os.path.basename(path), "why": str(e)})
    if class_path is None:
        wanted = [s["class_id"] for s in subs]
        matches = []
        for path in _files(folder, ".jnclass"):
            try:
                cls = load_class(path)
            except ClassError:
                continue
            if cls["id"] in wanted:
                matches.append((wanted.count(cls["id"]), path))
                versions.setdefault(cls["id"], {})[json.dumps(cls, sort_keys=True)] = os.path.basename(path)
        if not matches:
            raise ClassError("এই জমাগুলোর কাজের ফাইল (.jnclass) পাওয়া যায়নি। সেটি এই ফোল্ডারে রাখুন বা বেছে দিন।")
        class_path = max(matches)[1]
    cls = load_class(class_path)
    if len(versions.get(cls["id"], {})) > 1:  # পরীক্ষা বদলানো নকল ফাইল ঢুকে পড়লে শিক্ষক যেন জানেন
        notes.append(f"একই কাজের দুই রকম ফাইল আছে। '{os.path.basename(class_path)}' নেওয়া হলো। "
                     "আপনার বানানো ফাইলটিই আছে কিনা দেখে নিন।")
    latest = {}
    for sub in sorted(subs, key=lambda s: (s["time"], s["file"])):
        if sub["class_id"] != cls["id"]:
            bad.append({"file": sub["file"], "why": "এটি অন্য কোনো কাজের জমা।"})
            continue
        key = (sub["roll"], sub["name"])
        if key in latest:
            notes.append(f"রোল {sub['roll']} ({sub['name']}): পুরনো জমা {latest[key]['file']} বাদ, নতুনটি নেওয়া হলো।")
        latest[key] = sub
    chosen = sorted(latest.values(), key=_roll_order)
    rolls = [s["roll"] for s in chosen]
    notes += [f"রোল {roll} একাধিক নামে জমা পড়েছে, দেখে নিন।" for roll in sorted({r for r in rolls if rolls.count(r) > 1})]
    if not chosen:
        raise ClassError("এই কাজের কোনো জমা পাওয়া যায়নি।")
    for sub in chosen:
        sub["flags"] = {}
        for no, source in sub["answers"].items():
            reasons, _ = risks(source)
            if reasons and no <= len(cls["tasks"]):
                sub["flags"][no] = {"reasons": reasons, "key": approval_key(sub["file"], no, source)}
    return {"class": cls, "class_file": class_path, "subs": chosen, "bad": bad, "notes": notes}


def _fingerprint(source: str):
    """মন্তব্য, ফাঁকা আর সাজানো বাদ দিয়ে কোডের গঠন; খুব ছোট কোডের মিল স্বাভাবিক বলে ধরা হয় না।"""
    try:
        tree = _tree_of(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    return ast.dump(tree) if sum(1 for _ in ast.walk(tree)) >= 30 else None


def similar(data: dict) -> dict:
    """{(ফাইল, কাজ): [একই কোড যাদের]}"""
    out = {}
    for no, task in enumerate(data["class"]["tasks"], 1):
        starter = _fingerprint(task["starter"])
        groups = {}
        for sub in data["subs"]:
            mark = _fingerprint(sub["answers"].get(no, ""))
            if mark and mark != starter:
                groups.setdefault(mark, []).append(sub)
        for group in groups.values():
            if len(group) > 1:
                for sub in group:
                    out[sub["file"], no] = [o["roll"] for o in group if o is not sub]
    return out


def _brief(why: str) -> str:
    """শিক্ষকের টেবিলে পুরো ট্রেসব্যাক নয়: কী হলো আর ভুলের লাইনটুকু।"""
    lines = why.splitlines() or [""]
    error = next((line for line in lines[1:] if re.match(r"\S.*\([A-Za-z]+\)\s*:", line)), "")
    rest = error or " ".join(lines[1:]).strip()
    return f"{lines[0].rstrip(':')}{': ' + rest if rest else ''}"[:300]


def grade_all(data: dict, allow=()) -> dict:
    """শিক্ষকের নিজের কাজের ফাইলের পরীক্ষা দিয়ে আবার যাচাই। আটকানো কোড allow ছাড়া চলে না।"""
    tasks = data["class"]["tasks"]
    allow = set(allow)
    plan, jobs = [], []
    for sub in data["subs"]:
        for no, task in enumerate(tasks, 1):
            source = sub["answers"].get(no)
            flagged = sub["flags"].get(no)
            if source is None or not source.strip():
                plan.append("missing")
            elif flagged and flagged["key"] not in allow:
                plan.append("held")
            else:
                syntax = risks(source)[1]
                plan.append(syntax or "run")
                if not syntax:
                    jobs.append((source, task["tests"]))
    graded = iter(_parallel(jobs))
    status = iter(plan)
    matches = similar(data)
    rows = []
    for sub in data["subs"]:
        cells = []
        for no, task in enumerate(tasks, 1):
            state, total = next(status), len(task["tests"])
            cell = {"no": no, "status": state if state in ("missing", "held", "run") else "syntax",
                    "passed": 0, "total": total, "similar": matches.get((sub["file"], no), []), "why": ""}
            if state == "run":
                results = next(graded)
                cell["passed"] = sum(r["ok"] for r in results)
                first = next((r for r in results if not r["ok"]), None)
                if first:
                    cell["why"] = f"{first['label']}: {_brief(first.get('why') or 'চাওয়া ফল আসেনি')}"
            elif state == "held":
                cell["why"] = "চালানো হয়নি: " + "; ".join(sub["flags"][no]["reasons"])
            elif state != "missing":
                cell["why"] = state
            cells.append(cell)
        rows.append({"file": sub["file"], "roll": sub["roll"], "name": sub["name"], "time": sub["time"],
                     "cells": cells, "passed": sum(c["passed"] for c in cells),
                     "total": sum(c["total"] for c in cells),
                     "solved": sum(c["passed"] == c["total"] for c in cells)})
    cls = data["class"]
    return {"title": cls["title"], "class_name": cls["class_name"], "deadline": cls["deadline"],
            "tasks": [{"no": no, "title": t["title"], "tests": len(t["tests"])} for no, t in enumerate(tasks, 1)],
            "rows": rows, "bad": data["bad"], "notes": data["notes"]}


def _remarks(row: dict) -> str:
    out = []
    for cell in row["cells"]:
        label = f"কাজ {bn_num(cell['no'])}"
        if cell["similar"]:
            out.append(f"{label}: মিল আছে, দেখে নিন (রোল {', '.join(cell['similar'])})")
        if cell["status"] == "held":
            out.append(f"{label}: আটকানো")
        elif cell["status"] == "syntax":
            out.append(f"{label}: বাক্যগঠনের ভুল")
    return "; ".join(out)


def csv_cell(value) -> str:
    """স্প্রেডশিট যেন লেখাকে সূত্র (formula) হিসেবে না চালায়।"""
    text = str(value)
    if text[:1] in ("\t", "\r") or text.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def csv_text(report: dict) -> str:
    buf = io.StringIO()
    out = csv.writer(buf)
    total = sum(t["tests"] for t in report["tasks"])
    header = ["রোল", "নাম"] + [f"কাজ {bn_num(t['no'])}: {t['title']} ({bn_num(t['tests'])}টির মধ্যে)"
                                for t in report["tasks"]]
    out.writerow([csv_cell(x) for x in header + [f"মোট পাস ({bn_num(total)}টির মধ্যে)", "পুরো ঠিক কাজ", "মন্তব্য"]])
    words = {"missing": "নেই", "held": "আটকানো"}
    for row in report["rows"]:
        cells = [words.get(c["status"], c["passed"]) for c in row["cells"]]
        out.writerow([csv_cell(x) for x in
                      [row["roll"], row["name"], *cells, row["passed"], row["solved"], _remarks(row)]])
    return buf.getvalue()


def html_text(report: dict) -> str:
    esc = html.escape
    total = sum(t["tests"] for t in report["tasks"])
    head = "".join(f"<th>কাজ {bn_num(t['no'])}<br><small>{esc(t['title'])}</small></th>" for t in report["tasks"])
    words = {"missing": "নেই", "held": "আটকানো"}
    body = ""
    for row in report["rows"]:
        cells = "".join(
            f"<td class='{'ok' if c['passed'] == c['total'] else 'no'}'>"
            f"{words.get(c['status']) or bn_num(c['passed']) + '/' + bn_num(c['total'])}</td>" for c in row["cells"])
        body += (f"<tr><td>{esc(row['roll'])}</td><td class='l'>{esc(row['name'])}</td>{cells}"
                 f"<td><b>{bn_num(row['passed'])}/{bn_num(total)}</b></td><td class='l'>{esc(_remarks(row))}</td></tr>\n")
    extra = "".join(f"<li>{esc(n)}</li>" for n in report["notes"])
    extra += "".join(f"<li>{esc(b['file'])}: {esc(b['why'])}</li>" for b in report["bad"])
    info = " · ".join(x for x in (report["class_name"], report["deadline"] and "শেষ তারিখ: " + report["deadline"]) if x)
    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>ফলাফল — {esc(report['title'])}</title>
<style>
  @page {{ size: A4 landscape; margin: 12mm; }}
  body {{ font: 14px "Noto Sans Bengali", "Nirmala UI", "SolaimanLipi", sans-serif; color: #1c1c1c; margin: 24px; }}
  h1 {{ font-size: 20px; margin: 0 0 4px; }} p {{ color: #555; margin: 0 0 14px; }}
  table {{ border-collapse: collapse; width: 100%; }} thead {{ display: table-header-group; }}
  th, td {{ border: 1px solid #999; padding: 5px 8px; text-align: center; vertical-align: top; }}
  th {{ background: #eef0f6; }} th small {{ font-weight: 400; }} .l {{ text-align: left; }}
  td.ok {{ background: #e5f4e3; }} td.no {{ background: #fdf0d9; }} tr {{ break-inside: avoid; }}
  @media print {{ body {{ margin: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }} }}
</style>
</head>
<body>
<h1>{esc(report['title'])}</h1>
<p>{esc(info)}</p>
<table>
<thead><tr><th>রোল</th><th>নাম</th>{head}<th>মোট</th><th>মন্তব্য</th></tr></thead>
<tbody>
{body}</tbody>
</table>
{f'<h3>দেখে নিন</h3><ul>{extra}</ul>' if extra else ''}
<p>প্রতিটি জমা শিক্ষকের কম্পিউটারে আবার পরীক্ষা করা হয়েছে। "মিল আছে" মানে কোড হুবহু এক; কারণ নিজে দেখে নিন।</p>
</body>
</html>
"""


def write_report(report: dict, folder: str) -> dict:
    """ফলাফল.csv আর ফলাফল.html; আগের ফলাফল মুছে না, আলাদা নামে রাখে।"""
    return {"csv": course.write_new(folder, "ফলাফল", ".csv", csv_text(report), encoding="utf-8-sig"),
            "html": course.write_new(folder, "ফলাফল", ".html", html_text(report))}


def scan(root: str) -> dict:
    """খোলা ফোল্ডারের ভিতরে (৩ স্তর পর্যন্ত) কাজের ফাইল, ছাত্রের কাজের ফোল্ডার আর জমার ফোল্ডার।"""
    classes, works, inboxes, seen = [], [], [], 0
    for base, dirs, files in os.walk(root):
        rel = os.path.relpath(base, root).replace("\\", "/")
        depth = 0 if rel == "." else rel.count("/") + 1
        dirs[:] = sorted(d for d in dirs if depth < 3 and not d.startswith((".", "__")) and d != "node_modules")
        seen += len(files) + 1
        prefix = "" if rel == "." else rel + "/"
        classes += [prefix + f for f in sorted(files) if f.lower().endswith(".jnclass")]
        if WORK_FILE in files:
            works.append("" if rel == "." else rel)
        count = sum(1 for f in files if f.lower().endswith(".jnsubmit"))
        if count:
            inboxes.append({"folder": "" if rel == "." else rel, "count": count})
        if seen > 5000 or len(classes) > 200:
            break
    return {"classes": classes, "works": works, "inboxes": inboxes}


# ─────────── কমান্ড ───────────
HELP = """জোছনা ক্লাস — সার্ভার বা অ্যাকাউন্ট ছাড়া, ফাইল আদান-প্রদান করে।
শিক্ষক কাজের ফাইল (.jnclass) পাঠান, ছাত্র জমা ফাইল (.jnsubmit) ফেরত পাঠায়।

শিক্ষক:
  josna ক্লাস কাজ_বানাও                         প্রশ্ন করে করে কাজের ফাইল বানায়
  josna ক্লাস কাজ_বানাও --নাম "লুপ" --অনুশীলন ১,৩ --কোর্স ৯
  josna ক্লাস দেখো <জমার_ফোল্ডার> [--কাজ ফাইল.jnclass]
        --হ্যাঁ                     সতর্কতা পড়ে চালাতে রাজি
        --দেখাও <জমা ফাইল>          জমার কোড দেখা
        --তবু <জমা ফাইল,...>        কোড দেখে আটকানো কোডও চালানো
ছাত্র:
  josna ক্লাস খোলো ফাইল.jnclass                 নাম ও রোল দিয়ে কাজের ফোল্ডার
  josna ক্লাস যাচাই [ফোল্ডার]
  josna ক্লাস জমা_ফাইল_বানাও [ফোল্ডার]"""


def _ask(text: str) -> str:
    if not sys.stdin.isatty():
        return ""
    return input(text).strip()


def _said(text: str, *words) -> bool:
    return normalize_word(text) in {normalize_word(w) for w in words}


def parse_numbers(text: str) -> list:
    """"১,৩ ৫-৭" → [1, 3, 5, 6, 7]"""
    out = []
    for part in re.split(r"[,\s]+", str(text).translate(practice._BN_DIGITS).strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d{1,4})(?:-(\d{1,4}))?", part)
        if not m:
            raise ClassError(f"'{part}' কোনো নম্বর নয়।")
        out += range(int(m[1]), min(int(m[2] or m[1]), int(m[1]) + MAX_TASKS) + 1)
    return out


def _create_cli(args: list) -> int:
    title = course.take(args, "--নাম", "--title")
    class_name = course.take(args, "--শ্রেণি", "--class")
    deadline = course.take(args, "--শেষ", "--শেষ_তারিখ", "--deadline")
    folder = course.take(args, "--ফোল্ডার", "--folder") or "."
    own_file = course.take(args, "--নিজের", "--own")
    chosen = {"practice": course.take(args, "--অনুশীলন", "--practice"), "ict": course.take(args, "--আইসিটি", "--ict"),
              "course": course.take(args, "--কোর্স", "--course")}
    if title is None:
        title = _ask("কাজের শিরোনাম: ")
        class_name = class_name or _ask("শ্রেণি বা শাখা (না চাইলে Enter): ")
        deadline = deadline or _ask("শেষ তারিখ (না চাইলে Enter): ")
        if not any(chosen.values()) and not own_file:
            print("নম্বর কমা দিয়ে লিখুন; তালিকা দেখতে: josna অনুশীলন, josna আইসিটি, josna কোর্স")
            chosen = {"practice": _ask("অনুশীলনের নম্বর (না চাইলে Enter): "),
                      "ict": _ask("আইসিটির কোডের প্রশ্নের নম্বর (না চাইলে Enter): "),
                      "course": _ask("কোর্সের কোড ধাপের নম্বর (না চাইলে Enter): ")}
    own = read_json_list(own_file) if own_file else []
    picks = [(kind, n) for kind, text in chosen.items() if text for n in parse_numbers(text)]
    path = write_class(make_class(title or "", class_name or "", deadline or "", picks, own), folder)
    print(f"কাজের ফাইল তৈরি হলো: {path}")
    print("ফাইলটি ছাত্রদের পাঠান। তারা  josna ক্লাস খোলো <ফাইল>  দিয়ে শুরু করবে।")
    return 0


def read_json_list(path: str) -> list:
    """শিক্ষকের নিজের কাজের ফাইল: [{"title", "prompt", "starter", "tests": [{"input", "output"}]}]"""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.loads(fh.read(MAX_CLASS_BYTES))
    except (OSError, ValueError, RecursionError) as e:
        raise ClassError(f"নিজের কাজের ফাইল পড়া যায়নি: {e}") from None
    if not isinstance(data, list):
        raise ClassError("নিজের কাজের ফাইলে কাজের একটি তালিকা [ … ] থাকতে হবে।")
    return data


def _open_cli(args: list) -> int:
    name = course.take(args, "--নাম", "--name")
    roll = course.take(args, "--রোল", "--roll")
    rest = [a for a in args if not a.startswith("--")]
    if not rest:
        print("ব্যবহার:  josna ক্লাস খোলো ফাইল.jnclass")
        return 2
    cls = load_class(rest[0])
    print(f"{cls['title']}  ({bn_num(len(cls['tasks']))}টি কাজ)")
    if cls["deadline"]:
        print(f"শেষ তারিখ: {cls['deadline']}")
    made = open_class(rest[0], name or _ask("আপনার নাম: "), roll or _ask("রোল: "), ".")
    folder = os.path.relpath(made["folder"])
    print(f"\nকাজের ফোল্ডার: {folder}")
    for f in made["files"]:
        print(f"  {f}")
    print(f"লেখা শেষ হলে:  josna ক্লাস যাচাই {folder}\nতারপর:          josna ক্লাস জমা_ফাইল_বানাও {folder}")
    return 0


def _print_check(data: dict) -> None:
    for t in data["tasks"]:
        print(f"\nকাজ {bn_num(t['no'])}: {t['title']}  —  {bn_num(t['passed'])}/{bn_num(t['total'])}")
        if t["missing"]:
            print(f"  {t['file']} ফাইলটি পাওয়া যায়নি।")
        course.print_results(t["results"])
        if t["risks"]:
            print("  সতর্কতা: এই কোড শিক্ষকের যাচাইয়ে আটকে যেতে পারে: " + "; ".join(t["risks"]))


def _check_cli(args: list) -> int:
    data = self_check(args[0] if args else ".")
    print(f"{data['title']} — {data['name']}, রোল {data['roll']}")
    _print_check(data)
    return 0 if all(t["passed"] == t["total"] for t in data["tasks"]) else 1


def _submit_cli(args: list) -> int:
    made = submit(args[0] if args else ".")
    done = sum(t["passed"] == t["total"] for t in made["check"]["tasks"])
    print(f"জমা ফাইল তৈরি হলো: {os.path.relpath(made['path'])}")
    print(f"আপনার যাচাইয়ে {bn_num(len(made['check']['tasks']))}টি কাজের {bn_num(done)}টি পুরো ঠিক।")
    print("এই ফাইলটি শিক্ষককে পাঠান। পরে আবার বানালে সবচেয়ে নতুন ফাইলটি পাঠান।")
    return 0


def _print_code(sub: dict) -> None:
    for no, source in sorted(sub["answers"].items()):
        print(f"\n── কাজ {bn_num(no)} ──")
        if no in sub["flags"]:
            print("⚠ " + "; ".join(sub["flags"][no]["reasons"]))
        for i, line in enumerate(source.splitlines(), 1):
            # টার্মিনাল নিয়ন্ত্রণের অক্ষর দিয়ে কোড লুকানো যায়, তাই সেগুলো দেখিয়ে দেওয়া
            safe = "".join(c if c == "\t" or unicodedata.category(c) != "Cc" else "\ufffd" for c in line)
            print(f"{bn_num(i):>4} │ {safe}")


def _review_cli(args: list) -> int:
    agreed = course.has(args, "--হ্যাঁ", "--yes")
    class_file = course.take(args, "--কাজ", "--class-file")
    show = course.take(args, "--দেখাও", "--show")
    anyway = course.take(args, "--তবু", "--anyway")
    rest = [a for a in args if not a.startswith("--")]
    data = collect(rest[0] if rest else ".", class_file)
    by_file = {s["file"]: s for s in data["subs"]}
    if show:
        sub = by_file.get(os.path.basename(show))
        if not sub:
            print("এই নামে কোনো জমা নেই।")
            return 2
        print(f"{sub['name']}, রোল {sub['roll']}")
        _print_code(sub)
        return 0
    print(f"কাজ: {data['class']['title']}   জমা: {bn_num(len(data['subs']))}টি\n")
    for sub in data["subs"]:
        print(f"  রোল {sub['roll']}  {sub['name']}  ({sub['file']})")
        for no, flag in sorted(sub["flags"].items()):
            print(f"      ⚠ কাজ {bn_num(no)} আটকানো: " + "; ".join(flag["reasons"]))
    for note in data["notes"] + [f"{b['file']}: {b['why']}" for b in data["bad"]]:
        print("  • " + note)
    print("\nসতর্কতা: " + WARNING)
    if not agreed and not _said(_ask("চালিয়ে যাচাই করতে 'হ্যাঁ' লিখুন: "), "হ্যাঁ", "yes"):
        print("\nকিছু চালানো হয়নি। তালিকা দেখে চালাতে আবার --হ্যাঁ সহ দিন।")
        return 1
    allow = []
    wanted = {os.path.basename(x) for x in (anyway or "").split(",") if x}
    for sub in data["subs"]:
        if sub["file"] in wanted:
            allow += [f["key"] for f in sub["flags"].values()]
        elif sub["flags"] and sys.stdin.isatty() and anyway is None:
            if _said(_ask(f"\n{sub['name']} (রোল {sub['roll']}) এর আটকানো কোড দেখবেন? (হ্যাঁ/না): "), "হ্যাঁ", "yes"):
                _print_code(sub)
                if _said(_ask("কোডটি দেখেছেন। তবু চালাবেন? 'চালাও' লিখুন: "), "চালাও", "run"):
                    allow += [f["key"] for f in sub["flags"].values()]
    print("\nযাচাই চলছে…")
    report = grade_all(data, allow)
    total = sum(t["tests"] for t in report["tasks"])
    print()
    for row in report["rows"]:
        print(f"  রোল {row['roll']}  {row['name']}: {bn_num(row['passed'])}/{bn_num(total)}")
        if _remarks(row):
            print(f"      {_remarks(row)}")
    made = write_report(report, rest[0] if rest else ".")
    print(f"\nফলাফল রাখা হলো:\n  {made['csv']}\n  {made['html']}  (ব্রাউজারে খুলে ছাপানো যায়)")
    return 0


def main(args) -> int:
    args = course.flags_normalized(args)
    if not args:
        print(HELP)
        return 0
    actions = (
        (("কাজ_বানাও", "create"), _create_cli), (("খোলো", "open"), _open_cli), (("যাচাই", "check"), _check_cli),
        (("জমা_ফাইল_বানাও", "জমা", "submit"), _submit_cli), (("দেখো", "review"), _review_cli))
    word = normalize_word(args[0])
    for names, fn in actions:
        if word in [normalize_word(n) for n in names]:
            try:
                return fn(args[1:])
            except ClassError as e:
                print(e)
                return 2
            except OSError as e:
                print(f"ফাইলের কাজ করা যায়নি: {e}")
                return 2
    print(f"'{args[0]}' চেনা কাজ নয়।\n\n{HELP}")
    return 2
