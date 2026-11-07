"""`josna` কমান্ড।"""

from __future__ import annotations

import os
import sys

from ._version import __version__

USAGE = """জোছনা প্রোগ্রামিং ভাষা {version}

ব্যবহার:
  josna                          ইন্টারঅ্যাকটিভ মোড (REPL)
  josna ফাইল.jn [আর্গুমেন্ট...]    ফাইল চালাও  (josna run ফাইল.jn ও চলে)
  josna -c "কোড"                 সরাসরি কোড চালাও

  josna check [পথ...]            না চালিয়েই ভুল ও সন্দেহজনক নাম খোঁজো
        --machine                  এডিটরের জন্য path:line:col বিন্যাসে
        --strict                   সতর্কতাকেও ভুল ধরো
        --json                     ফল JSON আকারে (লাইন ও কলামসহ)
  josna test [পথ...]             test_*.jn / পরীক্ষা_*.jn ফাইলের পরীক্ষা চালাও
        -q                         শুধু ব্যর্থগুলো দেখাও
  josna build [উৎস] -o গন্তব্য     পুরো প্রোজেক্ট সাধারণ পাইথনে রূপান্তর করো
  josna new নাম                  নতুন প্রোজেক্ট তৈরি করো
  josna jupyter                  Jupyter এ "জোছনা" কার্নেল ইনস্টল করো
  josna শেখো [নম্বর]             বাংলায় প্রোগ্রামিং ও এআই শেখার পাঠ (josna learn)
        --কপি                      পাঠের ফাইল এই ফোল্ডারে কপি করো
  josna doctor                   কম্পিউটারে সব ঠিক আছে কিনা পরীক্ষা করো

  josna --python ফাইল.jn         রূপান্তরিত পাইথন কোড দেখাও
  josna --debug ...              পূর্ণ পাইথন traceback সহ চালাও
  josna --en ...                 আউটপুটে ইংরেজি সংখ্যা ও True/False দেখাও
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
    from .colors import color_error
    from .errors import format_error, write_error_file
    try:
        result = fn()
        return result if isinstance(result, int) else 0
    except SystemExit as e:
        return e.code
    except KeyboardInterrupt:
        _eprint("\nথামানো হয়েছে।")
        return 130
    except BaseException as e:  # noqa: BLE001
        sys.stderr.write(color_error(format_error(e, e.__traceback__, debug=debug), sys.stderr))
        write_error_file(e, e.__traceback__)
        return 1


def _split_flags(args, known):
    flags = {a for a in args if a in known}
    rest = [a for a in args if a not in known]
    return flags, rest


def _cmd_check(args):
    from .checker import run_check, serve
    flags, paths = _split_flags(args, {"--machine", "--strict", "--json", "--serve"})
    if "--serve" in flags:
        from .runtime import setup
        setup()
        return serve()
    return run_check(paths, machine="--machine" in flags, strict="--strict" in flags,
                     as_json="--json" in flags)


def _cmd_test(args):
    from .testing import run_tests
    flags, paths = _split_flags(args, {"-q", "--quiet"})
    return run_tests(paths, verbose=not flags)


def _cmd_build(args):
    from .builder import build
    out = "build"
    rest = []
    i = 0
    while i < len(args):
        if args[i] in ("-o", "--out"):
            if i + 1 >= len(args):
                _eprint("ত্রুটি: -o এর পরে গন্তব্য ফোল্ডারের নাম দিন।")
                return 2
            out = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return build(rest[0] if rest else ".", out)


def _cmd_new(args):
    from .scaffold import new_project
    if not args:
        _eprint("ত্রুটি: প্রোজেক্টের নাম দিন, যেমন:  josna new আমার_প্রোজেক্ট")
        return 2
    return new_project(args[0])


def _cmd_jupyter(args):
    from .jupyter import install_kernel
    return install_kernel()


def _cmd_learn(args):
    from .learn import run_learn
    return run_learn(args)


def _cmd_doctor(args):
    from .doctor import run_doctor
    return run_doctor()


COMMANDS = {
    "check": _cmd_check,
    "test": _cmd_test,
    "build": _cmd_build,
    "new": _cmd_new,
    "jupyter": _cmd_jupyter,
    "learn": _cmd_learn,
    "শেখো": _cmd_learn,
    "doctor": _cmd_doctor,
    "ডাক্তার": _cmd_doctor,
}


def main(argv=None):
    _fix_streams()
    args = list(sys.argv[1:] if argv is None else argv)
    debug = bool(os.environ.get("JOSNA_DEBUG"))

    while args and args[0] in ("--debug", "--en"):
        if args[0] == "--debug":
            debug = True
        else:
            from .output import set_bangla
            set_bangla(False)
        args = args[1:]

    if args and args[0] in ("-h", "--help", "help", "সাহায্য"):
        print(USAGE.format(version=__version__))
        return 0
    if args and args[0] in ("-V", "--version", "version"):
        print(f"জোছনা {__version__} (পাইথন {sys.version.split()[0]})")
        return 0

    if args and args[0] in ("-p", "--python"):
        if len(args) < 2:
            _eprint("ত্রুটি: --python এর পরে একটি .jn ফাইলের নাম দিন।")
            return 2
        from .files import read_source
        from .translator import translate
        sys.stdout.write(translate(read_source(args[1])))
        return 0

    if args and args[0] in COMMANDS and not os.path.isfile(args[0]):
        command = COMMANDS[args[0]]
        return _guard(lambda: command(args[1:]), debug)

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

    if args[0] == "run":
        args = args[1:]
        if not args:
            _eprint("ত্রুটি: run এর পরে একটি .jn ফাইলের নাম দিন।")
            return 2

    path = args[0]
    if not os.path.isfile(path):
        _eprint(f"ত্রুটি: '{path}' ফাইলটি পাওয়া যায়নি। সাহায্যের জন্য:  josna --help")
        return 2
    return _guard(lambda: run_file(path, args[1:]), debug)
