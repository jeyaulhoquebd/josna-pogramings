"""জোছনার নিজস্ব লেখার নিয়ম, যা পাইথনে নেই — পাইথনের গাছে (AST) বদলে দেওয়া হয়।

১. পাইপলাইন `|>`:  `ডেটা |> পরিষ্কার |> গড়`  →  `গড়(পরিষ্কার(ডেটা))`
                     `ক |> চ(খ)`               →  `চ(ক, খ)`   (বাম দিকের মান প্রথম আর্গুমেন্ট)
২. সমান্তরাল লুপ:  `প্রতিটি ছবি মধ্যে ছবিগুলো সমান্তরালে:` — প্রতিটি ধাপ একসাথে চলে।
৩. কঠোর ধরন:      ফাইলের শুরুতে `# জোছনা: কঠোর_ধরন` (বা `josna --কঠোর`) দিলে
                     কাজের প্যারামিটার, ফেরত মান আর `চ: পূর্ণসংখ্যা = …` চলার সময় যাচাই হয়।

অনুবাদক (translator.py) `|>` কে `|` আর `সমান্তরালে` কে `@ __josna_parallel__` বানায়, যাতে
পাইথন পড়তে পারে; তারপর এখানে সেগুলো আসল অর্থে বদলায়। লাইন নম্বর ঠিক থাকে।
"""

from __future__ import annotations

import ast
import os

PARALLEL_MARK = "__josna_parallel__"
PIPE_MARK = "__josna_pipe__"  # translator.PIPE_MARK এর সাথে একই
STRICT_PRAGMAS = ("কঠোর_ধরন", "strict_types")


class JosnaSyntaxError(SyntaxError):
    pass


def wants_strict(source: str) -> bool:
    if os.environ.get("JOSNA_STRICT_TYPES"):
        return True
    def pragma(line):
        s = line.strip().lstrip("\ufeff")
        return s.startswith("#") and any(p in s for p in STRICT_PRAGMAS)
    lines = source.splitlines()
    if any(pragma(line) for line in lines[:5]):
        return True
    # প্রথম কোডের আগে যত নিচেই থাকুক: josna fmt ফাঁকা লাইন বাড়ালে-কমালে যেন অর্থ না বদলায়
    for line in lines[5:] if all(not ln.strip() or ln.lstrip().startswith("#") for ln in lines[:5]) else ():
        if pragma(line):
            return True
        if line.strip() and not line.lstrip().startswith("#"):
            break
    return False


def needs_transform(source: str, pipes) -> bool:
    return bool(pipes) or "সমান্তরালে" in source or wants_strict(source)


# ───────────── অবস্থান: অনুবাদের অক্ষর-অবস্থান → (লাইন, UTF-8 বাইট কলাম) ─────────────
def _pipe_positions(python: str, offsets) -> set:
    found = set()
    if not offsets:
        return found
    line_starts = [0]
    for i, ch in enumerate(python):
        if ch == "\n":
            line_starts.append(i + 1)
    import bisect
    for off in offsets:
        ln = bisect.bisect_right(line_starts, off) - 1
        col = len(python[line_starts[ln]:off].encode("utf-8"))
        found.add((ln + 1, col))
    return found


