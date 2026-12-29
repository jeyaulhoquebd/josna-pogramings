"""বাংলা আউটপুট: `দেখাও` দিয়ে দেখানো মানগুলো বাংলায় সাজানো।

* সংখ্যা → বাংলা অঙ্ক:            5 → ৫,  75.0 → ৭৫.০
* True / False / None →            সত্য / মিথ্যা / কিছুনা
* তালিকা, টাপল, সেট, অভিধানের ভিতরের মানও একইভাবে
* লেখা (string) বা অন্য বস্তুর লেখায় আলাদা করে থাকা ইংরেজি সংখ্যাও
  বাংলা হয় (যেমন f"{ক} টাকা"), তবে শব্দের সাথে লাগানো অঙ্ক বদলায় না
  (file2.txt, x2, 0x1f অপরিবর্তিত থাকে)

এটা শুধু দেখানোর সময় হয়। ভিতরের হিসাব, `লেখা()`, `print()` আগের মতোই থাকে।
বন্ধ করতে: কোডে `বাংলা_আউটপুট(মিথ্যা)`, অথবা `josna --en ফাইল.jn`,
অথবা পরিবেশ চলক JOSNA_OUTPUT=en।
"""

from __future__ import annotations

import builtins
import os
import re
import sys

_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

# আলাদা করে থাকা সংখ্যা: আগে-পরে ইংরেজি অক্ষর, অঙ্ক বা _ নেই
_NUMBER = re.compile(
    r"(?<![A-Za-z0-9_])[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?(?![A-Za-z0-9_])"
)

_enabled = os.environ.get("JOSNA_OUTPUT", "").lower() not in ("en", "english", "0", "off")


def set_bangla(on: bool = True):
    """বাংলা আউটপুট চালু (সত্য) বা বন্ধ (মিথ্যা) করে।"""
    global _enabled
    _enabled = bool(on)


def is_bangla() -> bool:
    return _enabled


def bn_text(text: str) -> str:
    """লেখার ভিতরে আলাদা করে থাকা ইংরেজি সংখ্যাগুলো বাংলা অঙ্কে বদলায়।"""
    return _NUMBER.sub(lambda m: m.group(0).translate(_TO_BN), text)


def _is_numpy_scalar(obj) -> bool:
    kind = type(obj)
    return kind.__module__ == "numpy" and getattr(obj, "ndim", None) == 0 and hasattr(obj, "item")


def _value(obj, inner: bool, seen: set) -> str:
    if _is_numpy_scalar(obj):
        # np.float64(77.5) এর বদলে শুধু ৭৭.৫
        obj = obj.item()
    if obj is True:
        return "সত্য"
    if obj is False:
        return "মিথ্যা"
    if obj is None:
        return "কিছুনা"
    if isinstance(obj, int) and not isinstance(obj, bool):
        return int.__repr__(obj).translate(_TO_BN)
    if isinstance(obj, float):
        return float.__repr__(obj).translate(_TO_BN)
    if isinstance(obj, complex):
        return complex.__repr__(obj).translate(_TO_BN)
    if isinstance(obj, str):
        return repr(obj) if inner else bn_text(obj)

    kind = type(obj)
    if kind in (list, tuple, set, frozenset, dict):
        if id(obj) in seen:
            return "[...]" if kind is list else "{...}"
        seen = seen | {id(obj)}
        if kind is dict:
            items = ", ".join(f"{_value(k, True, seen)}: {_value(v, True, seen)}" for k, v in obj.items())
            return "{" + items + "}"
        parts = [_value(x, True, seen) for x in obj]
        if kind is list:
            return "[" + ", ".join(parts) + "]"
        if kind is tuple:
            return "(" + parts[0] + ",)" if len(parts) == 1 else "(" + ", ".join(parts) + ")"
        if not parts:
            return "set()" if kind is set else "frozenset()"
        body = "{" + ", ".join(parts) + "}"
        return body if kind is set else f"frozenset({body})"

    # অন্য সব বস্তু (নিজের শ্রেণী, numpy অ্যারে ...): তার নিজের লেখা, সংখ্যা বাংলায়
    return bn_text(repr(obj) if inner else str(obj))


def format_value(obj, inner: bool = False) -> str:
    """একটি মানকে বাংলা আউটপুটের লেখায় রূপান্তর করে।"""
    return _value(obj, inner, set())


def _rich_table(obj):
    """টেবিলের মতো বস্তু (জোছনার টেবিল বা pandas DataFrame) হলে (কলাম, সারি, শিরোনাম)।"""
    hook = getattr(type(obj), "_josna_table_", None)
    if hook is not None:
        return hook(obj)
    kind = type(obj)
    if kind.__name__ == "DataFrame" and kind.__module__.startswith("pandas"):
        head = obj.head(50)
        rows = [[format_value(v.item() if hasattr(v, "item") else v) for v in row]
                for row in head.itertuples(index=False)]
        return [str(c) for c in obj.columns], rows, ""
    return None


def show(*values, sep=" ", end="\n", file=None, flush=False):
    """দেখাও: print এর মতো, তবে বাংলা আউটপুট চালু থাকলে মানগুলো বাংলায় দেখায়।

    VS Code প্যানেল বা নোটবুকে একটি টেবিল (বা চার্ট) দেখাতে বললে আসল টেবিল/ছবি হিসেবে দেখায়।

    file= দিয়ে ফাইলে লিখলেও মান বাংলায় যায় (৫ → "৫", True → "সত্য")। অন্য প্রোগ্রামের পড়ার জন্য
    ডেটা (CSV ইত্যাদি) লিখতে হলে আগে বাংলা_আউটপুট(মিথ্যা) দিন, অথবা ফাইল.লেখো(লেখা(মান)) ব্যবহার করুন।
    """
    if len(values) == 1 and file is None:
        obj = values[0]
        if hasattr(type(obj), "_josna_table_") or type(obj).__name__ == "DataFrame" or hasattr(obj, "_repr_svg_"):
            from . import rich
            if rich.in_panel() or rich.in_notebook():
                if hasattr(obj, "_repr_svg_"):
                    rich.show_svg(obj._repr_svg_(), getattr(obj, "title", ""))
                    return
                table = _rich_table(obj)
                if table is not None and rich.show_table(*table):
                    return
    if _enabled:
        values = [format_value(v) for v in values]
    print(*values, sep=sep, end=end, file=file, flush=flush)


def displayhook(value):
    """REPL এ এক্সপ্রেশনের ফল দেখানোর জন্য।"""
    if value is None:
        return
    builtins._ = None
    text = format_value(value, inner=True) if _enabled else repr(value)
    sys.stdout.write(text + "\n")
    builtins._ = value
