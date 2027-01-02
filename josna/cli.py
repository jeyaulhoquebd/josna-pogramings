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
  josna build ফাইল.jn --exe       পাইথন ছাড়াই চলে এমন একটি প্রোগ্রাম (.exe) বানাও
        --জানালা                    কালো কনসোল ছাড়া (জানালা/খেলা অ্যাপের জন্য)
  josna build ফাইল.jn --micropython  ESP32 / Raspberry Pi Pico বোর্ডের জন্য
  josna build ফাইল.jn --arduino   Arduino (Uno, Nano, Mega, ESP32) এর C++ (.ino)
        --বোর্ড arduino:avr:uno --পোর্ট COM3   arduino-cli থাকলে কম্পাইল করে বোর্ডে তোলে
  josna new নাম                  নতুন প্রোজেক্ট তৈরি করো
        --নমুনা চ্যাটবট              তৈরি নমুনা থেকে শুরু (তালিকা: josna new --তালিকা)
  josna ঠিক_করো ফাইল.jn          সাধারণ ভুল খুঁজে আগে-পরে দেখাও, চাইলে ঠিক করো (josna fix)
        --লেখো                     ঠিক করা কোড ফাইলে রাখো
  josna সহকারী "প্রশ্ন"            এআই সহকারীর সাথে কথা বলো (josna ai); প্রশ্ন না দিলে কথোপকথন
  josna jupyter                  Jupyter এ "জোছনা" কার্নেল ইনস্টল করো
  josna শেখো [নম্বর]             বাংলায় প্রোগ্রামিং ও এআই শেখার পাঠ (josna learn)
        --কপি                      পাঠের ফাইল এই ফোল্ডারে কপি করো
  josna অনুশীলন [নম্বর]          ৩৫টি সমস্যা (DSA সহ), নিজে থেকে নম্বর দেয় (josna practice)
        --ইঙ্গিত / --সমাধান           সাহায্য বা একটি সমাধান
  josna কোর্স                    ধাপে ধাপে কোর্স আর নিজের অগ্রগতি (josna course)
  josna সনদ "নাম"                 কোর্স শেষে সনদ বানাও (josna certificate)
  josna আইসিটি [নম্বর]            এসএসসি/এইচএসসি আইসিটির অনুশীলন (josna ict)
  josna ক্লাস                    শিক্ষকের ক্লাস: কাজ দাও, জমা নাও, নিজে থেকে যাচাই (josna class)
  josna যাচাই [নম্বর|ফাইল]        অনুশীলনের সমাধান যাচাই করো (josna grade)
  josna install নাম|ফোল্ডার|zip     জোছনার প্যাকেজ বসাও (josna বসাও); শুধু install = josna.json এর সব
  josna uninstall নাম             প্যাকেজ সরাও      josna packages   বসানো প্যাকেজের তালিকা
  josna প্রকাশ [ফোল্ডার]          জোছনার ওয়েবসাইট ইন্টারনেটে তোলো (josna publish)
  josna শেয়ার ফাইল.jn            প্রোগ্রামটা পাঠানোর লিংক বানাও (josna share; --খোলো, --প্রদর্শনী)
  josna package [ফোল্ডার]         নিজের প্যাকেজ zip বানাও (--জমা দিলে তালিকায় জমার ফর্ম)
  josna packages --অনলাইন [শব্দ]   অনলাইন প্যাকেজ-তালিকায় খোঁজো
  josna ব্যাখ্যা [ত্রুটি]          ত্রুটির সহজ ব্যাখ্যা আর উদাহরণ (josna explain)
  josna doctor                   কম্পিউটারে সব ঠিক আছে কিনা পরীক্ষা করো
  josna fmt [পথ...]              কোড সুন্দর করে সাজাও (josna সাজাও)
        --check                    শুধু দেখাও কোনগুলো সাজানো দরকার
  josna convert ফাইল.py          পাইথন কোড জোছনায় রূপান্তর করো (josna রূপান্তর)
        -o নতুন.jn                 কোথায় রাখবে
        --বাংলা-অঙ্ক                সংখ্যাও বাংলা অঙ্কে
  josna ide [ফোল্ডার]             জোছনা এডিটর: VS Code এর মতো কোড লেখা, চালানো আর বই (josna এডিটর)
  josna খেলার_মাঠ                ব্রাউজারে খেলার মাঠ, শব্দকোষ আর পাঠ খোলো (josna playground)

  josna --python ফাইল.jn         রূপান্তরিত পাইথন কোড দেখাও
  josna --debug ...              পূর্ণ পাইথন traceback সহ চালাও
  josna --en ...                 আউটপুটে ইংরেজি সংখ্যা ও True/False দেখাও
  josna --কঠোর ফাইল.jn           ধরনের ইঙ্গিত (ক: পূর্ণসংখ্যা) চলার সময় যাচাই করো
                                 (অথবা ফাইলের শুরুতে লিখুন:  # জোছনা: কঠোর_ধরন)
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
        try:
            text = color_error(format_error(e, e.__traceback__, debug=debug), sys.stderr)
        except Exception:  # noqa: BLE001 — বাংলা বার্তা বানাতে না পারলে অন্তত পাইথনেরটা
            import traceback
            text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        sys.stderr.write(text)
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
    flags = {a for a in args if a in ("--exe", "--micropython", "--arduino", "--জানালা", "--windowed")}
    if flags & {"--exe", "--micropython", "--arduino"}:
        from . import native
        rest = [a for a in args if a not in flags]
        opts = {}
        for key in ("--বোর্ড", "--board", "--পোর্ট", "--port"):
            if key in rest:
                i = rest.index(key)
                opts[key.strip("-")] = rest[i + 1] if i + 1 < len(rest) else None
                rest = rest[:i] + rest[i + 2:]
        if "--arduino" in flags:
            from .arduino import build_arduino
            if not rest:
                _eprint("ব্যবহার:  josna build আলো.jn --arduino [--বোর্ড arduino:avr:uno --পোর্ট COM3]")
                return 2
            return build_arduino(rest[0], "arduino", opts.get("বোর্ড") or opts.get("board"),
                                 opts.get("পোর্ট") or opts.get("port"))
        out = None
        if "-o" in rest:
            i = rest.index("-o")
            out = rest[i + 1] if i + 1 < len(rest) else None
            rest = rest[:i] + rest[i + 2:]
        if not rest:
            _eprint("ব্যবহার:  josna build প্রোগ্রাম.jn --exe   অথবা   josna build প্রোগ্রাম.jn --micropython")
            return 2
        if "--micropython" in flags:
            return native.build_micropython(rest[0], out or "micropython")
        return native.build_exe(rest[0], out or "dist", windowed=bool(flags & {"--জানালা", "--windowed"}))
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
    from .templates import run_new
    return run_new(args)


def _cmd_jupyter(args):
    from .jupyter import install_kernel
    return install_kernel()


def _cmd_learn(args):
    from .learn import run_learn
    return run_learn(args)


def _cmd_fmt(args):
    from .errors import bn_num
    from .files import display_path, iter_jn_files, read_source
    from .formatter import format_checked
    flags, paths = _split_flags(args, {"--check", "--stdout"})
    files = iter_jn_files(paths or ["."])
    changed, skipped = [], []
    for path in files:
        try:
            source = read_source(path)
        except (OSError, UnicodeDecodeError):
            skipped.append((path, "পড়া যায়নি (ফাইলটি UTF-8 এ লেখা কিনা দেখুন)"))
            continue
        formatted, done = format_checked(source)
        if not done:
            skipped.append((path, "কোডে বাক্যগঠনের ভুল আছে বা নিরাপদে সাজানো যায়নি, তাই বদলানো হয়নি"))
        if "--stdout" in flags:
            sys.stdout.write(formatted)
            continue
        if formatted != source.replace("\r\n", "\n"):
            changed.append(path)
            if "--check" not in flags:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(formatted)
    for path, why in skipped:
        _eprint(f"সাজানো যায়নি: {display_path(path)} — {why}")
    if "--stdout" in flags:
        return 1 if skipped else 0
    for path in changed:
        print(("সাজানো দরকার: " if "--check" in flags else "সাজানো হলো: ") + display_path(path))
    if "--check" in flags:
        print(f"{bn_num(len(files))}টি ফাইলের {bn_num(len(changed))}টি সাজানো দরকার।" if changed
              else f"{bn_num(len(files) - len(skipped))}টি ফাইলই সাজানো আছে।")
        return 1 if changed or skipped else 0
    print(f"{bn_num(len(files))}টি ফাইল দেখা হলো, {bn_num(len(changed))}টি সাজানো হলো।")
    return 1 if skipped else 0


def _cmd_convert(args):
    from .convert import ConvertError, python_to_josna
    flags, rest = _split_flags(args, {"--bangla-digits", "--বাংলা-অঙ্ক", "--no-methods", "--stdout"})
    out = None
    if "-o" in rest:
        i = rest.index("-o")
        if i + 1 >= len(rest):
            _eprint("ত্রুটি: -o এর পরে ফাইল বা ফোল্ডারের নাম দিন।")
            return 2
        out = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if not rest:
        _eprint("ব্যবহার:  josna convert ফাইল.py [-o নতুন.jn] [--বাংলা-অঙ্ক] [--no-methods] [--stdout]")
        return 2
    sources = []
    for item in rest:
        if os.path.isdir(item):
            for folder, dirs, names in os.walk(item):
                dirs[:] = [d for d in dirs if not d.startswith((".", "__")) and d not in ("venv", ".venv", "node_modules")]
                sources += [os.path.join(folder, n) for n in sorted(names) if n.endswith(".py")]
        elif os.path.isfile(item):
            sources.append(item)
        else:
            _eprint(f"ত্রুটি: '{item}' পাওয়া যায়নি।")
            return 2
    options = dict(bangla_digits=bool(flags & {"--bangla-digits", "--বাংলা-অঙ্ক"}),
                   methods="--no-methods" not in flags)
    failed = 0
    for src in sources:
        with open(src, encoding="utf-8-sig") as fh:
            code = fh.read()
        try:
            converted = python_to_josna(code, **options)
        except ConvertError as e:
            _eprint(f"রূপান্তর হয়নি: {src}: {e}")
            failed += 1
            continue
        if "--stdout" in flags:
            sys.stdout.write(converted)
            continue
        if out and len(sources) == 1 and not os.path.isdir(out):
            target = out
        elif out:
            base = rest[0] if os.path.isdir(rest[0]) else os.path.dirname(src)
            target = os.path.join(out, os.path.relpath(os.path.splitext(src)[0] + ".jn", base))
        else:
            target = os.path.splitext(src)[0] + ".jn"
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(converted)
        print(f"রূপান্তর হলো: {src} → {target}")
    return 1 if failed else 0


def _cmd_playground(args):
    """খেলার মাঠ (ওয়েবসাইট) নিজের কম্পিউটারে খোলো।"""
    import functools
    import threading
    import webbrowser
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
    if not os.path.isfile(os.path.join(folder, "index.html")):
        _eprint("খেলার মাঠের ফাইল পাওয়া যায়নি। জোছনার ফোল্ডারে চালান:  python tools/build_site.py")
        return 1

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    port = int(args[0]) if args and args[0].isdigit() else 0
    server = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=folder))
    url = f"http://localhost:{server.server_address[1]}/"
    print(f"জোছনার খেলার মাঠ চলছে: {url}   (থামাতে Ctrl+C)")
    print("প্রথমবার কোড চালাতে ইন্টারনেট লাগে (ব্রাউজারে পাইথন নামানোর জন্য)।")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nবন্ধ হলো।")
    finally:
        server.server_close()
    return 0


