"""ওয়েবসাইট ইন্টারনেটে তোলা।

    josna প্রকাশ [ফোল্ডার|ফাইল.jn]    কোথায় তুলবেন জিজ্ঞেস করে
        --জিপ          সাইট.zip বানাও (Netlify Drop এ টেনে ছাড়ার জন্য)
        --নেটলিফাই     Netlify API দিয়ে তোলো (পরেরবার একই সাইট হালনাগাদ হয়)
        --গিটহাব       ফোল্ডারের git রিমোটের gh-pages ব্রাঞ্চে পাঠাও
        --হ্যাঁ          ফাইলের তালিকা দেখানোর পর আর জিজ্ঞেস কোরো না
        --বদলে-দাও      gh-pages ব্রাঞ্চে অন্য জিনিস থাকলেও নতুন সাইট বসাও
        --টোকেন-ভুলে-যাও  জমা রাখা Netlify টোকেন মুছে দাও
        --ব্রাউজার-ছাড়া   ঠিকানা শুধু ছাপাও

প্রথম ধাপে একটা আলাদা অস্থায়ী ফোল্ডারে সাধারণ HTML এর সাইট বানানো হয় (`ওয়েবসাইট` লাইব্রেরির
প্রোগ্রাম থাকলে সেটা চালিয়ে, নাহলে ফোল্ডারের ফাইলগুলো থেকে)। ব্যবহারকারী যে তালিকা দেখেন,
হুবহু সেই ফাইলগুলোই তোলা হয়। গোপন ফাইল বাদ যায়।
"""

from __future__ import annotations

import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from .errors import bn_num
from .keywords import normalize_word
from .packages import _allowed_url, home, private_reason
from .share import find_keys, open_url

NETLIFY_API = "https://api.netlify.com/api/v1"
NETLIFY_DROP = "https://app.netlify.com/drop"
NETLIFY_TOKENS = "https://app.netlify.com/user/applications#personal-access-tokens"
ZIP_NAME = "সাইট.zip"
ZIP_MARK = b"josna-publish"         # নিজের বানানো zip চেনার চিহ্ন (অন্যের zip এর ওপর লেখা হয় না)
COMMIT_MARK = "Josna-Publish: yes"  # gh-pages এর কমিটটা আমাদের বানানো কিনা
SITE_MARK = ".josna-site"
MAX_FILES = 3000
MAX_FILE = 25 * 1024 * 1024
MAX_TOTAL = 100 * 1024 * 1024
MAX_PAGES = 300
EXPORT_TIMEOUT = 60
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class PublishError(Exception):
    """বাংলা বার্তাসহ প্রকাশের ভুল।"""


class NeedConfirm(PublishError):
    """gh-pages ব্রাঞ্চে অন্য জিনিস আছে; ব্যবহারকারীর সম্মতি ছাড়া বদলানো হবে না।"""


# ─────────────────────────── কোন ধরনের সাইট ───────────────────────────
_IMPORT_RE = re.compile(r"^\s*(?:আমদানি|import)\s+(.+)$", re.MULTILINE)
_FROM_RE = re.compile(r"^\s*(?:থেকে|from)\s+([^\s]+)\s+(?:আমদানি|import)(?!\S)", re.MULTILINE)
_DYNAMIC = ("flask", "fastapi", "django", "bottle", "aiohttp", "tornado", "streamlit")


def imported_modules(source: str) -> set:
    """প্রোগ্রামটি কোন কোন লাইব্রেরি আমদানি করে (প্রথম অংশের নাম)।"""
    source = re.sub(r"#.*", "", normalize_word(source))
    names = set()
    for match in _FROM_RE.finditer(source):
        names.add(match.group(1).split(".")[0])
    for match in _IMPORT_RE.finditer(source):
        for part in match.group(1).split(","):
            words = part.split()
            if words:
                names.add(words[0].split(".")[0])
    return names


def _programs(folder: str):
    """ফোল্ডারের প্রোগ্রামগুলো থেকে (ওয়েবসাইট লাইব্রেরিরগুলো, Flask ইত্যাদিরগুলো)।"""
    from .files import iter_jn_files, read_source
    sites, dynamic = [], []
    found = iter_jn_files([folder])
    found += [os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".py")]
    for path in found[:500]:
        try:
            if os.path.getsize(path) > 1024 * 1024:
                continue
            modules = imported_modules(read_source(path))
        except (OSError, UnicodeDecodeError):
            continue
        if path.endswith(".jn") and normalize_word("ওয়েবসাইট") in modules:
            sites.append(path)
        elif modules & set(_DYNAMIC):
            dynamic.append(path)
    return sites, dynamic


def _choose_program(folder: str, sites: list) -> str:
    preferred = [normalize_word(n) for n in ("main.jn", "app.jn", "সাইট.jn", "ওয়েবসাইট.jn")]
    top = {normalize_word(os.path.basename(p)): p for p in sites if os.path.dirname(p) == folder}
    for name in preferred:
        if name in top:
            return top[name]
    if len(sites) == 1:
        return sites[0]
    names = ", ".join(os.path.relpath(p, folder) for p in sites[:6])
    raise PublishError(f"এই ফোল্ডারে একাধিক ওয়েবসাইট প্রোগ্রাম আছে ({names})। "
                       "কোনটা তুলবেন তার নাম দিন:  josna প্রকাশ সাইট.jn")


_DYNAMIC_MESSAGE = ("এটা চলন্ত (ডায়নামিক) সার্ভারের প্রোগ্রাম (Flask, FastAPI ইত্যাদি)। এভাবে প্রকাশ করা যায় শুধু স্থির "
                    "HTML পাতা। সার্ভার চালানো যায় এমন হোস্টিং লাগবে।")


