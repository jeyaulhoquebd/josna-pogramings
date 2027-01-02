"""জোছনার ডাউনলোড ওয়েবসাইট বানানো।

চালান (জোছনার মূল ফোল্ডার থেকে):  python website/build.py

যা হয়:
  ১. installer/dist থেকে সর্বশেষ JosnaSetup-<সংস্করণ>.exe নিয়ে website/downloads এ রাখা
     (না থাকলে আগে tools/build_installer.py চালিয়ে বানানো)
  ২. ফাইলের মাপ আর SHA-256 (নিরাপত্তা যাচাইয়ের জন্য) বের করা
  ৩. src/ এর পাতাগুলো (index, download, playground, learn, book) এ মাথা/পা জুড়ে, {{...}} ভরে,
     অনুবাদ (src/i18n/*.json) মিলিয়ে website/ এ রাখা
  ৪. লোগো আর আইকন assets এ কপি
  ৫. Tailwind দিয়ে assets/styles.css বানানো (Node.js এর npx লাগে)

ফল: website/ ফোল্ডারটি যেকোনো স্ট্যাটিক হোস্টে (Cloudflare Pages, Netlify)
সরাসরি তুলে দেওয়া যায়। বিস্তারিত: website/README.md
"""

from __future__ import annotations

import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


def version() -> str:
    scope = {}
    with open(os.path.join(ROOT, "josna", "_version.py"), encoding="utf-8") as fh:
        exec(fh.read(), scope)
    return scope["__version__"]


def find_installer(ver: str) -> str:
    path = os.path.join(ROOT, "installer", "dist", f"JosnaSetup-{ver}.exe")
    if not os.path.isfile(path):
        if os.name != "nt":
            raise SystemExit(f"{path} নেই। ইনস্টলার শুধু Windows এ বানানো যায়: python tools/build_installer.py")
        print("ইনস্টলার নেই, আগে বানানো হচ্ছে…")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_installer.py")], check=True)
    return path


def bangla_date(when: datetime.date) -> str:
    return f"{when.day} {MONTHS[when.month - 1]} {when.year}".translate(BN_DIGITS)


