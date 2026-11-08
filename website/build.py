"""জোছনার ডাউনলোড ওয়েবসাইট বানানো।

চালান (জোছনার মূল ফোল্ডার থেকে):  python website/build.py

যা হয়:
  ১. installer/dist থেকে সর্বশেষ JosnaSetup-<সংস্করণ>.exe নিয়ে website/downloads এ রাখা
     (না থাকলে আগে tools/build_installer.py চালিয়ে বানানো)
  ২. ফাইলের মাপ আর SHA-256 (নিরাপত্তা যাচাইয়ের জন্য) বের করা
  ৩. src/index.html এর {{...}} জায়গাগুলো ভরে website/index.html বানানো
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

    values = {
        "VERSION": ver.translate(BN_DIGITS),
        "FILE": os.path.basename(target),
        "SIZE": size,
        "SHA256": sha,
        "DATE": bangla_date(built),
        "YEAR": str(built.year).translate(BN_DIGITS),
    }
    pages, stamp = build_book()
    values["BOOK_PAGES"] = str(pages).translate(BN_DIGITS)
    with open(os.path.join(HERE, "assets", "reader.js"), "rb") as fh:
        reader_stamp = hashlib.sha256(fh.read()).hexdigest()[:8]
    values["BOOK_STAMP"] = stamp            # বই বদলালে book-data.js এর ঠিকানাও বদলায়
    values["READER_STAMP"] = reader_stamp   # reader.js বদলালে ব্রাউজার পুরনোটা রাখে না
    for name in ("index.html", "book.html"):
        with open(os.path.join(HERE, "src", name), encoding="utf-8") as fh:
            page = fh.read()
        for key, value in values.items():
            page = page.replace("{{" + key + "}}", value)
        if "{{" in page:
            raise SystemExit(f"{name} এ ভরা হয়নি এমন {{...}} রয়ে গেছে")
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page)

    build_editor(ver)
    build_css()
    print(f"ওয়েবসাইট তৈরি: {os.path.join(HERE, 'index.html')}")
    print(f"ডাউনলোড: downloads/{os.path.basename(target)} ({size_mb:.2f} MB)")
    print(f"SHA-256: {sha}")


if __name__ == "__main__":
    build()
