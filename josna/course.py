"""ধাপে ধাপে কোর্স, অগ্রগতি আর সনদ।

    josna কোর্স                          সব ধাপ আর নিজের অগ্রগতি
    josna কোর্স পরের                     পরের বাকি ধাপ
    josna কোর্স ৫                        ধাপ ৫ (কোডের ধাপে কোর্স/ধাপ_০৫.jn বানায়)
    josna কোর্স ৫ --উত্তর ২              প্রশ্নের উত্তর
    josna কোর্স ৫ --ইঙ্গিত / --সমাধান
    josna কোর্স --যাচাই [ফাইল]           কোডের ধাপ পরীক্ষা
    josna সনদ "নাম"                      সব ধাপ শেষ হলে সনদ (একটি HTML ফাইল)
    josna সনদ --যাচাই কোড "নাম" তারিখ    সনদের কোড মিলিয়ে দেখা

অগ্রগতি থাকে JOSNA_HOME/course_progress.json এ। ছোট সহায়কগুলো (নিরাপদে ফাইল লেখা,
নষ্ট ফাইল সরিয়ে রাখা, নিরাপদ নাম) আইসিটি আর ক্লাসও ব্যবহার করে।
"""

from __future__ import annotations

import datetime
import functools
import hashlib
import html
import json
import os
import re
import secrets
import sys
import threading
import time
import unicodedata

from . import practice
from .errors import bn_num
from .keywords import normalize_word

HERE = os.path.dirname(os.path.abspath(__file__))
COURSE_FILE = os.path.join(HERE, "course.json")
FOLDER = "কোর্স"
PROGRESS = "course_progress.json"
MAX_STATE = 1024 * 1024
MAX_NAME = 60
_lock = threading.Lock()


class CourseError(ValueError):
    """ব্যবহারকারীকে দেখানোর মতো বাংলা ভুল।"""


# ─────────── ফাইলের ছোট সহায়ক ───────────
def home_dir() -> str:
    return os.environ.get("JOSNA_HOME") or os.path.join(os.path.expanduser("~"), ".josna")


def atomic_write(path: str, text: str, encoding: str = "utf-8", newline: str = "\n") -> None:
    """আগে অস্থায়ী ফাইলে লিখে তারপর বদল: মাঝপথে বিদ্যুৎ গেলেও আগের ফাইলটি অক্ষত থাকে।"""
    tmp = f"{path}.{secrets.token_hex(4)}.josna-tmp"
    try:
        with open(tmp, "x", encoding=encoding, newline=newline) as fh:
            fh.write(text)
        for attempt in range(10):  # Windows এ অ্যান্টিভাইরাস ফাইলটি এক মুহূর্ত ধরে রাখতে পারে
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.03)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def read_state(name: str) -> tuple:
    """(তথ্য, সতর্কবার্তা, লেখা চলবে কিনা)। নষ্ট ফাইল মোছা হয় না, অন্য নামে সরিয়ে রাখা হয়।"""
    path = os.path.join(home_dir(), name)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.loads(fh.read(MAX_STATE))
        if not isinstance(data, dict) or not isinstance(data.get("done", {}), dict):
            raise ValueError("ধরন মেলেনি")
        return data, "", True
    except FileNotFoundError:
        return {}, "", True
    except (ValueError, RecursionError):
        stem, ext = os.path.splitext(path)
        aside = f"{stem}.damaged-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}{ext}"
        try:
            os.replace(path, aside)
        except OSError as e:
            return {}, f"অগ্রগতির ফাইলটি নষ্ট, আর সরানোও যায়নি: {e}", False
        return {}, f"অগ্রগতির ফাইলটি নষ্ট ছিল, তাই {aside} নামে সরিয়ে রাখা হলো। হিসাব নতুন করে শুরু হলো।", True
    except OSError as e:
        return {}, f"অগ্রগতির ফাইলটি পড়া যায়নি: {e}", False


def done_ids(name: str) -> tuple:
    data, warning, _ = read_state(name)
    return {str(k) for k in data.get("done", {})}, warning


def mark_done(name: str, key) -> str:
    """অগ্রগতিতে একটি কাজ যোগ করে। সমস্যা হলে বার্তা ফেরত দেয় (কাজ থামে না)।"""
    with _lock:
        data, warning, writable = read_state(name)
        if not writable:
            return warning
        done = data.setdefault("done", {})
        if str(key) not in done:
            done[str(key)] = datetime.date.today().isoformat()
            data["version"] = 1
            try:
                os.makedirs(home_dir(), exist_ok=True)
                atomic_write(os.path.join(home_dir(), name), json.dumps(data, ensure_ascii=False, indent=1))
            except OSError as e:
                return f"অগ্রগতি রাখা যায়নি: {e}"
        return warning


