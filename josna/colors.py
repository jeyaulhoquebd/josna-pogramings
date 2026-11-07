"""টার্মিনালে রঙিন লেখা: ভুল লাল, সতর্কতা হলুদ, সফল সবুজ।

রঙ দেখানো হয় শুধু তখনই, যখন আউটপুট সরাসরি টার্মিনালে যায়।
ফাইলে বা পাইপে পাঠালে, কিংবা VS Code এর আউটপুট প্যানেলে, লেখা সাধারণই থাকে।

নিয়ন্ত্রণ:
* NO_COLOR (যেকোনো মান) → রঙ বন্ধ   (https://no-color.org)
* JOSNA_COLOR=0 → রঙ বন্ধ,  JOSNA_COLOR=1 বা FORCE_COLOR → সবসময় রঙ
"""

from __future__ import annotations

import os
import sys

_STYLES = {
    "error": "\033[1;31m",    # মোটা লাল
    "red": "\033[31m",
    "warning": "\033[1;33m",  # মোটা হলুদ
    "ok": "\033[1;32m",       # মোটা সবুজ
    "hint": "\033[32m",       # সবুজ
    "path": "\033[36m",       # সায়ান
    "code": "\033[1m",        # মোটা
    "dim": "\033[2m",
}
_RESET = "\033[0m"
_windows_ready: bool | None = None


def _enable_windows_vt() -> bool:
    """উইন্ডোজ কনসোলে ANSI রঙের কোড চালু করে।"""
    global _windows_ready
    if _windows_ready is not None:
        return _windows_ready
    ok = False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        for handle_id in (-11, -12):  # stdout, stderr
            handle = kernel32.GetStdHandle(handle_id)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                if kernel32.SetConsoleMode(handle, mode.value | 0x0004):
                    ok = True
    except Exception:  # noqa: BLE001
        ok = False
    # Windows Terminal, VS Code ইত্যাদি এমনিতেই রঙ বোঝে
    env = os.environ
    if env.get("WT_SESSION") or env.get("TERM_PROGRAM") or env.get("ANSICON") or env.get("ConEmuANSI") == "ON":
        ok = True
    _windows_ready = ok
    return ok


def enabled(stream=None) -> bool:
    stream = stream or sys.stdout
    env = os.environ
    if "NO_COLOR" in env or env.get("JOSNA_COLOR") == "0":
        return False
    if env.get("JOSNA_COLOR") == "1" or env.get("FORCE_COLOR"):
        return True
    if env.get("TERM") == "dumb":
        return False
    try:
        if not stream.isatty():
            return False
    except Exception:  # noqa: BLE001
        return False
    if sys.platform == "win32":
        return _enable_windows_vt()
    return True


def paint(text: str, style: str, stream=None) -> str:
    """text কে style রঙে রাঙায় (রঙ বন্ধ থাকলে যেমন ছিল তেমনই ফেরত)।"""
    if not text or not enabled(stream):
        return text
    return f"{_STYLES.get(style, '')}{text}{_RESET}"


def color_error(report: str, stream=None) -> str:
    """format_error() এর বাংলা ত্রুটি-বার্তাকে লাইন ধরে রাঙায়।"""
    if not enabled(stream):
        return report
    out = []
    lines = report.split("\n")
    for line in lines:
        if not line:
            out.append(line)
        elif line.startswith("ভুল পাওয়া গেছে"):
            out.append(paint(line, "error", stream))
        elif line.startswith("  ফাইল "):
            out.append(paint(line, "path", stream))
        elif line.startswith("      "):
            out.append(paint(line, "code", stream))
        elif line.startswith("  (মূল বার্তা"):
            out.append(paint(line, "dim", stream))
        elif line.startswith("পরামর্শ:"):
            out.append(paint(line, "hint", stream))
        elif line.startswith("Traceback") or line.startswith("  "):
            out.append(line)  # --debug এর পূর্ণ traceback
        else:
            out.append(paint(line, "error", stream))  # ত্রুটির ধরন ও বার্তা
    return "\n".join(out)
