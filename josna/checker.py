"""`josna check`: কোড না চালিয়েই ভুল খোঁজা।

দুই ধরনের সমস্যা খোঁজা হয়:
* ভুল (error): বাক্যগঠনের ভুল, যেটা থাকলে প্রোগ্রাম চলবেই না।
* সতর্কতা (warning): এমন নাম যা ফাইলের কোথাও সংজ্ঞায়িত হয়নি, বিল্ট-ইনও নয়
  (সম্ভবত বানান ভুল)। এটা রক্ষণশীল পরীক্ষা: সন্দেহ থাকলে কিছু বলে না।
* সতর্কতা: মেথডের বাংলা নাম (যেমন `অবস্থান` = `index`) আর তার ইংরেজি নাম একই ফাইলে আলাদা
  চলক হিসেবে ব্যবহার — জোছনায় দুটো একই নাম, তাই একটির মান অন্যটিকে বদলে দেয়।
"""

from __future__ import annotations

import ast
import builtins
import difflib
import io
import json
import os
import re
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
    "__josna_parallel__", "__josna_pipe__",
    "__name__", "__class__", "__file__", "__doc__", "__builtins__", "__spec__", "__loader__",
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
    code: str = ""  # "syntax", "undefined-name", "type" বা "alias-clash"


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
    message = syntax_message(e)
    from .errors import keyword_name_hint
    hint = keyword_name_hint(smap.source_line(sline))
    if hint:
        message += " — " + hint
    return Problem(path, sline, "error", message, scol, sline, ecol, "syntax")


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
        elif type(node).__name__ in ("TypeVar", "ParamSpec", "TypeVarTuple"):  # কাজ প্রথম[T](…)
            names.add(node.name)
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


# ─────────── ধরনের ইঙ্গিত (type hints) পরীক্ষা ───────────
# `কাজ যোগ(ক: পূর্ণসংখ্যা, খ: পূর্ণসংখ্যা) -> পূর্ণসংখ্যা:` লিখলে, ভুল ধরনের মান দেওয়া হলে সতর্ক করা।
# রক্ষণশীল: শুধু সরাসরি লেখা মান (৫, "আম", [১, ২] …) দেখা হয়, সন্দেহ থাকলে কিছু বলে না।
_TYPE_ALIASES = {
    "int": "int", "পূর্ণসংখ্যা": "int", "float": "float", "দশমিক": "float",
    "str": "str", "লেখা": "str", "bool": "bool", "বুলিয়ান": "bool",
    "list": "list", "তালিকা": "list", "dict": "dict", "অভিধান": "dict",
    "set": "set", "সেট": "set", "tuple": "tuple", "টাপল": "tuple",
}
_TYPE_BN = {"int": "পূর্ণসংখ্যা", "float": "দশমিক", "str": "লেখা", "bool": "বুলিয়ান",
            "list": "তালিকা", "dict": "অভিধান", "set": "সেট", "tuple": "টাপল", "None": "কিছুনা"}


def _ann_type(node):
    """টীকা (annotation) থেকে ধরনের নাম, অথবা None (না বুঝলে)।"""
    if isinstance(node, ast.Name):
        return _TYPE_ALIASES.get(node.id)
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        return _TYPE_ALIASES.get(node.value.id)  # তালিকা[পূর্ণসংখ্যা] → তালিকা
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return _TYPE_ALIASES.get(node.value)
    return None


def _literal_type(node):
    if isinstance(node, ast.Constant):
        v = node.value
        if v is None:
            return "None"
        return {bool: "bool", int: "int", float: "float", str: "str"}.get(type(v))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        t = _literal_type(node.operand)
        return t if t in ("int", "float") else None
    if isinstance(node, ast.JoinedStr):
        return "str"
    return {ast.List: "list", ast.ListComp: "list", ast.Dict: "dict", ast.DictComp: "dict",
            ast.Set: "set", ast.SetComp: "set", ast.Tuple: "tuple"}.get(type(node))


def _fits(want: str, got: str) -> bool:
    if want == got:
        return True
    if want == "float" and got in ("int", "bool"):
        return True
    return want == "int" and got == "bool"


