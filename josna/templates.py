"""`josna new`: নতুন প্রোজেক্ট, চাইলে তৈরি নমুনা থেকে।

    josna new আমার_প্রোজেক্ট                 খালি প্রোজেক্ট
    josna new আমার_খেলা --নমুনা খেলা          তৈরি নমুনা থেকে (--template ও চলে)
    josna new --তালিকা [--json]              কোন কোন নমুনা আছে (--list ও চলে)

নমুনাগুলো থাকে josna/templates/<নাম>/ ফোল্ডারে, পরিচয় লেখা list.json এ।
"""

from __future__ import annotations

import json
import os
import sys
import unicodedata

from . import scaffold

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
MAIN_FILE = "main.jn"
_PUBLIC = ("id", "title", "about", "needs")

_USAGE = """ব্যবহার:
  josna new প্রোজেক্টের_নাম
  josna new প্রোজেক্টের_নাম --নমুনা নমুনার_নাম
  josna new --তালিকা"""


def _key(name: str) -> str:
    # কিবোর্ডভেদে একই বাংলা অক্ষর দুভাবে লেখা হতে পারে, তাই NFC করে মেলানো
    return unicodedata.normalize("NFC", name.strip()).casefold()


def _catalogue() -> list:
    with open(os.path.join(HERE, "list.json"), encoding="utf-8-sig") as fh:
        return json.load(fh)


def templates() -> list:
    """সব নমুনার পরিচয়: id, title, about, needs।"""
    return [{k: item[k] for k in _PUBLIC} for item in _catalogue()]


def find(name: str):
    """id বা ইংরেজি ডাকনাম দিয়ে নমুনা খোঁজা; না পেলে None।"""
    wanted = _key(name or "")
    for item in _catalogue():
        if wanted in [_key(item["id"])] + [_key(a) for a in item.get("aliases", [])]:
            return {k: item[k] for k in _PUBLIC}
    return None


def _template_files(template_id: str) -> dict:
    """নমুনা ফোল্ডারের ফাইলগুলো: {আপেক্ষিক পথ: লেখা}।"""
    base = os.path.join(HERE, template_id)
    files = {}
    for folder, dirs, names in os.walk(base):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in sorted(names):
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8-sig") as fh:
                files[os.path.relpath(path, base)] = fh.read()
    return files


def create(template_id: str, dest: str) -> list:
    """dest নামের নতুন ফোল্ডারে নমুনাটি বানায়; কোন কোন ফাইল হলো, ফেরত দেয়।

    dest আগে থেকে থাকলে FileExistsError — ব্যবহারকারীর কিছুতে হাত দেওয়া হয় না।
    """
    item = find(template_id)
    if item is None:
        raise ValueError(f"'{template_id}' নামে কোনো নমুনা নেই।")
    files = {**scaffold.common_files(), **_template_files(item["id"])}
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    os.mkdir(dest)
    scaffold.write_files(dest, files)
    return sorted(files)


def _show_list(as_json: bool) -> int:
    items = templates()
    if as_json:
        print(json.dumps(items, ensure_ascii=False))
        return 0
    print("তৈরি নমুনা:")
    for item in items:
        print(f"\n  {item['id']}  ({item['title']})")
        print(f"      {item['about']}")
        print(f"      দরকার: {item['needs']}")
    print("\nবানাতে লিখুন:  josna new প্রোজেক্টের_নাম --নমুনা খেলা")
    return 0


def _error(message: str) -> int:
    sys.stderr.write(f"ত্রুটি: {message}\n")
    return 2


def run_new(args) -> int:
    names, template, listing, as_json = [], None, False, False
    rest = iter(args)
    for arg in rest:
        option, _, value = arg.partition("=")
        if option in ("--নমুনা", "--template"):
            template = value or next(rest, "")
        elif arg in ("--তালিকা", "--list"):
            listing = True
        elif arg == "--json":
            as_json = True
        elif arg.startswith("-"):
            return _error(f"অচেনা বিকল্প {arg}\n{_USAGE}")
        else:
            names.append(arg)
    if listing:
        return _show_list(as_json)
    if len(names) != 1 or not names[0].strip():
        return _error("প্রোজেক্টের নাম দিন, যেমন:  josna new আমার_প্রোজেক্ট\n" + _USAGE)
    name = names[0]
    if template is None:
        return scaffold.new_project(name)
    item = find(template)
    if item is None:
        return _error(f"'{template}' নামে কোনো নমুনা নেই। তালিকা দেখতে লিখুন:  josna new --তালিকা")
    try:
        create(item["id"], name)
    except FileExistsError:
        return _error(f"'{name}' নামে ফাইল বা ফোল্ডার আগে থেকেই আছে। অন্য নাম দিন।")
    except OSError as e:
        return _error(f"ফোল্ডার বানানো যায়নি: {e}")
    print(f"'{item['title']}' নমুনা থেকে প্রোজেক্ট তৈরি হয়েছে: {name}")
    print(f"  cd {name}")
    print(f"  josna {MAIN_FILE}")
    print(f"দরকার: {item['needs']}। বিস্তারিত পড়ুন README.md ফাইলে।")
    return 0
