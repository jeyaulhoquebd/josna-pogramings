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
STRICT_PRAGMAS = ("কঠোর_ধরন", "strict_types")


class JosnaSyntaxError(SyntaxError):
    pass


def wants_strict(source: str) -> bool:
    if os.environ.get("JOSNA_STRICT_TYPES"):
        return True
    for line in source.splitlines()[:5]:
        s = line.strip()
        if s.startswith("#") and any(p in s for p in STRICT_PRAGMAS):
            return True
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
    def __init__(self, pipes: set, strict: bool, filename: str):
        self.pipes = pipes
        self.strict = strict
        self.filename = filename
        self.counter = 0
        self.func_stack: list = []

    # ── ১. পাইপলাইন ──
    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.BitOr) and self._is_pipe(node):
            right = node.right
            if isinstance(right, ast.Call):
                call = ast.Call(func=right.func, args=[node.left] + right.args, keywords=right.keywords)
            else:
                call = ast.Call(func=right, args=[node.left], keywords=[])
            return ast.copy_location(call, node)
        return node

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
                if isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name):
                    self._err(sub, f"সমান্তরাল লুপে '{sub.target.id}' এ এভাবে জমানো যায় না (সব ধাপ একসাথে চলে, "
                                   f"তাই হিসাব গুলিয়ে যায়)। ফল রাখতে তালিকা.যোগকরো() ব্যবহার করুন, তারপর যোগফল()।")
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

    # ── ৩. কঠোর ধরন ──
    def visit_FunctionDef(self, node):
        self.func_stack.append(node)
        self.generic_visit(node)
        self.func_stack.pop()
        if not self.strict:
            return node
        checks = []
        all_args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
        for a in all_args:
            if a.annotation is not None and _type_name(a.annotation):
                checks.append(_check_call("__josna_check_arg__", node.name, a.arg, ast.Name(a.arg, ast.Load()),
                                          a.annotation))
        if checks:
            pos = 1 if node.body and isinstance(node.body[0], ast.Expr) and \
                isinstance(getattr(node.body[0], "value", None), ast.Constant) and \
                isinstance(node.body[0].value.value, str) else 0
            stmts = [ast.copy_location(ast.Expr(c), node) for c in checks]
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


def transform(tree: ast.Module, pipes: set, strict: bool, filename: str) -> ast.Module:
    tree = _Josna(pipes, strict, filename).visit(tree)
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