# ─────────────────────────── ওয়েবসাইট লাইব্রেরি থেকে HTML ───────────────────────────
_LINK_RE = re.compile(r"""(?P<head>\b(?:href|src|action|poster)\s*=\s*(?P<q>["']))(?P<url>[^"'<>]*)(?P=q)""",
                      re.IGNORECASE)
_CSS_URL_RE = re.compile(r"""(?P<head>url\(\s*["']?)(?P<url>/(?!/)[^)"'\s]*)""")


def _internal(url: str, page: str):
    """পাতার একটা লিংক নিজের সাইটের হলে (পথ, ?…#… অংশ), নাহলে None।"""
    url = url.strip()
    if not url or url.startswith(("#", "?", "//")) or re.match(r"[a-zA-Z][\w+.-]*:", url):
        return None
    parts = urllib.parse.urlsplit(urllib.parse.urljoin("http://site" + urllib.parse.quote(page), url))
    if parts.netloc != "site":
        return None
    suffix = ("?" + parts.query if parts.query else "") + ("#" + parts.fragment if parts.fragment else "")
    return unicodedata.normalize("NFKC", urllib.parse.unquote(parts.path)) or "/", suffix


def _safe_relative(path: str):
    """URL এর পথ থেকে ফাইলের নিরাপদ আপেক্ষিক পথ; বিপজ্জনক হলে None।"""
    parts = [p for p in path.split("/") if p]
    for part in parts:
        if part in (".", "..") or any(c in '<>:"|?*\\' or ord(c) < 32 for c in part):
            return None
    return "/".join(parts)


def _relative_link(target: str, current: str) -> str:
    """current ফাইল থেকে target (ফাইল, অথবা '/' দিয়ে শেষ হলে ফোল্ডার) এ যাওয়ার আপেক্ষিক ঠিকানা।"""
    folder = target == "" or target.endswith("/")
    rel = posixpath.relpath(target.rstrip("/") or ".", posixpath.dirname(current) or ".")
    if folder:
        rel = "./" if rel == "." else rel + "/"
    for char, code in (("%", "%25"), (" ", "%20"), ("#", "%23"), ("?", "%3F"), ('"', "%22"), ("'", "%27")):
        rel = rel.replace(char, code)
    return rel


def _write(root: str, rel: str, data: bytes) -> None:
    full = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as fh:
        fh.write(data)


def _redirect_page(target: str) -> bytes:
    """স্থির সাইটে 302 হয় না, তাই পাতাটা নিজে থেকে পরের ঠিকানায় যায়।"""
    return (f'<!doctype html>\n<meta charset="utf-8">\n<meta http-equiv="refresh" content="0; url={target}">\n'
            f'<a href="{target}">পরের পাতায় যান</a>\n').encode("utf-8")


