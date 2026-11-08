"""জোছনা এডিটরের (josna ide) জন্য বাইরের ফাইল জোগাড়।

চালান (জোছনার মূল ফোল্ডার থেকে):  python tools/build_ide.py

যা করে:
  ১. tools/ide_vendor এ Monaco এডিটর (VS Code এর এডিটর) নামানো থাকলে তার দরকারি অংশটুকু
     josna/ide/static/vs এ কপি করা। অন্য ভাষার কর্মী (TypeScript, CSS, HTML, JSON) আর
     অনুবাদ বাদ, তাই ১৪ MB থেকে প্রায় ৫ MB।
  ২. জোছনার কিওয়ার্ড আর বিল্ট-ইন নাম দিয়ে রং করার তালিকা josna/ide/static/josna-words.js
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
VENDOR = os.path.join(ROOT, "tools", "ide_vendor")
MONACO_VERSION = "0.52.2"
STATIC = os.path.join(ROOT, "josna", "ide", "static")


def ensure_monaco() -> str:
    src = os.path.join(VENDOR, "node_modules", "monaco-editor", "min", "vs")
    if not os.path.isdir(src):
        npm = shutil.which("npm") or shutil.which("npm.cmd")
        if not npm:
            raise SystemExit("Monaco নামাতে Node.js (npm) লাগে")
        os.makedirs(VENDOR, exist_ok=True)
        if not os.path.isfile(os.path.join(VENDOR, "package.json")):
            with open(os.path.join(VENDOR, "package.json"), "w", encoding="utf-8") as fh:
                fh.write('{"name": "josna-ide-vendor", "private": true}\n')
        subprocess.run([npm, "install", f"monaco-editor@{MONACO_VERSION}", "--no-audit", "--no-fund"],
                       cwd=VENDOR, check=True)
    return src


def copy_monaco(src: str) -> None:
    dest = os.path.join(STATIC, "vs")
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    skip_dirs = {os.path.join(src, "language")}

    def ignore(folder, names):
        out = []
        for n in names:
            full = os.path.join(folder, n)
            if full in skip_dirs or (folder == src and n.startswith("nls.messages.")):
                out.append(n)
        return out

    shutil.copytree(src, dest, ignore=ignore)
    total = sum(os.path.getsize(os.path.join(b, f)) for b, _, fs in os.walk(dest) for f in fs)
    print(f"Monaco {MONACO_VERSION} কপি হলো: {total / 1024 / 1024:.1f} MB")


def write_words() -> None:
    from josna.builtins_bn import BN_BUILTINS
    from josna.keywords import ALIASES, KEYWORDS
    from josna import __version__
    consts = ["সত্য", "মিথ্যা", "কিছুনা"]
    words = {
        "version": __version__,
        "keywords": sorted(k for k in KEYWORDS if k not in consts),
        "constants": consts,
        "builtins": sorted(BN_BUILTINS),
        "methods": sorted(k for k in ALIASES if not k.startswith("__")),
    }
    with open(os.path.join(STATIC, "josna-words.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("window.JOSNA_WORDS = " + json.dumps(words, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("josna-words.js লেখা হলো")


if __name__ == "__main__":
    os.makedirs(STATIC, exist_ok=True)
    copy_monaco(ensure_monaco())
    write_words()
