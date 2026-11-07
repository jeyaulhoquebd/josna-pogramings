"""`josna check`: কোড না চালিয়েই ভুল খোঁজা।

দুই ধরনের সমস্যা খোঁজা হয়:
* ভুল (error): বাক্যগঠনের ভুল, যেটা থাকলে প্রোগ্রাম চলবেই না।
* সতর্কতা (warning): এমন নাম যা ফাইলের কোথাও সংজ্ঞায়িত হয়নি, বিল্ট-ইনও নয়
  (সম্ভবত বানান ভুল)। এটা রক্ষণশীল পরীক্ষা: সন্দেহ থাকলে কিছু বলে না।
"""

from __future__ import annotations

import ast
import builtins
import difflib
import sys
from dataclasses import dataclass

from .errors import bn_num, syntax_message
from .files import display_path, iter_jn_files, read_source
from .keywords import ALIASES, KEYWORDS
from .runtime import setup
from .translator import compile_source, translate

_MODULE_NAMES = {
    "__name__", "__file__", "__doc__", "__builtins__", "__spec__", "__loader__",
    "__package__", "__path__", "__annotations__", "__dict__", "__debug__",
}


@dataclass
class Problem:
    path: str
    line: int
    severity: str  # "error" বা "warning"
    message: str


def _bound_names(tree) -> set:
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
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            names.update(node.names)
        else:
            for attr in ("name", "rest"):  # match/case এর ধরন
                value = getattr(node, attr, None)
                if isinstance(value, str) and type(node).__name__.startswith("Match"):
                    names.add(value)
    return names


def _has_star_import(tree) -> bool:
    return any(
        isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)
        for n in ast.walk(tree)
    )


def check_source(source: str, path: str) -> list:
    """একটি ফাইলের সমস্যার তালিকা।"""
    try:
        compile_source(source, path)
    except SyntaxError as e:
        return [Problem(path, e.lineno or 1, "error", syntax_message(e))]

    tree = ast.parse(translate(source), path)
    if _has_star_import(tree):
        return []
    known = _bound_names(tree) | set(dir(builtins)) | _MODULE_NAMES
    candidates = sorted(known | set(KEYWORDS) | set(ALIASES))
    problems, reported = [], set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in known or node.id in reported:
                continue
            reported.add(node.id)
            msg = f"'{node.id}' নামে কিছু সংজ্ঞায়িত করা হয়নি"
            close = difflib.get_close_matches(node.id, candidates, n=1, cutoff=0.6)
            if close:
                msg += f" — আপনি কি '{close[0]}' লিখতে চেয়েছেন?"
            problems.append(Problem(path, node.lineno, "warning", msg))
    problems.sort(key=lambda p: p.line)
    return problems


def run_check(paths, machine: bool = False, strict: bool = False) -> int:
    setup()  # বাংলা বিল্ট-ইন নামগুলো চেনার জন্য
    files = iter_jn_files(paths or ["."])
    if not files:
        print("কোনো .jn ফাইল পাওয়া যায়নি।")
        return 0
    errors = warnings = 0
    for path in files:
        try:
            problems = check_source(read_source(path), path)
        except (OSError, UnicodeDecodeError) as e:
            problems = [Problem(path, 1, "error", f"ফাইল পড়া যায়নি: {e}")]
        for p in problems:
            if p.severity == "error":
                errors += 1
            else:
                warnings += 1
            if machine:
                # VS Code এর Problems প্যানেলের জন্য: path:line:col: severity: message
                print(f"{p.path}:{p.line}:1: {p.severity}: {p.message}")
            else:
                label = "ভুল" if p.severity == "error" else "সতর্কতা"
                print(f'{label}: {display_path(p.path)}, লাইন {bn_num(p.line)}: {p.message}')

    if not machine:
        summary = f"{bn_num(len(files))}টি ফাইল দেখা হলো: "
        if errors or warnings:
            summary += f"{bn_num(errors)}টি ভুল, {bn_num(warnings)}টি সতর্কতা।"
        else:
            summary += "কোনো সমস্যা পাওয়া যায়নি।"
        print(summary, file=sys.stderr if errors else sys.stdout)
    return 1 if errors or (strict and warnings) else 0
