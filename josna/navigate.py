"""এডিটরের চলাফেরা: সংজ্ঞায় যাও (F12), সব ব্যবহার খোঁজো, নাম বদলাও (F2), ফাইলের রূপরেখা।

সব কলাম ০ থেকে, লাইন ১ থেকে, মূল জোছনা কোডের অক্ষর হিসেবে।
"""

from __future__ import annotations

import ast
import keyword
import os
import unicodedata

from .complete import _class_at, _find_jn_module, document_symbols, _jedi_script, _jedi_lock
from .keywords import ALIASES, KEYWORDS
from .translator import _ZERO_WIDTH, _is_ident_part, _is_ident_start, _string_end, translate


def _n(word: str) -> str:
    from .keywords import normalize_word
    return normalize_word("".join(c for c in word if c not in _ZERO_WIDTH))


def identifiers(source: str):
    """কোডের সব নাম (লেখা আর মন্তব্য বাদে): [(লাইন, কলাম, শেষ_কলাম, নাম, ডটের_পরে)]"""
    out = []
    i, n = 0, len(source)
    line, line_start = 1, 0
    while i < n:
        c = source[i]
        if c == "\n":
            line += 1
            line_start = i + 1
            i += 1
        elif c == "#":
            j = source.find("\n", i)
            i = n if j == -1 else j
        elif c in "'\"":
            end = _string_end(source, i)
            line += source.count("\n", i, end)
            last_nl = source.rfind("\n", i, end)
            if last_nl != -1:
                line_start = last_nl + 1
            i = end
        elif _is_ident_start(c):
            j = i
            while j < n and _is_ident_part(source[j]):
                j += 1
            if j < n and source[j] in "'\"" and source[i:j].lower() in ("r", "u", "b", "f", "br", "rb", "fr", "rf"):
                i = j
                continue
            k = i - 1
            while k >= line_start and source[k] in " \t":
                k -= 1
            after_dot = k >= 0 and source[k] == "."
            out.append((line, i - line_start, j - line_start, _n(source[i:j]), after_dot))
            i = j
        elif c.isdigit():
            j = i
            while j < n and (_is_ident_part(source[j]) or source[j] == "."):
                j += 1
            i = j
        else:
            i += 1
    return out


def _word_at(source: str, line: int, col: int):
    for tok in identifiers(source):
        if tok[0] == line and tok[1] <= col <= tok[2]:
            return tok
    return None


def _token_on_line(tokens, line: int, name: str, after_def=False):
    for tok in tokens:
        if tok[0] == line and tok[3] == name and not tok[4]:
            return tok
    return None


def _definitions(source: str):
    """ফাইলে কোন নাম কোথায় সংজ্ঞায়িত: {নাম: [লাইন, ...]} (কাজ, শ্রেণী, চলক, আমদানি)"""
    try:
        tree = ast.parse(translate(source))
    except SyntaxError:
        return {}
    found = {}

    def add(name, line):
        found.setdefault(name, [])
        if line not in found[name]:
            found[name].append(line)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            add(node.name, node.lineno)
            for a in getattr(node, "args", None) and (node.args.posonlyargs + node.args.args + node.args.kwonlyargs) or []:
                add(a.arg, a.lineno)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            add(node.id, node.lineno)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                add(alias.asname or alias.name.split(".")[0], node.lineno)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            add(node.name, node.lineno)
    for v in found.values():
        v.sort()
    return found


def _module_file_definition(module_path: str, name: str):
    with open(module_path, encoding="utf-8-sig") as fh:
        text = fh.read()
    lines = _definitions(text).get(name)
    if not lines:
        return None
    tok = _token_on_line(identifiers(text), lines[0], name)
    return {"path": module_path, "line": lines[0], "col": tok[1] if tok else 0,
            "end_col": tok[2] if tok else 0}


