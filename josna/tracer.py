"""কোড চলার ছবি (ভিজ্যুয়ালাইজার) আর ডিবাগারের ভাগাভাগি করা অংশ।

* `encode()` — যেকোনো মানকে এডিটরে আঁকার মতো ছোট JSON এ (বাংলা অঙ্কে)।
* `frames_of()` — কোন কাজের ভিতরে আছি, আর সেখানে কোন চলকের কী মান।
* `record()` — পুরো প্রোগ্রাম চালিয়ে প্রতিটি লাইনের পরের অবস্থা জমা রাখা,
  যাতে এডিটরে সামনে-পিছনে ধাপে ধাপে দেখা যায়।

চালানো:  python -m josna.tracer ফাইল.jn [--ইনপুট '["রহিম", "৫"]']   → JSON (stdout এ)
"""

from __future__ import annotations

import builtins
import io
import json
import os
import sys
import types

from . import output

JOSNA_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_STEPS = 1000
MAX_ITEMS = 30
MAX_DEPTH = 3

_TYPE_BN = {
    "int": "পূর্ণসংখ্যা", "float": "দশমিক", "str": "লেখা", "bool": "বুলিয়ান", "NoneType": "কিছুনা",
    "list": "তালিকা", "tuple": "টাপল", "dict": "অভিধান", "set": "সেট", "frozenset": "সেট",
    "complex": "জটিল সংখ্যা", "range": "পরিসর", "bytes": "বাইট",
}


def is_user_file(filename: str) -> bool:
    """ব্যবহারকারীর নিজের .jn ফাইল (জোছনার নিজের স্ট্যান্ডার্ড লাইব্রেরি নয়)।"""
    if not filename or not filename.endswith(".jn"):
        return False
    full = os.path.normcase(os.path.abspath(filename))
    return not full.startswith(_JOSNA_PREFIX)


_JOSNA_PREFIX = os.path.normcase(JOSNA_DIR) + os.sep


def _label(v) -> str:
    name = type(v).__name__
    return _TYPE_BN.get(name, name)


def encode(v, depth: int = 0):
    """একটি মান → {"t": ধরন, "v": দেখানোর লেখা} অথবা ভিতরের উপাদানসহ।"""
    try:
        if v is None or isinstance(v, (bool, int, float, complex)):
            return {"t": _label(v), "v": output.format_value(v, True)}
        if isinstance(v, str):
            text = v if len(v) <= 200 else v[:200] + "…"
            return {"t": "লেখা", "v": output.format_value(text, True)}
        if isinstance(v, range):
            return {"t": "পরিসর", "v": output.bn_text(repr(v).replace("range", "পরিসর"))}
        if isinstance(v, (list, tuple, set, frozenset)):
            items = list(v)
            if isinstance(v, (set, frozenset)):
                try:
                    items.sort()
                except TypeError:
                    pass
            node = {"t": _label(v), "id": id(v), "n": len(items)}
            if depth >= MAX_DEPTH:
                node["v"] = "…"
                return node
            node["items"] = [encode(x, depth + 1) for x in items[:MAX_ITEMS]]
            return node
        if isinstance(v, dict):
            node = {"t": "অভিধান", "id": id(v), "n": len(v)}
            if depth >= MAX_DEPTH:
                node["v"] = "…"
                return node
            node["pairs"] = [[encode(k, depth + 1), encode(x, depth + 1)] for k, x in list(v.items())[:MAX_ITEMS]]
            return node
        if isinstance(v, (types.FunctionType, types.BuiltinFunctionType, types.MethodType)):
            return {"t": "কাজ", "v": f"কাজ {getattr(v, '__name__', '?')}()"}
        if isinstance(v, type):
            return {"t": "শ্রেণী", "v": f"শ্রেণী {v.__name__}"}
        if isinstance(v, types.ModuleType):
            return {"t": "মডিউল", "v": v.__name__}
        attrs = getattr(v, "__dict__", None)
        if isinstance(attrs, dict) and type(v).__module__ not in ("builtins",) and \
                not type(v).__module__.startswith(("numpy", "pandas")):
            node = {"t": "বস্তু", "cls": type(v).__name__, "id": id(v)}
            if depth >= MAX_DEPTH:
                node["v"] = "…"
                return node
            node["attrs"] = [[k, encode(x, depth + 1)] for k, x in list(attrs.items())[:MAX_ITEMS]
                             if not k.startswith("__")]
            return node
        text = output.format_value(v)
        if len(text) > 160:
            text = text[:160] + "…"
        return {"t": _label(v), "v": text}
    except Exception:  # noqa: BLE001 — কোনো মান আঁকা না গেলে পুরো ছবি যেন না ভাঙে
        return {"t": _label(v), "v": "?"}


def _visible(name: str, value) -> bool:
    if name.startswith("__") or name in ("_",):
        return False
    if isinstance(value, types.ModuleType):
        return False
    return True


