"""জোছনা প্রোগ্রাম যেকোনো জায়গায় চালানো:

    josna build প্রোগ্রাম.jn --exe            একটি .exe (Windows) / চলার ফাইল (Linux, macOS) —
                                              যে কম্পিউটারে চলবে সেখানে পাইথন বা জোছনা লাগবে না
        --জানালা                             কালো কনসোল ছাড়া (জানালা/খেলা অ্যাপের জন্য)
    josna build প্রোগ্রাম.jn --micropython    ESP32 / Raspberry Pi Pico তে চালানোর .py ফাইল
"""

from __future__ import annotations

import ast
import builtins
import os
import shutil
import subprocess
import sys
import tempfile

from .errors import bn_num
from .files import display_path

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
STDLIB = os.path.join(PKG_DIR, "stdlib")


# ═══════════════════════ .exe ═══════════════════════
def build_exe(main: str, out: str = "dist", windowed: bool = False) -> int:
    from .builder import build
    from .transliterate import to_ascii

    main = os.path.abspath(main)
    if not os.path.isfile(main) or not main.endswith(".jn"):
        print("ত্রুটি: একটি .jn ফাইল দিন, যেমন:  josna build খেলা.jn --exe")
        return 2
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("এর জন্য PyInstaller লাগবে। একবার চালান:  pip install pyinstaller")
        return 1
    name = to_ascii(os.path.splitext(os.path.basename(main))[0]) or "josna_app"
    out = os.path.abspath(out)
    work = tempfile.mkdtemp(prefix="josna-exe-")
    try:
        project = os.path.join(work, "project")
        print("১. জোছনা থেকে পাইথনে রূপান্তর…")
        if build(os.path.dirname(main), project) != 0:
            return 1
        from .builder import _py_name
        entry = os.path.join(work, "josna_main.py")
        with open(os.path.join(project, _py_name(os.path.basename(main))), encoding="utf-8") as fh:
            code = fh.read()
        with open(entry, "w", encoding="utf-8") as fh:
            fh.write(code)
        # বানানো .exe এ বাংলা আউটপুট যেন ঠিকমতো আসে। প্রোগ্রামের আগে আলাদা ফাইলে: প্রোগ্রামের মাথায় বসালে
        # শুরুর ব্যাখ্যা-লেখা আর `from __future__` আর "শুরুতে" থাকত না — .exe চালুই হতো না
        hook = os.path.join(work, "josna_utf8_hook.py")
        with open(hook, "w", encoding="utf-8") as fh:
            fh.write("import sys\nfor _s in (sys.stdout, sys.stderr):\n    try:\n        _s.reconfigure(encoding='utf-8')\n"
                     "    except Exception:\n        pass\n")
        print("২. PyInstaller দিয়ে একটি ফাইলে ভরা হচ্ছে (প্রথমবার ১-২ মিনিট লাগতে পারে)…")
        icon = os.path.join(os.path.dirname(PKG_DIR), "installer", "josna.ico")
        cmd = [sys.executable, "-m", "PyInstaller", "--onefile", "--noconfirm", "--clean", "--name", name,
               "--distpath", out, "--workpath", os.path.join(work, "build"), "--specpath", work,
               "--runtime-hook", hook, "--paths", project, "--paths", os.path.dirname(PKG_DIR),
               "--collect-data", "josna", "--hidden-import", "josna.auto", "--log-level", "WARN"]
        for module in _project_modules(project):
            cmd += ["--hidden-import", module]
        # জোছনার নিজের .jn লাইব্রেরি (পাইথন বিশ্লেষক এগুলো চেনে না, তাই নিজে দেওয়া)
        cmd += ["--add-data", f"{STDLIB}{os.pathsep}josna/stdlib"]
        used = _used_imports(project)
        for module in sorted(used - _HEAVY):
            if module.isascii() and module not in ("josna",):
                cmd += ["--hidden-import", module]
        for module in sorted(_HEAVY - used):
            cmd += ["--exclude-module", module]
        if windowed:
            cmd.append("--windowed")
        if os.path.isfile(icon):
            cmd += ["--icon", icon]
        p = subprocess.run(cmd + [entry], cwd=work)
        if p.returncode != 0:
            print("PyInstaller এ ভুল হয়েছে — উপরের বার্তা দেখুন।")
            return 1
        exe = os.path.join(out, name + (".exe" if os.name == "nt" else ""))
        size = os.path.getsize(exe) / 1024 / 1024
        print(f"তৈরি হয়েছে: {display_path(exe)} ({size:.1f} MB)")
        print("এই একটা ফাইল যেকোনো কম্পিউটারে (একই অপারেটিং সিস্টেমে) চলবে — পাইথন বা জোছনা লাগবে না।")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