_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


def safe_name(text: str, default: str = "নাম", limit: int = 40) -> str:
    """বাইরের লেখা (নাম, রোল, শিরোনাম) থেকে ফাইলের নাম: শুধু অক্ষর, চিহ্ন, সংখ্যা, _ আর -।"""
    out = []
    for ch in unicodedata.normalize("NFC", str(text)):
        if unicodedata.category(ch)[0] in "LMN" or ch in "-_\u200c\u200d":
            out.append(ch)
        elif ch.isspace():
            out.append("_")
    name = re.sub("_+", "_", "".join(out)).strip("_-\u200c\u200d")[:limit].rstrip("_-")
    return default if not name or name.upper() in _RESERVED else name


def write_new(folder: str, stem: str, ext: str, text: str, encoding: str = "utf-8", newline: str = "\n") -> str:
    """কারও ফাইল না মুছে লেখা: একই বিষয় থাকলে সেটিই, নইলে নাম_২, নাম_৩ …"""
    data = text if newline == "\n" else text.replace("\n", newline)
    for n in range(1, 1000):
        path = os.path.join(folder, f"{stem}{'' if n == 1 else '_' + bn_num(n)}{ext}")
        if not os.path.exists(path):
            atomic_write(path, data, encoding, "")
            return path
        try:
            with open(path, encoding=encoding, newline="") as fh:
                if fh.read(len(data) + 1) == data:
                    return path
        except (OSError, UnicodeDecodeError):
            continue
    raise CourseError("একই নামে অনেক ফাইল আছে। পুরনো কিছু ফাইল অন্য জায়গায় সরিয়ে আবার চেষ্টা করুন।")