def definition(source: str, line: int, col: int, path: str | None = None):
    """কার্সরের নামটি কোথায় সংজ্ঞায়িত: [{"path", "line", "col", "end_col"}]"""
    tok = _word_at(source, line, col)
    if tok is None:
        return []
    _, start, end, name, after_dot = tok
    if name in KEYWORDS or name in ALIASES:
        return []
    tokens = identifiers(source)
    here = path or "<জোছনা>"
    if after_dot:
        text_line = source.split("\n")[line - 1]
        dot = text_line.rfind(".", 0, start)
        j = dot
        while j > 0 and (_is_ident_part(text_line[j - 1]) or text_line[j - 1] == "."):
            j -= 1
        expr = _n(text_line[j:dot])
        root = expr.split(".")[0]
        syms = document_symbols(source, line)
        if root in ("নিজ", "self"):
            cls = _class_at(syms, line)
            if cls:
                first, last = syms.classes[cls]["line"]
                all_lines = source.split("\n")
                for t in tokens:
                    if not (first <= t[0] <= last and t[3] == name):
                        continue
                    line_text = all_lines[t[0] - 1]
                    before_tok = _n(line_text[:t[1]].strip())
                    rest = line_text[t[2]:].lstrip()
                    is_method = not t[4] and before_tok in ("কাজ", "ফাংশন", "def", "অসমলয় কাজ", "async def")
                    is_attr = t[4] and rest.startswith("=") and not rest.startswith("==")
                    if is_method or is_attr:
                        return [{"path": here, "line": t[0], "col": t[1], "end_col": t[2]}]
        module = syms.imports.get(root)
        if module:
            full = module + expr[len(root):]
            jn = _find_jn_module(full, path)
            if jn:
                found = _module_file_definition(jn, name)
                return [found] if found else [{"path": jn, "line": 1, "col": 0, "end_col": 0}]
    else:
        defs = _definitions(source).get(name)
        if defs:
            # একই লাইনে "মোট = যোগ(মোট, ১)" হলে ডানের মোট আগের সংজ্ঞাকে বোঝায়
            before = [d for d in defs if d < line] or [d for d in defs if d == line]
            target = before[-1] if before else defs[0]
            t = _token_on_line(tokens, target, name)
            return [{"path": here, "line": target, "col": t[1] if t else 0, "end_col": t[2] if t else 0}]
        syms = document_symbols(source, line)
        if name in syms.imports:
            jn = _find_jn_module(syms.imports[name], path)
            if jn:
                return [{"path": jn, "line": 1, "col": 0, "end_col": 0}]
    # বাকি সব (পাইথন লাইব্রেরি) jedi দিয়ে
    with _jedi_lock:
        script, smap = _jedi_script(source, path)
        if script is None:
            return []
        try:
            pyline, pycol = smap.to_python(line, start)
            names = script.goto(pyline, pycol, follow_imports=True)
        except Exception:  # noqa: BLE001
            return []
        out = []
        for d in names:
            if d.module_path and d.line:
                p = str(d.module_path)
                if p.endswith("__josna_editor__.py"):
                    p = here
                out.append({"path": p, "line": d.line, "col": d.column or 0,
                            "end_col": (d.column or 0) + len(d.name)})
        return out


def references(source: str, line: int, col: int):
    """এই ফাইলে নামটির সব ব্যবহার।"""
    tok = _word_at(source, line, col)
    if tok is None or tok[3] in KEYWORDS:
        return []
    name, after_dot = tok[3], tok[4]
    return [{"line": t[0], "col": t[1], "end_col": t[2]}
            for t in identifiers(source) if t[3] == name and t[4] == after_dot]


def rename(source: str, line: int, col: int, new_name: str):
    """নাম বদলানোর জায়গাগুলো, অথবা {"error": কারণ}।"""
    tok = _word_at(source, line, col)
    if tok is None:
        return {"error_bn": "এখানে কোনো নাম নেই"}
    new = _n(new_name.strip())
    if not new or not new.isidentifier():
        return {"error_bn": f"'{new_name}' বৈধ নাম নয় (অক্ষর, অঙ্ক আর _ দিয়ে হয়, অঙ্ক দিয়ে শুরু নয়)"}
    if new in KEYWORDS or keyword.iskeyword(new) or new in ALIASES:
        return {"error_bn": f"'{new}' একটি কিওয়ার্ড বা সংরক্ষিত নাম, অন্য নাম দিন"}
    if tok[3] in KEYWORDS or tok[3] in ALIASES:
        return {"error_bn": "কিওয়ার্ড বা বিশেষ নাম বদলানো যায় না"}
    return {"edits": references(source, line, col), "text": new}


def symbols(source: str):
    """ফাইলের রূপরেখা (Outline): কাজ, শ্রেণী আর তাদের মেথড, প্রধান চলক।"""
    try:
        tree = ast.parse(translate(source))
    except SyntaxError:
        return []
    tokens = identifiers(source)

    from .convert import DUNDER_TO_BN

    def entry(node, kind, children=()):
        shown = DUNDER_TO_BN.get(node.name, node.name)  # __init__ → __শুরু__
        t = _token_on_line(tokens, node.lineno, shown)
        end = getattr(node, "end_lineno", node.lineno)
        return {"name": shown, "kind": kind, "line": node.lineno, "end_line": end,
                "col": t[1] if t else 0, "end_col": t[2] if t else 0, "children": list(children)}

    out = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [entry(m, "method") for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            out.append(entry(node, "class", methods))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(entry(node, "function"))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not any(s["name"] == target.id for s in out):
                    t = _token_on_line(tokens, node.lineno, target.id)
                    out.append({"name": target.id, "kind": "constant" if target.id.isupper() else "variable",
                                "line": node.lineno, "end_line": node.lineno, "col": t[1] if t else 0,
                                "end_col": t[2] if t else 0, "children": []})
    return out


def handle(op, source, line, col, path, req):
    if op == "definition":
        return {"locations": definition(source, line, col, path)}
    if op == "references":
        return {"locations": references(source, line, col)}
    if op == "symbols":
        return {"symbols": symbols(source)}
    if op == "rename":
        return rename(source, line, col, req.get("new_name", ""))
    raise ValueError(op)