def _cmd_ide(args):
    """জোছনা এডিটর: VS Code এর মতো কোড লেখার জায়গা, নিজের কম্পিউটারে।"""
    from .ide import main as ide_main
    return ide_main(args)


def _cmd_practice(args):
    from .practice import run_practice
    return run_practice(args)


def _cmd_grade(args):
    from .practice import run_grade
    return run_grade(args)


def _cmd_pkg(name):
    def run(args):
        from . import packages
        return getattr(packages, name)(args)
    return run


def _cmd_from(module, name="main"):
    """বাড়তি কমান্ড: মডিউলটা দরকার হলেই আমদানি হয়, তাই `josna ফাইল.jn` ধীর হয় না।"""
    def run(args):
        import importlib
        return getattr(importlib.import_module("." + module, __package__), name)(args)
    return run


def _cmd_explain(args):
    from .explain import run_explain
    return run_explain(args)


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
    "practice": _cmd_practice,
    "অনুশীলন": _cmd_practice,
    "grade": _cmd_grade,
    "যাচাই": _cmd_grade,
    "install": _cmd_pkg("cmd_install"),
    "বসাও": _cmd_pkg("cmd_install"),
    "uninstall": _cmd_pkg("cmd_uninstall"),
    "সরাও": _cmd_pkg("cmd_uninstall"),
    "packages": _cmd_pkg("cmd_list"),
    "প্যাকেজগুলো": _cmd_pkg("cmd_list"),
    "package": _cmd_pkg("cmd_package"),
    "প্যাকেজ_বানাও": _cmd_pkg("cmd_package"),
    "explain": _cmd_explain,
    "ব্যাখ্যা": _cmd_explain,
    "doctor": _cmd_doctor,
    "ডাক্তার": _cmd_doctor,
    "fmt": _cmd_fmt,
    "format": _cmd_fmt,
    "সাজাও": _cmd_fmt,
    "convert": _cmd_convert,
    "রূপান্তর": _cmd_convert,
    "ide": _cmd_ide,
    "এডিটর": _cmd_ide,
    "ai": _cmd_from("assistant_cli"),
    "সহকারী": _cmd_from("assistant_cli"),
    "fix": _cmd_from("quickfix"),
    "ঠিক_করো": _cmd_from("quickfix"),
    "course": _cmd_from("course"),
    "কোর্স": _cmd_from("course"),
    "certificate": _cmd_from("course", "certificate_main"),
    "সনদ": _cmd_from("course", "certificate_main"),
    "ict": _cmd_from("ict"),
    "আইসিটি": _cmd_from("ict"),
    "class": _cmd_from("classroom"),
    "ক্লাস": _cmd_from("classroom"),
    "publish": _cmd_from("publish"),
    "প্রকাশ": _cmd_from("publish"),
    "share": _cmd_from("share"),
    "শেয়ার": _cmd_from("share"),
    "playground": _cmd_playground,
    "খেলার_মাঠ": _cmd_playground,
}


def main(argv=None):
    _fix_streams()
    args = list(sys.argv[1:] if argv is None else argv)
    debug = bool(os.environ.get("JOSNA_DEBUG"))

    while args and args[0] in ("--debug", "--en", "--কঠোর", "--strict"):
        if args[0] == "--debug":
            debug = True
        elif args[0] in ("--কঠোর", "--strict"):
            os.environ["JOSNA_STRICT_TYPES"] = "1"   # ধরনের ইঙ্গিত চলার সময় যাচাই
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
        from .translator import to_python_source
        try:
            source = read_source(args[1])
        except OSError:
            _eprint(f"ত্রুটি: '{args[1]}' ফাইলটি পাওয়া যায়নি বা পড়া যায়নি।")
            return 2
        except UnicodeDecodeError:
            _eprint(f"ত্রুটি: '{args[1]}' ফাইলটি UTF-8 এ লেখা নয়।")
            return 2
        sys.stdout.write(to_python_source(source))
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
