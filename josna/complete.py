"""এডিটরের বুদ্ধিমান সাজেশন (IntelliSense) — জোছনার জন্য।

তিনটি কাজ:
* complete():  টাইপ করার সময় সাজেশনের তালিকা
    - কিওয়ার্ড, বিল্ট-ইন, ফাইলের নিজের চলক/কাজ/শ্রেণী
    - ইংরেজি বা উচ্চারণে লিখলেও (if, jodi) বাংলা কিওয়ার্ড আসে
    - প্রসঙ্গ বুঝে পরের শব্দ: `প্রতিটি ক ` এর পরে `মধ্যে`, `থেকে গণিত ` এর পরে `আমদানি`,
      `যদি` ব্লকের পরে `নাহলে যদি` / `নাহলে` আগে আসে
    - ডট (.) এর পরে: মডিউলের জিনিস (জোছনার .jn মডিউলও), লেখা/তালিকার মেথড
      (বাংলা নামসহ), নিজ.বৈশিষ্ট্য, আর jedi থাকলে numpy সহ যেকোনো পাইথন লাইব্রেরি
* signature(): `(` লিখলে প্যারামিটারের ইঙ্গিত
* hover():     কোনো শব্দের উপর মাউস রাখলে বাংলায় ব্যাখ্যা

কোনো ব্যবহারকারীর কোড এখানে চালানো হয় না: জোছনা ফাইল আর ব্যবহারকারীর নিজের
পাইথন ফাইল শুধু পড়ে (ast দিয়ে) বিশ্লেষণ করা হয়।
"""

from __future__ import annotations

import ast
import contextlib
import importlib
import importlib.util
import inspect
import io
import os
import pkgutil
import re
import sys
import threading
import time
import unicodedata

from .builtins_bn import BN_BUILTINS
from .docs_bn import BUILTIN_DOCS, KEYWORD_DOCS, METHOD_DOCS
from .keywords import ALIASES, KEYWORDS
from .translator import _ZERO_WIDTH, _is_ident_part, translate, translate_with_map

STDLIB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stdlib")

# এডিটরের CompletionItemKind এর নাম
K_KEYWORD, K_FUNCTION, K_CLASS, K_VARIABLE, K_MODULE = "keyword", "function", "class", "variable", "module"
K_METHOD, K_PROPERTY, K_CONSTANT, K_SNIPPET, K_FIELD = "method", "property", "constant", "snippet", "field"

_IDENT = r"[^\W\d][\wঀ-৿‌‍]*"
_DOTTED = rf"{_IDENT}(?:\.{_IDENT})*"
_IMPORT = r"(?:আমদানি|import)"
_FROM = r"(?:থেকে|from)"

_EN_TO_BN: dict = {}
for _bn, _en in ALIASES.items():
    if not _bn.startswith("__") and _bn != "অভিভাবক":
        _EN_TO_BN.setdefault(_en, []).append(_bn)
_PY_TO_BN_KW = {"True": "সত্য", "False": "মিথ্যা", "None": "কিছুনা"}

# লাইনের শুরুতে বসে এমন কিওয়ার্ড, আর বাক্যের মাঝে বসে এমন কিওয়ার্ড
_STATEMENT_KW = {
    "যদি", "যতক্ষণ", "প্রতিটি", "কাজ", "শ্রেণী", "ফেরত", "আমদানি", "থেকে", "চেষ্টা",
    "থামো", "চালিয়েযাও", "পাস", "তোলো", "নিশ্চিত", "সাথে", "মুছো", "বৈশ্বিক",
    "অস্থানীয়", "মিলাও", "ক্ষেত্রে", "ফলন", "অসমলয়",
}
_EXPR_KW = {"এবং", "অথবা", "না", "মধ্যে", "হলো", "সত্য", "মিথ্যা", "কিছুনা", "লাম্বডা", "যদি", "নাহলে", "অপেক্ষা"}
_BLOCK_FOLLOWERS = {
    "if": ["নাহলে যদি", "নাহলে"],
    "elif": ["নাহলে যদি", "নাহলে"],
    "try": ["ধরো", "অবশেষে"],
    "except": ["ধরো", "নাহলে", "অবশেষে"],
    "for": ["নাহলে"],
    "while": ["নাহলে"],
}

_last_items: list = []   # শেষ সাজেশনের বিস্তারিত (resolve এর জন্য)
_last_seq = 0
_module_cache: dict = {}
_all_modules: list | None = None


def _n(s: str) -> str:
    from .keywords import normalize_word
    return normalize_word("".join(c for c in s if c not in _ZERO_WIDTH))


_STATEMENT_KW = {_n(k) for k in _STATEMENT_KW}
_EXPR_KW = {_n(k) for k in _EXPR_KW}
_BLOCK_FOLLOWERS = {k: [_n(w) for w in v] for k, v in _BLOCK_FOLLOWERS.items()}


def _item(label, kind, detail="", doc="", sort="5", insert=None, snippet=False, filter=None,
          call=False, data=None):
    it = {"label": label, "kind": kind, "sort": sort}
    if detail:
        it["detail"] = detail
    if doc:
        it["doc"] = doc
    if insert is not None:
        it["insert"] = insert
    if snippet:
        it["snippet"] = True
    if filter:
        it["filter"] = filter
    if call:
        it["call"] = True  # এক্সটেনশন বসানোর পরে প্যারামিটারের ইঙ্গিত দেখাবে
    if data is not None:
        it["data"] = data
    return it