def create_if_missing(path: str, text: str) -> bool:
    """ফাইল না থাকলে বানায়; থাকলে হাত দেয় না।"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return True
    except FileExistsError:
        return False


def comment_lines(text: str) -> list:
    return [f"# {line}" for line in practice._wrap(text, 76)]


# ─────────── কোর্স ───────────
@functools.lru_cache(maxsize=1)
def load_course() -> dict:
    with open(COURSE_FILE, encoding="utf-8-sig") as fh:
        return json.load(fh)


def all_steps() -> list:
    return [dict(step, unit=u["id"], unit_title=u["title"]) for u in load_course()["units"] for step in u["steps"]]


def find_step(number) -> dict | None:
    return next((s for s in all_steps() if s["id"] == number), None)


def overview() -> dict:
    done, warning = done_ids(PROGRESS)
    units = [{"id": u["id"], "title": u["title"],
              "steps": [{"id": s["id"], "kind": s["kind"], "title": s["title"], "done": str(s["id"]) in done}
                        for s in u["steps"]]} for u in load_course()["units"]]
    steps = [s for u in units for s in u["steps"]]
    left = [s["id"] for s in steps if not s["done"]]
    return {"title": load_course()["title"], "units": units, "total": len(steps), "done": len(steps) - len(left),
            "next": left[0] if left else None, "complete": not left, "warning": warning}


def answer(step: dict, choice: int) -> dict:
    if step["kind"] != "quiz" or not 0 <= choice < len(step["choices"]):
        raise CourseError("উত্তরটি ঠিক নয়। তালিকার একটি নম্বর দিন।")
    right = choice == step["answer"]
    warning = mark_done(PROGRESS, step["id"]) if right else ""
    return {"correct": right, "why": step["choices"][choice]["why"], "warning": warning}


def code_rel(step: dict) -> str:
    return f"{FOLDER}/ধাপ_{bn_num(str(step['id']).zfill(2))}.jn"


def example_rel(step: dict) -> str:
    return f"{FOLDER}/উদাহরণ_{bn_num(str(step['id']).zfill(2))}.jn"


def file_text(step: dict) -> str:
    if step["kind"] != "code":
        return f"# কোর্সের উদাহরণ, ধাপ {bn_num(step['id'])}: {step['title']}\n\n{step.get('code', '')}"
    lines = [f"# কোর্স ধাপ {bn_num(step['id'])}: {step['title']}", "#", *comment_lines(step["task"]),
             "#", f"# যাচাই:  josna কোর্স --যাচাই {code_rel(step)}", "", ""]
    return "\n".join(lines) + step["starter"]


def number_in_file(path: str):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            first = fh.readline(500)
    except (OSError, UnicodeDecodeError):
        return None
    m = re.match(r"#\s*কোর্স ধাপ\s*([০-৯0-9]+)", first)
    return practice.to_int(m.group(1)) if m else None


def check(path: str, step: dict) -> dict:
    """কোডের ধাপ যাচাই; সব পরীক্ষা পাস হলে ধাপটি শেষ হিসেবে ধরা হয়।"""
    results = practice.grade(path, step, exact=True)
    passed = sum(1 for r in results if r["ok"])
    warning = mark_done(PROGRESS, step["id"]) if passed == len(results) else ""
    return {"id": step["id"], "title": step["title"], "passed": passed, "total": len(results),
            "results": results, "warning": warning}


def print_results(results: list) -> None:
    for i, r in enumerate(results, 1):
        print(f"  {'✓' if r['ok'] else '✗'} পরীক্ষা {bn_num(i)}: {r['label']}")
        if r["ok"]:
            continue
        for line in (r.get("why") or "").splitlines():
            print(f"      {line}")
        if "want" in r:
            print("      চাওয়া হয়েছিল: " + str(r["want"]).replace("\n", "\n                     "))
        if "got" in r:
            print("      পাওয়া গেছে:   " + str(r["got"]).replace("\n", "\n                     "))


# ─────────── কোর্সের কমান্ড ───────────
def flags_normalized(args) -> list:
    """বাংলা অপশন (যেমন --হ্যাঁ) যেভাবেই টাইপ করা হোক মিলবে; ফাইলের নাম বদলায় না।"""
    return [normalize_word(a) if a.startswith("--") else a for a in args]


def take(args: list, *names):
    """অপশন আর তার মান সরিয়ে মানটি ফেরত দেয়।"""
    value = None
    for name in names:
        value = practice._take(args, normalize_word(name)) or value
    return value


def has(args: list, *names) -> bool:
    wanted = {normalize_word(n) for n in names}
    found = any(a in wanted for a in args)
    args[:] = [a for a in args if a not in wanted]
    return found


def _print_overview() -> int:
    data = overview()
    if data["warning"]:
        print(data["warning"] + "\n")
    print(f"{data['title']} — {bn_num(data['total'])}টি ধাপের মধ্যে {bn_num(data['done'])}টি শেষ\n")
    kinds = {"read": "পড়া", "quiz": "প্রশ্ন", "code": "কোড"}
    for unit in data["units"]:
        print(f"{bn_num(unit['id'])}. {unit['title']}")
        for s in unit["steps"]:
            print(f"   {'✓' if s['done'] else ' '} {bn_num(s['id']):>2}. {s['title']}  ({kinds[s['kind']]})")
    if data["complete"]:
        print('\nসব ধাপ শেষ। সনদ বানাতে:  josna সনদ "আপনার নাম"')
    else:
        print(f"\nপরের ধাপ:  josna কোর্স পরের    নির্দিষ্ট ধাপ:  josna কোর্স {bn_num(data['next'])}")
    return 0


def _answer_cli(step: dict, choice) -> int:
    number = practice.to_int(choice)
    try:
        result = answer(step, -1 if number is None else number - 1)
    except CourseError as e:
        print(e)
        return 2
    print(("ঠিক হয়েছে। " if result["correct"] else "ঠিক হয়নি। ") + result["why"])
    if result["warning"]:
        print(result["warning"])
    return 0 if result["correct"] else 1


def _show(step: dict, flags: list, reply) -> int:
    print(f"ধাপ {bn_num(step['id'])}/{bn_num(len(all_steps()))} · {step['unit_title']}\n{step['title']}\n")
    kind = step["kind"]
    if kind == "read":
        print("\n".join(step["text"]) + "\n")
        print("".join(f"    {line}\n" for line in step["code"].splitlines()))
        rel = example_rel(step)
        create_if_missing(rel, file_text(step))
        print(f"চালিয়ে দেখতে:  josna {rel}")
        warning = mark_done(PROGRESS, step["id"])
        if warning:
            print(warning)
        return 0
    if kind == "quiz":
        print(step["question"])
        if step.get("code"):
            print("\n" + "".join(f"    {line}\n" for line in step["code"].splitlines()))
        for i, c in enumerate(step["choices"], 1):
            print(f"  {bn_num(i)}) {c['text']}")
        if reply is None and sys.stdin.isatty():
            reply = input("\nআপনার উত্তরের নম্বর: ").strip()
        if reply:
            print()
            return _answer_cli(step, reply)
        print(f"\nউত্তর দিতে:  josna কোর্স {bn_num(step['id'])} --উত্তর ১")
        return 0
    print(step["task"])
    if has(flags, "--ইঙ্গিত", "--hint"):
        print("\nইঙ্গিত: " + step["hint"])
    if has(flags, "--সমাধান", "--solution"):
        print("\nএকটি সমাধান:\n\n" + step["solution"])
    rel = code_rel(step)
    made = create_if_missing(rel, file_text(step))
    print(f"\n{'ফাইল বানানো হলো' if made else 'আপনার ফাইল'}: {rel}")
    print(f"লেখা শেষ হলে:  josna কোর্স --যাচাই {rel}")
    return 0


def _check_cli(number, path) -> int:
    if path and number is None:
        number = number_in_file(path)
    if number is None:
        print("কোন ধাপ, বোঝা যায়নি। এভাবে লিখুন:  josna কোর্স --যাচাই কোর্স/ধাপ_০২.jn")
        return 2
    step = find_step(number)
    if not step or step["kind"] != "code":
        print(f"ধাপ {bn_num(number)} কোডের ধাপ নয়।")
        return 2
    path = path or code_rel(step)
    if not os.path.isfile(path):
        print(f"'{path}' ফাইলটি নেই। আগে চালান:  josna কোর্স {bn_num(number)}")
        return 2
    result = check(path, step)
    print(f"ধাপ {bn_num(number)}: {step['title']}\n")
    print_results(result["results"])
    if result["warning"]:
        print(result["warning"])
    if result["passed"] != result["total"]:
        print(f"\n{bn_num(result['total'])}টির মধ্যে {bn_num(result['passed'])}টি পাস। আবার চেষ্টা করুন।")
        print(f"সাহায্য:  josna কোর্স {bn_num(number)} --ইঙ্গিত")
        return 1
    left = overview()
    print("\nসব পরীক্ষা পাস হয়েছে।")
    print('কোর্স শেষ। সনদ বানাতে:  josna সনদ "আপনার নাম"' if left["complete"]
          else "পরের ধাপ:  josna কোর্স পরের")
    return 0


def main(args) -> int:
    args = flags_normalized(args)
    checking, path = False, None
    for flag in ("--যাচাই", "--check"):
        if flag in args:
            i = args.index(flag)
            checking = True
            if i + 1 < len(args) and args[i + 1].endswith(".jn"):
                path = args.pop(i + 1)
            args.pop(i)
    reply = take(args, "--উত্তর", "--answer")
    flags = [a for a in args if a.startswith("--")]
    rest = [a for a in args if not a.startswith("--")]
    number = None
    if rest:
        if normalize_word(rest[0]) in (normalize_word("পরের"), "next"):
            number = overview()["next"]
            if number is None:
                print('সব ধাপ শেষ। সনদ বানাতে:  josna সনদ "আপনার নাম"')
                return 0
        elif rest[0].endswith(".jn"):
            path = rest[0]
        else:
            number = practice.to_int(rest[0])
            if number is None or not find_step(number):
                print(f"'{rest[0]}' নামে কোনো ধাপ নেই। তালিকা দেখতে:  josna কোর্স")
                return 2
    if checking:
        return _check_cli(number, path)
    if number is None:
        return _print_overview()
    return _show(find_step(number), flags, reply)


# ─────────── সনদ ───────────
MONTHS = ("জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
          "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর")


def clean_name(name) -> str:
    text = " ".join(unicodedata.normalize("NFC", str(name or "")).split())
    text = "".join(ch for ch in text if ch in "\u200c\u200d" or unicodedata.category(ch)[0] != "C")
    if not text:
        raise CourseError("সনদে বসানোর জন্য আপনার নাম লিখুন।")
    if len(text) > MAX_NAME:
        raise CourseError(f"নামটি {bn_num(MAX_NAME)} অক্ষরের বেশি। একটু ছোট করে লিখুন।")
    return text


def bn_date(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{bn_num(d)} {MONTHS[m - 1]} {bn_num(y)}"


def parse_date(text: str) -> str | None:
    """সনদের তারিখ (২ জানুয়ারি ২০২৭), ২০২৭-০১-০২ বা ২/১/২০২৭ থেকে ISO তারিখ।"""
    text = unicodedata.normalize("NFC", " ".join(str(text).split())).translate(practice._BN_DIGITS)
    parts = None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        parts = (int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", text)
    if m:
        parts = (int(m[3]), int(m[2]), int(m[1]))
    m = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", text)
    months = [unicodedata.normalize("NFC", x) for x in MONTHS]
    if m and m[2] in months:
        parts = (int(m[3]), months.index(m[2]) + 1, int(m[1]))
    try:
        return datetime.date(*parts).isoformat() if parts else None
    except ValueError:
        return None


def cert_code(name: str, iso: str, version: int) -> str:
    seed = f"josna-certificate|{clean_name(name)}|{iso}|{version}"
    raw = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:10].upper()
    return f"{raw[:5]}-{raw[5:]}"


def verify(code: str, name: str, date_text: str) -> bool:
    iso = parse_date(date_text)
    if not iso:
        raise CourseError("তারিখ বোঝা যায়নি। সনদে যেভাবে আছে সেভাবে, অথবা ২০২৭-০১-০২ আকারে লিখুন।")
    code = str(code).strip().upper().translate(practice._BN_DIGITS)
    return any(cert_code(name, iso, v) == code for v in range(1, load_course()["version"] + 1))


def certificate_html(name: str, iso: str) -> str:
    """এক পাতার (A4, আড়াআড়ি) স্বয়ংসম্পূর্ণ সনদ: সবই SVG তে, বাইরের কোনো ফাইল লাগে না।"""
    course = load_course()
    name = clean_name(name)
    code = cert_code(name, iso, course["version"])
    size = round(min(17.0, 240 / (len(name) * 0.6)), 1)
    n, date, esc = bn_num(len(all_steps())), bn_date(iso), html.escape
    stars = "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in (
        (121, 29, .9), (128, 22, .55), (171, 24, .7), (177, 37, 1), (166, 45, .5), (133, 44, .45)))
    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>সনদ — {esc(name)}</title>
<style>
  @page {{ size: A4 landscape; margin: 0; }}
  html, body {{ margin: 0; padding: 0; background: #8d93ab; }}
  svg {{ display: block; margin: 0 auto; width: 100vw; max-width: 141.4vh; height: auto;
        font-family: "Noto Serif Bengali", "SolaimanLipi", "Kalpurush", "Nirmala UI", "Vrinda", serif;
        -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  p {{ font: 14px "Nirmala UI", sans-serif; color: #fff; text-align: center; margin: 8px; }}
  @media print {{ html, body {{ background: none; }} p {{ display: none; }}
                 svg {{ width: 296mm; height: 209mm; max-width: none; }} }}
</style>
</head>
<body>
<svg viewBox="0 0 297 210" role="img" aria-label="জোছনা প্রথম কোর্সের সনদ">
  <rect width="297" height="210" fill="#fdfaf1"/>
  <rect x="7" y="7" width="283" height="196" fill="none" stroke="#1e2a56" stroke-width="3.4"/>
  <rect x="11.5" y="11.5" width="274" height="187" fill="none" stroke="#b58a33" stroke-width=".7"/>
  <g fill="#b58a33">{stars}</g>
  <circle cx="148.5" cy="33" r="13" fill="#1e2a56"/>
  <path d="M152 24.2a10 10 0 1 0 5.6 14.9 8.2 8.2 0 0 1-5.6-14.9z" fill="#f4d58d"/>
  <g text-anchor="middle" fill="#1e2a56">
    <text x="148.5" y="54" font-size="6" letter-spacing=".4" fill="#8a6620">জোছনা প্রোগ্রামিং ভাষা</text>
    <text x="148.5" y="72" font-size="15" font-weight="700">সনদপত্র</text>
    <text x="148.5" y="87" font-size="5.6" fill="#454b63">এই মর্মে জানানো যাচ্ছে যে</text>
    <text x="148.5" y="108" font-size="{size}" font-weight="700">{esc(name)}</text>
    <path d="M58 114h181" stroke="#b58a33" stroke-width=".6" fill="none"/>
    <text x="148.5" y="128" font-size="6.6">“{esc(course['title'])}” এর {n}টি ধাপই শেষ করেছেন।</text>
    <text x="148.5" y="140" font-size="4.8" fill="#454b63">বিষয়: দেখানো ও চলক, ইনপুট, শর্ত, লুপ, তালিকা ও অভিধান, কাজ, ফাইল, ভুল ধরা আর ছোট প্রজেক্ট</text>
    <text x="75" y="163" font-size="6">{date}</text>
    <path d="M47 167h56" stroke="#1e2a56" stroke-width=".35" fill="none"/>
    <text x="75" y="173" font-size="4.2" fill="#454b63">তারিখ</text>
    <text x="222" y="163" font-size="6" font-family="Consolas, monospace" letter-spacing=".6">{code}</text>
    <path d="M194 167h56" stroke="#1e2a56" stroke-width=".35" fill="none"/>
    <text x="222" y="173" font-size="4.2" fill="#454b63">যাচাই কোড</text>
    <text x="148.5" y="186" font-size="3.9" fill="#454b63">এটি নিজে নিজে শেখার সনদ, শিক্ষার্থীর নিজের কম্পিউটারে তৈরি। এটি কোনো সরকারি বা শিক্ষা বোর্ডের সনদ নয়।</text>
    <text x="148.5" y="193" font-size="3.4" fill="#6b7088">কোড মিললে বোঝা যায় নাম ও তারিখ বদলানো হয়নি: josna সনদ --যাচাই {code} "নাম" তারিখ</text>
  </g>
</svg>
<p>ছাপাতে বা PDF বানাতে Ctrl+P চাপুন। কাগজ: A4, আড়াআড়ি (landscape)।</p>
</body>
</html>
"""


