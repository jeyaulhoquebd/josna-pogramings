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
import io
import json
import sys
from dataclasses import asdict, dataclass

from . import colors
from .builtins_bn import BN_BUILTINS
from .errors import bn_num, syntax_message
from .files import display_path, iter_jn_files, read_source
from .keywords import ALIASES, KEYWORDS
from .runtime import setup
from .translator import _is_ident_part, translate_with_map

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
    # কলাম ০ থেকে গোনা, মূল জোছনা কোডের অক্ষর হিসেবে (এডিটরে লাল দাগের জন্য)
    col: int = 0
    end_line: int = 0
    end_col: int = 0
    code: str = ""  # "syntax" বা "undefined-name"


def _word_end(text: str, col: int) -> int:
    """col থেকে শুরু হওয়া শব্দ বা চিহ্নের শেষ।"""
    n = len(text)
    if col >= n:
        return n
    j = col
    if _is_ident_part(text[j]):
        while j < n and _is_ident_part(text[j]):
            j += 1
    else:
        while j < n and not text[j].isspace() and not _is_ident_part(text[j]):
            j += 1
    return max(j, col + 1)


def _syntax_problem(e: SyntaxError, path: str, smap) -> Problem:
    line = e.lineno or 1
    total = max(1, len(smap.source.splitlines()))
    if line > total:  # ফাইলের শেষে বন্ধ না করা বন্ধনী ইত্যাদি
        line = total
    if e.offset and e.lineno and e.lineno <= len(smap.python.splitlines()):
        sline, scol = smap.to_source(e.lineno, e.offset - 1)
        end_off = getattr(e, "end_offset", None)
        end_lineno = getattr(e, "end_lineno", None) or e.lineno
        if end_off and end_off > e.offset and end_lineno == e.lineno:
            _, ecol = smap.to_source(e.lineno, end_off - 1)
        else:
            ecol = _word_end(smap.source_line(sline), scol)
    else:
        sline = line
        text = smap.source_line(sline)
        scol = len(text) - len(text.lstrip())
        ecol = len(text.rstrip())
    text = smap.source_line(sline)
    if ecol <= scol:
        if scol >= len(text) and text.strip():  # লাইনের শেষে — শেষ অক্ষরটি দাগাও
            scol = len(text.rstrip()) - 1
        ecol = scol + 1
    return Problem(path, sline, "error", syntax_message(e), scol, sline, ecol, "syntax")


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
    python, smap = translate_with_map(source)
    try:
        tree = ast.parse(python, path)
    except SyntaxError as e:  # পার্সারের কলাম অক্ষর হিসেবে
        return [_syntax_problem(e, path, smap)]
    try:
        # পার্সার যা ধরে না, যেমন কাজের বাইরে ফেরত বা লুপের বাইরে থামো
        compile(tree, path, "exec", dont_inherit=True)
    except SyntaxError as e:  # কম্পাইলারের কলাম UTF-8 বাইট হিসেবে
        if e.offset and e.lineno:
            e.offset = smap.byte_col_to_char(e.lineno, e.offset - 1) + 1
            end = getattr(e, "end_offset", None)
            if end and (getattr(e, "end_lineno", None) or e.lineno) == e.lineno:
                e.end_offset = smap.byte_col_to_char(e.lineno, end - 1) + 1
        return [_syntax_problem(e, path, smap)]

    if _has_star_import(tree):
        return []
    own = _bound_names(tree)
    known = own | set(dir(builtins)) | set(BN_BUILTINS) | _MODULE_NAMES
    own_candidates = sorted(own)
    candidates = sorted(known | set(KEYWORDS) | set(ALIASES))
    problems, reported = [], set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in known or node.id in reported:
                continue
            reported.add(node.id)
            msg = f"'{node.id}' নামে কিছু সংজ্ঞায়িত করা হয়নি"
            # আগে এই ফাইলেরই নামগুলোতে খোঁজো (বানান ভুল সাধারণত নিজের চলকেই হয়)
            close = (difflib.get_close_matches(node.id, own_candidates, n=1, cutoff=0.6)
                     or difflib.get_close_matches(node.id, candidates, n=1, cutoff=0.6))
            if close:
                msg += f" — আপনি কি '{close[0]}' লিখতে চেয়েছেন?"
            col = smap.byte_col_to_char(node.lineno, node.col_offset)
            line, scol = smap.to_source(node.lineno, col)
            ecol = _word_end(smap.source_line(line), scol)
            problems.append(Problem(path, line, "warning", msg, scol, line, ecol, "undefined-name"))
    problems.sort(key=lambda p: (p.line, p.col))
    return problems


def _check_path(path: str) -> list:
    try:
        return check_source(read_source(path), path)
    except (OSError, UnicodeDecodeError) as e:
        return [Problem(path, 1, "error", f"ফাইল পড়া যায়নি: {e}", 0, 1, 1, "read")]