def _bn_default(text: str) -> str:
    return _PY_TO_BN_KW.get(text, text)


# ─────────────────────────── লেখার বিশ্লেষণ ───────────────────────────

def _lines(source: str):
    return source.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _in_string_or_comment(prefix: str) -> bool:
    quote = None
    i, n = 0, len(prefix)
    while i < n:
        c = prefix[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if prefix.startswith(quote, i):
                i += len(quote)
                quote = None
                continue
        else:
            if c == "#":
                return True
            if c in "'\"":
                quote = c * 3 if prefix.startswith(c * 3, i) else c
                i += len(quote)
                continue
        i += 1
    return quote is not None


def _split_word(prefix: str):
    j = len(prefix)
    while j > 0 and _is_ident_part(prefix[j - 1]):
        j -= 1
    return prefix[:j], prefix[j:]


def _dotted_before(text: str) -> str:
    """text এর শেষে থাকা ডট-যুক্ত নাম (যেমন `np.random`)।"""
    j = len(text)
    while j > 0 and (_is_ident_part(text[j - 1]) or text[j - 1] == "."):
        j -= 1
    return text[j:].strip(".")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _first_word(line: str) -> str:
    stripped = line.strip()
    m = re.match(_IDENT, stripped)
    if not m:
        return ""
    word = _n(m.group(0))
    if word in ("নাহলে", "না"):
        rest = _n(stripped)
        if re.match(r"(নাহলে|না\s+হলে)\s+যদি\b", rest):
            return "elif"
    return KEYWORDS.get(word, word)


# ─────────────────────────── ফাইলের নিজের নামগুলো ───────────────────────────

class _Symbols:
    def __init__(self):
        self.items = {}        # নাম → (kind, detail, doc, params)
        self.imports = {}      # উপনাম → মডিউলের পূর্ণ নাম
        self.classes = {}      # শ্রেণী → {"members": {...}, "line": (শুরু, শেষ)}
        self.functions = {}    # নাম → (params, doc)

    def add(self, name, kind, detail="", doc="", params=None):
        if not name or name in self.items and self.items[name][0] in (K_FUNCTION, K_CLASS):
            return
        self.items[name] = (kind, detail, doc, params)


def _params_of(fn: ast.AST, drop_self=False):
    args = fn.args
    out = []
    positional = list(getattr(args, "posonlyargs", [])) + list(args.args)
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    for a, d in zip(positional, defaults):
        out.append(a.arg if d is None else f"{a.arg}={_bn_default(ast.unparse(d))}")
    if args.vararg:
        out.append("*" + args.vararg.arg)
    for a, d in zip(args.kwonlyargs, args.kw_defaults):
        out.append(a.arg if d is None else f"{a.arg}={_bn_default(ast.unparse(d))}")
    if args.kwarg:
        out.append("**" + args.kwarg.arg)
    if drop_self and out and not out[0].startswith("*"):
        out = out[1:]
    return out


def _parse_python(python: str):
    try:
        return ast.parse(python)
    except SyntaxError:
        return None


def _symbols_from_tree(tree, syms: _Symbols):
    def visit(node, in_class=None):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = _params_of(child, drop_self=in_class is not None)
                doc = ast.get_docstring(child) or ""
                if in_class is not None:
                    in_class["members"][child.name] = (K_METHOD, f"কাজ {child.name}({', '.join(params)})", doc, params)
                else:
                    syms.add(child.name, K_FUNCTION, f"কাজ {child.name}({', '.join(params)})", doc, params)
                    syms.functions[child.name] = (params, doc)
                for a in _params_of(child):
                    name = a.split("=")[0].lstrip("*")
                    syms.add(name, K_VARIABLE, "প্যারামিটার")
                # নিজ.x = ... → শ্রেণীর বৈশিষ্ট্য
                if in_class is not None and child.args.args:
                    me = child.args.args[0].arg
                    for sub in ast.walk(child):
                        if (isinstance(sub, ast.Attribute) and isinstance(sub.ctx, ast.Store)
                                and isinstance(sub.value, ast.Name) and sub.value.id == me):
                            in_class["members"].setdefault(sub.attr, (K_FIELD, "বৈশিষ্ট্য", "", None))
                visit(child, None)
            elif isinstance(child, ast.ClassDef):
                info = {"members": {}, "line": (child.lineno, getattr(child, "end_lineno", child.lineno)),
                        "doc": ast.get_docstring(child) or ""}
                syms.classes[child.name] = info
                visit(child, info)
                init = info["members"].get("__init__")
                params = init[3] if init else []
                syms.add(child.name, K_CLASS, f"শ্রেণী {child.name}({', '.join(params or [])})",
                         info["doc"], params)
                syms.functions.setdefault(child.name, (params or [], info["doc"]))
            else:
                if isinstance(child, (ast.Import, ast.ImportFrom)):
                    for alias in child.names:
                        if alias.name == "*":
                            continue
                        local = alias.asname or alias.name.split(".")[0]
                        if isinstance(child, ast.Import):
                            full = alias.name if alias.asname else alias.name.split(".")[0]
                            syms.imports[local] = full
                            syms.add(local, K_MODULE, f"আমদানি {alias.name}")
                        else:
                            mod = "." * child.level + (child.module or "")
                            syms.imports[local] = f"{mod}.{alias.name}" if mod else alias.name
                            syms.add(local, K_VARIABLE, f"থেকে {mod} আমদানি {alias.name}")
                elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                    syms.add(child.id, K_VARIABLE, "চলক")
                elif isinstance(child, ast.ExceptHandler) and child.name:
                    syms.add(child.name, K_VARIABLE, "ত্রুটি")
                elif isinstance(child, ast.Assign) and in_class is not None:
                    for t in child.targets:
                        if isinstance(t, ast.Name):
                            in_class["members"].setdefault(t.id, (K_FIELD, "শ্রেণীর চলক", "", None))
                visit(child, in_class)

    visit(tree)


def _symbols_by_regex(source: str, syms: _Symbols):
    for line in _lines(source):
        s = _n(line)
        m = re.match(rf"\s*(?:অসমলয়\s+)?(?:কাজ|ফাংশন|def)\s+({_IDENT})\s*\(([^)]*)", s)
        if m:
            params = [p.strip() for p in m.group(2).split(",") if p.strip()]
            syms.add(m.group(1), K_FUNCTION, f"কাজ {m.group(1)}({', '.join(params)})", "", params)
            syms.functions[m.group(1)] = (params, "")
            for p in params:
                syms.add(p.split("=")[0].strip().lstrip("*"), K_VARIABLE, "প্যারামিটার")
            continue
        m = re.match(rf"\s*(?:শ্রেণী|শ্রেণি|class)\s+({_IDENT})", s)
        if m:
            syms.add(m.group(1), K_CLASS, f"শ্রেণী {m.group(1)}")
            continue
        m = re.match(rf"\s*{_IMPORT}\s+({_DOTTED})(?:\s+(?:হিসেবে|as)\s+({_IDENT}))?", s)
        if m:
            local = m.group(2) or m.group(1).split(".")[0]
            syms.imports[local] = m.group(1) if m.group(2) else m.group(1).split(".")[0]
            syms.add(local, K_MODULE, f"আমদানি {m.group(1)}")
            continue
        m = re.match(rf"\s*{_FROM}\s+({_DOTTED})\s+{_IMPORT}\s+(.+)", s)
        if m:
            for part in m.group(2).strip("() ").split(","):
                bits = part.split()
                if bits:
                    local = bits[-1]
                    syms.imports[local] = f"{m.group(1)}.{bits[0]}"
                    syms.add(local, K_VARIABLE, f"থেকে {m.group(1)} আমদানি {bits[0]}")
            continue
        m = re.match(rf"\s*(?:প্রতিটি|for)\s+(.+?)\s+(?:মধ্যে|in)\b", s)
        if m:
            for name in re.findall(_IDENT, m.group(1)):
                syms.add(name, K_VARIABLE, "লুপের চলক")
            continue
        m = re.match(rf"\s*((?:{_IDENT}\s*,\s*)*{_IDENT})\s*(?:\+|-|\*|/)?=(?!=)", s)
        if m:
            for name in re.findall(_IDENT, m.group(1)):
                syms.add(name, K_VARIABLE, "চলক")


def document_symbols(source: str, cursor_line: int | None = None) -> _Symbols:
    syms = _Symbols()
    tree = _parse_python(translate(source))
    if tree is None and cursor_line:
        # কার্সরের লাইনটি সাধারণত অসম্পূর্ণ — সেটা বাদ দিয়ে আবার চেষ্টা
        lines = _lines(source)
        if 0 < cursor_line <= len(lines):
            line = lines[cursor_line - 1]
            lines[cursor_line - 1] = line[:_indent(line)] + "পাস"
            tree = _parse_python(translate("\n".join(lines)))
    if tree is not None:
        _symbols_from_tree(tree, syms)
    else:
        _symbols_by_regex(source, syms)
    return syms


# ─────────────────────────── মডিউলের জিনিসপত্র ───────────────────────────

def _find_jn_module(name: str, doc_path: str | None):
    rel = name.replace(".", os.sep)
    dirs = []
    if doc_path and not doc_path.startswith("<"):
        dirs.append(os.path.dirname(os.path.abspath(doc_path)))
    dirs.append(STDLIB_DIR)
    dirs.extend(p for p in sys.path if p and os.path.isdir(p))
    for d in dirs:
        candidate = os.path.join(d, rel + ".jn")
        if os.path.isfile(candidate):
            return candidate
        folder = os.path.dirname(candidate)
        base = _n(os.path.basename(rel))
        try:
            for entry in os.listdir(folder):
                if entry.endswith(".jn") and _n(entry[:-3]) == base:
                    return os.path.join(folder, entry)
        except OSError:
            pass
    return None


def _static_members(path: str, josna: bool):
    key = (path, os.path.getmtime(path))
    if key in _module_cache:
        return _module_cache[key]
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    tree = _parse_python(translate(text) if josna else text)
    members = {}
    if tree is not None:
        module_doc = ast.get_docstring(tree) or ""
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = _params_of(node)
                members[node.name] = (K_FUNCTION, f"কাজ {node.name}({', '.join(params)})",
                                      ast.get_docstring(node) or "", params)
            elif isinstance(node, ast.ClassDef):
                init = next((n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
                params = _params_of(init, drop_self=True) if init else []
                members[node.name] = (K_CLASS, f"শ্রেণী {node.name}({', '.join(params)})",
                                      ast.get_docstring(node) or "", params)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    if isinstance(t, ast.Name):
                        kind = K_CONSTANT if t.id.isupper() else K_VARIABLE
                        members[t.id] = (kind, "চলক", "", None)
        members["__doc__"] = (K_PROPERTY, "", module_doc, None)
    _module_cache[key] = members
    return members


_trusted = None


def _trusted_dirs() -> tuple:
    """যেসব ফোল্ডারের মডিউল সাজেশনের জন্য আমদানি (মানে চালানো) করা নিরাপদ: পাইথনের নিজের
    লাইব্রেরি, pip দিয়ে বসানো লাইব্রেরি (site-packages) আর জোছনা নিজে।"""
    global _trusted
    if _trusted is None:
        import site
        import sysconfig
        dirs = {os.path.dirname(os.path.abspath(__file__))}
        paths = sysconfig.get_paths()
        dirs.update(paths.get(k) for k in ("stdlib", "platstdlib", "purelib", "platlib"))
        for getter in (site.getsitepackages, lambda: [site.getusersitepackages()]):
            try:
                dirs.update(getter())
            except Exception:  # noqa: BLE001 — কিছু পরিবেশে site এর এই কাজগুলো থাকে না
                pass
        _trusted = tuple(sorted(os.path.normcase(os.path.realpath(d)) + os.sep for d in dirs if d))
    return _trusted


def _spec_trusted(spec) -> bool:
    origin = spec.origin
    if origin in ("built-in", "frozen"):
        return True
    paths = [origin] if origin else list(spec.submodule_search_locations or [])
    if not paths:
        return False
    dirs = _trusted_dirs()
    return all((os.path.normcase(os.path.realpath(p)) + os.sep).startswith(dirs) for p in paths)


def _source_file(spec, name: str):
    """আমদানি না করেই `ক.খ.গ` মডিউলের .py ফাইল খোঁজা (spec হলো প্রথম অংশ `ক` এর)।"""
    parts = name.split(".")[1:]
    if not parts:
        return spec.origin if (spec.origin or "").endswith(".py") else None
    for base in spec.submodule_search_locations or []:
        stem = os.path.join(base, *parts)
        for candidate in (stem + ".py", os.path.join(stem, "__init__.py")):
            if os.path.isfile(candidate):
                return candidate
    return None


def _package_dirs(package: str) -> list:
    """`ক.খ` প্যাকেজের ফোল্ডারগুলো। পুরো নাম দিয়ে find_spec ডাকলে পাইথন `ক` কে আমদানি করে (চালায়);
    ইনস্টল করা লাইব্রেরি না হলে তাই শুধু ফোল্ডার ধরে খোঁজা হয়।"""
    top = importlib.util.find_spec(package.split(".")[0])
    if top is None:
        return []
    if "." not in package:
        return list(top.submodule_search_locations or [])
    if _spec_trusted(top):
        spec = importlib.util.find_spec(package)
        return list(spec.submodule_search_locations or []) if spec else []
    parts = package.split(".")[1:]
    return [folder for folder in (os.path.join(base, *parts) for base in top.submodule_search_locations or [])
            if os.path.isdir(folder)]


def _imported_members(name: str):
    """ইনস্টল করা পাইথন লাইব্রেরির জিনিস (আমদানি করে দেখা)।"""
    if name in _module_cache:
        return _module_cache[name]
    with contextlib.redirect_stdout(io.StringIO()):
        module = importlib.import_module(name)
    members = {}
    for attr in dir(module):
        if attr.startswith("_"):
            continue
        try:
            obj = getattr(module, attr)
        except Exception:  # noqa: BLE001
            continue
        if inspect.ismodule(obj):
            members[attr] = (K_MODULE, "মডিউল", "", None)
            continue
        params = None
        if callable(obj):
            try:
                params = [str(p) for p in inspect.signature(obj).parameters.values()]
            except (TypeError, ValueError):
                params = None
        if inspect.isclass(obj):
            kind = K_CLASS
        elif callable(obj):
            kind = K_FUNCTION
        else:
            kind = K_CONSTANT if attr.isupper() else K_VARIABLE
        detail = f"{attr}({', '.join(params)})" if params is not None else type(obj).__name__
        doc = (inspect.getdoc(obj) or "")[:1500] if callable(obj) else ""
        members[attr] = (kind, detail, doc, params)
    _module_cache[name] = members
    return members


def module_members(name: str, doc_path: str | None):
    """মডিউলের জিনিসের তালিকা: {নাম: (kind, detail, doc, params)}। না পেলে None।"""
    if not name or name.startswith("."):
        return None
    jn = _find_jn_module(name, doc_path)
    if jn:
        members = _static_members(jn, josna=True)
        if os.path.normcase(os.path.dirname(os.path.abspath(jn))) != os.path.normcase(STDLIB_DIR):
            return members  # ব্যবহারকারীর নিজের .jn: শুধু পড়া, চালানো নয়
        # জোছনার নিজের লাইব্রেরি নিরাপদে আমদানি করা যায়: `ফ্যাক্টরিয়াল = math.factorial`
        # এর মতো নামগুলো আসলে কাজ কিনা, আর তার প্যারামিটার কী, তা জানা যায়
        try:
            runtime = _imported_members(name)
        except BaseException:  # noqa: BLE001
            return members
        merged = dict(members)
        for key, (kind, detail, doc, params) in members.items():
            if kind in (K_VARIABLE, K_CONSTANT) and key in runtime and runtime[key][0] in (K_FUNCTION, K_CLASS):
                rkind, rdetail, rdoc, rparams = runtime[key]
                detail = f"{key}({', '.join(rparams)})" if rparams is not None else rdetail
                merged[key] = (rkind, detail, doc or rdoc, rparams)
        return merged
    # আগে শুধু প্রথম অংশটা (`ক.খ` এর `ক`) খোঁজা: পুরো নাম দিয়ে find_spec ডাকলে পাইথন `ক` কে
    # আমদানি করে ফেলে — মানে তার কোড চলে যায়, সেটা কার লেখা তা যাচাইয়ের আগেই।
    try:
        spec = importlib.util.find_spec(name.split(".")[0])
    except (ImportError, ValueError, AttributeError):
        spec = None
    if spec is None:
        return None
    origin = spec.origin or ""
    user_dir = os.path.dirname(os.path.abspath(doc_path)) if doc_path and not doc_path.startswith("<") else None
    in_user_dir = (origin.endswith(".py") and user_dir
                   and os.path.abspath(origin).startswith(user_dir + os.sep))
    if in_user_dir or not _spec_trusted(spec):
        # ব্যবহারকারীর নিজের ফাইল, বা ইনস্টল করা লাইব্রেরি নয় এমন যেকোনো .py (খোলা ফোল্ডারে,
        # PYTHONPATH এ …): চালানো নয়, শুধু পড়া। নইলে কারও পাঠানো ফোল্ডার খুলে `আমদানি x`
        # টাইপ করলেই সেই ফোল্ডারের x.py এডিটরের ভিতরে চলে যেত।
        source = _source_file(spec, name)
        return _static_members(source, josna=False) if source else None
    try:
        return _imported_members(name)
    except BaseException:  # noqa: BLE001
        return None


def _all_module_names(doc_path):
    global _all_modules
    if _all_modules is None:
        names = set(sys.builtin_module_names)
        try:
            names.update(m.name for m in pkgutil.iter_modules())
        except Exception:  # noqa: BLE001
            pass
        names.update(os.path.splitext(f)[0] for f in os.listdir(STDLIB_DIR) if f.endswith(".jn"))
        _all_modules = sorted(n for n in names if not n.startswith("_"))
    names = list(_all_modules)
    if doc_path and not doc_path.startswith("<"):
        try:
            folder = os.path.dirname(os.path.abspath(doc_path))
            names += [os.path.splitext(f)[0] for f in os.listdir(folder)
                      if f.endswith((".jn", ".py")) and not f.startswith("_")]
        except OSError:
            pass
    return names


# ─────────────────────────── সাজেশন ───────────────────────────

def _keyword_item(bn: str, sort="3", insert=None):
    en, words, desc, example = KEYWORD_DOCS.get(bn, ("", "", "", ""))
    doc = f"{desc}\n\n```josna\n{example}\n```" if desc else ""
    return _item(bn, K_KEYWORD, f"{en} — কিওয়ার্ড" if en else "কিওয়ার্ড", doc, sort,
                 insert=insert, filter=f"{bn} {words}".strip())


def _builtin_item(name: str, sort="4"):
    obj = BN_BUILTINS.get(name)
    params, desc, example = BUILTIN_DOCS.get(name, ([], "", ""))
    en = getattr(obj, "__name__", "")
    if name == "দেখাও":
        en = "print"
    elif name == "ইনপুট":
        en = "input"
    is_class = inspect.isclass(obj)
    kind = K_CLASS if is_class else K_FUNCTION
    sig = f"{name}({', '.join(params)})"
    doc = f"```josna\n{sig}\n```\n{desc}" + (f"\n\n**উদাহরণ:**\n```josna\n{example}\n```" if example else "")
    call = not is_class
    return _item(name, kind, f"{en} — {desc[:40]}" if en else desc[:50], doc, sort,
                 insert=f"{name}($0)" if call else None, snippet=call, call=call,
                 filter=f"{name} {en}".strip())


def _symbol_items(syms: _Symbols, exclude: str, sort="2"):
    out = []
    for name, (kind, detail, doc, params) in syms.items.items():
        if name == exclude or name.startswith("__"):
            continue
        call = kind in (K_FUNCTION,)
        out.append(_item(name, kind, detail, doc, sort, insert=f"{name}($0)" if call else None,
                         snippet=call, call=call))
    return out


def _member_items(members: dict, word: str, sort="2"):
    out = []
    for name, (kind, detail, doc, params) in members.items():
        if name.startswith("_") and not word.startswith("_"):
            continue
        call = kind in (K_FUNCTION, K_METHOD)
        out.append(_item(name, kind, detail, doc, sort, insert=f"{name}($0)" if call else None,
                         snippet=call, call=call))
    return out


def _bangla_method_items(english_names, sort="1"):
    out = []
    for en in english_names:
        for bn in _EN_TO_BN.get(en, []):
            out.append(_item(bn, K_METHOD, f"{en} — {METHOD_DOCS.get(bn, '')}", METHOD_DOCS.get(bn, ""),
                             sort, insert=f"{bn}($0)", snippet=True, call=True, filter=f"{bn} {en}"))
    return out


def _jedi_script(source: str, path: str | None):
    try:
        import jedi
    except ImportError:
        return None, None
    python, smap = translate_with_map(source)
    fake = None
    if path and not path.startswith("<"):
        fake = os.path.join(os.path.dirname(os.path.abspath(path)), "__josna_editor__.py")
    try:
        return jedi.Script(python, path=fake), smap
    except Exception:  # noqa: BLE001
        return None, None


_jedi_lock = threading.Lock()


def warm_up():
    """jedi প্রথমবার পাইথনের বিল্ট-ইন তথ্য পড়তে কয়েক সেকেন্ড নেয়; পটভূমিতে আগেই সেরে রাখি।"""
    def run():
        with _jedi_lock:
            try:
                import jedi
                jedi.Script("''.\n[].\n").complete(1, 3)
                jedi.Script("[].\n").complete(1, 3)
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=run, daemon=True).start()


_JEDI_KIND = {"function": K_FUNCTION, "class": K_CLASS, "module": K_MODULE, "instance": K_VARIABLE,
              "statement": K_VARIABLE, "param": K_VARIABLE, "property": K_PROPERTY, "keyword": K_KEYWORD,
              "path": K_MODULE}


def _jedi_members(source, line, col, path, word, on_module=False):
    global _last_seq
    with _jedi_lock:
        script, smap = _jedi_script(source, path)
        if script is None:
            return []
        # ইংরেজি অংশ লেখা থাকলে jedi নিজেই ছাঁকুক (দ্রুত)। বাংলা হলে ডটের ঠিক পরের
        # অবস্থানে জিজ্ঞেস করি, যাতে `ফল.যো` তে `যোগকরো` (append) পাওয়া যায়
        at = col if word and word.isascii() else col - len(word)
        pyline, pycol = smap.to_python(line, at)
        try:
            completions = script.complete(pyline, pycol)
        except Exception:  # noqa: BLE001
            return []
        _last_seq += 1
        _last_items.clear()
        out, names = [], []
        started = time.perf_counter()
        for c in completions[:600]:
            name = c.name
            if name.startswith("_") and not word.startswith("_"):
                continue
            # ধরন বের করা প্রথমবার ধীর (numpy তে কয়েক সেকেন্ড) — সময়সীমা পেরোলে বাদ
            kind_name = c.type if time.perf_counter() - started < 0.5 else ""
            kind = _JEDI_KIND.get(kind_name, K_VARIABLE)
            names.append(name)
            _last_items.append(c)
            call = kind_name == "function"
            out.append(_item(name, kind, _JEDI_DETAIL.get(kind_name, ""), "", "3",
                             insert=f"{name}($0)" if call else None, snippet=call, call=call,
                             data=[_last_seq, len(_last_items) - 1]))
    if on_module:
        return out  # মডিউলের কাজের (যেমন np.append) বাংলা মেথড-নাম দেখানো বিভ্রান্তিকর
    return _bangla_method_items(names) + out


_JEDI_DETAIL = {"function": "কাজ (মেথড)", "class": "শ্রেণী", "module": "মডিউল", "instance": "মান",
                "statement": "মান", "property": "বৈশিষ্ট্য", "param": "প্যারামিটার"}


def resolve(data) -> str:
    """একটি সাজেশনের পূর্ণ ব্যাখ্যা (পরে চাইলে আনা হয়, কারণ সবগুলোর আগেই আনা ধীর)।"""
    try:
        seq, idx = data
        if seq != _last_seq or not (0 <= idx < len(_last_items)):
            return ""
        with _jedi_lock:
            text = _last_items[idx].docstring()
        return f"```\n{text[:3000]}\n```" if text else ""
    except Exception:  # noqa: BLE001
        return ""


def _enclosing(lines, line_no: int, indent: int):
    """কার্সরের লাইনের উপরে একই স্তরের আগের ব্লক আর বাইরের ব্লকের প্রথম শব্দ।"""
    previous = enclosing = None
    for i in range(line_no - 2, -1, -1):
        text = lines[i]
        if not text.strip() or text.strip().startswith("#"):
            continue
        ind = _indent(text)
        if ind == indent and previous is None and enclosing is None:
            previous = _first_word(text)
        elif ind < indent:
            enclosing = _first_word(text)
            break
        elif ind == indent and previous is not None:
            continue
    return previous, enclosing


def _class_at(syms: _Symbols, line: int):
    best = None
    for name, info in syms.classes.items():
        start, end = info["line"]
        if start <= line <= end and (best is None or start > syms.classes[best]["line"][0]):
            best = name
    return best


def complete(source: str, line: int, col: int, path: str | None = None, trigger: str = "") -> dict:
    """সাজেশনের তালিকা। line ১ থেকে, col ০ থেকে।

    ফেরত: {"items": [...], "incomplete": bool}
    """
    lines = _lines(source)
    if not (0 < line <= len(lines)):
        return {"items": []}
    text = lines[line - 1]
    prefix = text[:col]
    if _in_string_or_comment(prefix):
        return {"items": []}
    before, word = _split_word(prefix)
    b = _n(before)
    items = []

    # ১. ডটের পরে: বৈশিষ্ট্য ও মেথড
    if before.endswith("."):
        expr = _dotted_before(before[:-1])
        root = expr.split(".")[0] if expr else ""
        syms = document_symbols(source, line)
        if root in ("নিজ", "self") and _class_at(syms, line):
            cls = syms.classes[_class_at(syms, line)]
            items = _member_items(cls["members"], word, sort="1")
            return {"items": items}
        module = None
        if expr and root in syms.imports:
            module = syms.imports[root] + expr[len(root):]
        if module:
            members = module_members(module, path)
            if members and _find_jn_module(module, path):
                return {"items": _member_items(members, word)}
        items = _jedi_members(source, line, col, path, word, on_module=bool(module))
        if not items and module:
            members = module_members(module, path)
            if members:
                items = _member_items(members, word)
        if not items:
            items = _bangla_method_items(sorted(_EN_TO_BN), sort="4")
        # ইংরেজি অংশ দিয়ে jedi ছেঁকেছে, তাই অক্ষর মুছলে এডিটর যেন আবার জিজ্ঞেস করে
        return {"items": items, "incomplete": bool(word and word.isascii())}

    # ২. আমদানি
    m = re.fullmatch(rf"\s*{_FROM}\s+({_DOTTED})\s+{_IMPORT}\s+\(?\s*(?:{_IDENT}\s*,\s*)*", b)
    if m:
        members = module_members(m.group(1), path) or {}
        return {"items": _member_items(members, word)}
    m = re.fullmatch(rf"\s*(?:{_IMPORT}|{_FROM})\s+(?:{_DOTTED}\s*,\s*)*(?:({_DOTTED})\.)?", b)
    if m:
        package = m.group(1)
        if package:
            members = module_members(package, path) or {}
            names = [k for k, v in members.items() if v[0] == K_MODULE]
            try:
                names += [x.name for x in pkgutil.iter_modules(_package_dirs(package))]
            except Exception:  # noqa: BLE001
                pass
        else:
            names = _all_module_names(path)
        stdlib = {os.path.splitext(f)[0] for f in os.listdir(STDLIB_DIR) if f.endswith(".jn")}
        items = [_item(n, K_MODULE, "জোছনার লাইব্রেরি" if n in stdlib else "মডিউল", "",
                       "1" if n in stdlib else "5") for n in sorted(set(names))]
        return {"items": items, "incomplete": True}

    # ৩. প্রসঙ্গ বুঝে পরের শব্দ
    strong = []
    if re.fullmatch(rf"\s*{_FROM}\s+{_DOTTED}\s+", b):
        strong.append(_keyword_item("আমদানি", sort="0", insert="আমদানি "))
    elif re.fullmatch(rf"\s*{_IMPORT}\s+{_DOTTED}\s+", b):
        strong.append(_keyword_item("হিসেবে", sort="0", insert="হিসেবে "))
    elif re.fullmatch(rf"\s*(?:অসমলয়\s+)?(?:প্রতিটি|for)\s+{_IDENT}(?:\s*,\s*{_IDENT})*\s+", b):
        strong.append(_keyword_item("মধ্যে", sort="0", insert="মধ্যে "))
    elif re.fullmatch(rf"\s*(?:ধরো|except)\s+{_DOTTED}\s+", b):
        strong.append(_keyword_item("হিসেবে", sort="0", insert="হিসেবে "))
    elif re.fullmatch(r"\s*(?:সাথে|with)\s+.+\)\s+", b):
        strong.append(_keyword_item("হিসেবে", sort="0", insert="হিসেবে "))
    elif re.fullmatch(r"\s*(?:নাহলে|না\s+হলে)\s+", b):
        strong.append(_keyword_item("যদি", sort="0", insert="যদি "))
    if trigger == " ":
        # স্পেস চাপার পরে শুধু নিশ্চিত পরের শব্দটি দেখাও, নইলে প্রতিটি স্পেসে তালিকা ভেসে উঠবে
        return {"items": strong}
    items.extend(strong)

    # ৪. সাধারণ সাজেশন
    at_start = before.strip() == ""
    syms = document_symbols(source, line)
    if at_start:
        previous, enclosing = _enclosing(lines, line, _indent(text))
        for follower in _BLOCK_FOLLOWERS.get(previous, []):
            items.append(_keyword_item(follower, sort="1"))
        if enclosing in ("def",):
            items.append(_keyword_item("ফেরত", sort="1"))
        if enclosing == "class":
            items.append(_item("__শুরু__", K_SNIPPET, "নতুন বস্তু তৈরির কাজ (__init__)",
                               "বস্তু তৈরির সময় যে কাজটি নিজে থেকে চলে।", "1",
                               insert="কাজ __শুরু__(নিজ, ${1:নাম}):\n\tনিজ.${1:নাম} = ${1:নাম}",
                               snippet=True, filter="__শুরু__ init kaj"))
        keywords = [k for k in KEYWORD_DOCS if k in _STATEMENT_KW or k in _EXPR_KW]
    else:
        keywords = [k for k in KEYWORD_DOCS if k in _EXPR_KW]
    seen = {it["label"] for it in items}
    items.extend(_keyword_item(k) for k in keywords if k not in seen)
    items.extend(_symbol_items(syms, exclude=_n(word)))
    items.extend(_builtin_item(name) for name in BN_BUILTINS)
    return {"items": items}


# ─────────────────────────── প্যারামিটারের ইঙ্গিত ───────────────────────────

def _open_call(text: str):
    """text এর শেষে খোলা থাকা সবচেয়ে ভিতরের `(`: (অবস্থান, কমার সংখ্যা)।"""
    stack = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            j = text.find("\n", i)
            i = n if j == -1 else j
            continue
        if c in "'\"":
            q = c * 3 if text.startswith(c * 3, i) else c
            j = i + len(q)
            while j < n and not text.startswith(q, j):
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and len(q) == 1:
                    break
                j += 1
            i = j + len(q)
            continue
        if c in "([{":
            stack.append([c, i, 0])
        elif c in ")]}":
            if stack:
                stack.pop()
        elif c == "," and stack:
            stack[-1][2] += 1
        i += 1
    for kind, pos, commas in reversed(stack):
        if kind == "(":
            return pos, commas
    return None


_current_arg = ""


def _sig(label_name, params, doc, active):
    params = list(params)
    # `নাম=` লেখা থাকলে সেই নামের প্যারামিটার; নইলে *মানগুলো বাকি সব অবস্থানগত মান নেয়
    m = re.match(rf"\s*({_IDENT})\s*=(?!=)", _current_arg)
    names = [p.split("=")[0].strip().lstrip("*") for p in params]
    if m and _n(m.group(1)) in names:
        active = names.index(_n(m.group(1)))
    else:
        star = next((i for i, p in enumerate(params) if p.startswith("*") and not p.startswith("**")), None)
        if star is not None and active > star:
            active = star
    return {"label": f"{label_name}({', '.join(params)})", "params": params,
            "doc": doc, "active": active}


def signature(source: str, line: int, col: int, path: str | None = None):
    lines = _lines(source)
    if not (0 < line <= len(lines)):
        return None
    start = max(0, line - 30)
    text = "\n".join(lines[start:line - 1] + [lines[line - 1][:col]])
    found = _open_call(text)
    if not found:
        return None
    global _current_arg
    pos, active = found
    inside = text[pos + 1:]
    _current_arg = inside[inside.rfind(",") + 1:] if active else inside
    callee = _dotted_before(text[:pos].rstrip())
    if not callee:
        return None
    name = _n(callee)
    if name in KEYWORDS:
        return None
    root = name.split(".")[0]
    if name in BUILTIN_DOCS and "." not in name:
        params, desc, example = BUILTIN_DOCS[name]
        return _sig(name, params, desc, active)
    syms = document_symbols(source, line)
    if name in syms.functions:
        params, doc = syms.functions[name]
        return _sig(name, params, doc, active)
    if "." in name:
        cls = _class_at(syms, line)
        attr = name.split(".")[-1]
        if root in ("নিজ", "self") and cls:
            member = syms.classes[cls]["members"].get(attr)
            if member and member[3] is not None:
                return _sig(attr, member[3], member[2], active)
        if root in syms.imports:
            module = syms.imports[root] + name[len(root):name.rfind(".")]
            members = module_members(module, path) or {}
            member = members.get(attr)
            if member and member[3] is not None:
                return _sig(attr, member[3], member[2], active)
    with _jedi_lock:
        script, smap = _jedi_script(source, path)
        if script is not None:
            try:
                pyline, pycol = smap.to_python(line, col)
                sigs = script.get_signatures(pyline, pycol)
                if sigs:
                    s = sigs[0]
                    params = [p.description.replace("param ", "") for p in s.params]
                    idx = s.index if s.index is not None else active
                    return _sig(s.name, params, (s.docstring(raw=True) or "")[:1500], idx)
            except Exception:  # noqa: BLE001
                pass
    return None


# ─────────────────────────── মাউস রাখলে ব্যাখ্যা ───────────────────────────

def _word_at(text: str, col: int):
    i = j = min(col, len(text))
    while i > 0 and _is_ident_part(text[i - 1]):
        i -= 1
    while j < len(text) and _is_ident_part(text[j]):
        j += 1
    return i, j


def hover(source: str, line: int, col: int, path: str | None = None):
    lines = _lines(source)
    if not (0 < line <= len(lines)):
        return None
    text = lines[line - 1]
    i, j = _word_at(text, col)
    if i == j:
        return None
    raw = text[i:j]
    word = _n(raw)
    after_dot = i > 0 and text[i - 1] == "."
    rng = {"col": i, "end_col": j}

    if not after_dot:
        # "নাহলে যদি" দুই শব্দের কিওয়ার্ড
        if word in ("নাহলে", "যদি") and re.search(r"নাহলে\s+যদি", _n(text)):
            m = re.search(r"নাহলে\s+যদি", _n(text))
            if m and m.start() <= i <= m.end():
                word = "নাহলে যদি"
        if word in KEYWORD_DOCS:
            en, _, desc, example = KEYWORD_DOCS[word]
            return dict(rng, md=f"**{word}** — কিওয়ার্ড (পাইথনে `{en}`)\n\n{desc}\n\n**উদাহরণ:**\n```josna\n{example}\n```")
        if word in BUILTIN_DOCS:
            params, desc, example = BUILTIN_DOCS[word]
            return dict(rng, md=f"```josna\n{word}({', '.join(params)})\n```\n{desc}\n\n**উদাহরণ:**\n```josna\n{example}\n```")
    if after_dot and word in METHOD_DOCS:
        en = ALIASES.get(word, "")
        return dict(rng, md=f"**.{word}()** — মেথড (পাইথনে `.{en}()`)\n\n{METHOD_DOCS[word]}")

    syms = document_symbols(source, line)
    if not after_dot and word in syms.items:
        kind, detail, doc, params = syms.items[word]
        md = f"```josna\n{detail or word}\n```"
        if word in syms.imports:
            members = module_members(syms.imports[word], path)
            doc = doc or (members or {}).get("__doc__", ("", "", "", None))[2]
        if doc:
            md += f"\n{doc}"
        return dict(rng, md=md)
    if after_dot:
        expr = _dotted_before(text[:i - 1])
        root = expr.split(".")[0] if expr else ""
        if root in syms.imports:
            members = module_members(syms.imports[root] + expr[len(root):], path) or {}
            if word in members:
                kind, detail, doc, params = members[word]
                md = f"```josna\n{detail or word}\n```" + (f"\n{doc}" if doc else "")
                return dict(rng, md=md)
    with _jedi_lock:
        script, smap = _jedi_script(source, path)
        if script is not None:
            try:
                pyline, pycol = smap.to_python(line, col)
                for nm in script.help(pyline, pycol):
                    doc = nm.docstring()
                    if doc:
                        return dict(rng, md=f"```\n{doc[:2000]}\n```")
            except Exception:  # noqa: BLE001
                pass
    return None