class _Josna(ast.NodeTransformer):
    def __init__(self, pipes: set, strict: bool, filename: str, source: str | None = None):
        self.lines = source.split("\n") if source is not None else None
        self.pipes = pipes
        self.strict = strict
        self.filename = filename
        self.counter = 0
        self.func_stack: list = []

    # ── ১. পাইপলাইন ──
    def visit_BinOp(self, node):
        self.generic_visit(node)
        if not isinstance(node.op, ast.BitOr):
            return node
        if _is_pipe_mark(node.right):
            return node  # `ক |চিহ্ন` — অর্ধেক; বাইরের `… | চ` এ গিয়ে পুরো হয়
        left = node.left
        if isinstance(left, ast.BinOp) and isinstance(left.op, ast.BitOr) and _is_pipe_mark(left.right):
            return self._pipe_call(node, left.left, node.right, left.right)  # ক |চিহ্ন| চ
        if self._is_pipe(node):
            return self._pipe_call(node, node.left, node.right, node.left)
        return node

    def _bare(self, before, right) -> bool:
        """ডান পাশটা বন্ধনী ছাড়া লেখা কিনা। `ক |> চ + ১` প্রায় নিশ্চিত ভুল (মানে দাঁড়ায় ক |> (চ + ১)),
        কিন্তু `ক |> (চ >> ছ)` ইচ্ছা করে লেখা — নিজের অপারেটর দিয়ে জোড়া লাগানো কাজ। নিশ্চিত না হলে মিথ্যা।
        before: পাইপ-চিহ্নের ঠিক আগের নোড; তার শেষ থেকে ডান পাশের শুরু পর্যন্ত লেখাটা দেখা হয়।"""
        if self.lines is None:
            return False
        try:
            if before.end_lineno == right.lineno:
                gap = self.lines[right.lineno - 1].encode("utf-8")[before.end_col_offset:right.col_offset]
            else:
                gap = (self.lines[before.end_lineno - 1].encode("utf-8")[before.end_col_offset:] + b"\n"
                       + self.lines[right.lineno - 1].encode("utf-8")[:right.col_offset])
        except (AttributeError, IndexError, TypeError):
            return False
        # শেষ `|` এর পরে ফাঁকা ছাড়া কিছু নেই → ডান পাশ বন্ধনী ছাড়াই শুরু
        return b"|" in gap and not gap.rsplit(b"|", 1)[1].strip()

    def _pipe_call(self, node, left, right, before):
        if isinstance(right, _NOT_CALLABLE) or (
                isinstance(right, _OPERATORS) and self._bare(before, right)):
            self._err(right, "|> এর ডান পাশে একটা কাজ থাকতে হবে, যেমন  ক |> দ্বিগুণ  বা  ক |> যোগ(৫)। "
                             "ফল নিয়ে আরও হিসাব করতে বন্ধনী দিন:  (ক |> দ্বিগুণ) + ১")
        if isinstance(right, ast.Call):
            call = ast.Call(func=right.func, args=[left] + right.args, keywords=right.keywords)
        else:
            call = ast.Call(func=right, args=[left], keywords=[])
        return ast.copy_location(call, node)

    def _is_pipe(self, node) -> bool:
        start = (node.left.end_lineno, node.left.end_col_offset)
        end = (node.right.lineno, node.right.col_offset)
        return any(start <= p < end for p in self.pipes)

    # ── ২. সমান্তরাল লুপ ──
    def visit_For(self, node):
        it = node.iter
        if isinstance(it, ast.BinOp) and isinstance(it.op, ast.MatMult) and \
                isinstance(it.right, ast.Name) and it.right.id == PARALLEL_MARK:
            return self._parallel_for(node)
        self.generic_visit(node)
        return node

    def _err(self, node, msg):
        e = JosnaSyntaxError(msg)
        e.filename, e.lineno, e.offset = self.filename, node.lineno, node.col_offset + 1
        e.msg = msg
        raise e

    def _parallel_for(self, node):
        if node.orelse:
            self._err(node, "সমান্তরাল লুপে 'নাহলে' ব্লক দেওয়া যায় না")
        for stmt in node.body:
            for sub in _walk_same_scope(stmt):
                if isinstance(sub, (ast.Break, ast.Continue)):
                    self._err(sub, "সমান্তরাল লুপে থামো/চালিয়েযাও চলে না — সব ধাপ একসাথে চলে")
                if isinstance(sub, ast.Return):
                    self._err(sub, "সমান্তরাল লুপের ভিতর থেকে ফেরত দেওয়া যায় না")
                if isinstance(sub, (ast.Yield, ast.YieldFrom, ast.Await)):
                    self._err(sub, "সমান্তরাল লুপে ফলন/অপেক্ষা চলে না")
        self._check_parallel_names(node)
        self.counter += 1
        node.iter = node.iter.left
        self.generic_visit(node)
        item = f"__josna_item_{self.counter}"
        fname = f"__josna_parallel_body_{self.counter}"
        body = [ast.Assign(targets=[node.target], value=ast.Name(item, ast.Load()))] + node.body
        args = ast.arguments(posonlyargs=[], args=[ast.arg(arg=item)], vararg=None, kwonlyargs=[],
                             kw_defaults=[], kwarg=None, defaults=[])
        extra = {"type_params": []} if "type_params" in ast.FunctionDef._fields else {}
        func = ast.FunctionDef(name=fname, args=args, body=body, decorator_list=[], returns=None, **extra)
        run = ast.Expr(ast.Call(func=ast.Name("__josna_run_parallel__", ast.Load()),
                                args=[ast.Name(fname, ast.Load()), node.iter], keywords=[]))
        for n in (func, run):
            ast.copy_location(n, node)
        return [func, run]

    def _check_parallel_names(self, node):
        """লুপের ভিতরে মান রাখা প্রতিটি নাম সেই ধাপের নিজস্ব চলক (লুপের ভিতরটা একটা আলাদা কাজ হয়ে চলে)।
        তাই বাইরের চলকে জমানো (মোট += ক, মোট = মোট + ক) কাজ করে না — চলার সময়ের দুর্বোধ্য
        UnboundLocalError এর বদলে এখানেই পরিষ্কার বার্তা। ভিতরেই শুরু করা চলক (মোট = ০ … মোট += ক) ঠিক আছে।"""
        first = {}      # নাম → (প্রথম ব্যবহারের ধরন, নোড, সবসময় চলে না এমন জায়গায় কিনা)
        stored = set()
        shared = set()  # বৈশ্বিক/অস্থানীয় বলে দেওয়া নাম: সত্যিই বাইরের চলক
        augmented = {}  # নাম → প্রথম `+=` জাতীয় লাইন
        for stmt in node.body:
            for sub, maybe in _ordered(stmt):
                bound = None  # Name ছাড়া অন্যভাবে বাঁধা নাম: আমদানি, `ধরো … হিসেবে e`, মিলাও এর ধরা নাম
                if isinstance(sub, (ast.Global, ast.Nonlocal)):
                    shared.update(sub.names)
                elif isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name):
                    augmented.setdefault(sub.target.id, sub)
                    first.setdefault(sub.target.id, ("aug", sub, maybe))
                elif isinstance(sub, ast.Name):
                    kind = "store" if isinstance(sub.ctx, ast.Store) else "load" if isinstance(sub.ctx, ast.Load) else "del"
                    first.setdefault(sub.id, (kind, sub, maybe))
                    if kind == "store":
                        stored.add(sub.id)
                elif isinstance(sub, ast.alias):
                    bound = (sub.asname or sub.name).split(".")[0]
                elif isinstance(sub, ast.ExceptHandler) or type(sub).__name__ in ("MatchAs", "MatchStar"):
                    bound = sub.name
                elif type(sub).__name__ == "MatchMapping":
                    bound = sub.rest
                if bound and bound != "*":
                    first.setdefault(bound, ("store", sub, maybe))
                    stored.add(bound)
        loop_vars = {n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)}
        race = ("সমান্তরাল লুপে '{}' এ এভাবে জমানো যায় না (সব ধাপ একসাথে চলে, "
                "তাই হিসাব গুলিয়ে যায়)। ফল রাখতে তালিকা.যোগকরো() ব্যবহার করুন, তারপর যোগফল()।")
        for name in shared & set(augmented):
            self._err(augmented[name], race.format(name))  # বাইরের চলকে একসাথে অনেক সুতো থেকে +=
        for name, (kind, sub, maybe) in first.items():
            if name in shared or name in loop_vars:
                continue
            if kind == "aug":
                self._err(sub, race.format(name))
            # শর্তের ভিতরে (সবসময় চলে না) হলে ধরা হয় না: সেই পথে না গেলে প্রোগ্রামটা ঠিকই চলে
            if kind == "load" and name in stored and not maybe:
                self._err(sub, f"সমান্তরাল লুপের ভিতরে '{name}' এ নতুন মান রাখা হচ্ছে, তাই প্রতিটি ধাপে এটা আলাদা, "
                               f"নিজস্ব চলক: বাইরের '{name}' এর মান ভিতরে পাওয়া যায় না, ভিতরের বদলও বাইরে যায় না। "
                               f"ফল রাখতে তালিকা.যোগকরো() ব্যবহার করুন।")

    # ── ৩. কঠোর ধরন ──
    def visit_FunctionDef(self, node):
        self.func_stack.append(node)
        self.generic_visit(node)
        self.func_stack.pop()
        if not self.strict:
            return node
        checks = []
        positional = node.args.posonlyargs + node.args.args
        defaults = dict(zip([a.arg for a in reversed(positional)], reversed(node.args.defaults)))
        defaults.update((a.arg, d) for a, d in zip(node.args.kwonlyargs, node.args.kw_defaults) if d is not None)
        for a in positional + node.args.kwonlyargs:
            if a.annotation is not None and _type_name(a.annotation):
                check = ast.Expr(_check_call("__josna_check_arg__", node.name, a.arg, ast.Name(a.arg, ast.Load()),
                                             a.annotation))
                default = defaults.get(a.arg)
                if isinstance(default, ast.Constant) and default.value is None:
                    # `ক: পূর্ণসংখ্যা = কিছুনা` মানে "না দিলেও চলে": তখন কিছুনা ঠিক আছে
                    check = ast.If(ast.Compare(ast.Name(a.arg, ast.Load()), [ast.IsNot()], [ast.Constant(None)]),
                                   [check], [])
                checks.append(check)
        if checks:
            pos = 1 if node.body and isinstance(node.body[0], ast.Expr) and \
                isinstance(getattr(node.body[0], "value", None), ast.Constant) and \
                isinstance(node.body[0].value.value, str) else 0
            stmts = [ast.copy_location(c, node) for c in checks]
            node.body[pos:pos] = stmts
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Return(self, node):
        self.generic_visit(node)
        if self.strict and node.value is not None and self.func_stack:
            fn = self.func_stack[-1]
            if fn.returns is not None and _type_name(fn.returns):
                node.value = ast.copy_location(
                    _check_call("__josna_check_return__", fn.name, "", node.value, fn.returns), node.value)
        return node

    def visit_AnnAssign(self, node):
        self.generic_visit(node)
        if self.strict and node.value is not None and isinstance(node.target, ast.Name) and _type_name(node.annotation):
            node.value = ast.copy_location(
                _check_call("__josna_check_var__", "", node.target.id, node.value, node.annotation), node.value)
        return node


