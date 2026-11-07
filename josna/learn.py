"""`josna শেখো` (বা `josna learn`): বাংলায় প্রোগ্রামিং আর এআই শেখার পাঠ।

    josna শেখো            সব পাঠের তালিকা
    josna শেখো ৫          পাঠ ৫ এর ব্যাখ্যা, কোড আর ফলাফল
    josna শেখো ৫ --কপি    পাঠ ৫ এর ফাইল এই ফোল্ডারে কপি (নিজে বদলে চালানোর জন্য)
"""

from __future__ import annotations

import builtins
import importlib.util
import os
import shutil
import sys

from .errors import bn_num, format_error
from .files import read_source
from .runtime import setup
from .translator import compile_source

LESSON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lessons")

_PIP = {"scikit-learn": "sklearn"}


class Lesson:
    def __init__(self, number: int, path: str):
        self.number = number
        self.path = path
        self.source = read_source(path)
        header = []
        for line in self.source.splitlines():
            if not line.startswith("#"):
                break
            header.append(line[1:].strip() if len(line) > 1 else "")
        first = header[0] if header else f"পাঠ {number}"
        self.title = first.split(":", 1)[1].strip() if ":" in first else first
        self.requires = []
        body = []
        for line in header[1:]:
            if line.startswith("দরকার:"):
                self.requires = line.split(":", 1)[1].split()
            else:
                body.append(line)
        self.explanation = "\n".join(body).strip()

    def missing(self):
        return [pkg for pkg in self.requires if importlib.util.find_spec(_PIP.get(pkg, pkg)) is None]


def lessons():
    found = []
    for name in sorted(os.listdir(LESSON_DIR)):
        if name.endswith(".jn") and name[:2].isdigit():
            found.append(Lesson(int(name[:2]), os.path.join(LESSON_DIR, name)))
    return found


def _list():
    print("জোছনা পাঠশালা — বাংলায় প্রোগ্রামিং আর এআই শেখা\n")
    for lesson in lessons():
        need = f"  (দরকার: {', '.join(lesson.requires)})" if lesson.requires else ""
        mark = "  ⚠ লাইব্রেরি ইনস্টল নেই" if lesson.missing() else ""
        print(f"  {bn_num(lesson.number):>3}. {lesson.title}{need}{mark}")
    print("\nএকটি পাঠ চালাতে:      josna শেখো ১")
    print("নিজে বদলে দেখতে:     josna শেখো ১ --কপি   (ফাইলটি এই ফোল্ডারে আসবে)")
    return 0


def _run(lesson: Lesson, show_code: bool) -> int:
    line = "═" * 64
    print(line)
    print(f"পাঠ {bn_num(lesson.number)}: {lesson.title}")
    print(line)
    if lesson.explanation:
        print(lesson.explanation + "\n")

    missing = lesson.missing()
    if missing:
        print("এই পাঠের জন্য লাইব্রেরি দরকার। ইনস্টল করুন:")
        print(f"    pip install {' '.join(missing)}")
        return 1

    if show_code:
        print("── কোড " + "─" * 57)
        code_lines = lesson.source.splitlines()
        start = next((i for i, l in enumerate(code_lines) if not l.startswith("#")), 0)
        for number, text in enumerate(code_lines[start:], start + 1):
            if text.strip() or number > start + 1:
                print(f"{bn_num(number):>4} │ {text}")
        print()

    print("── ফলাফল " + "─" * 55)
    namespace = {"__name__": "__main__", "__file__": lesson.path, "__builtins__": builtins}
    try:
        exec(compile_source(lesson.source, lesson.path), namespace)
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        sys.stderr.write(format_error(e, e.__traceback__))
        return 1
    print("\n" + line)
    total = len(lessons())
    if lesson.number < total:
        print(f"পরের পাঠ:  josna শেখো {bn_num(lesson.number + 1)}")
    else:
        print("অভিনন্দন! সব পাঠ শেষ। এবার josna new দিয়ে নিজের প্রোজেক্ট বানাও।")
    return 0


def run_learn(args) -> int:
    setup()
    flags = {a for a in args if a.startswith("--")}
    rest = [a for a in args if not a.startswith("--")]
    if not rest:
        return _list()
    try:
        number = int(rest[0])  # int() বাংলা অঙ্কও বোঝে
    except ValueError:
        print(f"ত্রুটি: '{rest[0]}' পাঠের নম্বর নয়। তালিকা দেখতে:  josna শেখো")
        return 2
    by_number = {lesson.number: lesson for lesson in lessons()}
    lesson = by_number.get(number)
    if lesson is None:
        print(f"ত্রুটি: পাঠ {bn_num(number)} নেই। পাঠ আছে ১ থেকে {bn_num(len(by_number))} পর্যন্ত।")
        return 2

    if flags & {"--কপি", "--copy"}:
        target = f"পাঠ_{bn_num(number)}.jn"
        if os.path.exists(target):
            print(f"ত্রুটি: '{target}' আগে থেকেই আছে।")
            return 2
        shutil.copy(lesson.path, target)
        print(f"কপি হয়েছে: {target}")
        print(f"বদলে চালাও:  josna {target}")
        return 0
    return _run(lesson, show_code=not (flags & {"--শুধু-ফল", "--no-code"}))
