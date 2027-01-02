"""জোছনার নিজের প্যাকেজ: অন্যদের লেখা বাংলা লাইব্রেরি নামানো আর নিজেরটা শেয়ার করা।

    josna install নাম                জোছনার প্যাকেজ-তালিকা থেকে নামাও
    josna install ফোল্ডার/ বা x.zip   নিজের কম্পিউটারের ফোল্ডার বা zip থেকে
    josna install https://…/x.zip    ইন্টারনেটের zip থেকে (--sha256 দিয়ে যাচাই করা যায়)
    josna install                    প্রোজেক্টের josna.json এ লেখা সব প্যাকেজ
    josna uninstall নাম              সরাও
    josna packages                   কোনগুলো বসানো আছে
    josna package [ফোল্ডার]          নিজের প্যাকেজ zip বানাও, শেয়ার করার জন্য
    josna package --জমা              যাচাই করে প্যাকেজ-তালিকায় জমা দেওয়ার ফর্ম খোলো
    josna packages --অনলাইন [শব্দ]    অনলাইন প্যাকেজ-তালিকা দেখো আর খোঁজো

একটি প্যাকেজ হলো একটি ফোল্ডার, যার ভিতরে josna.json:
    {"নাম": "বাংলা_ক্যালেন্ডার", "সংস্করণ": "০.১.০", "বিবরণ": "…", "লেখক": "…"}
আর .jn ফাইলগুলো (মূলটা <নাম>.jn)। বসানো হয় ~/.josna/packages/<নাম>/ এ, আর
`আমদানি বাংলা_ক্যালেন্ডার` লিখলেই চলে।

পাইথনের লাইব্রেরির (numpy, pandas …) জন্য আগের মতোই:  pip install নাম
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
import urllib.parse
import urllib.request
import zipfile

from .errors import bn_num

DEFAULT_INDEX = "https://josna.pages.dev/packages/index.json"
MANIFEST = "josna.json"
MAX_DOWNLOAD = 50 * 1024 * 1024


class PackageError(Exception):
    """বাংলা বার্তাসহ প্যাকেজের ভুল।"""


def home() -> str:
    return os.environ.get("JOSNA_HOME") or os.path.join(os.path.expanduser("~"), ".josna")


def packages_dir() -> str:
    return os.path.join(home(), "packages")


def add_to_path() -> None:
    """বসানো প্রতিটি প্যাকেজের ফোল্ডার sys.path এ যোগ করা (runtime.setup থেকে ডাকা হয়)।

    তাই প্যাকেজের <নাম>.jn (আর তার পাশের অন্য .jn ফাইলও) সরাসরি আমদানি করা যায়।
    """
    base = packages_dir()
    if not os.path.isdir(base):
        return
    for name in sorted(os.listdir(base)):
        folder = os.path.join(base, name)
        if os.path.isdir(folder) and not name.endswith(".নতুন") and folder not in sys.path:
            sys.path.append(folder)


def _field(meta: dict, *names, default=""):
    for n in names:
        if meta.get(n):
            return meta[n]
    return default


def read_manifest(folder: str) -> dict:
    path = os.path.join(folder, MANIFEST)
    if not os.path.isfile(path):
        raise PackageError(f"'{folder}' এ {MANIFEST} নেই — এটা জোছনার প্যাকেজ নয়।")
    try:
        with open(path, encoding="utf-8-sig") as fh:
            meta = json.load(fh)
    except ValueError as e:
        raise PackageError(f"{MANIFEST} পড়া যায়নি: {e}") from None
    name = _field(meta, "নাম", "name")
    if not name or not _safe_name(name):
        raise PackageError(f"{MANIFEST} এ প্যাকেজের ঠিকঠাক 'নাম' নেই (শুধু অক্ষর, অঙ্ক আর _ চলে)।")
    meta["নাম"] = unicodedata.normalize("NFKC", name)
    meta["সংস্করণ"] = _field(meta, "সংস্করণ", "version", default="০.০.০")
    meta["বিবরণ"] = _field(meta, "বিবরণ", "description")
    meta["নির্ভরতা"] = _field(meta, "নির্ভরতা", "dependencies", default=[])
    return meta


def _safe_name(name: str) -> bool:
    return bool(name) and all(c == "_" or c.isalnum() or unicodedata.category(c) in ("Mn", "Mc") for c in name) \
        and not name[0].isdigit()


def _safe_extract(zf: zipfile.ZipFile, dest: str) -> None:
    """zip খোলা, কিন্তু কোনো ফাইল যেন dest এর বাইরে না যায় (../ কৌশল আটকানো)।"""
    dest = os.path.abspath(dest)
    total = 0
    for info in zf.infolist():
        target = os.path.abspath(os.path.join(dest, info.filename))
        try:
            inside = os.path.commonpath([target, dest]) == dest
        except ValueError:  # Windows এ অন্য ড্রাইভের পথ (যেমন D:\x) — সেটাও বাইরে
            inside = False
        if not inside:
            raise PackageError(f"zip এ সন্দেহজনক পথ আছে: {info.filename}")
        total += info.file_size
        if total > 200 * 1024 * 1024:
            raise PackageError("zip এর ভিতরের ফাইল অনেক বড়।")
    zf.extractall(dest)


def _package_root(folder: str) -> str:
    """zip খোলার পর josna.json কোথায় (zip এর ভিতরে একটা ফোল্ডার থাকতে পারে)।"""
    if os.path.isfile(os.path.join(folder, MANIFEST)):
        return folder
    subs = [os.path.join(folder, d) for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d))]
    for sub in subs:
        if os.path.isfile(os.path.join(sub, MANIFEST)):
            return sub
    raise PackageError(f"প্যাকেজের ভিতরে {MANIFEST} পাওয়া যায়নি।")


def _allowed_url(url: str) -> bool:
    """https:// চলে; সাধারণ http:// শুধু নিজের কম্পিউটারের (localhost) জন্য।

    শুরুর অক্ষর মিলিয়ে দেখা যথেষ্ট নয়: "http://localhost.evil.com" ও "http://localhost" দিয়ে শুরু।
    তাই ঠিকানা ভেঙে হোস্টের নাম হুবহু মেলানো হয়।
    """
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    if not host:
        return False
    if parts.scheme == "https":
        return True
    return parts.scheme == "http" and host in ("localhost", "127.0.0.1", "::1")


def _opener():
    """urllib.request ভারী, তাই শুধু নামানোর সময় আনা হয়। https ঠিকানা যেন পথে সাধারণ http তে ঘুরিয়ে দেওয়া না যায়।"""
    
    class SafeRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not _allowed_url(newurl):
                raise PackageError("ঠিকানাটি অনিরাপদ (https নয়) জায়গায় পাঠাচ্ছে, তাই নামানো হলো না।")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return urllib.request.build_opener(SafeRedirect)


def _split_hash(spec: str):
    """`https://…/x.zip#sha256=<৬৪ অক্ষর>` থেকে ঠিকানা আর হ্যাশ আলাদা করা (josna.json এর নির্ভরতার জন্য)।"""
    if spec.startswith(("https://", "http://")) and "#" in spec:
        url, frag = spec.split("#", 1)
        for part in frag.split("&"):
            if part.lower().startswith("sha256="):
                return url, part[7:].strip()
        return url, None
    return spec, None


def _download(url: str) -> bytes:
    if not _allowed_url(url):
        raise PackageError("শুধু https:// ঠিকানা থেকে নামানো যায়।")
    from urllib.request import Request  # ভারী, তাই দেরিতে

    req = Request(url, headers={"User-Agent": "josna-package-installer"})
    opener = _opener()
    try:
        with opener.open(req, timeout=60) as r:
            data = r.read(MAX_DOWNLOAD + 1)
    except OSError as e:
        raise PackageError(f"নামানো যায়নি ({url}): {e}") from None
    if len(data) > MAX_DOWNLOAD:
        raise PackageError("ফাইলটি অনেক বড় (৫০ MB এর বেশি)।")
    return data


def fetch_index(url: str | None = None) -> dict:
    url = url or os.environ.get("JOSNA_INDEX") or DEFAULT_INDEX
    if os.path.isfile(url):
        with open(url, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    else:
        try:
            data = json.loads(_download(url).decode("utf-8-sig"))
        except ValueError:
            raise PackageError("প্যাকেজ-তালিকা পড়া যায়নি।") from None
    items = data.get("packages", data) if isinstance(data, dict) else {}
    if isinstance(items, list):
        items = {p.get("নাম") or p.get("name"): p for p in items}
    return items


def _refuse_shadowing(folder: str) -> None:
    """প্যাকেজের ভিতরে জোছনার নিজের লাইব্রেরির নামে পাইথন মডিউল থাকলে বসানো হয় না।

    প্যাকেজের ফোল্ডার sys.path এ থাকে, আর পাইথন আগে .py খোঁজে, পরে .jn। তাই প্যাকেজে `অ্যালগরিদম.py`
    থাকলে সব প্রোগ্রামের `আমদানি অ্যালগরিদম` চুপচাপ সেটাই চালাত।
    """
    from .keywords import normalize_word
    here = os.path.dirname(os.path.abspath(__file__))
    ours = set()
    for sub, ext in (("stdlib", ".jn"), ("maps", ".json")):
        where = os.path.join(here, sub)
        if os.path.isdir(where):
            ours.update(normalize_word(os.path.splitext(n)[0]) for n in os.listdir(where) if n.endswith(ext))
    for entry in sorted(os.listdir(folder)):
        full = os.path.join(folder, entry)
        stem = entry if os.path.isdir(full) else entry.split(".")[0] \
            if entry.endswith((".py", ".pyc", ".pyw", ".pyd", ".so")) else None
        if stem and normalize_word(stem) in ours:
            raise PackageError(f"প্যাকেজের '{entry}' জোছনার নিজের '{normalize_word(stem)}' লাইব্রেরিকে ঢেকে দেবে, "
                               "তাই বসানো হলো না। প্যাকেজের লেখককে নামটা বদলাতে বলুন।")


def install_folder(src: str, quiet: bool = False) -> dict:
    meta = read_manifest(src)
    _refuse_shadowing(src)
    dest = os.path.join(packages_dir(), meta["নাম"])
    os.makedirs(packages_dir(), exist_ok=True)
    tmp = dest + ".নতুন"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    shutil.copytree(src, tmp, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.pyc"))
    if not os.path.isfile(os.path.join(tmp, "__init__.jn")) and not os.path.isfile(os.path.join(tmp, "__init__.py")):
        # প্যাকেজের মূল ফাইল: <নাম>.jn থাকলে সেটাই "আমদানি নাম" এ আসে
        main = os.path.join(tmp, meta["নাম"] + ".jn")
        with open(os.path.join(tmp, "__init__.jn"), "w", encoding="utf-8", newline="\n") as fh:
            if os.path.isfile(main):
                fh.write(f"থেকে .{meta['নাম']} আমদানি *\n")
            else:
                fh.write(f"# {meta['নাম']} প্যাকেজ\n")
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.replace(tmp, dest)
    if not quiet:
        print(f"বসানো হলো: {meta['নাম']} {meta['সংস্করণ']}" + (f" — {meta['বিবরণ']}" if meta["বিবরণ"] else ""))
    deps = meta["নির্ভরতা"]
    if deps:
        print("এই প্যাকেজের দরকার: " + ", ".join(deps) + "  (জোছনার না হলে:  pip install …)")
    return meta


def install_zip_bytes(data: bytes, sha256: str | None = None) -> dict:
    if sha256:
        got = hashlib.sha256(data).hexdigest()
        if got.lower() != sha256.lower():
            raise PackageError("ফাইলের SHA-256 মিলছে না — ফাইলটি নষ্ট বা বদলানো হতে পারে, তাই বসানো হলো না।")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise PackageError("এটা zip ফাইল নয়।") from None
    with tempfile.TemporaryDirectory() as tmp:
        _safe_extract(zf, tmp)
        return install_folder(_package_root(tmp))


def install(spec: str, sha256: str | None = None, index: str | None = None) -> dict:
    if os.path.isdir(spec):
        return install_folder(spec)
    if os.path.isfile(spec):
        with open(spec, "rb") as fh:
            return install_zip_bytes(fh.read(), sha256)
    if spec.startswith(("https://", "http://")):
        url, frag_hash = _split_hash(spec)
        sha256 = sha256 or frag_hash
        if not sha256:
            sys.stderr.write("সতর্কতা: SHA-256 ছাড়া নামানো হচ্ছে — ফাইলটি বদলে দেওয়া হলে ধরা পড়বে না। "
                             "নিরাপদ উপায়:  josna install <ঠিকানা> --sha256 <হ্যাশ>\n")
        return install_zip_bytes(_download(url), sha256)
    items = fetch_index(index)
    entry = items.get(spec) or items.get(unicodedata.normalize("NFKC", spec))
    if not entry:
        raise PackageError(f"'{spec}' নামে কোনো জোছনা প্যাকেজ তালিকায় নেই। পাইথনের লাইব্রেরি হলে:  pip install {spec}")
    url = entry.get("url") or entry.get("ঠিকানা")
    if not url:
        raise PackageError(f"'{spec}' এর নামানোর ঠিকানা তালিকায় নেই।")
    digest = entry.get("sha256")
    if not digest:
        raise PackageError(f"'{spec}' এর SHA-256 তালিকায় নেই, তাই ফাইলটি আসল কিনা যাচাই করা যায় না — বসানো হলো না।")
    return install_zip_bytes(_download(url), digest)


def installed() -> list:
    base = packages_dir()
    out = []
    if os.path.isdir(base):
        for name in sorted(os.listdir(base)):
            folder = os.path.join(base, name)
            if os.path.isdir(folder) and not name.endswith(".নতুন"):
                try:
                    out.append(read_manifest(folder))
                except PackageError:
                    pass
    return out


def uninstall(name: str) -> bool:
    name = unicodedata.normalize("NFKC", name)
    # নাম যাচাই না করলে `josna uninstall ..` বা পুরো পথ দিলে packages ফোল্ডারের বাইরের জিনিস মুছে যেত
    if not _safe_name(name):
        raise PackageError(f"'{name}' প্যাকেজের নাম নয় (শুধু অক্ষর, অঙ্ক আর _ চলে)। "
                           "বসানো প্যাকেজের নাম দেখতে:  josna packages")
    base = os.path.realpath(packages_dir())
    folder = os.path.join(base, name)
    if not os.path.isdir(folder):
        return False
    if os.path.dirname(os.path.realpath(folder)) != base:
        raise PackageError(f"'{name}' প্যাকেজের ফোল্ডারটি অন্য জায়গার লিংক, তাই মোছা হলো না।")
    shutil.rmtree(folder)
    return True


def build_zip(folder: str = ".", out_dir: str = "dist", quiet: bool = False) -> str:
    meta = read_manifest(folder)
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, f"{meta['নাম']}-{meta['সংস্করণ']}.zip")
    skip_dirs = {"__pycache__", ".git", "dist", "build", ".venv", "venv", "node_modules"}
    out_abs = os.path.abspath(out_dir)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in skip_dirs and not d.startswith(".")
                       and os.path.abspath(os.path.join(base, d)) != out_abs]
            for f in files:
                if f.startswith("."):
                    if not quiet:
                        print(f"বাদ দেওয়া হলো: {f} (গোপন ফাইল — .env এর মতো পাসওয়ার্ড যেন শেয়ার না হয়)")
                    continue
                if f.endswith(".pyc"):
                    continue
                full = os.path.join(base, f)
                zf.write(full, os.path.join(meta["নাম"], os.path.relpath(full, folder)))
    if quiet:
        return target
    with open(target, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    print(f"প্যাকেজ তৈরি: {target}")
    print(f"SHA-256: {digest}")
    print("শেয়ার করুন, অন্যরা বসাবে:  josna install " + os.path.basename(target))
    return target


# ─────────── শেয়ার করার আগে গোপন ফাইল চেনা ───────────
_SKIP_FOLDERS = {"__pycache__", ".git", "dist", "build", ".venv", "venv", "node_modules"}
_KEY_FILES = re.compile(r"\.(pem|key|p12|pfx|jks|keystore|ppk)$|^id_(rsa|dsa|ecdsa|ed25519)$|"
                        r"^(credentials|secrets?|client_secret|service[-_]account)([-_.][^/]*)?\.json$", re.IGNORECASE)
_DATA_FILES = re.compile(r"\.(db|sqlite|sqlite3|mdb|accdb)(-journal|-wal|-shm)?$", re.IGNORECASE)


def private_reason(name: str, is_dir: bool = False) -> str:
    """এই ফাইল বা ফোল্ডার অন্যের কাছে পাঠানো ঠিক না হলে তার কারণ; নাহলে ""।"""
    if is_dir:
        return "নিজে থেকে বানানো বা গোপন ফোল্ডার" if name in _SKIP_FOLDERS or name.startswith(".") else ""
    if name.startswith("."):
        return "গোপন ফাইল (.env এর মতো ফাইলে পাসওয়ার্ড থাকে)"
    if _KEY_FILES.search(name):
        return "চাবি বা গোপন তথ্যের ফাইল"
    if _DATA_FILES.search(name):
        return "ডেটাবেস ফাইল (এতে ব্যক্তিগত তথ্য থাকতে পারে)"
    return "পাইথনের বানানো ফাইল" if name.endswith(".pyc") else ""


# ─────────── প্যাকেজ-তালিকায় জমা ───────────
_VERSION_RE = re.compile(r"[0-9০-৯]+(\.[0-9০-৯]+){0,3}([-+.]?[A-Za-z0-9]+)*")


def _check_contents(folder: str) -> list:
    """zip এ যা যাবে তাতে চাবি বা গোপন ফাইল থাকলে PackageError; পাসওয়ার্ডের মতো কিছু থাকলে সতর্কতা।"""
    from .share import find_keys, find_passwords
    bad, warnings, code_files = [], [], 0
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in _SKIP_FOLDERS and not d.startswith(".")]
        for name in sorted(files):
            if name.startswith(".") or name.endswith(".pyc"):
                continue                    # build_zip এগুলো নেয়ই না
            full = os.path.join(base, name)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            reason = private_reason(name)
            if reason:
                bad.append(f"{rel}: {reason}")
                continue
            code_files += name.endswith(".jn")
            if os.path.getsize(full) > 2 * 1024 * 1024:
                continue
            with open(full, "rb") as fh:
                text = fh.read().decode("utf-8", "replace")
            if find_keys(text):
                bad.append(f"{rel}: ভিতরে API চাবি বা গোপন টোকেনের মতো লেখা")
            elif find_passwords(text):
                warnings.append(f"{rel} এ পাসওয়ার্ডের মতো কিছু আছে। আসল পাসওয়ার্ড হলে সরিয়ে দিন।")
    if bad:
        raise PackageError("এই ফাইলগুলো থাকলে জমা দেওয়া যাবে না, সরিয়ে আবার চেষ্টা করুন:\n  " + "\n  ".join(bad))
    if not code_files:
        raise PackageError("প্যাকেজে কোনো .jn ফাইল নেই।")
    return warnings


def submission(folder: str = ".", out_dir: str | None = None) -> dict:
    """জমা দেওয়ার আগে যাচাই করে zip আর আগে থেকে ভরা ফর্মের ঠিকানা বানানো। কিছু পাঠায় না।"""
    from .share import issue_url
    if not os.path.isdir(folder):
        raise PackageError(f"'{folder}' ফোল্ডারটি পাওয়া যায়নি।")
    meta = read_manifest(folder)
    name, version = meta["নাম"], str(meta["সংস্করণ"]).strip()
    summary = str(meta["বিবরণ"]).strip()
    if not _safe_name(name):
        raise PackageError("প্যাকেজের নামে শুধু অক্ষর, অঙ্ক আর _ চলে।")
    if not _VERSION_RE.fullmatch(version) or version == "০.০.০":
        raise PackageError(f"{MANIFEST} এ ঠিকঠাক \"সংস্করণ\" লিখুন, যেমন ০.১.০")
    if not summary:
        raise PackageError(f"{MANIFEST} এ এক বাক্যে \"বিবরণ\" লিখুন।")
    _refuse_shadowing(folder)
    warnings = _check_contents(folder)
    if not os.path.isfile(os.path.join(folder, name + ".jn")):
        warnings.append(f"মূল ফাইল {name}.jn নেই, তাই 'আমদানি {name}' করলে কিছু নাও আসতে পারে।")
    target = build_zip(folder, out_dir or os.path.join(folder, "dist"), quiet=True)
    with open(target, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    url, omitted = issue_url("new-package.yml", f"নতুন প্যাকেজ: {name} {version}",
                             {"package": name, "version": version, "summary": summary,
                              "author": str(_field(meta, "লেখক", "author")), "sha256": digest})
    return {"name": name, "version": version, "sha256": digest, "zip": target, "url": url,
            "omitted": omitted, "warnings": warnings}


def search_index(items: dict, words: str = "") -> list:
    """অনলাইন তালিকা থেকে খোঁজা: নাম, বিবরণ বা লেখকে শব্দটি থাকলে।"""
    needle = unicodedata.normalize("NFKC", words).casefold().strip()
    found = []
    for name in sorted(items, key=str):
        entry = items[name] if isinstance(items[name], dict) else {}
        row = {"নাম": str(name), "সংস্করণ": str(_field(entry, "সংস্করণ", "version")),
               "বিবরণ": str(_field(entry, "বিবরণ", "description")), "লেখক": str(_field(entry, "লেখক", "author"))}
        if needle in unicodedata.normalize("NFKC", " ".join(row.values())).casefold():
            found.append(row)
    return found


def _list_online(args) -> int:
    args = list(args)
    index = _opt(args, "--index", "--তালিকা")
    words = " ".join(args)
    try:
        rows = search_index(fetch_index(index), words)
    except (PackageError, OSError, ValueError) as e:
        sys.stderr.write(f"ভুল: {e}\nইন্টারনেট সংযোগ আছে কিনা দেখুন।\n")
        return 1
    if not rows:
        print(f"'{words}' এর সাথে মেলে এমন কোনো প্যাকেজ নেই।" if words else "অনলাইন তালিকায় এখনও কোনো প্যাকেজ নেই।")
        return 0
    print(f"অনলাইন প্যাকেজ ({bn_num(len(rows))}টি):\n")
    for r in rows:
        # অন্যের লেখা: টার্মিনালের নিয়ন্ত্রণ-অক্ষর বাদ
        line = "  ".join(x for x in (r["নাম"], r["সংস্করণ"], r["বিবরণ"], r["লেখক"]) if x)
        print("  " + "".join(c for c in line if c.isprintable() or c in "\u200c\u200d")[:200])
    print("\nবসাতে:  josna install <নাম>")
    return 0


def _submit(folder: str, browser: bool) -> int:
    from .share import open_url
    try:
        info = submission(folder)
    except PackageError as e:
        sys.stderr.write(f"ভুল: {e}\n")
        return 1
    for warning in info["warnings"]:
        sys.stderr.write(f"সতর্কতা: {warning}\n")
    print(f"যাচাই হলো: {info['name']} {info['version']}")
    print(f"zip ফাইল: {info['zip']}")
    print(f"SHA-256: {info['sha256']}")
    print("\nএবার GitHub এর ফর্মটি খুলুন। zip ফাইলটি \"zip ফাইল\" ঘরে টেনে ছাড়ুন, সব দেখে নিজে জমা দিন:\n")
    print(info["url"])
    open_url(info["url"], browser)
    return 0


# ─────────── কমান্ড ───────────
def _opt(args, *names):
    for n in names:
        if n in args:
            i = args.index(n)
            if i + 1 < len(args):
                v = args[i + 1]
                del args[i:i + 2]
                return v
    return None


def cmd_install(args) -> int:
    args = list(args)
    sha = _opt(args, "--sha256")
    index = _opt(args, "--index", "--তালিকা")
    try:
        if not args:
            if not os.path.isfile(MANIFEST):
                sys.stderr.write("কোন প্যাকেজ বসাবেন? যেমন:  josna install বাংলা_ক্যালেন্ডার\n"
                                 "(অথবা প্রোজেক্টের josna.json এ \"নির্ভরতা\" লিখে শুধু josna install)\n")
                return 2
            with open(MANIFEST, encoding="utf-8-sig") as fh:
                deps = _field(json.load(fh), "নির্ভরতা", "dependencies", default=[])
            if isinstance(deps, str):
                deps = [deps]  # "নির্ভরতা": "ক" লিখলেও অক্ষর ধরে ধরে নয়
            if not deps:
                print("josna.json এ কোনো নির্ভরতা লেখা নেই।")
            for dep in deps:
                # হাতে লেখা ঠিকানায় শুধু সতর্কতা, কিন্তু অন্যের প্রকল্পের josna.json থেকে এলে হ্যাশ লাগবেই
                if dep.startswith(("https://", "http://")) and not _split_hash(dep)[1]:
                    raise PackageError(f"josna.json এর '{dep}' এ SHA-256 নেই, তাই ফাইলটি আসল কিনা যাচাই করা যায় না। "
                                       "ঠিকানার শেষে #sha256=<হ্যাশ> যোগ করুন।")
                install(dep, index=index)
            return 0
        for spec in args:
            install(spec, sha, index)
    except PackageError as e:
        sys.stderr.write(f"ভুল: {e}\n")
        return 1
    return 0


def cmd_uninstall(args) -> int:
    if not args:
        sys.stderr.write("কোনটা সরাবেন? যেমন:  josna uninstall বাংলা_ক্যালেন্ডার\n")
        return 2
    code = 0
    for name in args:
        try:
            removed = uninstall(name)
        except PackageError as e:
            sys.stderr.write(f"ভুল: {e}\n")
            code = 1
            continue
        if removed:
            print(f"সরানো হলো: {name}")
        else:
            sys.stderr.write(f"'{name}' বসানো নেই।\n")
            code = 1
    return code


def cmd_list(args) -> int:
    rest = [a for a in args if a not in ("--অনলাইন", "--online")]
    if len(rest) != len(args):
        return _list_online(rest)
    items = installed()
    if not items:
        print("কোনো জোছনা প্যাকেজ বসানো নেই।  বসাতে:  josna install নাম")
        return 0
    print(f"বসানো জোছনা প্যাকেজ ({bn_num(len(items))}টি), ফোল্ডার: {packages_dir()}\n")
    for m in items:
        print(f"  {m['নাম']:<24} {m['সংস্করণ']:<10} {m['বিবরণ']}")
    return 0


def cmd_package(args) -> int:
    args = list(args)
    from .keywords import normalize_word
    # "ছাড়া" দুইভাবে টাইপ হতে পারে (এক অক্ষরে বা ড + নুক্তা), তাই মিলিয়ে নেওয়ার আগে এক রূপে আনা
    known = {normalize_word(k): v for k, v in (("--জমা", "submit"), ("--submit", "submit"),
                                               ("--ব্রাউজার-ছাড়া", "quiet"), ("--no-browser", "quiet"))}
    flags = {known[normalize_word(a)] for a in args if normalize_word(a) in known}
    args = [a for a in args if normalize_word(a) not in known]
    if "submit" in flags:
        return _submit(args[0] if args else ".", "quiet" not in flags)
    out = _opt(args, "-o", "--out") or "dist"
    try:
        build_zip(args[0] if args else ".", out)
    except PackageError as e:
        sys.stderr.write(f"ভুল: {e}\n")
        return 1
    return 0