# |> এর ডান পাশে এগুলো থাকলে তা কাজ হতে পারে না (৫, "লেখা", [১, ২] …)
_NOT_CALLABLE = (ast.Constant, ast.JoinedStr, ast.List, ast.Tuple, ast.Set, ast.Dict, ast.ListComp,
                 ast.SetComp, ast.DictComp, ast.GeneratorExp)
# এগুলো বন্ধনী ছাড়া থাকলে ভুল ধরা হয় (ক |> চ + ১); বন্ধনীর ভিতরে থাকলে নয় (ক |> (চ >> ছ))
_OPERATORS = (ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare)
_OWN_SCOPE = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp,
              ast.DictComp, ast.GeneratorExp)


def _is_pipe_mark(node) -> bool:
    return isinstance(node, ast.Name) and node.id == PIPE_MARK


def _ordered(node, maybe=False):
    """(নোড, সবসময়-চলে-না কিনা) — চলার ক্রমে: আগে মান, তারপর যেখানে সেটা রাখা হয়।
    "সবসময় চলে না": শর্ত, লুপ, চেষ্টা/ধরো বা মিলাও এর ভিতরের অংশ (একবারও না চলতে পারে, বা বারবার চলে)।
    ভিতরের কাজ/শ্রেণী/কম্প্রিহেনশন বাদ (ওদের নামগুলো ওদের নিজস্ব)।"""
    if isinstance(node, _OWN_SCOPE):
        return
    yield node, maybe
    kind = type(node).__name__
    if isinstance(node, ast.Assign):
        parts = [(node.value, maybe)] + [(t, maybe) for t in node.targets]
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
        parts = [(n, maybe) for n in (node.value, node.target) if n is not None]
    elif isinstance(node, (ast.For, ast.AsyncFor)):
        parts = [(node.iter, maybe)] + [(n, True) for n in [node.target] + node.body + node.orelse]
    elif isinstance(node, ast.If):
        parts = [(node.test, maybe)] + [(n, True) for n in node.body + node.orelse]
    elif isinstance(node, ast.IfExp):
        parts = [(node.test, maybe), (node.body, True), (node.orelse, True)]
    elif isinstance(node, ast.BoolOp):
        parts = [(node.values[0], maybe)] + [(v, True) for v in node.values[1:]]
    elif kind == "Match":
        parts = [(node.subject, maybe)] + [(c, True) for c in node.cases]
    elif isinstance(node, ast.While) or kind in ("Try", "TryStar"):
        parts = [(n, True) for n in ast.iter_child_nodes(node)]
    else:
        parts = [(n, maybe) for n in ast.iter_child_nodes(node)]
    for child, inner in parts:
        yield from _ordered(child, inner)