# প্রোগ্রাম না চাইলে .exe এ ঢোকানো হয় না (নাহলে কয়েকশো MB হয়ে যায়)
_HEAVY = {"torch", "numba", "llvmlite", "numpy", "pandas", "sklearn", "scipy", "transformers", "matplotlib",
          "IPython", "jedi", "parso", "anthropic", "PIL", "tkinter", "debugpy", "ipykernel", "jupyter_client",
          "notebook", "setuptools", "pytest", "sympy", "cv2"}


def _imports_of(tree) -> set:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
    return found


def _used_imports(project: str) -> set:
    """প্রোজেক্ট আর তার ব্যবহার করা জোছনা লাইব্রেরি কোন কোন মডিউল আমদানি করে।"""
    from .translator import to_python_tree
    used, seen, queue = set(), set(), []
    for base, _, files in os.walk(project):
        for f in files:
            if f.endswith(".py"):
                with open(os.path.join(base, f), encoding="utf-8") as fh:
                    try:
                        queue.extend(_imports_of(ast.parse(fh.read())))
                    except SyntaxError:
                        pass
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        used.add(name)
        jn = os.path.join(STDLIB, name + ".jn")
        if os.path.isfile(jn):
            with open(jn, encoding="utf-8-sig") as fh:
                python, tree = to_python_tree(fh.read(), jn)
            queue.extend(_imports_of(tree if tree is not None else ast.parse(python)))
    if "tkinter" in used or "turtle" in used:
        used.add("tkinter")
    return used


def _project_modules(folder: str) -> list:
    mods = []
    for name in os.listdir(folder):
        if name.endswith(".py"):
            mods.append(name[:-3])
    return mods


# ═══════════════════════ MicroPython ═══════════════════════
# বাংলা বিল্ট-ইন → MicroPython এ আছে এমন পাইথন নাম
_DIRECT = {len, range, sum, max, min, abs, round, pow, sorted, reversed, enumerate, zip, map, filter, all, any,
           next, iter, chr, ord, isinstance, hasattr, int, float, str, bool, list, dict, set, tuple, open, type,
           object, Exception, ValueError, TypeError, IndexError, KeyError, ZeroDivisionError, NameError,
           AttributeError, ImportError, RuntimeError, NotImplementedError, OSError}

SHIM = '''# জোছনা → MicroPython সহায়ক (স্বয়ংক্রিয়ভাবে বানানো)
_BN = "০১২৩৪৫৬৭৮৯"


def _bn(text):
    out = []
    for c in text:
        out.append(_BN[ord(c) - 48] if "0" <= c <= "9" else c)
    return "".join(out)


def _value(v):
    if v is True:
        return "সত্য"
    if v is False:
        return "মিথ্যা"
    if v is None:
        return "কিছুনা"
    if isinstance(v, str):
        return v
    return _bn(_inner(v))


def _inner(v):
    if v is True or v is False or v is None:
        return _value(v)
    if isinstance(v, str):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(_inner(x) for x in v) + "]"
    if isinstance(v, tuple):
        return "(" + ", ".join(_inner(x) for x in v) + ("," if len(v) == 1 else "") + ")"
    if isinstance(v, dict):
        return "{" + ", ".join(_inner(k) + ": " + _inner(x) for k, x in v.items()) + "}"
    return repr(v)


def dekhao(*values, sep=" ", end="\\n"):
    print(sep.join(_value(v) for v in values), end=end)


def input_(prompt=""):
    return input(prompt)
'''


