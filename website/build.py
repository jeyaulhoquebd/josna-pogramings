"""জোছনার ডাউনলোড ওয়েবসাইট বানানো।

চালান (জোছনার মূল ফোল্ডার থেকে):  python website/build.py

যা হয়:
  ১. installer/dist থেকে সর্বশেষ JosnaSetup-<সংস্করণ>.exe নিয়ে website/downloads এ রাখা
     (না থাকলে আগে tools/build_installer.py চালিয়ে বানানো)
  ২. ফাইলের মাপ আর SHA-256 (নিরাপত্তা যাচাইয়ের জন্য) বের করা
  ৩. src/index.html এর {{...}} জায়গাগুলো ভরে website/index.html বানানো
  ৪. লোগো আর আইকন assets এ কপি
  ৫. Tailwind দিয়ে assets/styles.css বানানো (Node.js এর npx লাগে)

ফল: website/ ফোল্ডারটি যেকোনো স্ট্যাটিক হোস্টে (Cloudflare Pages, GitHub Pages, Netlify)
সরাসরি তুলে দেওয়া যায়। বিস্তারিত: website/README.md
"""

from __future__ import annotations

import datetime
import glob
import hashlib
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

    with open(os.path.join(HERE, "src", "index.html"), encoding="utf-8") as fh:
        page = fh.read()
    values = {
        "VERSION": ver.translate(BN_DIGITS),
        "FILE": os.path.basename(target),
        "SIZE": size,
        "SHA256": sha,
        "DATE": bangla_date(built),
        "YEAR": str(built.year).translate(BN_DIGITS),
    }
    for key, value in values.items():
        page = page.replace("{{" + key + "}}", value)
    if "{{" in page:
        raise SystemExit("index.html এ ভরা হয়নি এমন {{...}} রয়ে গেছে")
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)

    build_css()
    print(f"ওয়েবসাইট তৈরি: {os.path.join(HERE, 'index.html')}")
    print(f"ডাউনলোড: downloads/{os.path.basename(target)} ({size_mb:.2f} MB)")
    print(f"SHA-256: {sha}")


if __name__ == "__main__":
    build()
