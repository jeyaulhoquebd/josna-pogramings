"""`josna test`: জোছনায় লেখা পরীক্ষা (test) খুঁজে চালানো।

নিয়ম:
* ফাইলের নাম `test_*.jn`, `*_test.jn`, `পরীক্ষা_*.jn` অথবা `*_পরীক্ষা.jn`
* ফাইলের ভিতরে যে কাজের নাম `test` বা `পরীক্ষা` দিয়ে শুরু, সেটাই একটি পরীক্ষা
* `নিশ্চিত শর্ত` অথবা `পরীক্ষা` মডিউলের `সমান()` ইত্যাদি দিয়ে যাচাই করুন
"""

from __future__ import annotations

import builtins
import os
import sys
import time
import types
import unicodedata

from . import colors
from .errors import bn_num, format_error
from .files import display_path, iter_jn_files, read_source
from .runtime import setup
from .translator import compile_source

_PREFIXES = tuple(unicodedata.normalize("NFKC", p) for p in ("test", "পরীক্ষা"))
_FILE_PREFIXES = tuple(unicodedata.normalize("NFKC", p) for p in ("test_", "পরীক্ষা_"))
_FILE_SUFFIXES = tuple(unicodedata.normalize("NFKC", p) for p in ("_test", "_পরীক্ষা"))


def is_test_file(path: str) -> bool:
    stem = unicodedata.normalize("NFKC", os.path.splitext(os.path.basename(path))[0])
    return stem.startswith(_FILE_PREFIXES) or stem.endswith(_FILE_SUFFIXES)


def _collect_tests(namespace: dict, path: str):
    tests = []
    for name, obj in namespace.items():
        if (
            isinstance(obj, types.FunctionType)
            and name.startswith(_PREFIXES)
            and os.path.abspath(obj.__code__.co_filename) == path
        ):
            tests.append((obj.__code__.co_firstlineno, name, obj))
    return [(name, fn) for _, name, fn in sorted(tests)]


def run_tests(paths, verbose: bool = True) -> int:
    setup()
    files = [f for f in iter_jn_files(paths or ["."]) if is_test_file(f)]
    if not files:
        print("কোনো পরীক্ষার ফাইল পাওয়া যায়নি। নাম দিন test_*.jn অথবা পরীক্ষা_*.jn")
        return 5

    passed = failed = errored = 0
    reports = []
    start = time.perf_counter()
    for path in files:
        folder = os.path.dirname(path)
        if folder not in sys.path:
            sys.path.insert(0, folder)
        module_name = os.path.splitext(os.path.basename(path))[0]
        namespace = {"__name__": module_name, "__file__": path, "__builtins__": builtins}
        print(display_path(path))
        try:
            exec(compile_source(read_source(path), path), namespace)
        except BaseException as e:  # noqa: BLE001
            errored += 1
            print(colors.paint("  ✗ ফাইলটি লোড করা যায়নি", "error"))
            reports.append((display_path(path), format_error(e, e.__traceback__)))
            continue

        for name, fn in _collect_tests(namespace, path):
            t0 = time.perf_counter()
            try:
                fn()
            except AssertionError as e:
                failed += 1
                status = "✗ ব্যর্থ"
                reports.append((f"{display_path(path)} :: {name}", format_error(e, e.__traceback__)))
            except BaseException as e:  # noqa: BLE001
                if isinstance(e, KeyboardInterrupt):
                    raise
                errored += 1
                status = "✗ ত্রুটি"
                reports.append((f"{display_path(path)} :: {name}", format_error(e, e.__traceback__)))
            else:
                passed += 1
                status = "✓"
            if verbose or not status.startswith("✓"):
                ms = (time.perf_counter() - t0) * 1000
                mark = colors.paint(status, "ok" if status.startswith("✓") else "error")
                print(f"  {mark} {name} ({bn_num(f'{ms:.1f}')} ms)")

    for title, text in reports:
        print("\n" + "─" * 60)
        print(colors.paint(title, "error"))
        print(colors.color_error(text.rstrip(), sys.stdout))

    total = passed + failed + errored
    elapsed = time.perf_counter() - start
    print("\n" + "═" * 60)
    summary = (
        f"মোট {bn_num(total)}টি পরীক্ষা: {bn_num(passed)}টি সফল, {bn_num(failed)}টি ব্যর্থ, "
        f"{bn_num(errored)}টি ত্রুটি ({bn_num(f'{elapsed:.2f}')} সেকেন্ড)"
    )
    print(colors.paint(summary, "ok" if total and failed == 0 and errored == 0 else "error"))
    if not total:
        print("ফাইলে কোনো পরীক্ষা নেই। কাজের নাম test_ বা পরীক্ষা_ দিয়ে শুরু করুন।")
        return 5  # "সব ঠিক" নয়: কিছুই পরীক্ষা হয়নি
    return 0 if failed == 0 and errored == 0 else 1
