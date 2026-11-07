"""জোছনার ইন্টারঅ্যাকটিভ মোড (REPL): এক লাইন লিখুন, সাথে সাথে ফল দেখুন।"""

from __future__ import annotations

import code
import linecache
import os
import sys

from . import __version__, output
from .colors import color_error
from .errors import format_error
from .runtime import setup
from .translator import translate

FILENAME = "<জোছনা>"

BANNER = (
    f"জোছনা {__version__} — বাংলায় প্রোগ্রামিং (পাইথন {sys.version.split()[0]} এর উপর)\n"
    "সাহায্য: সাহায্য()    বের হতে: প্রস্থান()  অথবা Ctrl+Z তারপর Enter (উইন্ডোজ) / Ctrl+D"
)


class JosnaConsole(code.InteractiveConsole):
    def __init__(self, debug: bool = False):
        super().__init__(locals={"__name__": "__main__", "__doc__": None}, filename=FILENAME)
        self.debug = debug

    def runsource(self, source, filename=FILENAME, symbol="single"):
        linecache.cache[filename] = (len(source), None, source.splitlines(True), filename)
        try:
            py = translate(source)
        except Exception:
            py = source
        return super().runsource(py, filename, symbol)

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