def _type_problems(tree, smap, path) -> list:
    problems = []

    def add(node, msg):
        col = smap.byte_col_to_char(node.lineno, node.col_offset)
        line, scol = smap.to_source(node.lineno, col)
        end = getattr(node, "end_col_offset", None)
        if end is not None and getattr(node, "end_lineno", node.lineno) == node.lineno:
            _, ecol = smap.to_source(node.lineno, smap.byte_col_to_char(node.lineno, end) - 1)
            ecol += 1
        else:
            ecol = _word_end(smap.source_line(line), scol)
        problems.append(Problem(path, line, "warning", msg, scol, line, max(ecol, scol + 1), "type"))

    def mismatch(want, value, what, node=None):
        got = _literal_type(value)
        if want and got and not _fits(want, got):
            add(node or value, f"{what} {_TYPE_BN[want]} হওয়ার কথা, কিন্তু এখানে {_TYPE_BN[got]} দেওয়া হয়েছে")

    # কোনো কাজের ভিতরে একই নামে নিজস্ব চলক বা কাজ থাকলে সেটা প্রধান অংশেরটা নয়, তাই মেলানো হয় না
    local = set()
    for scope in ast.walk(tree):
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            inner = scope.body if isinstance(scope.body, list) else [scope.body]
            a = scope.args
            local.update(x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [v for v in (a.vararg, a.kwarg) if v])
            local.update(n for stmt in inner for n in _bound_names(stmt))
    for scope in ast.walk(tree):
        if isinstance(scope, ast.Global):
            local.difference_update(scope.names)

    funcs, var_types = {}, {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs[node.name] = node
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            t = _ann_type(node.annotation)
            if t:
                var_types[node.target.id] = t

    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
            mismatch(_ann_type(node.annotation), node.value, f"'{node.target.id}' এর মান")
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in var_types and name not in local:
                mismatch(var_types[name], node.value, f"'{name}' এর মান")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            want = _ann_type(node.returns)
            if want:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Return) and sub.value is not None and \
                            _innermost_func(node, sub) is node:
                        mismatch(want, sub.value, f"'{node.name}' কাজের ফেরত মান")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in funcs \
                and node.func.id not in local:
            fn = funcs[node.func.id]
            params = fn.args.posonlyargs + fn.args.args
            if params and params[0].arg in ("নিজ", "self"):
                continue
            for arg, value in zip(params, node.args):
                if isinstance(value, ast.Starred):
                    break
                if arg.annotation is not None:
                    mismatch(_ann_type(arg.annotation), value, f"'{fn.name}' কাজের '{arg.arg}'")
            by_name = {a.arg: a for a in params + fn.args.kwonlyargs}
            for kw in node.keywords:
                a = by_name.get(kw.arg)
                if a is not None and a.annotation is not None:
                    mismatch(_ann_type(a.annotation), kw.value, f"'{fn.name}' কাজের '{a.arg}'")
    return problems


_DEF_HEAD = re.compile(r"(?:async\s+)?(?:def|class)\s+")
_AS = re.compile(r"\s+as\s+")
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _scope_bindings(scope, smap):
    """এই পরিসরে (ফাইল, কাজ বা শ্রেণী) সরাসরি বাঁধা নাম: (নাম, পাইথন লাইন, নামটার অক্ষর-কলাম)।"""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        if isinstance(node, _SCOPES):
            col = smap.byte_col_to_char(node.lineno, node.col_offset)
            head = _DEF_HEAD.match(smap.python_line(node.lineno), col)
            yield node.name, node.lineno, head.end() if head else col
            continue  # ভিতরটা আলাদা পরিসর
        if isinstance(node, ast.Lambda):
            continue
        if isinstance(node, ast.arg):
            yield node.arg, node.lineno, smap.byte_col_to_char(node.lineno, node.col_offset)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            yield node.id, node.lineno, smap.byte_col_to_char(node.lineno, node.col_offset)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:  # আমদানি copy / আমদানি x হিসেবে copy
                if alias.name == "*":
                    continue
                # পুরনো পাইথনে alias এর অবস্থান নেই: তখন লাইনের `import` শব্দটাই ধরা হয় (উপনাম নয়)
                lineno = getattr(alias, "lineno", node.lineno)
                col = smap.byte_col_to_char(lineno, getattr(alias, "col_offset", node.col_offset))
                if alias.asname and hasattr(alias, "col_offset"):
                    gap = _AS.match(smap.python_line(lineno), col + len(alias.name))
                    col = gap.end() if gap else col
                yield (alias.asname or alias.name).split(".")[0], lineno, col
            continue
        stack.extend(ast.iter_child_nodes(node))


