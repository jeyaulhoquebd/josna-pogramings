"""`josna` কমান্ড।"""

from __future__ import annotations

import os
import sys

from . import __version__
from .errors import format_error
from .translator import translate

USAGE = """জোছনা প্রোগ্রামিং ভাষা

ব্যবহার:
  josna                          ইন্টারঅ্যাকটিভ মোড (REPL)
  josna ফাইল.jn [আর্গুমেন্ট...]    ফাইল চালাও
  josna -c "কোড"                 সরাসরি কোড চালাও
  josna --python ফাইল.jn         রূপান্তরিত পাইথন কোড দেখাও
  josna --debug ফাইল.jn          পূর্ণ পাইথন traceback সহ চালাও
  josna --en ফাইল.jn             আউটপুটে ইংরেজি সংখ্যা ও True/False দেখাও
  josna --version                সংস্করণ দেখাও

josna ইনস্টল না করে থাকলে "josna" এর জায়গায় "python -m josna" লিখুন।
"""


def _fix_streams():
    # পাইপ বা ফাইলে আউটপুট পাঠালে উইন্ডোজে বাংলা অক্ষরে সমস্যা না হয়
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _eprint(msg: str):
    sys.stderr.write(msg + "\n")


def _guard(fn, debug: bool) -> int:
    try:
        fn()
        return 0
    except SystemExit as e:
        return e.code
    except KeyboardInterrupt:
        _eprint("\nথামানো হয়েছে।")
        return 130
    except BaseException as e:  # noqa: BLE001
        sys.stderr.write(format_error(e, e.__traceback__, debug=debug))
        return 1


def main(argv=None):
    _fix_streams()
    args = list(sys.argv[1:] if argv is None else argv)
    debug = bool(os.environ.get("JOSNA_DEBUG"))

    if args and args[0] in ("-h", "--help", "সাহায্য"):
        print(USAGE)
        return 0
    if args and args[0] in ("-V", "--version"):
        print(f"জোছনা {__version__} (পাইথন {sys.version.split()[0]})")
        return 0
    while args and args[0] in ("--debug", "--en"):
        if args[0] == "--debug":
            debug = True
        else:
            from .output import set_bangla
            set_bangla(False)
        args = args[1:]

    if args and args[0] in ("-p", "--python"):
        if len(args) < 2:
            _eprint("ত্রুটি: --python এর পরে একটি .jn ফাইলের নাম দিন।")
            return 2
        with open(args[1], encoding="utf-8-sig") as f:
            sys.stdout.write(translate(f.read()))
        return 0

    from .runtime import run_file, run_source

    if not args:
        from .repl import start
        return start(debug)

    if args[0] == "-c":
        if len(args) < 2:
            _eprint("ত্রুটি: -c এর পরে কোড দিন।")
            return 2
        source = args[1]
        sys.argv = ["-c"] + args[2:]
        if os.getcwd() not in sys.path:
            sys.path.insert(0, os.getcwd())
        return _guard(lambda: run_source(source, "<জোছনা -c>"), debug)

    path = args[0]
    if not os.path.isfile(path):
        _eprint(f"ত্রুটি: '{path}' ফাইলটি পাওয়া যায়নি।")
        return 2
    return _guard(lambda: run_file(path, args[1:]), debug)
