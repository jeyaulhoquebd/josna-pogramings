"""এসএসসি/এইচএসসি আইসিটির অনুশীলন (প্রশ্নগুলো জোছনার জন্য নতুন লেখা, বোর্ডের প্রশ্ন নয়)।

    josna আইসিটি                          সব প্রশ্ন, শ্রেণি আর অধ্যায় ধরে
    josna আইসিটি ৫                        প্রশ্ন ৫ (কোডের প্রশ্নে আইসিটি/প্রশ্ন_০৫.jn বানায়)
    josna আইসিটি ৫ --উত্তর খ              বহুনির্বাচনী প্রশ্নের উত্তর (ক/খ/গ/ঘ বা ১–৪)
    josna আইসিটি ৫ --ইঙ্গিত / --সমাধান      কোডের প্রশ্নে সাহায্য
    josna আইসিটি --যাচাই [ফাইল]            কোডের সমাধান পরীক্ষা
    josna আইসিটি পরীক্ষা [এসএসসি|এইচএসসি]     ১০টি প্রশ্নের নমুনা পরীক্ষা

সংখ্যা রূপান্তর আর সত্যক সারণির উত্তরগুলো পরীক্ষার কোডে (tests/test_ict.py) হিসাব করে মেলানো হয়।
"""

from __future__ import annotations

import functools
import json
import os
import random
import re
import sys

from . import course, practice
from .errors import bn_num
from .keywords import normalize_word

HERE = os.path.dirname(os.path.abspath(__file__))
QUESTIONS = os.path.join(HERE, "ict.json")
FOLDER = "আইসিটি"
PROGRESS = "ict_progress.json"
CLASSES = ("এসএসসি", "এইচএসসি")
LABELS = "কখগঘ"
MOCK_SIZE = 10


@functools.lru_cache(maxsize=1)
def load() -> list:
    with open(QUESTIONS, encoding="utf-8-sig") as fh:
        return json.load(fh)["questions"]


def find(number) -> dict | None:
    return next((q for q in load() if q["id"] == number), None)


def title_of(q: dict) -> str:
    if q["type"] == "code":
        return q["title"]
    text = q["question"]
    return text if len(text) <= 60 else text[:58].rstrip() + "…"


def listing() -> dict:
    done, warning = course.done_ids(PROGRESS)
    items = [{"id": q["id"], "class": q["class"], "chapter": q["chapter"], "type": q["type"],
              "title": title_of(q), "done": str(q["id"]) in done} for q in load()]
    return {"items": items, "classes": list(CLASSES), "warning": warning}


def public(q: dict) -> dict:
    """উত্তর, ব্যাখ্যা আর সমাধান ছাড়া প্রশ্ন (পর্দায় দেখানোর জন্য)।"""
    hidden = ("answer", "explain", "check", "solution", "tests")
    return {k: v for k, v in q.items() if k not in hidden}


def parse_choice(text) -> int:
    """"খ", "২", "2" বা "b" থেকে বিকল্পের সূচক; না বুঝলে -1।"""
    text = normalize_word(str(text).strip().strip(").।"))
    if text and len(text) == 1 and text in LABELS:
        return LABELS.index(text)
    if len(text) == 1 and text.lower() in "abcd":
        return "abcd".index(text.lower())
    number = practice.to_int(text)
    return number - 1 if number else -1


def answer(q: dict, choice: int) -> dict:
    if q["type"] != "mcq" or not 0 <= choice < len(q["choices"]):
        raise course.CourseError("উত্তরটি ঠিক নয়। ক, খ, গ বা ঘ দিন।")
    right = choice == q["answer"]
    warning = course.mark_done(PROGRESS, q["id"]) if right else ""
    return {"correct": right, "answer": q["answer"], "explain": q["explain"], "warning": warning}


def code_rel(q: dict) -> str:
    return f"{FOLDER}/প্রশ্ন_{bn_num(str(q['id']).zfill(2))}.jn"


def file_text(q: dict) -> str:
    lines = [f"# আইসিটি প্রশ্ন {bn_num(q['id'])}: {q['title']}", "#", *course.comment_lines(q["task"])]
    if q.get("c"):
        lines += ["#", "# সি প্রোগ্রামটি:", *[f"#   {line}" for line in q["c"].splitlines()]]
    lines += ["#", f"# যাচাই:  josna আইসিটি --যাচাই {code_rel(q)}", "", ""]
    return "\n".join(lines) + q["starter"]