def export_site(site, out: str) -> dict:
    """`ওয়েবসাইট.সাইট` এর পাতাগুলো সার্ভার না চালিয়ে ফাইলে লেখা (ওয়েবসাইট.রপ্তানি এখান থেকে চলে)।

    প্যারামিটার ছাড়া সব GET পাতা আর সেগুলোর লিংক ধরে পাওয়া পাতা রপ্তানি হয়। লিংকগুলো আপেক্ষিক করা হয়,
    যাতে GitHub Pages এর মতো উপ-ফোল্ডার ঠিকানাতেও কাজ করে। ফল: {"pages", "warnings", "skipped"}।
    """
    out = os.path.abspath(out)
    if os.path.isdir(out) and os.listdir(out) and not os.path.isfile(os.path.join(out, SITE_MARK)):
        raise PublishError(f"'{out}' ফোল্ডারে আগে থেকে অন্য ফাইল আছে। খালি বা নতুন ফোল্ডারের নাম দিন।")
    os.makedirs(out, exist_ok=True)
    _write(out, SITE_MARK, b"josna\n")
    warnings, skipped = [], []

    def warn(text):
        if text not in warnings:
            warnings.append(text)

    statics = [(prefix, folder) for prefix, folder in site._স্থির]
    routes = [(path, set(methods)) for path, methods in site._পথগুলো]
    queue = [("/", False)]
    for path, methods in routes:
        if "GET" in methods and "<" not in path:
            queue.append((path, False))
        elif "GET" not in methods:
            warn(f"'{path}' শুধু {', '.join(sorted(methods))} অনুরোধ নেয়। স্থির সাইটে এটা (যেমন ফর্ম জমা) কাজ করবে না।")

    pages = {}                  # URL পথ → (ফাইল, বাইট, HTML কিনা)
    redirects = {}              # URL পথ → যেখানে পাঠায়
    seen = set()
    while queue:
        path, from_link = queue.pop(0)
        path = unicodedata.normalize("NFKC", path)
        if path in seen or any(path.startswith(prefix) for prefix, _ in statics):
            continue
        seen.add(path)
        if len(pages) >= MAX_PAGES:
            warn(f"{bn_num(MAX_PAGES)}টির বেশি পাতা আছে, বাকিগুলো রপ্তানি হয়নি।")
            break
        answer = site.সামলাও("GET", urllib.parse.quote(path))
        status, kind = answer.অবস্থা, str(answer.ধরন or "")
        body = answer.দেহ if isinstance(answer.দেহ, bytes) else str(answer.দেহ).encode("utf-8")
        location = answer.শিরোনাম.get("Location")
        if 300 <= status < 400 and location:
            redirects[path] = urllib.parse.unquote(location)
            found = _internal(redirects[path], path)
            if found:
                queue.append((found[0], True))
            body, kind = b"", "text/html"
        elif status >= 500:
            raise PublishError(f"'{path}' পাতাটি বানাতে গিয়ে প্রোগ্রামে ভুল হয়েছে।")
        elif status != 200:
            if status == 404 and from_link:
                warn(f"'{path}' এর লিংক আছে, কিন্তু পাতাটি নেই।")
            elif status not in (404, 405):      # 405: শুধু POST এর পথ, আগেই জানানো হয়েছে
                warn(f"'{path}' পাতাটি {bn_num(status)} অবস্থা দেয়, তাই রাখা হয়নি।")
            continue
        html = kind.startswith("text/html")
        rel = _safe_relative(path)
        if rel is None:
            warn(f"'{path}' নামে ফাইল বানানো যায় না, তাই বাদ গেল।")
            continue
        if html and not rel.endswith((".html", ".htm")):
            rel = rel + "/index.html" if rel else "index.html"
        elif not html and "." not in rel.rsplit("/", 1)[-1]:
            warn(f"'{path}' পাতা নয় (যেমন JSON/API), স্থির সাইটে এটা চলবে না।")
            continue
        pages[path] = (rel, body, html)
        if not html:
            continue
        text = body.decode("utf-8", "replace")
        if re.search(r"""<form\b[^>]*\bmethod\s*=\s*["']?post""", text, re.IGNORECASE):
            warn(f"'{path}' এর ফর্ম জমা দেওয়ার জন্য সার্ভার লাগে। স্থির সাইটে কাজ করবে না।")
        if "fetch(" in text or "XMLHttpRequest" in text:
            warn(f"'{path}' এর স্ক্রিপ্ট সার্ভারে অনুরোধ পাঠায়। স্থির সাইটে সেটা কাজ নাও করতে পারে।")
        for match in _LINK_RE.finditer(text):
            found = _internal(match.group("url").replace("&amp;", "&"), path)
            if found:
                if found[1].startswith("?"):
                    warn(f"'{found[0]}{found[1].split('#')[0]}' এর মতো ?… লিংক স্থির সাইটে আলাদা পাতা দেখায় না।")
                queue.append((found[0], True))

    for path, methods in routes:
        if "<" in path and "GET" in methods:
            pattern = re.compile("^" + re.sub(r"\\<[^>]*?\\>|<[^>]*>", "[^?]+", re.escape(path)) + "/?$")
            if not any(pattern.match(url) for url in pages):
                warn(f"'{path}' এর কোনো লিংক কোনো পাতায় নেই, তাই এই পাতাগুলো রপ্তানি হয়নি।")

    def link_for(url: str, current: str):
        found = _internal(url.replace("&amp;", "&"), current[0])
        if not found:
            return None
        path, suffix = found
        page = pages.get(path) or pages.get(path.rstrip("/") or "/")
        if page:
            target = page[0][:-len("index.html")] if page[0].endswith("index.html") else page[0]
        else:
            target = _safe_relative(path)
            if target is None:
                return None
        return _relative_link(target, current[1]) + suffix.replace("&", "&amp;")

    for path, (rel, body, html) in pages.items():
        if path in redirects:
            target = redirects[path].replace("&", "&amp;").replace('"', "&quot;")
            body = _redirect_page(link_for(target, (path, rel)) or target)
        elif html:
            def fix(match, current=(path, rel)):
                new = link_for(match.group("url"), current)
                if new is None:
                    return match.group(0)
                return match.group("head") + new + match.groupdict().get("q", "")
            body = _CSS_URL_RE.sub(fix, _LINK_RE.sub(fix, body.decode("utf-8", "replace"))).encode("utf-8")
        _write(out, rel, body)
    if not any(rel == "index.html" for rel, _, _ in pages.values()):
        warn('প্রথম পাতা নেই। @সাইট.পাতা("/") দিয়ে একটি প্রথম পাতা বানান।')

    for prefix, folder in statics:
        base = _safe_relative(prefix)
        if base is None or not os.path.isdir(folder):
            warn(f"স্থির ফোল্ডার '{folder}' পাওয়া যায়নি।")
            continue
        if os.path.normcase(os.path.realpath(out) + os.sep).startswith(os.path.normcase(os.path.realpath(folder) + os.sep)):
            warn(f"রপ্তানির ফোল্ডারটি স্থির ফোল্ডার '{folder}' এর ভিতরে, তাই সেটা কপি করা হলো না।")
            continue
        for rel, full in _walk_public(folder, skipped, base):
            _write_copy(full, out, posixpath.join(base, rel))
    return {"pages": len(pages), "warnings": warnings, "skipped": skipped}


def export_from_env(site) -> None:
    """`josna প্রকাশ` যখন প্রোগ্রামটি চালায়: সাইট.চালাও() সার্ভার না খুলে রপ্তানি করে।"""
    out, report = os.environ["JOSNA_EXPORT"], os.environ["JOSNA_EXPORT_REPORT"]
    if os.path.exists(report):      # প্রোগ্রামে একাধিক চালাও() থাকলে প্রথমটাই
        return
    try:
        result = export_site(site, out)
    except PublishError as e:
        result = {"error": str(e)}
    with open(report, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)