def build_editor(ver: str) -> None:
    """খেলার মাঠের ইঞ্জিন tools/site_template.html থেকে নিয়ে assets/editor.js বানানো,
    আর জোছনার ফাইল ও শব্দকোষ assets/josna-data.json এ রাখা (ব্রাউজারের পাইথনের জন্য)।"""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from build_site import collect  # noqa: E402

    with open(os.path.join(ROOT, "tools", "site_template.html"), encoding="utf-8") as fh:
        template = fh.read()

    def segment(start: str, end: str) -> str:
        i = template.index(start)
        return template[i:template.index(end, i)]

    engine = "".join([
        segment("  // ── বাংলা কোডের রং ──", "  // ── পাতা বদল"),
        segment("  // ── খেলার মাঠের এডিটর ──", "  const options = [];"),
        segment("  // ── ফলাফল: সাধারণ লেখা", "  // ── ব্রাউজারে পাইথন"),
        segment("  // ── ব্রাউজারে পাইথন", "})();"),
    ])
    # খেলার মাঠ পাতায় পাইথন সাথে সাথে লোড হয়; ওয়েবসাইটে শুধু জানালাটি চোখে পড়লে
    for line in ('  if ((location.hash || "#khela") === "#khela") startChecker();\n',
                 '  window.addEventListener("hashchange", () => { if (location.hash === "#khela") startChecker(); });\n'):
        if line not in engine:
            raise SystemExit("খেলার মাঠের ইঞ্জিনে প্রত্যাশিত লাইন পাওয়া যায়নি: " + line.strip())
        engine = engine.replace(line, "")
    engine = "\n".join("    " + l if l else l for l in engine.split("\n"))  # start() এর ভিতরে বসানোর জন্য

    with open(os.path.join(HERE, "src", "editor-shell.js"), encoding="utf-8") as fh:
        shell = fh.read()
    with open(os.path.join(HERE, "assets", "editor.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(shell.replace("    /*__ENGINE__*/", engine))

    # .js হিসেবে রাখা হয় (fetch নয়), যাতে index.html সরাসরি ডাবল-ক্লিক করে খুললেও কাজ করে।
    # শব্দকোষ ছোট, পাতার সাথে আসে; জোছনার ফাইলগুলো বড়, শুধু কোড চালানোর সময় আসে।
    data, _logo = collect()
    words = {k: data[k] for k in ("version", "keywords", "builtins", "methods", "modules", "hl_keywords", "hl_builtins")}
    for name, var, value in (("josna-words.js", "JOSNA_WORDS", words), ("josna-files.js", "JOSNA_FILES", data["files"])):
        with open(os.path.join(HERE, "assets", name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(f"window.{var} = " + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + ";\n")
    old_json = os.path.join(HERE, "assets", "josna-data.json")
    if os.path.exists(old_json):
        os.remove(old_json)


BOOK_PDF = os.path.join(ROOT, "book", "out", "এআই-এর-যুগে-জোছনা-প্রোগ্রামিং.pdf")
BOOK_TOC = os.path.join(ROOT, "book", "out", "book_toc.json")


def build_book() -> tuple[int, str]:
    """বই অনলাইনে শুধু পড়ার জন্য: PDF টা ওয়েবসাইটে রাখা হয় না।
    প্রতিটি পাতা ছবি (JPEG) করে, একটা চাবি দিয়ে XOR করে, .js ফাইলে রাখা হয়।
    ফাইলগুলো সরাসরি খুললে বা নামালে শুধু অর্থহীন লেখা পাওয়া যায়; পাতাটি
    (assets/reader.js) সেগুলো খুলে canvas এ আঁকে। ফেরত দেয় মোট পৃষ্ঠা সংখ্যা।"""
    import base64
    import tempfile

    if not (os.path.isfile(BOOK_PDF) and os.path.isfile(BOOK_TOC)):
        print("সতর্কতা: বইয়ের PDF/সূচিপত্র নেই, আগে চালান: python book/build_book.py")
        return 0, "none"
    with open(BOOK_TOC, encoding="utf-8") as fh:
        meta = json.load(fh)
    with open(BOOK_PDF, "rb") as fh:
        pdf_bytes = fh.read()
    stamp = hashlib.sha256(pdf_bytes).hexdigest()[:10]
    # চাবি বই থেকেই আসে: একই বই মানে একই ফাইল, তাই ব্রাউজারের ক্যাশ কখনো বেমানান হয় না
    key = hashlib.sha256(b"josna-book:" + pdf_bytes).digest()

    book_dir = os.path.join(HERE, "book")
    if os.path.isdir(book_dir):
        shutil.rmtree(book_dir)  # এই ফোল্ডারটা পুরোটাই build.py বানায়
    out_dir = os.path.join(book_dir, stamp)
    os.makedirs(out_dir)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=80", "-scale-to-x", "1100", "-scale-to-y", "-1",
                        BOOK_PDF, os.path.join(tmp, "p")], check=True)
        files = sorted(glob.glob(os.path.join(tmp, "p-*.jpg")))
        with open(files[0], "rb") as fh:
            head = fh.read()
        # প্রথম পাতার মাপ (JPEG এর SOF অংশ থেকে)
        i = 2
        while head[i + 1] not in (0xC0, 0xC2):
            i += 2 + int.from_bytes(head[i + 2:i + 4], "big")
        height, width = int.from_bytes(head[i + 5:i + 7], "big"), int.from_bytes(head[i + 7:i + 9], "big")
        for no, path in enumerate(files, start=1):
            with open(path, "rb") as fh:
                data = fh.read()
            pad = (key * (len(data) // len(key) + 1))[:len(data)]
            mixed = (int.from_bytes(data, "big") ^ int.from_bytes(pad, "big")).to_bytes(len(data), "big")
            with open(os.path.join(out_dir, f"p{no:03d}.js"), "w", encoding="ascii", newline="\n") as fh:
                fh.write(f'JB({no},"{base64.b64encode(mixed).decode()}");\n')
        # প্রথম পাতের (কভার) ছোট ছবি, মূল পাতার "বই" অংশের জন্য
        subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=85", "-scale-to-x", "560", "-scale-to-y", "-1",
                        "-f", "1", "-l", "1", "-singlefile", BOOK_PDF, os.path.join(HERE, "assets", "book-cover")], check=True)
    info = {"title": meta["title"], "author": meta["author"], "pages": len(files), "w": width, "h": height,
            "dir": "book/" + stamp, "k": base64.b64encode(key).decode(), "toc": meta["toc"]}
    with open(os.path.join(HERE, "assets", "book-data.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("window.JOSNA_BOOK = " + json.dumps(info, ensure_ascii=False, separators=(",", ":")) + ";\n")
    total = sum(os.path.getsize(os.path.join(out_dir, f)) for f in os.listdir(out_dir)) / 1024 / 1024
    print(f"বই: {len(files)} পৃষ্ঠা, {total:.1f} MB (book/{stamp})")
    return len(files), stamp


def build_css() -> None:
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        print("সতর্কতা: Node.js (npx) পাওয়া যায়নি, তাই assets/styles.css নতুন করে বানানো হলো না।")
        return
    subprocess.run([npx, "--yes", "tailwindcss@3.4.17", "-c", "tailwind.config.js", "-i", "src/input.css",
                    "-o", "assets/styles.css", "--minify"], check=True, cwd=HERE)


def _mb(path: str) -> str:
    return (f"{os.path.getsize(path) / 1024 / 1024:.1f} MB" if os.path.getsize(path) > 1024 * 1024
            else f"{os.path.getsize(path) / 1024:.0f} KB").translate(BN_DIGITS)


def build_other_downloads(ver: str, downloads: str) -> dict:
    """Windows ছাড়া বাকি সবার জন্য: পাইথন প্যাকেজ (wheel), VS Code এক্সটেনশন আর Linux/macOS এর install.sh।"""
    site = "https://josna.pages.dev/"
    # ১. পাইথন প্যাকেজ — pip install আর install.sh দুটোই এটা নামায়
    for old in glob.glob(os.path.join(downloads, "josna-*.whl")):
        os.remove(old)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", downloads, ROOT], check=True)
    wheel = glob.glob(os.path.join(downloads, f"josna-{ver}-*.whl"))[0]
    # ২. VS Code এক্সটেনশন: ওয়েবসাইট থেকে আর নামানো হয় না — Marketplace থেকে বসে (শুধু সংস্করণটা দেখানো)
    with open(os.path.join(ROOT, "editors", "vscode", "package.json"), encoding="utf-8") as fh:
        ext_ver = json.load(fh)["version"]
    for old in glob.glob(os.path.join(downloads, "josna-language-*.vsix")):
        os.remove(old)
    # ৩. Linux / macOS:  curl -fsSL https://josna.pages.dev/install.sh | bash
    with open(os.path.join(ROOT, "installer", "install.sh"), encoding="utf-8") as fh:
        script = fh.read().replace("__JOSNA_WHEEL_URL__", site + "downloads/" + os.path.basename(wheel))
    # install.sh নামানো প্যাকেজের SHA-256 মিলিয়ে তবে বসায়
    with open(wheel, "rb") as fh:
        script = script.replace("__JOSNA_WHEEL_SHA256__", hashlib.sha256(fh.read()).hexdigest())
    with open(os.path.join(HERE, "install.sh"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(script)
    return {
        "WHEEL": os.path.basename(wheel), "WHEEL_SIZE": _mb(wheel),
        "EXT_VERSION": ext_ver.translate(BN_DIGITS),
        "MARKETPLACE": "https://marketplace.visualstudio.com/items?itemName=josna.josna-language",
    }


# ───────── বহু-পাতার সাইট: মাথা/পা জুড়ে দেওয়া, শেখার পাতার টেবিল, অনুবাদ ─────────
PAGES = ("index.html", "download.html", "playground.html", "learn.html", "book.html")
LANGS = ("en", "hi", "es")
NAV = {"index.html": "home", "download.html": "download", "playground.html": "playground",
       "learn.html": "learn", "book.html": "book"}

# কিওয়ার্ডের ইংরেজি অর্থ (অন্য ভাষার পাঠকের জন্য; হিন্দি/স্প্যানিশেও এটাই দেখায়)
KW_EN = {
    "if": "run the block when the condition is true", "elif": "otherwise, test another condition",
    "else": "when no condition above was true", "match": "pattern matching on a value", "case": "one pattern inside match",
    "while": "repeat while the condition is true", "for": "repeat for every item", "in": "membership / loop over",
    "break": "leave the loop", "continue": "skip to the next round", "pass": "do nothing (placeholder)",
    "def": "define a function", "return": "send a value back from a function", "lambda": "small one-line function",
    "yield": "produce values one at a time (generator)", "class": "define a class", "global": "use a module-level variable",
    "nonlocal": "use a variable of the enclosing function", "import": "load a library", "from": "import names from a library",
    "as": "give a short name", "and": "both true", "or": "at least one true", "not": "the opposite", "is": "the same object",
    "True": "true", "False": "false", "None": "nothing / no value", "try": "try code that may fail",
    "except": "handle an error", "finally": "always run at the end", "raise": "throw an error", "assert": "make sure something holds",
    "with": "use a resource and close it safely", "del": "delete", "async": "asynchronous function", "await": "wait for an async result",
}

# লাইব্রেরির দল আর ইংরেজি পরিচয়
LIB_GROUPS = [
    ("lib.g.basics", "মৌলিক", "Basics", ["গণিত", "এলোমেলো", "তারিখ", "সময়", "বাংলা", "ফাইল", "পরীক্ষা", "সিস্টেম", "পঞ্জিকা", "বাংলাদেশ"]),
    ("lib.g.dsa", "ডেটা স্ট্রাকচার, অ্যালগরিদম আর গতি", "Data structures, algorithms & speed", ["ডেটাকাঠামো", "অ্যালগরিদম", "মাপকাঠি", "সমান্তরাল", "নিম্নস্তর", "ম্যাট্রিক্স"]),
    ("lib.g.ai", "ডেটা আর এআই", "Data & AI", ["ডেটা", "চার্ট", "এআই", "গভীর_শিক্ষা", "টেনসর", "ট্রান্সফর্মার", "ভাষা", "চ্যাট", "এজেন্ট", "কণ্ঠ", "ক্লড_কোড"]),
    ("lib.g.apps", "অ্যাপ, ওয়েব আর গেম", "Apps, web & games", ["জানালা", "খেলা", "কচ্ছপ", "ওয়েব", "ওয়েবসাইট", "ডেটাবেস", "ইমেইল", "নিরাপত্তা", "সংকোচন"]),
    ("lib.g.iot", "IoT আর ইলেকট্রনিক্স", "IoT & electronics", ["বোর্ড", "সেন্সর", "মোটর", "ওয়াইফাই"]),
]
LIB_EN = {
    "গণিত": "math (Python's full math module)", "এলোমেলো": "random numbers and choices", "তারিখ": "dates and times (datetime)",
    "সময়": "time, sleep and timers", "বাংলা": "Bengali numbers, money and text", "ফাইল": "files and folders (always UTF-8)",
    "পরীক্ষা": "helpers for writing tests", "সিস্টেম": "OS, paths and running programs", "পঞ্জিকা": "Bengali calendar (Bangabda)",
    "বাংলাদেশ": "divisions, districts, phone-number checks", "ডেটাকাঠামো": "linked list, AVL tree, heap, graph, trie, LRU…",
    "অ্যালগরিদম": "sorting, searching, dynamic programming, backtracking", "মাপকাঠি": "measure speed, memory and Big-O growth",
    "সমান্তরাল": "use every CPU core at once", "নিম্নস্তর": "bits, bytes, memory and C libraries", "ম্যাট্রিক্স": "arrays and matrices (NumPy)",
    "ডেটা": "table data analysis (pandas)", "চার্ট": "graphs and charts", "এআই": "machine learning (scikit-learn)",
    "গভীর_শিক্ষা": "deep learning (PyTorch)", "টেনসর": "tiny autograd engine written in Josna", "ট্রান্সফর্মার": "ready AI models (HuggingFace)",
    "ভাষা": "Bengali text NLP", "চ্যাট": "talk to an AI (Gemini, Groq, Claude…), build a chatbot", "এজেন্ট": "AI agents that call your Josna functions",
    "কণ্ঠ": "speak and listen in Bengali", "ক্লড_কোড": "run your installed Claude Code from Josna",
    "জানালা": "desktop apps (buttons, inputs, lists)", "খেলা": "2D games", "কচ্ছপ": "turtle drawing for kids",
    "ওয়েব": "fetch and send data over the internet", "ওয়েবসাইট": "build websites and APIs", "ডেটাবেস": "small database (sqlite3)",
    "ইমেইল": "send email (smtplib)", "নিরাপত্তা": "hashes, passwords, secrets", "সংকোচন": "zip, gzip and compression",
    "বোর্ড": "microcontroller pins (ESP32, Pico)", "সেন্সর": "temperature, distance, soil, light, motion sensors",
    "মোটর": "servo, stepper and DC motors", "ওয়াইফাই": "Wi-Fi and MQTT for IoT",
}
CHEAT = ["যদি", "নাহলে যদি", "নাহলে", "প্রতিটি", "মধ্যে", "যতক্ষণ", "থামো", "কাজ", "ফেরত", "শ্রেণী", "আমদানি",
         "এবং", "অথবা", "না", "সত্য", "মিথ্যা", "কিছুনা", "চেষ্টা", "ধরো"]


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def _roman(kw: dict) -> str:
    r = kw.get("roman", "")
    return r[len(kw["en"]):].strip() if r.startswith(kw["en"] + " ") else r


def reference_tables() -> dict:
    """শেখার পাতা আর খেলার মাঠের টেবিল জোছনার নিজের শব্দকোষ থেকে বানানো (তাই সবসময় হালনাগাদ)।"""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from build_site import collect  # noqa: E402
    data, _logo = collect()
    by_bn = {k["bn"]: k for k in data["keywords"]}
    kw_rows, cheat_rows, bi_rows, cards = [], [], [], []
    for k in data["keywords"]:
        en = KW_EN.get(k["en"], "")
        kw_rows.append(f'<tr><td class="jn">{_esc(k["bn"])}</td><td class="py">{_esc(k["en"])}</td>'
                       f'<td class="ro">{_esc(_roman(k))}</td><td class="ds" data-en="{_esc(en)}">{_esc(k["desc"])}</td></tr>')
    for bn in CHEAT:
        k = by_bn.get(bn)
        if k:
            cheat_rows.append(f'<tr><td class="jn">{_esc(bn)}</td><td class="ro">{_esc(_roman(k))}</td><td class="py">{_esc(k["en"])}</td></tr>')
    for b in data["builtins"]:
        if not b["en"]:
            continue
        sig = _esc(b["bn"]) + ("" if b["is_class"] and b["en"].endswith("Error") else "()")
        bi_rows.append(f'<tr><td class="jn">{sig}</td><td class="py">{_esc(b["en"])}</td><td class="ds">{_esc(b["desc"])}</td></tr>')
    mods = {m["name"]: m for m in data["modules"]}
    seen = set()
    for key, bn_title, en_title, names in LIB_GROUPS:
        items = []
        for n in names:
            m = mods.get(n)
            if not m:
                continue
            seen.add(n)
            tag = '<span class="tag" data-i18n="lib.online">ব্রাউজারে</span>' if m.get("runs_online") else ""
            items.append(f'<div class="lib"><b>{_esc(n)}</b>{tag}<p>{_esc(m["summary"])}</p>'
                         f'<span class="en">{_esc(LIB_EN.get(n, ""))}</span></div>')
        cards.append(f'<h3 class="lib-cat" data-i18n="{key}">{_esc(bn_title)}</h3>\n<div class="libs">{"".join(items)}</div>')
    missing = sorted(set(mods) - seen)
    if missing:
        raise SystemExit("শেখার পাতায় এই লাইব্রেরিগুলোর দল ঠিক করা নেই (LIB_GROUPS): " + ", ".join(missing))
    return {"KEYWORD_ROWS": "\n".join(kw_rows), "CHEAT_ROWS": "\n".join(cheat_rows),
            "BUILTIN_ROWS": "\n".join(bi_rows), "LIB_CARDS": "\n".join(cards),
            "N_KEYWORDS": str(len(data["keywords"])).translate(BN_DIGITS),
            "N_LIBS": str(len(mods)).translate(BN_DIGITS)}


def _stamp(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def build_i18n(values: dict) -> dict:
    """src/i18n/{en,hi,es}.json → assets/i18n.js ({{...}} ভরা হয় ইংরেজি অঙ্কে)"""
    latin = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    dicts = {}
    for lang in LANGS:
        with open(os.path.join(HERE, "src", "i18n", lang + ".json"), encoding="utf-8") as fh:
            d = json.load(fh)
        for k, text in d.items():
            for key, value in values.items():
                text = text.replace("{{" + key + "}}", str(value).translate(latin))
            if "{{" in text:
                raise SystemExit(f"{lang}.json এর {k} এ ভরা হয়নি এমন {{...}}")
            d[k] = text
        dicts[lang] = d
    with open(os.path.join(HERE, "src", "i18n.js"), encoding="utf-8") as fh:
        js = fh.read().replace("__I18N__", json.dumps(dicts, ensure_ascii=False, separators=(",", ":")))
    with open(os.path.join(HERE, "assets", "i18n.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(js)
    return dicts


def check_i18n(name: str, page: str, dicts: dict) -> None:
    """পাতার প্রতিটি data-i18n চাবির অনুবাদ সব ভাষায় আছে কিনা।"""
    keys = set(re.findall(r'data-i18n(?:-html)?="([^"]+)"', page))
    for attr in re.findall(r'data-i18n-attr="([^"]+)"', page):
        keys |= {p.split(":", 1)[1].strip() for p in attr.split(";") if ":" in p}
    for lang, d in dicts.items():
        lost = sorted(keys - set(d))
        if lost:
            raise SystemExit(f"{name}: {lang}.json এ অনুবাদ নেই: " + ", ".join(lost))


def render_pages(values: dict, dicts: dict) -> None:
    parts = {}
    for part in ("head", "header", "footer"):
        with open(os.path.join(HERE, "src", f"_{part}.html"), encoding="utf-8") as fh:
            parts[part] = fh.read().rstrip("\n")
    parts["scripts"] = (f'  <script src="assets/i18n.js?v={values["I18N_STAMP"]}"></script>\n'
                        f'  <script src="assets/script.js?v={values["SCRIPT_STAMP"]}" defer></script>')
    for name in PAGES:
        with open(os.path.join(HERE, "src", name), encoding="utf-8") as fh:
            page = fh.read()
        for part, html in parts.items():
            if part == "header":
                nav = NAV[name]
                html = html.replace(f'data-nav="{nav}"', f'data-nav="{nav}" aria-current="page"')
            page = page.replace(f"<!--include:{part}-->", html)
        for key, value in values.items():
            page = page.replace("{{" + key + "}}", value)
        if "{{" in page or "<!--include:" in page:
            raise SystemExit(f"{name} এ ভরা হয়নি এমন {{...}} বা include রয়ে গেছে")
        check_i18n(name, page, dicts)
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page)


def build() -> None:
    ver = version()
    exe = find_installer(ver)
    downloads = os.path.join(HERE, "downloads")
    os.makedirs(downloads, exist_ok=True)
    for old in glob.glob(os.path.join(downloads, "JosnaSetup-*.exe")):
        if os.path.basename(old) != os.path.basename(exe):
            os.remove(old)  # পুরনো সংস্করণ সরানো, যাতে ভুল ফাইল না নামে
    target = os.path.join(downloads, os.path.basename(exe))
    shutil.copy2(exe, target)

    with open(target, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest().upper()
    size_mb = os.path.getsize(target) / 1024 / 1024
    size = (f"{size_mb:.1f} MB").translate(BN_DIGITS)
    built = datetime.date.fromtimestamp(os.path.getmtime(exe))

    assets = os.path.join(HERE, "assets")
    shutil.copy(os.path.join(ROOT, "docs", "logo.svg"), os.path.join(assets, "logo.svg"))
    shutil.copy(os.path.join(ROOT, "docs", "logo.png"), os.path.join(assets, "logo.png"))
    shutil.copy(os.path.join(ROOT, "installer", "josna.ico"), os.path.join(assets, "favicon.ico"))

    extra = build_other_downloads(ver, downloads)

    values = {
        **extra,
        "VERSION": ver.translate(BN_DIGITS),
        "FILE": os.path.basename(target),
        "SIZE": size,
        "SHA256": sha,
        "DATE": bangla_date(built),
        "DATE_EN": built.strftime("%d %B %Y").lstrip("0"),
        "YEAR": str(built.year).translate(BN_DIGITS),
    }
    pages, stamp = build_book()
    values["BOOK_PAGES"] = str(pages).translate(BN_DIGITS)
    with open(os.path.join(HERE, "assets", "reader.js"), "rb") as fh:
        reader_stamp = hashlib.sha256(fh.read()).hexdigest()[:8]
    values["BOOK_STAMP"] = stamp            # বই বদলালে book-data.js এর ঠিকানাও বদলায়
    values["READER_STAMP"] = reader_stamp   # reader.js বদলালে ব্রাউজার পুরনোটা রাখে না
    values.update(reference_tables())
    build_editor(ver)
    dicts = build_i18n(values)
    build_css()
    values["CSS_STAMP"] = _stamp(os.path.join(HERE, "assets", "styles.css"))
    values["EDITOR_STAMP"] = _stamp(os.path.join(HERE, "assets", "editor.js"))
    values["I18N_STAMP"] = _stamp(os.path.join(HERE, "assets", "i18n.js"))
    values["SCRIPT_STAMP"] = _stamp(os.path.join(HERE, "assets", "script.js"))
    render_pages(values, dicts)
    print(f"ওয়েবসাইট তৈরি: {os.path.join(HERE, 'index.html')}")
    print(f"ডাউনলোড: downloads/{os.path.basename(target)} ({size_mb:.2f} MB)")
    print(f"SHA-256: {sha}")


if __name__ == "__main__":
    build()