class _Ascii(ast.NodeTransformer):
    """সব বাংলা নাম ASCII তে; বাংলা বিল্ট-ইন সরাসরি পাইথনের নামে।"""

    def __init__(self, names, builtins_map, local_modules):
        self.names = names
        self.builtins_map = builtins_map
        self.local_modules = local_modules
        self.used_shim = False

    def n(self, name):
        if name is None or name.isascii():
            return name
        if name in self.builtins_map:
            target = self.builtins_map[name]
            if target.startswith("_jn."):
                self.used_shim = True
            return target
        return self.names.get(name)

    def visit_Name(self, node):
        node.id = self.n(node.id)
        return node

    def visit_arg(self, node):
        node.arg = self.names.get(node.arg)
        self.generic_visit(node)
        return node

    def visit_keyword(self, node):
        if node.arg:
            node.arg = self.names.get(node.arg)
        self.generic_visit(node)
        return node

    def visit_Attribute(self, node):
        self.generic_visit(node)
        node.attr = self.names.get(node.attr)
        return node

    def _def(self, node):
        node.name = self.names.get(node.name)
        self.generic_visit(node)
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _def

    def visit_alias(self, node):
        node.name = ".".join(self.names.get(p) for p in node.name.split("."))
        if node.asname:
            node.asname = self.names.get(node.asname)
        return node

    def visit_ImportFrom(self, node):
        if node.module:
            node.module = ".".join(self.names.get(p) for p in node.module.split("."))
        self.generic_visit(node)
        return node

    def visit_Global(self, node):
        node.names = [self.names.get(x) for x in node.names]
        return node

    visit_Nonlocal = visit_Global

    def visit_JoinedStr(self, node):
        self.generic_visit(node)
        return node


def _builtins_map() -> dict:
    from .builtins_bn import BN_BUILTINS
    table = {}
    for name, value in BN_BUILTINS.items():
        if value in _DIRECT:
            table[name] = value.__name__
    table["দেখাও"] = "_jn.dekhao"
    table["ইনপুট"] = "input"
    return table


def _module_imports(tree) -> set:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
    return found


def build_micropython(main: str, out: str = "micropython") -> int:
    from .builder import _py_name
    from .runtime import setup
    from .translator import to_python_tree
    from .transliterate import Names

    setup()
    main = os.path.abspath(main)
    if not os.path.isfile(main) or not main.endswith(".jn"):
        print("ত্রুটি: একটি .jn ফাইল দিন, যেমন:  josna build আলো.jn --micropython")
        return 2
    folder = os.path.dirname(main)
    names = Names(reserved=set(dir(builtins)) | {"_jn", "main", "josna_mp"})
    bmap = _builtins_map()
    # কোন কোন মডিউল লাগবে: মূল ফাইল, পাশের .jn, আর জোছনার stdlib এর .jn
    queue, done, outputs = [("main", main)], set(), {}
    while queue:
        mod_name, path = queue.pop()
        if path in done:
            continue
        done.add(path)
        with open(path, encoding="utf-8-sig") as fh:
            source = fh.read()
        try:
            python, tree = to_python_tree(source, path)
            tree = tree if tree is not None else ast.parse(python, path)
        except SyntaxError as e:
            print(f"ভুল: {display_path(path)}, লাইন {bn_num(e.lineno or 1)}: {e.msg}")
            return 1
        for imported in _module_imports(tree):
            for base in (folder, STDLIB):
                cand = os.path.join(base, imported + ".jn")
                if not imported.isascii() and os.path.isfile(cand):
                    queue.append((imported, cand))
                    break
        conv = _Ascii(names, bmap, set())
        tree = ast.fix_missing_locations(conv.visit(tree))
        body = ast.unparse(tree)
        header = "import josna_mp as _jn\n" if conv.used_shim else ""
        target = "main.py" if mod_name == "main" else names.get(mod_name) + ".py"
        outputs[target] = header + body + "\n"
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "josna_mp.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(SHIM)
    for target, text in outputs.items():
        with open(os.path.join(out, target), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    with open(os.path.join(out, "নামের_তালিকা.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# বাংলা নাম → বোর্ডের ফাইলে ইংরেজি নাম\n")
        for bn, en in sorted(names.map.items()):
            fh.write(f"{bn} → {en}\n")
    files = ", ".join(sorted(outputs) + ["josna_mp.py"])
    print(f"তৈরি হয়েছে: {display_path(out)}  ({files})")
    print("বোর্ডে তুলতে (USB তারে যুক্ত করে):")
    print(f"    pip install mpremote")
    # *.py লেখা যায় না: Windows এর টার্মিনাল আর mpremote কেউই তারকাচিহ্ন খোলে না
    print(f'    cd "{display_path(out)}"')
    print(f"    mpremote cp {' '.join(sorted(outputs) + ['josna_mp.py'])} :")
    print("    mpremote reset")
    print("অথবা Thonny এডিটর দিয়ে ফাইলগুলো বোর্ডে রাখুন। main.py বোর্ড চালু হলেই চলে।")
    return 0