def frame_vars(frame) -> list:
    if frame.f_code.co_name == "<module>":
        items = frame.f_globals.items()
    else:
        items = frame.f_locals.items()
    return [[k, encode(v)] for k, v in list(items) if _visible(k, v)]


def user_stack(frame) -> list:
    """ভিতরের থেকে বাইরের দিকে ব্যবহারকারীর frame গুলো, বাইরেরটা আগে।"""
    stack = []
    while frame is not None:
        if is_user_file(frame.f_code.co_filename):
            stack.append(frame)
        frame = frame.f_back
    stack.reverse()
    return stack


def frames_of(frame) -> list:
    out = []
    for f in user_stack(frame):
        name = "মূল অংশ" if f.f_code.co_name == "<module>" else f.f_code.co_name
        out.append({"name": name, "file": os.path.abspath(f.f_code.co_filename), "line": f.f_lineno,
                    "vars": frame_vars(f)})
    return out


# ─────────────── ভিজ্যুয়ালাইজার: পুরোটা চালিয়ে প্রতিটি ধাপ রাখা ───────────────
class _Stop(BaseException):
    """অনেক বেশি ধাপ হয়ে গেলে প্রোগ্রাম থামানোর জন্য।"""


class _Tee(io.TextIOBase):
    def __init__(self):
        self.buf = io.StringIO()

    def write(self, s):
        self.buf.write(s)
        return len(s)

    def getvalue(self):
        return self.buf.getvalue()

    @property
    def encoding(self):
        return "utf-8"


def record(path: str, inputs=None, max_steps: int = MAX_STEPS) -> dict:
    from .errors import error_location, format_error
    from .runtime import setup
    from .translator import compile_source

    setup()
    path = os.path.abspath(path)
    with open(path, encoding="utf-8-sig") as fh:
        source = fh.read()
    pending = list(inputs or [])
    tee = _Tee()
    steps: list = []
    state = {"truncated": False}

    def fake_input(prompt=""):
        tee.write(str(prompt))
        if not pending:
            raise EOFError("EOF when reading a line")
        answer = str(pending.pop(0))
        tee.write(answer + "\n")
        return answer

    def add(frame, event, extra=None):
        if len(steps) >= max_steps:
            state["truncated"] = True
            raise _Stop()
        step = {"line": frame.f_lineno, "file": os.path.abspath(frame.f_code.co_filename), "event": event,
                "frames": frames_of(frame), "out": len(tee.getvalue())}
        if extra:
            step.update(extra)
        steps.append(step)

    def local(frame, event, arg):
        if event == "line":
            add(frame, "line")
        elif event == "return" and frame.f_code.co_name != "<module>":
            add(frame, "return", {"ret": encode(arg)})
        return local

    def global_trace(frame, event, arg):
        if event == "call" and is_user_file(frame.f_code.co_filename):
            return local
        return None

    old = sys.stdout, builtins.input, sys.argv
    namespace = {"__name__": "__main__", "__file__": path, "__builtins__": builtins}
    error = None
    sys.stdout = tee
    builtins.input = fake_input
    sys.argv = [path]
    folder = os.path.dirname(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        code = compile_source(source, path)
        sys.settrace(global_trace)
        try:
            exec(code, namespace)
        finally:
            sys.settrace(None)
    except _Stop:
        pass
    except SystemExit:
        pass
    except BaseException as e:  # noqa: BLE001
        loc = error_location(e, e.__traceback__)
        error = {"text": format_error(e, e.__traceback__), "line": loc["line"] if loc else None,
                 "message": loc["message"] if loc else str(e)}
        tb, last = e.__traceback__, None
        while tb is not None:
            if is_user_file(tb.tb_frame.f_code.co_filename):
                last = tb
            tb = tb.tb_next
        if last is not None:
            steps.append({"line": last.tb_lineno, "file": os.path.abspath(last.tb_frame.f_code.co_filename),
                          "event": "exception", "frames": frames_of(last.tb_frame), "out": len(tee.getvalue()),
                          "error": error["message"]})
    finally:
        sys.stdout, builtins.input, sys.argv = old
    return {"file": path, "source": source, "steps": steps, "output": tee.getvalue(), "error": error,
            "truncated": state["truncated"], "max_steps": max_steps}


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    inputs = []
    for flag in ("--ইনপুট", "--inputs"):
        if flag in args:
            i = args.index(flag)
            inputs = json.loads(args[i + 1])
            del args[i:i + 2]
    if not args:
        sys.stderr.write("ব্যবহার:  python -m josna.tracer ফাইল.jn [--ইনপুট '[\"…\"]']\n")
        return 2
    os.environ.setdefault("JOSNA_NO_BROWSER", "1")
    real = sys.stdout
    result = record(args[0], inputs)
    data = json.dumps(result, ensure_ascii=False)
    try:
        real.buffer.write(data.encode("utf-8"))
        real.flush()
    except AttributeError:
        real.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