def make_certificate(name: str, folder: str, today: str | None = None) -> dict:
    name = clean_name(name)
    data = overview()
    if not data["complete"]:
        left = data["total"] - data["done"]
        raise CourseError(f"সনদ পেতে কোর্সের সব ধাপ শেষ করতে হবে। এখনও {bn_num(left)}টি ধাপ বাকি।")
    iso = today or datetime.date.today().isoformat()
    os.makedirs(folder, exist_ok=True)
    path = write_new(folder, f"সনদ_{safe_name(name, 'শিক্ষার্থী')}", ".html", certificate_html(name, iso))
    return {"path": path, "name": name, "date": bn_date(iso),
            "code": cert_code(name, iso, load_course()["version"])}


def certificate_main(args) -> int:
    args = flags_normalized(args)
    checking = has(args, "--যাচাই", "--verify")
    folder = take(args, "--ফোল্ডার", "--folder") or "."
    rest = [a for a in args if not a.startswith("--")]
    try:
        if checking:
            if len(rest) < 3:
                print('ব্যবহার:  josna সনদ --যাচাই কোড "নাম" তারিখ')
                return 2
            ok = verify(rest[0], rest[1], " ".join(rest[2:]))
            print("কোডটি মিলেছে: এই নাম আর তারিখের সাথেই কোডটি তৈরি।" if ok
                  else "কোডটি মেলেনি। নাম, তারিখ বা কোডের কোথাও অমিল আছে।")
            print("মনে রাখুন: এতে শুধু বোঝা যায় লেখা বদলানো হয়েছে কিনা। কোর্সটি কে কীভাবে শেষ করেছে তা প্রমাণ হয় না।")
            return 0 if ok else 1
        name = " ".join(rest)
        if not name:
            data = overview()
            if not data["complete"]:
                return _print_left(data)
            if not sys.stdin.isatty():
                print('ব্যবহার:  josna সনদ "আপনার নাম"')
                return 2
            name = input("সনদে কোন নাম লিখব? ")
        data = overview()
        if not data["complete"]:
            return _print_left(data)
        result = make_certificate(name, folder)
    except CourseError as e:
        print(e)
        return 2
    except OSError as e:
        print(f"সনদের ফাইল লেখা যায়নি: {e}")
        return 2
    print(f"সনদ তৈরি হলো: {result['path']}")
    print(f"তারিখ: {result['date']}    যাচাই কোড: {result['code']}")
    print("ফাইলটি ব্রাউজারে খুলে Ctrl+P দিয়ে ছাপান বা PDF বানান।")
    return 0


def _print_left(data: dict) -> int:
    print(f"সনদ পেতে আরও {bn_num(data['total'] - data['done'])}টি ধাপ বাকি:\n")
    for unit in data["units"]:
        left = [bn_num(s["id"]) for s in unit["steps"] if not s["done"]]
        if left:
            print(f"  {unit['title']}: ধাপ {', '.join(left)}")
    print("\nপরের ধাপটি খুলতে:  josna কোর্স পরের")
    return 1
