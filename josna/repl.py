"""জোছনার ইন্টারঅ্যাকটিভ মোড (REPL): এক লাইন লিখুন, সাথে সাথে ফল দেখুন।"""

from __future__ import annotations

import ast
import code
import linecache
import os
import sys

from . import __version__, output
from .colors import color_error
from .errors import format_error
from .runtime import setup
from .translator import PIPE_MARK, _Translator

FILENAME = "<জোছনা>"

BANNER = (
    f"জোছনা {__version__} — বাংলায় প্রোগ্রামিং (পাইথন {sys.version.split()[0]} এর উপর)\n"
    "সাহায্য: সাহায্য()    বের হতে: প্রস্থান()  অথবা Ctrl+Z তারপর Enter (উইন্ডোজ) / Ctrl+D"
)


class JosnaConsole(code.InteractiveConsole):
    def __init__(self, debug: bool = False):
        super().__init__(locals={"__name__": "__main__", "__doc__": None}, filename=FILENAME)
        self.debug = debug
        self.strict = False  # একবার `# জোছনা: কঠোর_ধরন` লিখলে বাকি সময় চালু থাকে

    def runsource(self, source, filename=FILENAME, symbol="single"):
        from . import transform
        linecache.cache[filename] = (len(source), None, source.splitlines(True), filename)
        try:
            t = _Translator(source)
            py = t.run()
        except Exception:
            return super().runsource(source, filename, symbol)
        self.strict = self.strict or transform.wants_strict(source)
        if not (t.pipes or PIPE_MARK in py or "সমান্তরালে" in source or self.strict):
            return super().runsource(py, filename, symbol)
        if not any(line.strip() and not line.lstrip().startswith("#") for line in py.splitlines()):
            return super().runsource(py, filename, symbol)  # ফাঁকা লাইন বা শুধু মন্তব্য: বদলানোর কিছু নেই
        # জোছনার নিজস্ব নিয়ম (|>, সমান্তরালে, কঠোর ধরন): ফাইল চালানোর মতোই গাছে বদলে তারপর চালানো
        try:
            if self.compile(py, filename, symbol) is None:
                return True  # লেখা এখনও শেষ হয়নি — পরের লাইনের অপেক্ষা
            tree = ast.parse(py, filename, symbol)
            tree = transform.transform(tree, transform._pipe_positions(py, t.pipes), self.strict, filename, py)
            compiled = compile(tree, filename, symbol, dont_inherit=True)
        except (OverflowError, SyntaxError, ValueError):
            self.showsyntaxerror(filename)
            return False
        self.runcode(compiled)
        return False

    def showsyntaxerror(self, filename=None, *args, **kwargs):
        _, value, _ = sys.exc_info()
        self.write(color_error(format_error(value, None, self.debug), sys.stderr))

    def showtraceback(self):
        _, value, tb = sys.exc_info()
        self.write(color_error(format_error(value, tb, self.debug), sys.stderr))


def start(debug: bool = False) -> int:
    setup()
    cwd = os.getcwd()
    if cwd not in sys.path:
        sys.path.insert(0, cwd)
    sys.displayhook = output.displayhook
    sys.ps1 = "জোছনা> "
    sys.ps2 = "  ...  "
    try:
        JosnaConsole(debug).interact(banner=BANNER, exitmsg="বিদায়!")
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0
    return 0
