"""জোছনার ওয়েবসাইট বানানো: অনলাইন খেলার মাঠ, শব্দকোষ, লাইব্রেরি আর পাঠ।

চালান:  python tools/build_site.py
তৈরি হয়:
  docs/index.html             GitHub Pages বা `josna খেলার_মাঠ` এ চালানোর পূর্ণ পাতা
  docs/site-body.html         একই পাতার ভিতরের অংশ (Claude Artifact হিসেবে প্রকাশের জন্য)

খেলার মাঠে কোড চলে ব্রাউজারেই, Pyodide (WebAssembly তে পাইথন) দিয়ে। জোছনার সব
ফাইল পাতার ভিতরেই থাকে, তাই কোনো সার্ভার লাগে না।
"""

from __future__ import annotations

import ast
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import __version__  # noqa: E402
from josna.complete import _params_of  # noqa: E402
from josna.convert import DUNDER_TO_BN  # noqa: E402
from josna.builtins_bn import BN_BUILTINS  # noqa: E402
from josna.docs_bn import BUILTIN_DOCS, KEYWORD_DOCS, METHOD_DOCS  # noqa: E402
from josna.keywords import ALIASES, KEYWORDS  # noqa: E402
from josna.learn import lessons  # noqa: E402
from josna.translator import translate  # noqa: E402

# Pyodide এ চলে না বা ইনপুট/জানালা চায়, এমন উদাহরণ বাদ
SKIP_EXAMPLES = {"game.jn", "app_calculator.jn", "game_catch.jn", "turtle_flower.jn", "website.jn",
                 "ai_ml.jn", "data_chart.jn"}
PLAYGROUND_MODULES = {"গণিত", "ডেটাকাঠামো", "তারিখ", "এলোমেলো", "ফাইল", "পরীক্ষা", "বাংলা", "ভাষা", "চার্ট"}


def header_comment(source: str) -> list:
    lines = []
    for line in source.splitlines():
        if not line.startswith("#"):
            break
        lines.append(line[1:].strip())
    return lines


def module_info(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    name = os.path.splitext(os.path.basename(path))[0]
    head = header_comment(source)
    summary = head[0].split("—", 1)[-1].strip() if head else ""
    tree = ast.parse(translate(source))
    members = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            members.append({"kind": "কাজ", "name": node.name, "params": _params_of(node),
                            "doc": ast.get_docstring(node) or ""})
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            init = next((n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
            methods = [{"name": DUNDER_TO_BN.get(m.name, m.name), "params": _params_of(m, drop_self=True),
                        "doc": ast.get_docstring(m) or ""}
                       for m in node.body if isinstance(m, ast.FunctionDef) and not m.name.startswith("_")]
            members.append({"kind": "শ্রেণী", "name": node.name,
                            "params": _params_of(init, drop_self=True) if init else [],
                            "doc": ast.get_docstring(node) or "", "methods": methods})
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and not t.id.startswith("_"):
                    members.append({"kind": "মান", "name": t.id, "params": None, "doc": ""})
    usage = "\n".join(l for l in head[1:] if l and not l.startswith("দরকার")).strip()
    needs = next((l.split(":", 1)[1].strip() for l in head if l.startswith("দরকার")), "")
    return {"name": name, "summary": summary, "usage": usage, "needs": needs,
            "members": members, "runs_online": name in PLAYGROUND_MODULES}


def collect():
    files = {}
    for path in glob.glob(os.path.join(ROOT, "josna", "*.py")):
        files["josna/" + os.path.basename(path)] = open(path, encoding="utf-8").read()
    for sub in ("stdlib", "lessons"):
        for path in glob.glob(os.path.join(ROOT, "josna", sub, "*.jn")):
            files[f"josna/{sub}/" + os.path.basename(path)] = open(path, encoding="utf-8").read()

    examples = []
    for path in sorted(glob.glob(os.path.join(ROOT, "examples", "*.jn"))):
        base = os.path.basename(path)
        if base in SKIP_EXAMPLES:
            continue
        src = open(path, encoding="utf-8").read()
        head = header_comment(src)
        examples.append({"title": (head[0] if head else base).split("—")[0].strip("# ").strip() or base,
                         "file": base, "code": src})

    lesson_list = []
    for lesson in lessons():
        lesson_list.append({"number": lesson.number, "title": lesson.title, "requires": lesson.requires,
                            "explanation": lesson.explanation, "code": lesson.source,
                            "runs_online": not lesson.requires})

    keywords = [{"bn": bn, "en": en, "roman": roman, "desc": desc, "example": ex}
                for bn, (en, roman, desc, ex) in KEYWORD_DOCS.items()]
    english = {"দেখাও": "print", "ইনপুট": "input"}
    builtins_ = [{"bn": bn, "params": params, "desc": desc, "example": ex,
                  "en": english.get(bn) or getattr(BN_BUILTINS.get(bn), "__name__", ""),
                  "is_class": isinstance(BN_BUILTINS.get(bn), type)}
                 for bn, (params, desc, ex) in BUILTIN_DOCS.items()]
    methods = [{"bn": bn, "en": ALIASES.get(bn, ""), "desc": desc} for bn, desc in METHOD_DOCS.items()]
    modules = [module_info(p) for p in sorted(glob.glob(os.path.join(ROOT, "josna", "stdlib", "*.jn")))]
    highlight_words = sorted(set(KEYWORDS) | {"নাহলে যদি"}, key=lambda w: (-len(w), w))  # ক্রম স্থির, যাতে অকারণে ফাইল না বদলায়
    builtin_words = sorted(BUILTIN_DOCS, key=len, reverse=True)
    with open(os.path.join(ROOT, "docs", "logo.svg"), encoding="utf-8") as fh:
        logo = fh.read().split("?>")[-1]
    return {"version": __version__, "files": files, "examples": examples, "lessons": lesson_list,
            "keywords": keywords, "builtins": builtins_, "methods": methods, "modules": modules,
            "hl_keywords": highlight_words, "hl_builtins": builtin_words}, logo


def build():
    data, logo = collect()
    with open(os.path.join(ROOT, "tools", "site_template.html"), encoding="utf-8") as fh:
        template = fh.read()
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    body = (template.replace("__JOSNA_DATA__", payload)
                    .replace("__LOGO__", logo.replace('width="256" height="256"', 'width="44" height="44"'))
                    .replace("__VERSION__", data["version"]))
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "site-body.html"), "w", encoding="utf-8") as fh:
        fh.write(body)
    full = ("<!doctype html>\n<html lang=\"bn\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            "</head>\n<body>\n" + body + "\n</body>\n</html>\n")
    with open(os.path.join(ROOT, "docs", "index.html"), "w", encoding="utf-8") as fh:
        fh.write(full)
    # `josna খেলার_মাঠ` কমান্ডের জন্য প্যাকেজের ভিতরেও একটি কপি
    os.makedirs(os.path.join(ROOT, "josna", "site"), exist_ok=True)
    with open(os.path.join(ROOT, "josna", "site", "index.html"), "w", encoding="utf-8") as fh:
        fh.write(full)
    print(f"ওয়েবসাইট তৈরি: docs/index.html ({len(full) // 1024} KB), "
          f"{len(data['keywords'])}টি কিওয়ার্ড, {len(data['modules'])}টি লাইব্রেরি, {len(data['lessons'])}টি পাঠ")


if __name__ == "__main__":
    build()