def serve(stdin=None, stdout=None) -> int:
    """এডিটরের জন্য চলতে থাকা পরীক্ষক।

    প্রতি লাইনে একটি JSON অনুরোধ: {"id": .., "op": .., "path": .., "source": .., "line": .., "col": ..}
    প্রতি লাইনে একটি JSON উত্তর:  {"id": .., ...}

    op: "check" (ভুল খোঁজা, ডিফল্ট), "complete" (সাজেশন), "resolve" (সাজেশনের ব্যাখ্যা),
        "signature" (প্যারামিটারের ইঙ্গিত), "hover" (মাউস রাখলে ব্যাখ্যা)।
    একবার চালু হলে প্রতিবার পাইথন চালু করার সময় বাঁচে, তাই টাইপ করার সাথে সাথে ফল আসে।
    """
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    # আমদানি করা লাইব্রেরি কিছু ছাপলে বা ইনপুট চাইলে যেন উত্তরের ধারা নষ্ট না হয়
    saved = sys.stdout, sys.stdin
    sys.stdout, sys.stdin = sys.stderr, io.StringIO()
    if stdin is saved[1]:  # সত্যিকারের এডিটর-সার্ভার: jedi আগেই গরম করে রাখো
        from .complete import warm_up
        warm_up()
    try:
        _serve_loop(stdin, stdout)
    finally:
        sys.stdout, sys.stdin = saved
    return 0


def _handle(req: dict) -> dict:
    from . import complete as comp
    op = req.get("op", "check")
    path = req.get("path") or "<জোছনা>"
    source = req["source"] if "source" in req else read_source(path)
    line, col = int(req.get("line", 1)), int(req.get("col", 0))
    if op == "check":
        return {"problems": [asdict(p) for p in check_source(source, path)]}
    if op == "complete":
        return comp.complete(source, line, col, path, req.get("trigger") or "")
    if op == "resolve":
        return {"doc": comp.resolve(req.get("data"))}
    if op == "signature":
        return {"signature": comp.signature(source, line, col, path)}
    if op == "hover":
        return {"hover": comp.hover(source, line, col, path)}
    if op == "format":
        from .formatter import format_source
        return {"text": format_source(source)}
    if op == "convert":
        from .convert import ConvertError, python_to_josna
        try:
            return {"text": python_to_josna(source, bangla_digits=bool(req.get("bangla_digits")))}
        except ConvertError as e:
            return {"error_bn": str(e)}
    if op in ("definition", "references", "symbols", "rename"):
        from . import navigate
        return navigate.handle(op, source, line, col, path, req)
    raise ValueError(f"অজানা কাজ: {op}")


def _serve_loop(stdin, stdout):
    for raw in stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
            reply = _handle(req)
            reply["id"] = req.get("id")
        except Exception as e:  # noqa: BLE001 — পরীক্ষক কখনও বন্ধ হবে না
            reply = {"id": None, "error": f"{type(e).__name__}: {e}"}
            try:
                reply["id"] = json.loads(raw).get("id")
            except Exception:  # noqa: BLE001
                pass
        stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
        stdout.flush()
    return 0


def run_check(paths, machine: bool = False, strict: bool = False, as_json: bool = False) -> int:
    setup()  # বাংলা বিল্ট-ইন নামগুলো চেনার জন্য
    files = iter_jn_files(paths or ["."])
    if as_json:
        found = [asdict(p) for path in files for p in _check_path(path)]
        print(json.dumps(found, ensure_ascii=False, indent=2))
        has_error = any(p["severity"] == "error" for p in found)
        return 1 if has_error or (strict and found) else 0
    if not files:
        print("কোনো .jn ফাইল পাওয়া যায়নি।")
        return 0
    errors = warnings = 0
    for path in files:
        for p in _check_path(path):
            if p.severity == "error":
                errors += 1
            else:
                warnings += 1
            if machine:
                # VS Code এর Problems প্যানেলের জন্য: path:line:col: severity: message
                print(f"{p.path}:{p.line}:{p.col + 1}: {p.severity}: {p.message}")
            else:
                if p.severity == "error":
                    label = colors.paint("ভুল", "error", sys.stdout)
                else:
                    label = colors.paint("সতর্কতা", "warning", sys.stdout)
                where = colors.paint(f"{display_path(p.path)}, লাইন {bn_num(p.line)}", "path", sys.stdout)
                print(f"{label}: {where}: {p.message}")

    if not machine:
        summary = f"{bn_num(len(files))}টি ফাইল দেখা হলো: "
        if errors or warnings:
            summary += f"{bn_num(errors)}টি ভুল, {bn_num(warnings)}টি সতর্কতা।"
            style = "error" if errors else "warning"
        else:
            summary += "কোনো সমস্যা পাওয়া যায়নি।"
            style = "ok"
        stream = sys.stderr if errors else sys.stdout
        print(colors.paint(summary, style, stream), file=stream)
    return 1 if errors or (strict and warnings) else 0
