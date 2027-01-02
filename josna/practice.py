"""`josna অনুশীলন` আর `josna যাচাই`: সমস্যা সমাধান করে নিজে থেকেই নম্বর পাওয়া।

    josna অনুশীলন                  সব অনুশীলনের তালিকা (✓ = সমাধান হয়েছে)
    josna অনুশীলন ৫                অনুশীলন ৫ দেখাও, আর অনুশীলন/অনুশীলন_০৫.jn ফাইল বানাও
    josna অনুশীলন ৫ --ইঙ্গিত        একটু সাহায্য
    josna অনুশীলন ৫ --সমাধান        একটা সমাধান দেখাও (আগে নিজে চেষ্টা করুন!)
    josna যাচাই [৫ | ফাইল.jn]      সমাধান পরীক্ষা করে ফল দেখাও
    --প্রশ্ন প্রশ্ন.json            শিক্ষকের নিজের প্রশ্নের ফাইল (একই বিন্যাসে)

প্রতিটি পরীক্ষা আলাদা প্রক্রিয়ায় (process) সময়সীমাসহ চলে, তাই অসীম লুপেও কিছু আটকে যায় না।
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from .errors import bn_num

HERE = os.path.dirname(os.path.abspath(__file__))
BUILTIN = os.path.join(HERE, "exercises.json")
TIME_LIMIT = 10  # সেকেন্ড, প্রতিটি পরীক্ষার জন্য
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def to_int(text: str):
    try:
        return int(str(text).translate(_BN_DIGITS))
    except ValueError:
        return None


def load(path: str | None = None) -> list:
    with open(path or BUILTIN, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    items = data["exercises"] if isinstance(data, dict) else data
    for i, ex in enumerate(items, 1):
        ex.setdefault("id", i)
        ex.setdefault("tests", [])
    return items


def find(items: list, number) -> dict | None:
    for ex in items:
        if int(ex["id"]) == int(number):
            return ex
    return None


# ─────────── অগ্রগতি (কোনগুলো সমাধান হয়েছে) ───────────
def _progress_path() -> str:
    base = os.environ.get("JOSNA_HOME") or os.path.join(os.path.expanduser("~"), ".josna")
    return os.path.join(base, "progress.json")


def load_progress() -> dict:
    try:
        with open(_progress_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def mark_solved(key: str) -> None:
    data = load_progress()
    solved = set(data.get("solved", []))
    solved.add(key)
    data["solved"] = sorted(solved)
    path = _progress_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass  # অগ্রগতি রাখতে না পারলেও যাচাই চলবে


def _key(ex: dict, source: str | None) -> str:
    return f"{'' if source is None else os.path.basename(source) + ':'}{ex['id']}"


# ─────────── ফাইল ───────────
def file_for(ex: dict, folder: str = "অনুশীলন") -> str:
    return os.path.join(folder, f"অনুশীলন_{bn_num(str(ex['id']).zfill(2))}.jn")


def starter_text(ex: dict) -> str:
    lines = [f"# অনুশীলন {bn_num(ex['id'])}: {ex['title']}", "#"]
    for part in _wrap(ex["prompt"], 76):
        lines.append(f"# {part}")
    lines += ["#", "# লেখা শেষ হলে যাচাই করুন:  josna যাচাই " + bn_num(ex["id"]), "", ""]
    return "\n".join(lines) + ex.get("starter", "")


def _wrap(text: str, width: int) -> list:
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    return out


def number_in_file(path: str):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            first = fh.readline()
    except OSError:
        return None
    m = re.match(r"#\s*অনুশীলন\s*([০-৯0-9]+)", first)
    return to_int(m.group(1)) if m else None


# ─────────── পরীক্ষা চালানো ───────────
def _josna_env() -> dict:
    root = os.path.dirname(HERE)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", JOSNA_COLOR="0", JOSNA_NO_EXAMPLES="1")
    env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _normalize(text: str) -> list:
    text = text.replace("\r\n", "\n").translate(_BN_DIGITS)
    lines = [ln.rstrip() for ln in text.split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


# ইনপুট() এর প্রশ্ন না ছাপিয়ে চালানো (হুবহু মেলানোর জন্য; কোর্স আর আইসিটি ব্যবহার করে)
_QUIET = ("import builtins,sys; r=builtins.input; builtins.input=lambda *a: r(); "
          "from josna.cli import main; sys.exit(main(sys.argv[1:]))")


def run_output_test(path: str, test: dict, exact: bool = False) -> dict:
    """exact=True হলে প্রতিটি লাইন হুবহু মিলতে হয়; নইলে লাইনের শেষটা মিললেই চলে।"""
    path = os.path.abspath(path)
    how = ["-c", _QUIET] if exact else ["-m", "josna"]
    try:
        p = subprocess.run([sys.executable, *how, path], input=test.get("input", "").encode("utf-8"),
                           capture_output=True, timeout=TIME_LIMIT, env=_josna_env(),
                           cwd=os.path.dirname(os.path.abspath(path)))
    except subprocess.TimeoutExpired:
        return {"ok": False, "why": f"{bn_num(TIME_LIMIT)} সেকেন্ডেও শেষ হয়নি — অসীম লুপ আছে কি?"}
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace").strip()
        return {"ok": False, "why": "প্রোগ্রাম ভুলের কারণে থেমে গেছে:\n" + err}
    want = _normalize(test["output"])
    got = _normalize(out)
    # ইনপুট() এর প্রশ্নের লেখা (যেমন "নাম কী? ") একই লাইনের শুরুতে বসে, তাই প্রতিটি লাইনের শেষটা মেলানো যথেষ্ট
    if len(got) == len(want) and all(g == w if exact else g.endswith(w) for g, w in zip(got, want)):
        return {"ok": True}
    return {"ok": False, "why": "আউটপুট মেলেনি।", "want": test["output"],
            "got": out.strip()}


_CHILD = r'''
import contextlib, io, json, sys, builtins
sys.setrecursionlimit(3000)
from josna.runtime import setup, run_source
from josna.translator import translate
from josna.output import format_value
setup()
path, tests = sys.argv[1], json.loads(sys.stdin.read())
src = open(path, encoding="utf-8-sig").read()
ns = {"__name__": "__josna_practice__", "__file__": path, "__builtins__": builtins}
sink = io.StringIO()
def no_input(*a):
    raise EOFError("এই অনুশীলনে ইনপুট() লাগে না — শুধু কাজ বা শ্রেণী লিখুন")
builtins.input = no_input
try:
    with contextlib.redirect_stdout(sink):
        run_source(src, path, ns)
except BaseException as e:
    from josna.errors import format_error
    print(json.dumps({"load_error": format_error(e, e.__traceback__)}, ensure_ascii=False))
    sys.exit(0)
results = []
for t in tests:
    r = {}
    try:
        local = dict(ns)
        with contextlib.redirect_stdout(io.StringIO()):
            if t.get("setup"):
                exec(compile(translate(t["setup"]), "<পরীক্ষা>", "exec"), local)
            want = None if t.get("raises") else eval(translate(t["expect"]), local)
            got = eval(translate(t["call"]), local)
        if t.get("raises"):
            r = {"ok": False, "why": f"{t['raises']} ত্রুটি হওয়ার কথা ছিল, কিন্তু হয়নি", "got": format_value(got, True)}
        else:
            same = got == want
            if not same and isinstance(got, (int, float)) and isinstance(want, (int, float)):
                same = abs(got - want) < 1e-6
            r = {"ok": bool(same), "got": format_value(got, True), "want": format_value(want, True)}
    except BaseException as e:
        if t.get("raises") and type(e).__name__ == t["raises"]:
            r = {"ok": True}
        else:
            from josna.errors import _summary
            r = {"ok": False, "why": "চালাতে গিয়ে ত্রুটি: " + _summary(e, e.__traceback__)}
    results.append(r)
print(json.dumps({"results": results}, ensure_ascii=False))
'''


def run_call_tests(path: str, tests: list) -> list:
    path = os.path.abspath(path)
    try:
        p = subprocess.run([sys.executable, "-c", _CHILD, path], input=json.dumps(tests).encode("utf-8"),
                           capture_output=True, timeout=TIME_LIMIT, env=_josna_env(),
                           cwd=os.path.dirname(os.path.abspath(path)))
    except subprocess.TimeoutExpired:
        return [{"ok": False, "why": f"{bn_num(TIME_LIMIT)} সেকেন্ডেও শেষ হয়নি — অসীম লুপ আছে কি?"} for _ in tests]
    text = p.stdout.decode("utf-8", "replace").strip().splitlines()
    try:
        data = json.loads(text[-1])
    except (IndexError, ValueError):
        err = p.stderr.decode("utf-8", "replace").strip()
        return [{"ok": False, "why": "পরীক্ষা চালানো যায়নি:\n" + err}] * len(tests)
    if "load_error" in data:
        return [{"ok": False, "why": "ফাইলটি চালাতে গিয়ে ভুল:\n" + data["load_error"].strip()}] * len(tests)
    return data["results"]


def grade(path: str, ex: dict, exact: bool = False) -> list:
    """প্রতিটি পরীক্ষার ফল: [{"ok": bool, "why"?, "want"?, "got"?, "label"}]"""
    results = [None] * len(ex["tests"])
    calls = [(i, t) for i, t in enumerate(ex["tests"]) if "call" in t]
    if calls:
        for (i, t), r in zip(calls, run_call_tests(path, [t for _, t in calls])):
            r["label"] = t["call"]
            results[i] = r
    for i, t in enumerate(ex["tests"]):
        if "output" in t:
            r = run_output_test(path, t, exact)
            given = t.get("input", "").strip().replace("\n", ", ")
            r["label"] = f"ইনপুট: {given}" if given else "ইনপুট ছাড়া"
            results[i] = r
    return results


# ─────────── কমান্ড ───────────
def _take(args, flag):
    if flag in args:
        i = args.index(flag)
        if i + 1 < len(args):
            value = args[i + 1]
            del args[i:i + 2]
            return value
    return None


def run_practice(args) -> int:
    args = list(args)
    source = _take(args, "--প্রশ্ন") or _take(args, "--questions")
    flags = {a for a in args if a.startswith("--")}
    args = [a for a in args if not a.startswith("--")]
    try:
        items = load(source)
    except (OSError, ValueError, KeyError) as e:
        sys.stderr.write(f"প্রশ্নের ফাইল পড়া যায়নি: {e}\n")
        return 2
    solved = set(load_progress().get("solved", []))
    if not args:
        print("জোছনা অনুশীলন — সমস্যা সমাধান করুন, জোছনা নিজেই যাচাই করবে।\n")
        for ex in items:
            mark = "✓" if _key(ex, source) in solved else " "
            print(f"  {mark} {bn_num(str(ex['id'])).rjust(2, '০')}. {ex['title']}")
        done = sum(1 for ex in items if _key(ex, source) in solved)
        print(f"\n{bn_num(len(items))}টির মধ্যে {bn_num(done)}টি সমাধান হয়েছে।")
        print("শুরু করতে:  josna অনুশীলন ১        যাচাই করতে:  josna যাচাই ১")
        return 0
    number = to_int(args[0])
    ex = find(items, number) if number is not None else None
    if not ex:
        sys.stderr.write(f"অনুশীলন '{args[0]}' পাওয়া যায়নি। তালিকা দেখতে:  josna অনুশীলন\n")
        return 2
    print(f"অনুশীলন {bn_num(ex['id'])}: {ex['title']}\n")
    print(ex["prompt"])
    if flags & {"--ইঙ্গিত", "--hint"}:
        print("\nইঙ্গিত: " + ex.get("hint", "এই অনুশীলনে ইঙ্গিত নেই।"))
        return 0
    if flags & {"--সমাধান", "--solution"}:
        print("\nএকটি সমাধান (অনেকভাবেই করা যায়):\n")
        print(ex.get("solution", "এই অনুশীলনের সমাধান দেওয়া নেই।"))
        return 0
    path = file_for(ex)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(starter_text(ex))
        print(f"\nফাইল বানানো হলো: {path}")
    else:
        print(f"\nআপনার ফাইল: {path}")
    print(f"লেখা শেষ হলে:  josna যাচাই {bn_num(ex['id'])}      আটকে গেলে:  josna অনুশীলন {bn_num(ex['id'])} --ইঙ্গিত")
    return 0


def run_grade(args) -> int:
    args = list(args)
    source = _take(args, "--প্রশ্ন") or _take(args, "--questions")
    as_json = "--json" in args
    args = [a for a in args if not a.startswith("--")]
    items = load(source)
    path, ex = None, None
    if args and os.path.isfile(args[0]):
        path = args[0]
        number = to_int(args[1]) if len(args) > 1 else number_in_file(path)
    elif args:
        number = to_int(args[0])
        if number is not None:
            path = args[1] if len(args) > 1 else file_for({"id": number})
    else:
        number = None
    if number is not None:
        ex = find(items, number)
    if not ex or not path:
        sys.stderr.write("ব্যবহার:  josna যাচাই ৫   অথবা   josna যাচাই আমার_ফাইল.jn [নম্বর]\n")
        return 2
    if not os.path.isfile(path):
        sys.stderr.write(f"'{path}' ফাইলটি নেই। আগে চালান:  josna অনুশীলন {bn_num(ex['id'])}\n")
        return 2
    results = grade(path, ex)
    passed = sum(1 for r in results if r["ok"])
    if as_json:
        print(json.dumps({"id": ex["id"], "title": ex["title"], "passed": passed, "total": len(results),
                          "results": results}, ensure_ascii=False))
    else:
        print(f"অনুশীলন {bn_num(ex['id'])}: {ex['title']}\n")
        for i, r in enumerate(results, 1):
            print(f"  {'✓' if r['ok'] else '✗'} পরীক্ষা {bn_num(i)}: {r['label']}")
            if not r["ok"]:
                if r.get("why"):
                    for line in r["why"].splitlines():
                        print(f"      {line}")
                if "want" in r:
                    print(f"      চাওয়া হয়েছিল: {r['want']}")
                if "got" in r:
                    print(f"      পাওয়া গেছে:   {r['got']}")
        print()
    if passed == len(results):
        mark_solved(_key(ex, source))
        if not as_json:
            nxt = find(items, int(ex["id"]) + 1)
            print(f"অভিনন্দন! {bn_num(len(results))}টি পরীক্ষার সবগুলোতেই পাস করেছেন। 🎉")
            if nxt:
                print(f"পরেরটা:  josna অনুশীলন {bn_num(nxt['id'])}  ({nxt['title']})")
        return 0
    if not as_json:
        print(f"{bn_num(len(results))}টির মধ্যে {bn_num(passed)}টি পাস। আবার চেষ্টা করুন!"
              f"  সাহায্য:  josna অনুশীলন {bn_num(ex['id'])} --ইঙ্গিত")
    return 1