def _walk_same_scope(node, in_loop=False):
    """node আর তার ভিতরের সব কিছু, ভিতরের কাজ/শ্রেণী বাদে। ভিতরের লুপের থামো/চালিয়েযাও সেই লুপেরই, তাই বাদ।"""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        return
    if not (isinstance(node, (ast.Break, ast.Continue)) and in_loop):
        yield node
    inner = in_loop or isinstance(node, (ast.For, ast.While, ast.AsyncFor))
    for child in ast.iter_child_nodes(node):
        yield from _walk_same_scope(child, inner)


def _type_name(ann):
    from .checker import _ann_type
    return _ann_type(ann)


def _element_type(ann):
    if isinstance(ann, ast.Subscript):
        from .checker import _ann_type
        inner = ann.slice
        return _ann_type(inner)
    return None


def _check_call(fn, owner, name, value, ann):
    return ast.Call(func=ast.Name(fn, ast.Load()),
                    args=[ast.Constant(owner), ast.Constant(name), value, ast.Constant(_type_name(ann)),
                          ast.Constant(_element_type(ann))], keywords=[])


def transform(tree: ast.Module, pipes: set, strict: bool, filename: str, source: str | None = None) -> ast.Module:
    """source: গাছটা যে পাইথন লেখা থেকে (দিলে `ক |> চ + ১` এর মতো ভুল ধরা যায়)।"""
    tree = _Josna(pipes, strict, filename, source).visit(tree)
    return ast.fix_missing_locations(tree)