def number_in_file(path: str):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            first = fh.readline(500)
    except (OSError, UnicodeDecodeError):
        return None
    m = re.match(r"#\s*আইসিটি প্রশ্ন\s*([০-৯0-9]+)", first)
    return practice.to_int(m.group(1)) if m else None


def check(path: str, q: dict) -> dict:
    results = practice.grade(path, q, exact=True)
    passed = sum(1 for r in results if r["ok"])
    warning = course.mark_done(PROGRESS, q["id"]) if passed == len(results) else ""
    return {"id": q["id"], "title": q["title"], "passed": passed, "total": len(results),
            "results": results, "warning": warning}


# ─────────── নমুনা পরীক্ষা ───────────
def mock(klass: str | None = None, count: int = MOCK_SIZE, rng=None) -> list:
    pool = [q for q in load() if q["type"] == "mcq" and (klass not in CLASSES or q["class"] == klass)]
    return (rng or random).sample(pool, min(count, len(pool)))


def score(answers: dict) -> dict:
    """answers: {প্রশ্নের নম্বর: বিকল্পের সূচক বা None}। ভুলগুলোর ঠিক উত্তর আর ব্যাখ্যা ফেরত দেয়।"""
    right, wrong = 0, []
    for number, chosen in answers.items():
        q = find(practice.to_int(number))
        if not q or q["type"] != "mcq":
            raise course.CourseError("পরীক্ষার প্রশ্ন মেলেনি। নতুন করে পরীক্ষা শুরু করুন।")
        if chosen == q["answer"]:
            right += 1
            continue
        picked = q["choices"][chosen] if isinstance(chosen, int) and 0 <= chosen < len(q["choices"]) else ""
        wrong.append({"id": q["id"], "question": q["question"], "code": q.get("c") or q.get("josna") or "",
                      "chosen": picked, "right": q["choices"][q["answer"]], "explain": q["explain"]})
    return {"score": right, "total": len(answers), "wrong": wrong}


# ─────────── কমান্ড ───────────
def _block(label: str, text: str) -> None:
    print(f"  {label}:")
    for line in text.splitlines():
        print(f"    {line}")


def _print_question(q: dict, number: str) -> None:
    print(f"{number}. {q['question'] if q['type'] == 'mcq' else q['title']}")
    if q.get("c"):
        _block("সি", q["c"])
    if q.get("josna") and q["type"] == "mcq":
        _block("জোছনা", q["josna"])
    for i, choice in enumerate(q.get("choices", ())):
        print(f"    {LABELS[i]}) {choice}")


def _list() -> int:
    data = listing()
    if data["warning"]:
        print(data["warning"] + "\n")
    print("জোছনা আইসিটি অনুশীলন (প্রশ্নগুলো অনুশীলনের জন্য লেখা, বোর্ডের প্রশ্ন নয়)")
    last = None
    for it in data["items"]:
        group = (it["class"], it["chapter"])
        if group != last:
            print(f"\n{it['class']} — {it['chapter']}")
            last = group
        kind = "  [কোড]" if it["type"] == "code" else ""
        print(f"  {'✓' if it['done'] else ' '} {bn_num(it['id']):>2}. {it['title']}{kind}")
    print("\nপ্রশ্ন খুলতে:  josna আইসিটি ১        নমুনা পরীক্ষা:  josna আইসিটি পরীক্ষা")
    return 0


def _mock_cli(klass) -> int:
    questions = mock(klass)
    print(f"নমুনা পরীক্ষা: {bn_num(len(questions))}টি প্রশ্ন। না জানলে Enter চাপুন।\n")
    answers = {}
    try:
        for i, q in enumerate(questions, 1):
            _print_question(q, bn_num(i))
            chosen = parse_choice(input("  আপনার উত্তর: "))
            answers[q["id"]] = chosen if 0 <= chosen < len(q["choices"]) else None
            print()
    except EOFError:
        print("\nপরীক্ষা মাঝপথে বন্ধ হলো।")
        if not answers:
            return 1
    result = score(answers)
    print(f"ফল: {bn_num(result['total'])}টির মধ্যে {bn_num(result['score'])}টি ঠিক।")
    for item in result["wrong"]:
        print(f"\n• {item['question']}")
        if item["code"]:
            _block("কোড", item["code"])
        print(f"  আপনার উত্তর: {item['chosen'] or 'দেননি'}\n  ঠিক উত্তর: {item['right']}\n  {item['explain']}")
    return 0