def _run_export(program: str, out: str) -> dict:
    """প্রোগ্রামটি আলাদা প্রসেসে চালিয়ে রপ্তানি করা (ইনপুট বন্ধ, সময় বাঁধা)।"""
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe" and os.path.isfile(os.path.join(os.path.dirname(exe), "python.exe")):
        exe = os.path.join(os.path.dirname(exe), "python.exe")
    parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "report.json")
        env = dict(os.environ, JOSNA_EXPORT=out, JOSNA_EXPORT_REPORT=report, JOSNA_NO_BROWSER="1",
                   PYTHONIOENCODING="utf-8", JOSNA_COLOR="0",
                   PYTHONPATH=parent + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""))
        try:
            done = subprocess.run([exe, "-m", "josna", "run", program], cwd=os.path.dirname(program), env=env,
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=EXPORT_TIMEOUT,
                                  creationflags=_NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise PublishError(f"প্রোগ্রামটি {bn_num(EXPORT_TIMEOUT)} সেকেন্ডেও শেষ হয়নি। "
                               "সাইট.চালাও() এর আগে যেন অনেকক্ষণের কাজ না থাকে।") from None
        trace = done.stderr.decode("utf-8", "replace").strip()[-1500:]
        if os.path.isfile(report):
            with open(report, encoding="utf-8") as fh:
                result = json.load(fh)
        elif done.returncode:
            raise PublishError("প্রোগ্রাম চালাতে গিয়ে ভুল হয়েছে:\n" + trace)
        else:
            raise PublishError("প্রোগ্রামটি সাইট.চালাও() ডাকে না, তাই পাতা বানানো গেল না। শেষে সাইট.চালাও() লিখুন।")
    if result.get("error"):
        raise PublishError(result["error"] + ("\n" + trace if trace else ""))
    return result


# ─────────────────────────── স্থির ফোল্ডার তৈরি ───────────────────────────
def _own_zip(path: str) -> bool:
    try:
        with zipfile.ZipFile(path) as zf:
            return zf.comment == ZIP_MARK
    except (OSError, zipfile.BadZipFile):
        return False


def _walk_public(folder: str, skipped: list, label: str = ""):
    """তোলার মতো ফাইল: (আপেক্ষিক পথ, পূর্ণ পথ)। বাদ পড়াগুলো কারণসহ skipped এ যায়।"""
    root = os.path.realpath(folder)

    def outside(full):      # লিংক বা junction দিয়ে বাইরের ফাইল (যেমন নিজের চাবি) যেন চলে না যায়
        real = os.path.realpath(full)
        return os.path.islink(full) or os.path.normcase(real) != os.path.normcase(
            os.path.join(root, os.path.relpath(full, folder)))

    for base, dirs, files in os.walk(folder):
        here = os.path.relpath(base, folder).replace("\\", "/")
        here = "" if here == "." else here + "/"
        shown = (label + "/" if label else "") + here
        keep = []
        for d in sorted(dirs):
            reason = private_reason(d, True) or ("অন্য জায়গার লিংক" if outside(os.path.join(base, d)) else "")
            if reason:
                skipped.append([shown + d + "/", reason])
            else:
                keep.append(d)
        dirs[:] = keep
        for name in sorted(files):
            full = os.path.join(base, name)
            reason = private_reason(name)
            if not reason and outside(full):
                reason = "অন্য জায়গার লিংক"
            if not reason and name.lower().endswith(".zip") and _own_zip(full):
                reason = "আগের বার বানানো সাইটের zip"
            if not reason and os.path.getsize(full) > MAX_FILE:
                reason = f"{bn_num(MAX_FILE // (1024 * 1024))} MB এর চেয়ে বড়"
            if not reason and _has_key(full):
                reason = "ভিতরে API চাবি বা গোপন টোকেনের মতো লেখা"
            if reason:
                skipped.append([shown + name, reason])
            else:
                yield here + name, full


def _has_key(path: str) -> bool:
    if os.path.getsize(path) > 3 * 1024 * 1024:
        return False
    with open(path, "rb") as fh:
        data = fh.read()
    return b"\0" not in data[:4096] and bool(find_keys(data.decode("utf-8", "replace")))


def _write_copy(source: str, root: str, rel: str) -> None:
    full = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    shutil.copyfile(source, full)


def prepare(path: str = ".") -> dict:
    """তোলার জন্য অস্থায়ী ফোল্ডারে সাইট বানানো। কাজ শেষে discard(plan) ডাকতে হয়।"""
    path = os.path.abspath(path)
    program, dynamic = "", []
    if os.path.isfile(path):
        folder = os.path.dirname(path)
        from .files import read_source
        try:
            website = path.endswith(".jn") and normalize_word("ওয়েবসাইট") in imported_modules(read_source(path))
        except (OSError, UnicodeDecodeError):
            raise PublishError(f"'{path}' ফাইলটি পড়া যায়নি। ফাইলটি UTF-8 এ সেভ করা আছে কিনা দেখুন।") from None
        if not website:
            raise PublishError("ফোল্ডারের নাম দিন, অথবা `ওয়েবসাইট` লাইব্রেরি ব্যবহার করে এমন .jn ফাইল দিন।")
        program = path
    elif os.path.isdir(path):
        folder = path
        sites, dynamic = _programs(folder)
        if sites:
            program = _choose_program(folder, sites)
        elif not os.path.isfile(os.path.join(folder, "index.html")):
            if dynamic:
                raise PublishError(_DYNAMIC_MESSAGE)
            raise PublishError("এখানে তোলার মতো ওয়েবসাইট পাওয়া যায়নি। ফোল্ডারে index.html, অথবা `ওয়েবসাইট` লাইব্রেরি "
                               "ব্যবহার করা একটি .jn প্রোগ্রাম থাকতে হবে।")
    else:
        raise PublishError(f"'{path}' পাওয়া যায়নি।")

    stage = tempfile.mkdtemp(prefix="josna-publish-")
    plan = {"folder": folder, "stage": stage, "kind": "export" if program else "static",
            "program": program, "skipped": [], "warnings": [], "files": [], "size": 0}
    try:
        if program:
            report = _run_export(program, stage)
            os.remove(os.path.join(stage, SITE_MARK))
            plan["warnings"], plan["skipped"] = report["warnings"], report["skipped"]
        else:
            count = size = 0
            for rel, full in _walk_public(folder, plan["skipped"]):
                _write_copy(full, stage, rel)
                count, size = count + 1, size + os.path.getsize(full)
                if count > MAX_FILES or size > MAX_TOTAL:
                    break           # সীমা ছাড়িয়েছে; _measure বার্তা দেবে, বাকিটা কপি করার দরকার নেই
            if dynamic:
                plan["warnings"].append("ফোল্ডারে সার্ভারের প্রোগ্রামও আছে। শুধু স্থির ফাইলগুলো কাজ করবে।")
        _measure(plan)
    except BaseException:
        discard(plan)
        raise
    return plan


def _measure(plan: dict) -> None:
    files, total = [], 0
    for base, dirs, names in os.walk(plan["stage"]):
        dirs.sort()
        for name in sorted(names):
            full = os.path.join(base, name)
            rel = os.path.relpath(full, plan["stage"]).replace("\\", "/")
            size = os.path.getsize(full)
            if plan["kind"] == "export" and _has_key(full):
                raise PublishError(f"তৈরি হওয়া '{rel}' পাতায় API চাবির মতো লেখা দেখা যাচ্ছে। পাতায় চাবি রাখলে সবাই "
                                   "দেখতে পাবে। প্রোগ্রাম থেকে সেটা সরিয়ে আবার চেষ্টা করুন।")
            files.append((rel, size))
            total += size
    if not files:
        raise PublishError("তোলার মতো কোনো ফাইল পাওয়া যায়নি।")
    if len(files) > MAX_FILES or total > MAX_TOTAL:
        raise PublishError(f"সাইটটি অনেক বড় ({bn_num(len(files))}টি ফাইল, {size_text(total)})। সর্বোচ্চ "
                           f"{bn_num(MAX_FILES)}টি ফাইল আর {size_text(MAX_TOTAL)}।")
    if not any(rel == "index.html" for rel, _ in files):
        plan["warnings"].append("index.html নেই, তাই সাইটের ঠিকানায় প্রথম পাতা খুলবে না।")
    plan["files"], plan["size"] = files, total


def discard(plan: dict) -> None:
    shutil.rmtree(plan["stage"], ignore_errors=True)


def size_text(size: int) -> str:
    if size < 1024:
        return f"{bn_num(size)} বাইট"
    if size < 1024 * 1024:
        return f"{bn_num(round(size / 1024, 1))} KB"
    return f"{bn_num(round(size / (1024 * 1024), 1))} MB"


# ─────────────────────────── zip ───────────────────────────
def _zip_bytes(plan: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as zf:
        for rel, _ in plan["files"]:
            zf.write(os.path.join(plan["stage"], *rel.split("/")), rel)
        zf.comment = ZIP_MARK
    return buffer.getvalue()


def make_zip(plan: dict) -> str:
    """ফোল্ডারে সাইট.zip বানানো। অন্য কারও বানানো একই নামের ফাইল থাকলে নতুন নাম।"""
    stem, ext = os.path.splitext(ZIP_NAME)
    for n in range(1, 100):
        target = os.path.join(plan["folder"], ZIP_NAME if n == 1 else f"{stem}-{bn_num(n)}{ext}")
        if not os.path.lexists(target) or (not os.path.islink(target) and _own_zip(target)):
            break
    else:
        raise PublishError("সাইট.zip নামে অনেকগুলো ফাইল আছে। কয়েকটা সরিয়ে আবার চেষ্টা করুন।")
    tmp = target + ".josna-tmp"
    try:
        with open(tmp, "wb") as fh:
            fh.write(_zip_bytes(plan))
        os.replace(tmp, target)
    except OSError as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise PublishError(f"zip ফাইল লেখা যায়নি: {e.strerror or e}") from None
    return target


# ─────────────────────────── Netlify ───────────────────────────
def _config_path() -> str:
    return os.path.join(home(), "netlify.json")


def _load_config() -> dict:
    try:
        with open(_config_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    if not isinstance(data.get("sites"), dict):
        data["sites"] = {}
    return data


def _save_config(data: dict) -> None:
    path = _config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    # শুধু নিজের পড়ার অনুমতি (0600) দিয়েই ফাইলটা তৈরি হয়, কারণ ভিতরে টোকেন থাকতে পারে
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _site_key(folder: str) -> str:
    return os.path.normcase(os.path.realpath(folder))


def saved_token() -> str:
    return os.environ.get("NETLIFY_AUTH_TOKEN", "").strip() or str(_load_config().get("token") or "")


def saved_site(folder: str) -> dict:
    site = _load_config()["sites"].get(_site_key(folder))
    return site if isinstance(site, dict) else {}


def forget_token() -> bool:
    data = _load_config()
    if not data.pop("token", None):
        return False
    _save_config(data)
    return True


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """টোকেন যেন অন্য ঠিকানায় চলে না যায়, তাই redirect মানা হয় না।"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _Missing(PublishError):
    pass


def _netlify(method: str, path: str, token: str, body: bytes | None = None, ctype: str = "") -> dict:
    base = os.environ.get("JOSNA_NETLIFY_API") or NETLIFY_API
    if not _allowed_url(base):
        raise PublishError("Netlify এর ঠিকানা নিরাপদ (https) নয়।")
    headers = {"Authorization": "Bearer " + token, "User-Agent": "josna-publish"}
    if ctype:
        headers["Content-Type"] = ctype
    request = urllib.request.Request(base.rstrip("/") + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=120) as answer:
            data = json.loads(answer.read(5 * 1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise PublishError("Netlify টোকেনটি মানেনি। নতুন টোকেন দিন। (জমা রাখা টোকেন মুছতে:  "
                               "josna প্রকাশ --টোকেন-ভুলে-যাও)") from None
        if e.code == 404:
            raise _Missing("Netlify তে সাইটটি পাওয়া যায়নি।") from None
        if e.code == 429:
            raise PublishError("Netlify তে অল্প সময়ে অনেকবার তোলা হয়েছে। কয়েক মিনিট পরে আবার চেষ্টা করুন।") from None
        raise PublishError(f"Netlify কাজটি করেনি (HTTP {e.code})।") from None
    except (OSError, ValueError) as e:
        reason = str(getattr(e, "reason", e)).replace(token, "…")
        raise PublishError(f"Netlify এর সাথে যোগাযোগ করা যায়নি: {reason}") from None
    if not isinstance(data, dict):
        raise PublishError("Netlify এর উত্তর বোঝা যায়নি।")
    return data


def _ident(data: dict) -> str:
    value = str(data.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):    # ঠিকানার অংশ হবে, তাই যাচাই
        raise PublishError("Netlify এর উত্তর বোঝা যায়নি।")
    return value


def netlify_publish(plan: dict, token: str, remember: bool = False, wait: float = 90) -> dict:
    """zip বানিয়ে Netlify তে তোলা। ফল: {"url", "admin", "created", "ready"}।"""
    import time
    token = token.strip()
    if not re.fullmatch(r"[\x21-\x7e]{1,500}", token):
        raise PublishError("টোকেনটি ঠিক নয়। Netlify থেকে পুরোটা কপি করে দিন।")
    package = _zip_bytes(plan)
    site = saved_site(plan["folder"])
    deploy = None
    if re.fullmatch(r"[A-Za-z0-9_-]+", str(site.get("id") or "")):
        try:
            deploy = _netlify("POST", f"/sites/{site['id']}/deploys", token, package, "application/zip")
        except _Missing:
            site = {}           # Netlify থেকে সাইটটা মুছে ফেলা হয়েছে, নতুন বানানো হবে
    created = deploy is None
    if created:
        made = _netlify("POST", "/sites", token, b"{}", "application/json")
        site = {"id": _ident(made), "url": str(made.get("ssl_url") or made.get("url") or ""),
                "admin": str(made.get("admin_url") or "")}
        _remember(plan["folder"], site, "")      # তোলা আটকে গেলেও পরেরবার যেন আরেকটা খালি সাইট না হয়
        deploy = _netlify("POST", f"/sites/{site['id']}/deploys", token, package, "application/zip")
    deploy_id = _ident(deploy)
    pause = float(os.environ.get("JOSNA_NETLIFY_POLL") or 1.5)
    deadline = time.monotonic() + wait
    while deploy.get("state") != "ready":
        if deploy.get("state") == "error":
            raise PublishError("Netlify সাইটটি বানাতে পারেনি: " + str(deploy.get("error_message") or "অজানা কারণ")[:300])
        if time.monotonic() > deadline:
            break
        time.sleep(pause)
        deploy = _netlify("GET", f"/deploys/{deploy_id}", token)
    site["url"] = str(deploy.get("ssl_url") or site.get("url") or deploy.get("url") or "")
    _remember(plan["folder"], site, token if remember else "")
    return {"url": site["url"], "admin": str(site.get("admin") or ""), "created": created,
            "ready": deploy.get("state") == "ready"}


def _remember(folder: str, site: dict, token: str) -> None:
    data = _load_config()
    data["sites"][_site_key(folder)] = site
    if token:
        data["token"] = token
    _save_config(data)


# ─────────────────────────── GitHub Pages ───────────────────────────
def _git(args: list, cwd: str, env: dict | None = None, check: bool = True, prompt: bool = False):
    """git চালানো (কখনো শেল দিয়ে নয়)। অন্য রিপোর পরিবেশ চলক বাদ দেওয়া হয়।"""
    clean = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    if not prompt:
        clean["GIT_TERMINAL_PROMPT"] = "0"      # এডিটরে প্রশ্নের জবাব দেওয়ার জায়গা নেই, আটকে থাকবে
    clean.update(env or {})
    try:
        done = subprocess.run(["git"] + args, cwd=cwd, env=clean, capture_output=True, timeout=300,
                              creationflags=0 if prompt else _NO_WINDOW)
    except FileNotFoundError:
        raise PublishError("git পাওয়া যায়নি। git-scm.com থেকে Git ইনস্টল করুন।") from None
    except subprocess.TimeoutExpired:
        raise PublishError("git অনেকক্ষণেও কাজ শেষ করেনি। ইন্টারনেট আর GitHub এ সাইন-ইন দেখে নিন।") from None
    if check and done.returncode:
        raise PublishError("git এ ভুল হয়েছে:\n" + _hide_secret(done.stderr.decode("utf-8", "replace").strip()[-600:]))
    return done.returncode, done.stdout.decode("utf-8", "replace").strip()


def _hide_secret(text: str) -> str:
    return re.sub(r"(https?://)[^/@\s]+@", r"\1", text)     # রিমোট ঠিকানায় টোকেন থাকতে পারে


def pages_address(url: str) -> str:
    """GitHub রিমোটের ঠিকানা থেকে Pages এর ঠিকানা; GitHub না হলে ""।"""
    match = re.match(r"(?:https?://(?:[^/@]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])"
                     r"([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$", url)
    if not match:
        return ""
    owner, repo = match.group(1).lower(), match.group(2)
    return f"https://{owner}.github.io/" + ("" if repo.lower() == owner + ".github.io" else repo + "/")


def github_target(folder: str) -> dict:
    """কোন রিপো আর রিমোটে যাবে। git রিপো বা রিমোট না থাকলে PublishError।"""
    code, gitdir = _git(["rev-parse", "--absolute-git-dir"], folder, check=False)
    if code:
        raise PublishError("এই ফোল্ডারটি git রিপোজিটরিতে নেই। আগে GitHub এ রিপোজিটরি বানিয়ে ফোল্ডারে চালান:\n"
                           "  git init\n  git remote add origin https://github.com/<আপনার-নাম>/<রিপো>.git")
    remotes = _git(["remote"], folder)[1].split()
    if "origin" in remotes:
        remote = "origin"
    elif len(remotes) == 1 and not remotes[0].startswith("-"):
        remote = remotes[0]
    else:
        raise PublishError("কোন রিমোটে পাঠাব বোঝা যাচ্ছে না। একটি origin রিমোট যোগ করুন:  git remote add origin <ঠিকানা>")
    url = _git(["remote", "get-url", "--push", remote], folder)[1]
    return {"gitdir": gitdir, "remote": remote, "url": _hide_secret(url), "pages": pages_address(url)}


def github_publish(plan: dict, replace: bool = False, prompt: bool = False) -> dict:
    """gh-pages ব্রাঞ্চে সাইটটা পাঠানো।

    বর্তমান ব্রাঞ্চ, ইনডেক্স আর ফোল্ডারের ফাইল ছোঁয়া হয় না: আলাদা অস্থায়ী ইনডেক্সে গাছ বানিয়ে
    সরাসরি কমিট করা হয়। নতুন কমিট আগের gh-pages এর ওপরে বসে, তাই কখনো force-push লাগে না।
    """
    folder, stage = plan["folder"], plan["stage"]
    target = github_target(folder)
    remote = target["remote"]
    listing = _git(["ls-remote", remote, "refs/heads/gh-pages"], folder, prompt=prompt)[1]
    parent = listing.split()[0] if listing else ""
    if parent:
        _git(["fetch", "--quiet", "--no-tags", remote, "refs/heads/gh-pages"], folder, prompt=prompt)
        message = _git(["log", "-1", "--format=%B", parent], folder)[1]
        if COMMIT_MARK not in message and not replace:
            names = _git(["-c", "core.quotepath=false", "ls-tree", "--name-only", parent], folder)[1].splitlines()
            raise NeedConfirm("রিমোটের gh-pages ব্রাঞ্চে আগে থেকে অন্য কিছু আছে (" + ", ".join(names[:6]) +
                              (" …" if len(names) > 6 else "") + ")। এগুলোর জায়গায় নতুন সাইট বসবে। আগের জিনিস "
                              "ব্রাঞ্চের ইতিহাসে থেকে যাবে।")
    with open(os.path.join(stage, ".nojekyll"), "wb"):
        pass                    # নাহলে GitHub _ দিয়ে শুরু হওয়া ফাইল বাদ দেয়
    try:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": os.path.join(tmp, "index")}
            base = ["--git-dir=" + target["gitdir"], "--work-tree=" + stage,
                    "-c", "core.autocrlf=false", "-c", "core.sparseCheckout=false"]
            _git(base + ["add", "-A", "-f", "."], stage, env)
            tree = _git(base + ["write-tree"], stage, env)[1]
    finally:
        os.remove(os.path.join(stage, ".nojekyll"))
    result = {"pages": target["pages"], "url": target["url"], "unchanged": False}
    if parent and tree == _git(["rev-parse", parent + "^{tree}"], folder)[1]:
        result["unchanged"] = True
        return result
    if _git(["var", "GIT_COMMITTER_IDENT"], folder, check=False)[0]:
        raise PublishError('git আপনার নাম জানে না। একবার চালান:\n  git config --global user.name "আপনার নাম"\n'
                           '  git config --global user.email "you@example.com"')
    message = f"জোছনা প্রকাশ: {bn_num(len(plan['files']))}টি ফাইল\n\n{COMMIT_MARK}"
    commit = _git(["commit-tree", tree] + (["-p", parent] if parent else []) + ["-m", message], folder)[1]
    _git(["push", remote, f"{commit}:refs/heads/gh-pages"], folder, prompt=prompt)
    return result


PAGES_SETTING = ("প্রথমবার GitHub এ একটি সেটিং চালু করতে হবে: রিপোজিটরি → Settings → Pages → Build and deployment → "
                 "Source: Deploy from a branch → Branch: gh-pages, ফোল্ডার / (root) → Save। ফ্রি একাউন্টে রিপোজিটরিটি "
                 "পাবলিক হতে হবে।")
NOT_GITHUB = "রিমোটটি GitHub এর নয়, তাই পাতা নিজে থেকে চালু নাও হতে পারে।"
DROP_HINT = ("এবার পাতাটি খুলে zip ফাইলটি টেনে ছাড়ুন। লগইন না করলে সাইটটি অল্প সময় পরে মুছে যেতে পারে। "
             "রেখে দিতে Netlify এর ফ্রি একাউন্টে লগইন করুন।")


# ─────────────────────────── কমান্ড ───────────────────────────
_OPTIONS = {"--জিপ": "--zip", "--নেটলিফাই": "--netlify", "--গিটহাব": "--github", "--হ্যাঁ": "--yes",
            "--বদলে-দাও": "--replace", "--টোকেন-ভুলে-যাও": "--forget-token", "--ব্রাউজার-ছাড়া": "--no-browser"}
_TARGETS = {"--zip": "zip", "--netlify": "netlify", "--github": "github"}


def _yes(question: str) -> bool:
    if not sys.stdin.isatty():
        raise PublishError("এখানে প্রশ্নের উত্তর দেওয়া যাচ্ছে না। রাজি থাকলে --হ্যাঁ যোগ করুন।")
    return normalize_word(input(question + " (হ্যাঁ/না): ")).strip().lower() in (
        normalize_word("হ্যাঁ"), normalize_word("হ্যা"), "y", "yes")


def _show(plan: dict) -> None:
    if plan["program"]:
        print(f"প্রোগ্রাম '{os.path.relpath(plan['program'], plan['folder'])}' থেকে পাতা বানানো হলো।")
    print(f"\nযে ফাইলগুলো তোলা হবে ({bn_num(len(plan['files']))}টি, মোট {size_text(plan['size'])}):")
    for rel, size in plan["files"][:40]:
        print(f"  {rel}  ({size_text(size)})")
    if len(plan["files"]) > 40:
        print(f"  … আরও {bn_num(len(plan['files']) - 40)}টি")
    if plan["skipped"]:
        print("\nবাদ দেওয়া হলো:")
        for rel, reason in plan["skipped"][:40]:
            print(f"  {rel} — {reason}")
    for warning in plan["warnings"]:
        print(f"\nসতর্কতা: {warning}")
    print()


def _ask_target() -> str:
    if not sys.stdin.isatty():
        raise PublishError("কোথায় তুলবেন বলুন:  --জিপ, --নেটলিফাই অথবা --গিটহাব")
    print("কোথায় তুলবেন?\n  ১. zip বানিয়ে Netlify Drop এ টেনে ছাড়ব (টোকেন লাগে না)\n"
          "  ২. Netlify (আপনার টোকেন দিয়ে; পরেরবার একই সাইট হালনাগাদ হয়)\n"
          "  ৩. GitHub Pages (এই ফোল্ডারের git রিমোটের gh-pages ব্রাঞ্চ)")
    choice = input("নম্বর লিখুন: ").strip().translate(str.maketrans("১২৩", "123"))
    if choice not in ("1", "2", "3"):
        raise PublishError("বাতিল করা হলো।")
    return ("zip", "netlify", "github")[int(choice) - 1]


def _cli_netlify(plan: dict, browser: bool) -> None:
    token, typed = saved_token(), False
    if not token:
        if not sys.stdin.isatty():
            raise PublishError(f"NETLIFY_AUTH_TOKEN পরিবেশ চলকে টোকেন দিন। টোকেন বানাতে: {NETLIFY_TOKENS}")
        import getpass
        print(f"Netlify টোকেন লাগবে। বানাতে: {NETLIFY_TOKENS}")
        token, typed = getpass.getpass("টোকেন পেস্ট করুন (পর্দায় দেখা যাবে না): ").strip(), True
        if not token:
            raise PublishError("টোকেন দেওয়া হয়নি।")
    print("তোলা হচ্ছে…")
    result = netlify_publish(plan, token)
    print(("নতুন সাইট তৈরি হলো" if result["created"] else "সাইট হালনাগাদ হলো") + f": {result['url']}")
    if not result["ready"]:
        print("Netlify এখনও পাতাগুলো সাজাচ্ছে। একটু পরে ঠিকানাটি খুলুন।")
    if typed and _yes("টোকেনটি এই কম্পিউটারে রেখে দেব, যাতে পরেরবার চাইতে না হয়?"):
        data = _load_config()
        data["token"] = token
        _save_config(data)
        print(f"রাখা হলো: {_config_path()}")
    open_url(result["url"], browser)


def _cli_github(plan: dict, replace: bool, yes: bool) -> None:
    prompt = sys.stdin.isatty()
    try:
        result = github_publish(plan, replace, prompt)
    except NeedConfirm as e:
        print(e)
        # --হ্যাঁ শুধু ফাইলের তালিকার জন্য; অন্যের জিনিস সরাতে আলাদা সম্মতি লাগে
        if yes or not _yes("তবুও বদলে দেব?"):
            raise PublishError("কিছু বদলানো হয়নি। রাজি থাকলে --বদলে-দাও যোগ করুন।") from None
        result = github_publish(plan, True, prompt)
    print("কিছু বদলায়নি, সাইট আগের মতোই আছে।" if result["unchanged"] else "gh-pages ব্রাঞ্চে পাঠানো হলো।")
    if result["pages"]:
        print(f"ঠিকানা: {result['pages']}  (চালু হতে কয়েক মিনিট লাগতে পারে)\n{PAGES_SETTING}")
    else:
        print(NOT_GITHUB)


def main(args) -> int:
    if {"-h", "--help"} & set(args):
        print(__doc__.split("\n\nপ্রথম ধাপে")[0])
        return 0
    table = {normalize_word(k): v for k, v in _OPTIONS.items()}
    names = [table.get(normalize_word(a), a) if a.startswith("-") else a for a in args]
    flags = {a for a in names if a.startswith("-")}
    rest = [a for a in names if not a.startswith("-")]
    targets = [_TARGETS[a] for a in sorted(flags) if a in _TARGETS]
    unknown = flags - set(_TARGETS) - {"--yes", "--replace", "--forget-token", "--no-browser"}
    if unknown or len(rest) > 1 or len(targets) > 1:
        sys.stderr.write("ব্যবহার:  josna প্রকাশ [ফোল্ডার] [--জিপ | --নেটলিফাই | --গিটহাব] [--হ্যাঁ]\n")
        return 2
    browser, yes = "--no-browser" not in flags, "--yes" in flags
    plan = None
    try:
        if "--forget-token" in flags:
            print("জমা রাখা টোকেন মুছে ফেলা হলো।" if forget_token() else "কোনো টোকেন জমা রাখা ছিল না।")
            if not rest and not targets:
                return 0
        plan = prepare(rest[0] if rest else ".")
        _show(plan)
        target = targets[0] if targets else _ask_target()
        if target == "github":
            info = github_target(plan["folder"])
            print(f"রিমোট: {info['url']}  (ব্রাঞ্চ: gh-pages)")
            if not info["pages"]:
                print(NOT_GITHUB)
        if not yes and not _yes("এই ফাইলগুলো তুলবেন? সাইটটি যে কেউ দেখতে পারবে।" if target != "zip"
                                else "এই ফাইলগুলো দিয়ে zip বানাব?"):
            print("বাতিল করা হলো।")
            return 1
        if target == "zip":
            print(f"তৈরি হলো: {make_zip(plan)}\nNetlify Drop: {NETLIFY_DROP}\n{DROP_HINT}")
            open_url(NETLIFY_DROP, browser)
        elif target == "netlify":
            _cli_netlify(plan, browser)
        else:
            _cli_github(plan, "--replace" in flags, yes)
    except PublishError as e:
        sys.stderr.write(f"ভুল: {e}\n")
        return 1
    except EOFError:
        sys.stderr.write("\nবাতিল করা হলো।\n")
        return 1
    finally:
        if plan:
            discard(plan)
    return 0