# ───────────── চলার সময়ের সাহায্যকারী (builtins এ বসে) ─────────────
_PY = {"int": int, "float": (int, float), "str": str, "bool": bool, "list": list, "dict": dict,
       "set": set, "tuple": tuple}
_BN = {"int": "পূর্ণসংখ্যা", "float": "দশমিক", "str": "লেখা", "bool": "বুলিয়ান", "list": "তালিকা",
       "dict": "অভিধান", "set": "সেট", "tuple": "টাপল"}


def _ok(value, kind) -> bool:
    if kind == "float":
        return isinstance(value, (int, float))     # পূর্ণসংখ্যাও দশমিক হিসেবে চলে
    return isinstance(value, _PY[kind])            # বুলিয়ানও পূর্ণসংখ্যা হিসেবে চলে (পাইথনের নিয়ম)


def _fail(where, value, kind):
    from .output import format_value
    from .tracer import _label
    raise TypeError(f"{where} {_BN[kind]} হওয়ার কথা, কিন্তু {_label(value)} ({format_value(value, True)[:60]}) দেওয়া হয়েছে")


def _check(where, value, kind, element):
    if not _ok(value, kind):
        _fail(where, value, kind)
    if element and kind in ("list", "set", "tuple"):
        for i, item in enumerate(value):
            if not _ok(item, element):
                _fail(f"{where} এর ভিতরের উপাদান", item, element)
    return value


def check_arg(fn, arg, value, kind, element=None):
    return _check(f"'{fn}' কাজের '{arg}'", value, kind, element)


def check_return(fn, _arg, value, kind, element=None):
    return _check(f"'{fn}' কাজের ফেরত মান", value, kind, element)


def check_var(_fn, name, value, kind, element=None):
    return _check(f"'{name}' এর মান", value, kind, element)


def run_parallel(body, items):
    """সমান্তরাল লুপের প্রতিটি ধাপ আলাদা সুতোয় (thread) একসাথে চালানো; কোনোটায় ভুল হলে সেটা তোলা হয়।"""
    from concurrent.futures import ThreadPoolExecutor
    items = list(items)
    if not items:
        return None
    workers = min(32, len(items), (os.cpu_count() or 4) * 2)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for _ in pool.map(body, items):
            pass
    return None