def _show(q: dict, args: list, reply) -> int:
    print(f"{q['class']} — {q['chapter']}\n")
    _print_question(q, bn_num(q["id"]))
    if q["type"] == "mcq":
        if reply is None and sys.stdin.isatty():
            reply = input("\nআপনার উত্তর (ক/খ/গ/ঘ): ").strip()
        if not reply:
            print(f"\nউত্তর দিতে:  josna আইসিটি {bn_num(q['id'])} --উত্তর ক")
            return 0
        try:
            result = answer(q, parse_choice(reply))
        except course.CourseError as e:
            print(e)
            return 2
        print("\n" + ("ঠিক হয়েছে। " if result["correct"]
                      else f"ঠিক হয়নি। সঠিক উত্তর {LABELS[result['answer']]}। ") + result["explain"])
        if result["warning"]:
            print(result["warning"])
        return 0 if result["correct"] else 1
    print("\n" + q["task"])
    if course.has(args, "--ইঙ্গিত", "--hint"):
        print("\nইঙ্গিত: " + q["hint"])
    if course.has(args, "--সমাধান", "--solution"):
        print("\nএকটি সমাধান:\n\n" + q["solution"])
    rel = code_rel(q)
    made = course.create_if_missing(rel, file_text(q))
    print(f"\n{'ফাইল বানানো হলো' if made else 'আপনার ফাইল'}: {rel}")
    print(f"লেখা শেষ হলে:  josna আইসিটি --যাচাই {rel}")
    return 0


def _check_cli(number, path) -> int:
    if path and number is None:
        number = number_in_file(path)
    q = find(number) if number is not None else None
    if not q or q["type"] != "code":
        print("কোন কোডের প্রশ্ন, বোঝা যায়নি। এভাবে লিখুন:  josna আইসিটি --যাচাই আইসিটি/প্রশ্ন_১১.jn")
        return 2
    path = path or code_rel(q)
    if not os.path.isfile(path):
        print(f"'{path}' ফাইলটি নেই। আগে চালান:  josna আইসিটি {bn_num(q['id'])}")
        return 2
    result = check(path, q)
    print(f"প্রশ্ন {bn_num(q['id'])}: {q['title']}\n")
    course.print_results(result["results"])
    if result["warning"]:
        print(result["warning"])
    if result["passed"] != result["total"]:
        print(f"\n{bn_num(result['total'])}টির মধ্যে {bn_num(result['passed'])}টি পাস। আবার চেষ্টা করুন।")
        return 1
    print("\nসব পরীক্ষা পাস হয়েছে।")
    return 0


def main(args) -> int:
    args = course.flags_normalized(args)
    checking, path = False, None
    for flag in ("--যাচাই", "--check"):
        if flag in args:
            i = args.index(flag)
            checking = True
            if i + 1 < len(args) and args[i + 1].endswith(".jn"):
                path = args.pop(i + 1)
            args.pop(i)
    reply = course.take(args, "--উত্তর", "--answer")
    rest = [a for a in args if not a.startswith("--")]
    flags = [a for a in args if a.startswith("--")]
    number = None
    if rest:
        word = normalize_word(rest[0])
        if word in (normalize_word("পরীক্ষা"), "test", "mock"):
            klass = normalize_word(rest[1]) if len(rest) > 1 else None
            if klass is not None and klass not in CLASSES:
                print("শ্রেণি হিসেবে এসএসসি বা এইচএসসি লিখুন।")
                return 2
            return _mock_cli(klass)
        if rest[0].endswith(".jn"):
            path = rest[0]
        else:
            number = practice.to_int(rest[0])
            if number is None or not find(number):
                print(f"'{rest[0]}' নামে কোনো প্রশ্ন নেই। তালিকা দেখতে:  josna আইসিটি")
                return 2
    if checking:
        return _check_cli(number, path)
    if number is None:
        return _list()
    return _show(find(number), flags, reply)