def _shadowed_modules(tree, smap, path) -> list:
    """পাশের `queue.jn` আমদানি করতে গিয়ে পাইথনের নিজের queue চলে আসে (.py আগে খোঁজা হয়) — আগেই বলে দেওয়া।"""
    standard = getattr(sys, "stdlib_module_names", ())
    folder = os.path.dirname(os.path.abspath(path))
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names = [node.module]
        else:
            continue
        for name in names:
            top = name.split(".")[0]
            if top in standard and os.path.isfile(os.path.join(folder, top + ".jn")):
                line, col = smap.to_source(node.lineno, smap.byte_col_to_char(node.lineno, node.col_offset))
                msg = (f"'{top}' পাইথনের নিজের একটি লাইব্রেরিরও নাম, তাই এখানে আপনার {top}.jn নয়, সেটাই আমদানি হবে। "
                       f"আপনার ফাইলের নাম বদলান।")
                problems.append(Problem(path, line, "warning", msg, col, line, _word_end(smap.source_line(line), col),
                                        "shadowed-module"))
    return problems


def _alias_clashes(smap, tree, path) -> list:
    """`অবস্থান = ৫` আর `index = ১০` একই জায়গায়: জোছনায় `অবস্থান` মানেই `index`, তাই দুটো একই চলক।

    শুধু তখনই ধরা হয়, যখন একই পরিসরে (একই ফাইল-স্তর, একই কাজ বা একই শ্রেণী) নামটা দুভাবেই *বাঁধা* হয়
    — চলক, প্যারামিটার, কাজ বা শ্রেণীর নাম হিসেবে। ডটের পরের ব্যবহার (`তালিকা.অবস্থান(x)`), নামযুক্ত
    আর্গুমেন্ট (`index=…`), আলাদা কাজের ভিতরের চলক — এগুলো সংঘর্ষ নয়। বিশেষ নাম (`__শুরু__`) আর
    `অভিভাবক` (super) দুই ভাষাতেই একই জিনিস, তাই সেগুলোও না।
    """
    alias_at = {}  # (পাইথন লাইন, কলাম) → বাংলা শব্দ
    for word, py, start, after_dot in getattr(smap, "alias_uses", ()):
        if not (after_dot or py.startswith("__") or py == "super"):
            alias_at[smap.to_python(*smap.source_pos(start))] = word
    if not alias_at:
        return []
    targets = set(ALIASES.values())
    problems = []
    for scope in [tree] + [n for n in ast.walk(tree) if isinstance(n, _SCOPES)]:
        found = {}  # পাইথন নাম → {"alias": (শব্দ, লাইন, কলাম), "plain": (None, লাইন, কলাম)}
        for name, lineno, col in _scope_bindings(scope, smap):
            if name not in targets:
                continue
            word = alias_at.get((lineno, col))
            slot = found.setdefault(name, {})
            kind = "alias" if word else "plain"
            if kind not in slot or (lineno, col) < slot[kind][1:]:
                slot[kind] = (word, lineno, col)
        for py, slot in found.items():
            if len(slot) < 2:
                continue
            word, pline, pcol = slot["alias"]
            line, col = smap.to_source(pline, pcol)
            other, _ = smap.to_source(*slot["plain"][1:])
            msg = (f"'{word}' হলো '{py}' এর বাংলা নাম, তাই জোছনায় দুটো একই নাম। এখানে '{py}' ও আছে "
                   f"(লাইন {bn_num(other)}) — একটির মান অন্যটিকে বদলে দেবে। যেকোনো একটির নাম বদলান।")
            ecol = _word_end(smap.source_line(line), col)
            problems.append(Problem(path, line, "warning", msg, col, line, ecol, "alias-clash"))
    return problems


def _innermost_func(outer, target):
    """target (ফেরত) কোন কাজের ভিতরে — ভিতরের কাজের ফেরত বাইরের কাজের নয়।"""
    best = outer
    for node in ast.walk(outer):
        if node is not outer and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            if any(sub is target for sub in ast.walk(node)):
                best = node
    return best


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

    try:
        typed = _type_problems(tree, smap, path)
    except Exception:  # noqa: BLE001 — ধরনের পরীক্ষা না পারলেও বাকি পরীক্ষা চলবে
        typed = []
    try:
        typed += _alias_clashes(smap, tree, path) + _shadowed_modules(tree, smap, path)
    except Exception:  # noqa: BLE001 — এই সতর্কতা না পারলেও বাকি পরীক্ষা চলবে
        pass
    if _has_star_import(tree):
        typed.sort(key=lambda p: (p.line, p.col))
        return typed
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
    problems += typed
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
    if op == "paste":
        from .convert import convert_pasted
        is_python, text = convert_pasted(source, bool(req.get("bangla_digits", True)))
        return {"python": is_python, "text": text}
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
