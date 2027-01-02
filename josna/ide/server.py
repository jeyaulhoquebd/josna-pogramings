"""জোছনা এডিটরের স্থানীয় সার্ভার।

ব্রাউজারের পাতা (static/index.html) এই সার্ভারের সাথে কথা বলে:
  * ফাইল: ফোল্ডারের তালিকা, পড়া, লেখা, নতুন, নাম বদল, মুছে ফেলা (Recycle Bin এ)
  * চালানো: আসল জোছনা দিয়ে .jn ফাইল চালানো, আউটপুট ধারা, ইনপুট পাঠানো, থামানো
  * ভাষা: সাজেশন, ভুল খোঁজা, ইঙ্গিত, সংজ্ঞা, নাম বদল, কোড সাজানো (VS Code এক্সটেনশনের একই ইঞ্জিন)

নিরাপত্তা: সার্ভার শুধু 127.0.0.1 এ শোনে। প্রতিটি /api অনুরোধে একটি গোপন চাবি
(X-Josna-Token) লাগে, যা শুধু এডিটরের জানালা জানে, আর Host মিলিয়ে দেখা হয় —
তাই অন্য কোনো ওয়েবসাইট এই সার্ভার দিয়ে ফাইল পড়তে বা কোড চালাতে পারে না।
ফাইলের সব কাজ খোলা ফোল্ডারের (ওয়ার্কস্পেস) ভিতরেই সীমাবদ্ধ।

আসল চাবিটা কখনো ঠিকানায় বা কমান্ড লাইনে যায় না: ঠিকানায় থাকে একবার-ব্যবহারের একটা
কোড (#b=…), পাতা সেটা /api/boot এ দিয়ে আসল চাবি নেয়, আর কোডটা সাথে সাথে বাতিল হয়।
পাতাটি Content-Security-Policy সহ আসে, তাই বাইরের কোনো স্ক্রিপ্ট এখানে চলতে পারে না।
"""

from __future__ import annotations

import base64
import codecs
import hashlib
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from .. import __version__

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
LESSONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lessons")
HIDDEN = {"__pycache__", ".git", ".hg", ".svn", "node_modules", ".venv", "venv", ".mypy_cache", ".pytest_cache"}
MAX_READ = 5 * 1024 * 1024
MAX_BODY = 64 * 1024 * 1024     # চাবি মিললে তবেই এত বড় অনুরোধ পড়া হয়
MAX_UNAUTH_BODY = 64 * 1024     # চাবি ছাড়া অনুরোধের এর বেশি পড়া হয় না
MAX_OUTPUT_CHARS = 16 * 1024 * 1024  # একটি প্রোগ্রামের আউটপুট এর বেশি জমা রাখা হয় না
BOOK_ORIGIN = "https://josna.pages.dev"
IDLE_EXIT = 90  # এতক্ষণ কোনো জানালা না থাকলে (আর কিছু না চললে) সার্ভার নিজে বন্ধ হয়
IDLE_EXIT_BUSY = 600  # প্রোগ্রাম চলতে থাকলেও এতক্ষণ পরে: জানালা নেই, তাই ইনপুট দেওয়া বা আউটপুট দেখার কেউ নেই
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # Windows এ চালানো প্রোগ্রামের কালো জানালা না দেখানো


def console_python() -> str:
    """এডিটর pythonw.exe দিয়ে চললেও প্রোগ্রাম চালানো হয় python.exe দিয়ে (ইনপুট/আউটপুট ঠিক রাখতে)।"""
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        alt = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.isfile(alt):
            return alt
    return exe

PKG_PARENT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def child_env(**extra) -> dict:
    """চালানো প্রোগ্রামের পরিবেশ: জোছনা ইনস্টল না থাকলেও (শুধু ফোল্ডার থেকে চালালেও) যেন খুঁজে পায়।"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", JOSNA_NO_BROWSER="1", JOSNA_COLOR="0")
    env["PYTHONPATH"] = PKG_PARENT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.update(extra)
    return env


mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("image/svg+xml", ".svg")


class ApiError(Exception):
    """ব্যবহারকারীকে দেখানোর মতো বাংলা ভুল।"""


def _same(a: str, b: str) -> bool:
    """গোপন মান তুলনা। str এ ASCII ছাড়া অক্ষর থাকলে compare_digest ভুল তোলে, তাই বাইটে।"""
    return secrets.compare_digest(a.encode("utf-8", "replace"), b.encode("utf-8", "replace"))


def content_security_policy() -> str:
    """পাতায় শুধু এই সার্ভারের নিজের স্ক্রিপ্ট চলবে; বাইরের ঠিকানা থেকে শুধু বইয়ের ডেটা পড়া যাবে।

    index.html এর ভিতরে লেখা ছোট স্ক্রিপ্টগুলোর SHA-256 হিসাব করে অনুমতি দেওয়া হয়
    (ব্রাউজার CRLF কে LF ধরে হিসাব করে — এখানেও টেক্সট মোডে পড়ায় তা-ই হয়)।
    """
    hashes = []
    try:
        with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        for m in re.finditer(r"<script>(.*?)</script>", html, re.S):
            digest = base64.b64encode(hashlib.sha256(m.group(1).encode("utf-8")).digest()).decode("ascii")
            hashes.append(f"'sha256-{digest}'")
    except OSError:
        pass
    return "; ".join([
        "default-src 'none'",
        "script-src 'self' " + " ".join(hashes),
        "worker-src 'self' blob:",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        f"connect-src 'self' {BOOK_ORIGIN}",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ])


def default_workspace() -> str:
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    if not os.path.isdir(docs):
        docs = os.path.expanduser("~")
    return os.path.join(docs, "জোছনা")


WELCOME = '''# স্বাগতম! এটা আপনার প্রথম জোছনা ফাইল।
# চালাতে উপরের ▶ বোতাম চাপুন, অথবা F5।

নাম = ইনপুট("আপনার নাম কী? ")
দেখাও(f"আসসালামু আলাইকুম, {নাম}! জোছনায় স্বাগতম।")

প্রতিটি ক মধ্যে পরিসর(১, ৬):
    দেখাও(f"৭ × {ক} = {৭ * ক}")
'''


# ─────────────────────────── অবস্থা ───────────────────────────
def _within(path: str, root: str) -> bool:
    path, root = os.path.normcase(path), os.path.normcase(root)
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:  # অন্য ড্রাইভ
        return False


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


class State:
    def __init__(self, root: str):
        self.root = ""
        self.token = secrets.token_urlsafe(24)
        # ঠিকানায় (আর ব্রাউজারের কমান্ড লাইনে) শুধু এই কোডটা যায়; একবার ব্যবহারেই বাতিল
        self.boot_code: str | None = secrets.token_urlsafe(24)
        self._boot_lock = threading.Lock()
        self.lang_lock = threading.Lock()
        self.runs: dict[str, Run] = {}
        self.last_seen = time.time()
        self.set_root(root)

    def set_root(self, path: str) -> None:
        path = os.path.abspath(os.path.expanduser(path))
        if not os.path.isdir(path):
            raise ApiError(f"ফোল্ডারটি পাওয়া যায়নি: {path}")
        self.root = path

    def redeem(self, code: str) -> str | None:
        """একবার-ব্যবহারের কোডের বদলে আসল চাবি। কোড ভুল হলে বা আগেই ব্যবহার হয়ে গেলে None।"""
        with self._boot_lock:
            current = self.boot_code
            if not current or not code or not _same(code, current):
                return None
            self.boot_code = None
            return self.token

    def inside(self, path: str, allow_root: bool = True, follow: bool = True) -> str:
        """ওয়ার্কস্পেসের ভিতরের পূর্ণ পথ; বাইরে গেলে ভুল।

        লিংক (symlink/junction) ধরে আসল জায়গাটাও দেখা হয়: অচেনা প্রকল্পে বাইরের ফোল্ডারের লিংক থাকতে পারে।
        follow=False: জিনিসটা নিজেই লিংক হলে চলবে (মোছার সময় — লিংকটাই মোছা হয়, যেখানে গেছে সেটা নয়)।
        """
        if not path or not isinstance(path, str):
            if not allow_root:
                raise ApiError("ফাইলের নাম দেওয়া হয়নি")
            return self.root
        full = os.path.abspath(path if os.path.isabs(path) else os.path.join(self.root, path))
        if not _within(full, self.root):
            raise ApiError("খোলা ফোল্ডারের বাইরের ফাইলে কাজ করা যায় না")
        if not _same_path(full, self.root):
            real = os.path.realpath(full if follow else os.path.dirname(full))
            if not _within(real, os.path.realpath(self.root)):
                raise ApiError("এই লিংকটি খোলা ফোল্ডারের বাইরে নিয়ে যায়, তাই এখানে কাজ করা যায় না")
        return full


# ─────────────────────────── প্রোগ্রাম চালানো ───────────────────────────
class Run:
    """একটি চলমান প্রোগ্রাম: আউটপুট টুকরো টুকরো জমা হয়, ব্রাউজার নিয়ে যায়।"""

    def __init__(self, args: list[str], cwd: str, extra_env: dict | None = None):
        env = child_env(JOSNA_PANEL="1", **(extra_env or {}))
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP | NO_WINDOW) if os.name == "nt" else 0
        self.proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, creationflags=flags)
        self.chunks: list[dict] = []
        self.size = 0
        self._capped = False
        self.cond = threading.Condition()
        self.code: int | None = None
        self.started = time.time()
        self._open = 2
        for stream, name in ((self.proc.stdout, "out"), (self.proc.stderr, "err")):
            threading.Thread(target=self._pump, args=(stream, name), daemon=True).start()

    def _pump(self, stream, name: str) -> None:
        dec = codecs.getincrementaldecoder("utf-8")("replace")
        while True:
            data = stream.read1(65536) if hasattr(stream, "read1") else stream.read(4096)
            if not data:
                break
            self._add(name, dec.decode(data))
        self._add(name, dec.decode(b"", final=True))
        with self.cond:
            self._open -= 1
            if self._open == 0:
                self.code = self.proc.wait()
                self.chunks.append({"stream": "exit", "text": "", "code": self.code,
                                    "seconds": round(time.time() - self.started, 2)})
            self.cond.notify_all()

    def _add(self, name: str, text: str) -> None:
        if not text:
            return
        with self.cond:
            # অসীম লুপে মেমরি না ভরে: টুকরোর সংখ্যা আর মোট আকার — দুটোরই সীমা আছে।
            # (শুধু সংখ্যা গুনলে ৬৪ KB এর ২০,০০০ টুকরো মানে ১ GB এর বেশি।)
            if len(self.chunks) >= 20000 or self.size + len(text) > MAX_OUTPUT_CHARS:
                if not self._capped:
                    self._capped = True
                    self.chunks.append({"stream": "err", "text": "\n… আউটপুট অনেক বেশি, বাকিটা দেখানো হচ্ছে না …\n"})
                    self.cond.notify_all()
                return
            self.size += len(text)
            self.chunks.append({"stream": name, "text": text})
            self.cond.notify_all()

    def poll(self, since: int, wait: float) -> dict:
        with self.cond:
            if len(self.chunks) <= since and self.code is None:
                self.cond.wait(wait)
            return {"chunks": self.chunks[since:], "next": len(self.chunks), "done": self.code is not None,
                    "code": self.code}

    def send(self, text: str) -> None:
        if self.code is not None or not self.proc.stdin:
            raise ApiError("প্রোগ্রামটি আর চলছে না")
        try:
            self.proc.stdin.write(text.encode("utf-8"))
            self.proc.stdin.flush()
        except OSError:
            raise ApiError("প্রোগ্রামে ইনপুট পাঠানো যায়নি") from None

    def stop(self) -> None:
        if self.code is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True,
                                   creationflags=NO_WINDOW)
                else:
                    self.proc.kill()
            except OSError:
                pass


class DebugRun(Run):
    """ডিবাগারসহ চালানো: আলাদা লোকাল সংযোগে থামা/চলার খবর আসে, chunk হিসেবে {"stream": "dbg"}।"""

    def __init__(self, path: str, cwd: str, breakpoints: dict, first: str):
        import socket
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(20)
        self.secret = secrets.token_urlsafe(16)
        self.conn = None
        self.wlock = threading.Lock()
        self.pending = [{"cmd": "breakpoints", "bps": breakpoints}, {"cmd": first}]
        port = self.listener.getsockname()[1]
        # গোপন চাবি কমান্ড লাইনে নয় (অন্য ব্যবহারকারী প্রসেসের তালিকায় দেখে ফেলত) — পরিবেশ চলকে যায়
        super().__init__([console_python(), "-u", "-m", "josna.debugger", str(port), "-", path], cwd,
                         {"JOSNA_DEBUG_SECRET": self.secret})
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        try:
            conn, _ = self.listener.accept()
            conn.settimeout(None)
            reader = conn.makefile("r", encoding="utf-8")
            hello = json.loads(reader.readline() or "{}")
            if not _same(str(hello.get("hello", "")), self.secret):
                conn.close()
                return
        except (OSError, ValueError):
            return
        finally:
            self.listener.close()
        self.conn = conn
        for raw in reader:
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if event.get("ev") == "ready":
                for cmd in self.pending:
                    self.command(cmd)
                self.pending = []
                continue
            with self.cond:
                self.chunks.append({"stream": "dbg", "event": event})
                self.cond.notify_all()

    def command(self, cmd: dict) -> None:
        if self.conn is None:
            self.pending.append(cmd)
            return
        with self.wlock:
            try:
                self.conn.sendall((json.dumps(cmd, ensure_ascii=False) + "\n").encode("utf-8"))
            except OSError:
                raise ApiError("ডিবাগারের সাথে যোগাযোগ নেই") from None

    def stop(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
        super().stop()


# ─────────────────────────── ফাইলের কাজ ───────────────────────────
def _entry(full: str, name: str) -> dict:
    try:
        st = os.stat(full)
        return {"name": name, "dir": os.path.isdir(full), "size": st.st_size, "mtime": st.st_mtime}
    except OSError:
        return {"name": name, "dir": False, "size": 0, "mtime": 0}


def fs_list(state: State, req: dict) -> dict:
    full = state.inside(req.get("path", ""))
    if not os.path.isdir(full):
        raise ApiError("ফোল্ডারটি পাওয়া যায়নি")
    items = []
    with os.scandir(full) as it:
        for e in it:
            if e.name in HIDDEN or (e.name.startswith(".") and e.name != ".vscode"):
                continue
            items.append(_entry(e.path, e.name))
    items.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    return {"path": os.path.relpath(full, state.root).replace("\\", "/") if full != state.root else "",
            "items": items}


def fs_walk(state: State, req: dict) -> dict:
    """দ্রুত খোঁজার (Ctrl+P) জন্য ওয়ার্কস্পেসের সব ফাইল (সর্বোচ্চ ৫০০০)।"""
    found = []
    for base, dirs, files in os.walk(state.root):
        dirs[:] = [d for d in dirs if d not in HIDDEN and not d.startswith(".")]
        for f in files:
            if f.startswith("."):
                continue
            found.append(os.path.relpath(os.path.join(base, f), state.root).replace("\\", "/"))
            if len(found) >= 5000:
                return {"files": found, "more": True}
    return {"files": found, "more": False}


def fs_read(state: State, req: dict) -> dict:
    full = state.inside(req.get("path"), allow_root=False)
    if not os.path.isfile(full):
        raise ApiError("ফাইলটি পাওয়া যায়নি")
    if os.path.getsize(full) > MAX_READ:
        raise ApiError("ফাইলটি অনেক বড় (৫ MB এর বেশি), এডিটরে খোলা যাবে না")
    with open(full, "rb") as fh:
        data = fh.read()
    if b"\0" in data[:8192]:
        raise ApiError("এটা লেখার ফাইল নয় (ছবি বা অন্য কিছু), এডিটরে খোলা যাবে না")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # জোর করে খুললে অচেনা অক্ষরগুলো � হয়ে যেত, আর রাখলে আসল ফাইলটাই নষ্ট হতো
        raise ApiError("ফাইলটি UTF-8 এ লেখা নয় (পুরনো এনকোডিং)। এখানে খুলে রাখলে অক্ষর নষ্ট হতো, তাই খোলা হলো না। "
                       "যে প্রোগ্রামে বানানো, সেখানে UTF-8 হিসেবে রেখে আবার খুলুন।") from None
    return {"text": text.replace("\r\n", "\n"), "mtime": os.path.getmtime(full),
            "crlf": b"\r\n" in data, "bom": data.startswith(b"\xef\xbb\xbf")}


_write_lock = threading.Lock()


def _replace(src: str, dst: str) -> None:
    """os.replace, তবে Windows এ অ্যান্টিভাইরাস বা ইনডেক্সার ফাইলটা এক মুহূর্ত ধরে রাখলে আবার চেষ্টা।"""
    for attempt in range(10):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if os.name != "nt" or attempt == 9:
                raise
            time.sleep(0.03)


def fs_write(state: State, req: dict) -> dict:
    full = state.inside(req.get("path"), allow_root=False)
    if os.path.isdir(full):
        raise ApiError("একই নামে একটি ফোল্ডার আছে")
    old = req.get("mtime")
    if old and os.path.exists(full) and abs(os.path.getmtime(full) - float(old)) > 0.01 and not req.get("force"):
        return {"conflict": True, "mtime": os.path.getmtime(full)}
    os.makedirs(os.path.dirname(full), exist_ok=True)
    text = req.get("text", "")
    if req.get("crlf"):
        text = text.replace("\n", "\r\n")
    # আলাদা নাম আর এক এক করে: একই ফাইল একসাথে দুবার রাখলে একটার অস্থায়ী ফাইল অন্যটা সরিয়ে ফেলত
    tmp = f"{full}.{secrets.token_hex(4)}.josna-tmp"
    with _write_lock:
        try:
            with open(tmp, "w", encoding="utf-8-sig" if req.get("bom") else "utf-8", newline="") as fh:
                fh.write(text)
            if os.path.exists(full):
                shutil.copymode(full, tmp)
            _replace(tmp, full)
        except OSError:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        return {"mtime": os.path.getmtime(full)}


def fs_create(state: State, req: dict) -> dict:
    full = state.inside(req.get("path"), allow_root=False)
    if os.path.exists(full):
        raise ApiError("এই নামে আগেই একটি ফাইল বা ফোল্ডার আছে")
    name = os.path.basename(full)
    if not name or any(c in name for c in '<>:"|?*'):
        raise ApiError('নামে এই চিহ্নগুলো দেওয়া যায় না: < > : " | ? *')
    if req.get("dir"):
        os.makedirs(full)
    else:
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(req.get("text", ""))
    return {"ok": True}


def fs_rename(state: State, req: dict) -> dict:
    src, dst = state.inside(req.get("path"), allow_root=False), state.inside(req.get("to"), allow_root=False)
    if not os.path.exists(src):
        raise ApiError("ফাইলটি পাওয়া যায়নি")
    if os.path.exists(dst) and os.path.normcase(src) != os.path.normcase(dst):
        raise ApiError("এই নামে আগেই একটি ফাইল বা ফোল্ডার আছে")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.replace(src, dst)
    return {"ok": True}


def _recycle(path: str) -> bool:
    """Windows এ Recycle Bin এ পাঠানো, যাতে ভুল করে মুছলেও ফেরত আনা যায়।"""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 4, 16, 64, 1024
    op = SHFILEOPSTRUCTW(None, FO_DELETE, path + "\0", None,
                         FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI, False, None, None)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not os.path.exists(path)


def fs_delete(state: State, req: dict) -> dict:
    full = state.inside(req.get("path"), allow_root=False, follow=False)
    if _same_path(full, state.root):  # বড়-ছোট হাতের অক্ষর বা লিংক দিয়ে লিখলেও
        raise ApiError("পুরো ওয়ার্কস্পেস মোছা যায় না")
    if not os.path.exists(full):
        raise ApiError("ফাইলটি পাওয়া যায়নি")
    if _recycle(full):
        return {"recycled": True}
    if os.path.isdir(full):
        shutil.rmtree(full)
    else:
        os.remove(full)
    return {"recycled": False}


PICK_SCRIPT = r"""
import sys, tkinter as tk
from tkinter import filedialog
r = tk.Tk(); r.withdraw(); r.attributes("-topmost", True)
p = filedialog.askdirectory(initialdir=sys.argv[1], title="জোছনা: কোন ফোল্ডারে কাজ করবেন?")
sys.stdout.buffer.write((p or "").encode("utf-8"))
"""


def fs_pick(state: State, req: dict) -> dict:
    """কম্পিউটারের নিজস্ব "ফোল্ডার বাছাই" জানালা।"""
    try:
        p = subprocess.run([sys.executable, "-c", PICK_SCRIPT, state.root], capture_output=True, timeout=600,
                           creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        raise ApiError("ফোল্ডার বাছাইয়ের জানালা খোলা যায়নি — পথটা হাতে লিখুন") from None
    path = p.stdout.decode("utf-8", "replace").strip()
    if not path:
        return {"path": ""}
    state.set_root(path)
    return {"path": state.root}


def workspace(state: State, req: dict) -> dict:
    if req.get("path"):
        state.set_root(req["path"])
    return {"root": state.root, "name": os.path.basename(state.root) or state.root}


def info(state: State, req: dict) -> dict:
    return {"version": __version__, "python": sys.version.split()[0], "root": state.root,
            "name": os.path.basename(state.root) or state.root, "sep": os.sep, "home": default_workspace()}


def lessons(state: State, req: dict) -> dict:
    items = []
    if os.path.isdir(LESSONS):
        for name in sorted(os.listdir(LESSONS)):
            if not name.endswith(".jn"):
                continue
            with open(os.path.join(LESSONS, name), encoding="utf-8") as fh:
                text = fh.read()
            first = text.splitlines()[0] if text else name
            title = first.lstrip("# ").strip()
            items.append({"file": name, "title": title, "text": text})
    return {"items": items}


# ─────────────────────────── ভাষার কাজ ───────────────────────────
_lang_ready = threading.Event()


def _warm(state: State) -> None:
    try:
        with state.lang_lock:
            from ..checker import setup
            setup()
            from ..complete import warm_up
            warm_up()
    except Exception:  # noqa: BLE001 — jedi না থাকলেও এডিটর চলবে
        pass
    finally:
        _lang_ready.set()


def lang(state: State, req: dict) -> dict:
    from ..checker import _handle
    if req.get("path") and not str(req["path"]).startswith("<"):
        try:
            req["path"] = state.inside(req["path"])
        except ApiError:
            req["path"] = "<জোছনা>"
    with state.lang_lock:
        saved = sys.stdout, sys.stdin
        sys.stdout = sys.stderr
        try:
            reply = _handle(req)
        finally:
            sys.stdout, sys.stdin = saved
    # সংজ্ঞা/ব্যবহারের পথ ওয়ার্কস্পেসের হিসেবে
    for key in ("locations",):
        for loc in reply.get(key) or []:
            p = loc.get("path")
            if p and not p.startswith("<"):
                try:
                    full = state.inside(p)
                    loc["path"] = os.path.relpath(full, state.root).replace("\\", "/")
                except ApiError:
                    loc["outside"] = True
    return reply


# ─────────────────────────── চালানোর কাজ ───────────────────────────
def run_start(state: State, req: dict) -> dict:
    kind = req.get("kind", "file")
    if kind == "file":
        full = state.inside(req.get("path"), allow_root=False)
        if not os.path.isfile(full):
            raise ApiError("ফাইলটি পাওয়া যায়নি — আগে সংরক্ষণ করুন")
        if full.endswith(".py"):
            args = [console_python(), "-u", full]
        else:
            args = [console_python(), "-u", "-m", "josna", full] + [str(a) for a in req.get("args", [])]
        cwd = os.path.dirname(full)
    elif kind == "command":
        allowed = {"test", "check", "fmt", "doctor"}
        cmd = req.get("command", [])
        if not cmd or cmd[0] not in allowed:
            raise ApiError("এই কমান্ড এখানে চালানো যায় না")
        args = [console_python(), "-u", "-m", "josna"] + [str(a) for a in cmd]
        cwd = state.root
    else:
        raise ApiError("অজানা ধরন")
    _forget_finished(state)
    run = Run(args, cwd)
    rid = secrets.token_hex(6)
    state.runs[rid] = run
    return {"id": rid}


def _forget_finished(state: State) -> None:
    """আগের শেষ হয়ে যাওয়া প্রোগ্রামগুলো (আর তাদের জমানো আউটপুট) সরানো।"""
    for rid in [k for k, r in list(state.runs.items()) if r.code is not None and time.time() - r.started > 600]:
        state.runs.pop(rid, None)


def _run(state: State, req: dict) -> Run:
    run = state.runs.get(req.get("id", ""))
    if not run:
        raise ApiError("প্রোগ্রামটি পাওয়া যায়নি")
    return run


def run_poll(state: State, req: dict) -> dict:
    return _run(state, req).poll(int(req.get("since", 0)), min(float(req.get("wait", 20)), 25))


def run_input(state: State, req: dict) -> dict:
    _run(state, req).send(req.get("text", ""))
    return {"ok": True}


def run_stop(state: State, req: dict) -> dict:
    _run(state, req).stop()
    return {"ok": True}


def _abs_breakpoints(state: State, bps) -> dict:
    out = {}
    for path, lines in (bps or {}).items():
        try:
            out[state.inside(path, allow_root=False)] = [int(n) for n in lines][:500]
        except (ApiError, ValueError, TypeError):
            continue
    return out


def debug_start(state: State, req: dict) -> dict:
    full = state.inside(req.get("path"), allow_root=False)
    if not os.path.isfile(full) or not full.endswith(".jn"):
        raise ApiError("ডিবাগ করা যায় শুধু সংরক্ষিত জোছনা (.jn) ফাইল")
    first = "step" if req.get("stopAtStart") else "continue"
    _forget_finished(state)
    run = DebugRun(full, os.path.dirname(full), _abs_breakpoints(state, req.get("breakpoints")), first)
    rid = secrets.token_hex(6)
    state.runs[rid] = run
    return {"id": rid}


def debug_cmd(state: State, req: dict) -> dict:
    run = _run(state, req)
    if not isinstance(run, DebugRun):
        raise ApiError("এই প্রোগ্রামটি ডিবাগার ছাড়া চলছে")
    cmd = req.get("cmd")
    if cmd == "breakpoints":
        run.command({"cmd": "breakpoints", "bps": _abs_breakpoints(state, req.get("breakpoints"))})
    elif cmd in ("continue", "step", "next", "out", "pause"):
        run.command({"cmd": cmd})
    else:
        raise ApiError("অজানা ডিবাগ আদেশ")
    return {"ok": True}


def viz_trace(state: State, req: dict) -> dict:
    """কোড চলার ছবি: পুরো প্রোগ্রাম চালিয়ে প্রতিটি ধাপের অবস্থা।"""
    full = state.inside(req.get("path"), allow_root=False)
    if not os.path.isfile(full) or not full.endswith(".jn"):
        raise ApiError("শুধু সংরক্ষিত জোছনা (.jn) ফাইলের ছবি দেখা যায়")
    inputs = [str(x) for x in (req.get("inputs") or [])][:200]
    try:
        p = subprocess.run([console_python(), "-m", "josna.tracer", full, "--inputs", json.dumps(inputs, ensure_ascii=False)],
                           cwd=os.path.dirname(full), env=child_env(), capture_output=True, timeout=30,
                           creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ApiError("৩০ সেকেন্ডেও শেষ হয়নি — প্রোগ্রামটা ছোট করে আবার চেষ্টা করুন") from None
    try:
        data = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        err = p.stderr.decode("utf-8", "replace").strip()[-2000:]
        raise ApiError("ছবি বানানো যায়নি: " + (err or "অজানা কারণ")) from None
    data["file"] = os.path.relpath(full, state.root).replace("\\", "/")
    return data


def practice_list(state: State, req: dict) -> dict:
    from ..practice import _key, load, load_progress
    solved = set(load_progress().get("solved", []))
    items = [{"id": ex["id"], "title": ex["title"], "prompt": ex["prompt"], "hint": ex.get("hint", ""),
              "starter": ex.get("starter", ""), "solved": _key(ex, None) in solved, "lesson": ex.get("lesson")}
             for ex in load()]
    return {"items": items}


def practice_open(state: State, req: dict) -> dict:
    from ..practice import file_for, find, load, starter_text
    ex = find(load(), int(req.get("id", 0)))
    if not ex:
        raise ApiError("অনুশীলনটি পাওয়া যায়নি")
    rel = file_for(ex).replace("\\", "/")
    full = state.inside(rel, allow_root=False)
    if not os.path.exists(full):
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(starter_text(ex))
    return {"path": rel}


def practice_grade(state: State, req: dict) -> dict:
    from ..practice import _key, find, grade, load, mark_solved, number_in_file
    full = state.inside(req.get("path"), allow_root=False)
    number = req.get("id") or number_in_file(full)
    ex = find(load(), int(number)) if number else None
    if not ex:
        raise ApiError("ফাইলের প্রথম লাইনে '# অনুশীলন <নম্বর>' নেই, তাই কোন অনুশীলন বোঝা যাচ্ছে না")
    results = grade(full, ex)
    passed = sum(1 for r in results if r["ok"])
    if passed == len(results):
        mark_solved(_key(ex, None))
    return {"id": ex["id"], "title": ex["title"], "passed": passed, "total": len(results), "results": results}


def explain_error(state: State, req: dict) -> dict:
    from ..explain import find, render
    hit = find(str(req.get("name", "")))
    return {"text": render(*hit) if hit else ""}


def convert_paste(state: State, req: dict) -> dict:
    """পেস্ট করা লেখা পাইথন হলে জোছনায় রূপান্তর।"""
    from ..convert import convert_pasted
    is_python, text = convert_pasted(str(req.get("text", ""))[:200000], bool(req.get("bangla_digits")))
    return {"python": is_python, "text": text}


def ai_status(state: State, req: dict) -> dict:
    from .. import assistant
    return assistant.status()


def ai_config(state: State, req: dict) -> dict:
    """সেবা বাছা, আর তার চাবি, মডেল বা ঠিকানা রাখা (যেটা পাঠানো হয়নি সেটা যেমন আছে তেমনই থাকে)।"""
    from .. import ai_providers, assistant
    given = {k: str(req[k])[:2000] for k in ("key", "model", "base") if req.get(k) is not None}
    try:
        ai_providers.configure(str(req.get("provider") or "anthropic"), **given)
    except ai_providers.AIError as e:
        raise ApiError(str(e)) from None
    except OSError as e:
        raise ApiError(f"সেটিং রাখা যায়নি: {e}") from None
    return assistant.status()


def ai_models(state: State, req: dict) -> dict:
    """চাবিটা যাচাই করা আর মডেলের তালিকা আনা।"""
    from .. import ai_providers, assistant
    pid = str(req.get("provider", ""))
    if pid not in ai_providers.PROVIDERS:
        raise ApiError("এই এআই সেবা চেনা নেই")
    try:
        return {"models": assistant.models(pid)}
    except ai_providers.AIError as e:
        raise ApiError(str(e)) from None


AI_RUNNING = 2                  # একসাথে এর বেশি উত্তর আসতে পারে না
AI_KEEP = 300                   # শেষ হওয়া উত্তর এত সেকেন্ড পরে ভুলে যাওয়া হয়
AI_CHARS = 200_000              # একটি উত্তর এর চেয়ে লম্বা হলে থামানো হয়


def _ai_request(req: dict) -> dict:
    """সহকারীর অনুরোধের ঘরগুলো (মাপ আর ছবি যাচাই করে)।"""
    from .. import ai_providers, assistant
    try:
        return assistant.request_fields(req)
    except ai_providers.AIError as e:
        raise ApiError(str(e)) from None


def ai_ask(state: State, req: dict) -> dict:
    from .. import assistant
    return assistant.ask(**_ai_request(req))


class AiJob:
    """পেছনে আসতে থাকা একটি উত্তর; এডিটর ai/poll দিয়ে টুকরো টুকরো নেয়।"""

    def __init__(self):
        self.text, self.by, self.note = "", "", ""
        self.ai, self.done, self.finished = True, False, 0.0
        self.stop = threading.Event()
        self.cond = threading.Condition()

    def pump(self, fields: dict) -> None:
        from .. import assistant
        events = assistant.stream(stopped=self.stop.is_set, **fields)
        try:
            for event in events:
                with self.cond:
                    if self.stop.is_set():
                        break
                    if event["type"] == "delta":
                        self.text += event["text"]
                        if len(self.text) > AI_CHARS:
                            self.text = self.text[:AI_CHARS]
                            self.note = "উত্তর অনেক লম্বা হওয়ায় থামানো হয়েছে।"
                            break
                    else:
                        self.ai, self.by, self.note = event["ai"], event["by"], event["note"]
                    self.cond.notify_all()
        except Exception as e:  # noqa: BLE001 — থ্রেড চুপচাপ মরলে এডিটর চিরকাল অপেক্ষা করবে
            self.note = f"উত্তর আনা যায়নি: {type(e).__name__}: {e}"
        finally:
            events.close()
            self.finish()

    def finish(self) -> None:
        with self.cond:
            if not self.done:
                self.done, self.finished = True, time.time()
            self.cond.notify_all()


AI_JOBS: dict = {}
_ai_lock = threading.Lock()


def ai_start(state: State, req: dict) -> dict:
    """ai/ask এর মতোই, তবে সাথে সাথে {"id"} দেয়; উত্তর ai/poll দিয়ে আসে।"""
    fields = _ai_request(req)
    job, ident = AiJob(), secrets.token_hex(8)
    with _ai_lock:
        old = time.time() - AI_KEEP
        for key in [k for k, j in AI_JOBS.items() if j.done and j.finished < old]:
            del AI_JOBS[key]
        if sum(not j.done for j in AI_JOBS.values()) >= AI_RUNNING:
            raise ApiError("আগের দুটি উত্তর এখনও আসছে। একটু অপেক্ষা করুন, অথবা \"থামাও\" চাপুন।")
        AI_JOBS[ident] = job
    threading.Thread(target=job.pump, args=(fields,), daemon=True).start()
    return {"id": ident}


def ai_poll(state: State, req: dict) -> dict:
    """pos এর পরের নতুন লেখা; না থাকলে প্রায় এক সেকেন্ড পর্যন্ত অপেক্ষা।"""
    job = AI_JOBS.get(str(req.get("id", "")))
    if job is None:
        raise ApiError("উত্তরটি আর পাওয়া যাচ্ছে না। আবার প্রশ্ন করুন।")
    try:
        pos = max(0, int(req.get("pos", 0)))
    except (TypeError, ValueError):
        pos = 0
    with job.cond:
        job.cond.wait_for(lambda: job.done or len(job.text) > pos, 1.0)
        return {"text": job.text[pos:], "pos": len(job.text), "done": job.done,
                "ai": job.ai, "by": job.by, "note": job.note}


def ai_stop(state: State, req: dict) -> dict:
    job = AI_JOBS.get(str(req.get("id", "")))
    if job is not None:
        job.stop.set()
        job.finish()  # সংযোগ থেকে পরের টুকরো আসার অপেক্ষা না করে
    return {"ok": True}


def translate(state: State, req: dict) -> dict:
    from ..translator import translate as tr
    try:
        return {"text": tr(req.get("source", ""))}
    except SyntaxError as e:
        raise ApiError(f"রূপান্তর করা যায়নি: {e}") from None


ROUTES = {
    "info": info, "workspace": workspace, "lessons": lessons, "ping": lambda s, r: {"ok": True},
    "fs/list": fs_list, "fs/walk": fs_walk, "fs/read": fs_read, "fs/write": fs_write, "fs/create": fs_create,
    "fs/rename": fs_rename, "fs/delete": fs_delete, "fs/pick": fs_pick,
    "lang": lang, "translate": translate,
    "run/start": run_start, "run/poll": run_poll, "run/input": run_input, "run/stop": run_stop,
    "debug/start": debug_start, "debug/cmd": debug_cmd, "viz/trace": viz_trace,
    "practice/list": practice_list, "practice/open": practice_open, "practice/grade": practice_grade,
    "explain": explain_error, "convert/paste": convert_paste, "ai/status": ai_status, "ai/config": ai_config,
    "ai/models": ai_models, "ai/ask": ai_ask, "ai/start": ai_start, "ai/poll": ai_poll, "ai/stop": ai_stop,
}


def _extra_routes() -> dict:
    """বাড়তি অংশের রাস্তা: প্রতিটি মডিউলের নিজের ROUTES আছে (route(state, req) -> dict)।"""
    from . import routes_easy, routes_learn, routes_share
    found = {}
    for mod in (routes_easy, routes_learn, routes_share):
        for name, fn in mod.ROUTES.items():
            if name in ROUTES or name in found:
                raise RuntimeError(f"একই রাস্তা দুবার: {name}")
            found[name] = fn
    return found


# ─────────────────────────── HTTP ───────────────────────────
def make_handler(state: State, port_box: list):
    csp = content_security_policy()
    routes = {**ROUTES, **_extra_routes()}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "Josna-IDE"

        def log_message(self, *args):
            pass

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").lower()
            return host in (f"127.0.0.1:{port_box[0]}", f"localhost:{port_box[0]}")

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: dict) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                       {"Cache-Control": "no-store"})

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, b"forbidden", "text/plain")
            url = urlparse(self.path)
            rel = unquote(url.path).lstrip("/") or "index.html"
            full = os.path.abspath(os.path.join(STATIC, rel))
            if not _within(full, STATIC) or not os.path.isfile(full):
                return self._send(404, "পাওয়া যায়নি".encode("utf-8"), "text/plain; charset=utf-8")
            with open(full, "rb") as fh:
                body = fh.read()
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            cache = "no-cache" if rel.endswith(".html") or rel.startswith(("app.", "blocks.")) else "max-age=86400"
            self._send(200, body, ctype, {"Cache-Control": cache, "Content-Security-Policy": csp})

        def _refuse(self, length: int, code: int = 403) -> None:
            """চাবি ছাড়া অনুরোধ: ছোট হলে পড়ে ফেলে দেওয়া, বড় হলে না পড়েই সংযোগ বন্ধ।"""
            if 0 < length <= MAX_UNAUTH_BODY:
                self.rfile.read(length)
            elif length != 0:
                self.close_connection = True
            self._json(code, {"error_bn": "অনুমতি নেই"})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self.close_connection = True
                return self._json(400, {"error_bn": "অনুরোধটি ঠিক নয়"})
            if not self._host_ok():
                return self._refuse(length)
            name = urlparse(self.path).path[len("/api/"):] if self.path.startswith("/api/") else ""
            if name == "boot":
                # একবার-ব্যবহারের কোডের বদলে আসল চাবি (চাবি ছাড়া এই একটাই কাজ করা যায়)
                if length > 4096:
                    return self._refuse(length)
                raw = self.rfile.read(length) if length else b""
                try:
                    code = json.loads(raw or b"{}").get("code", "")
                except (ValueError, AttributeError):
                    code = ""
                token = state.redeem(code if isinstance(code, str) else "")
                if not token:
                    return self._json(403, {"error_bn": "অনুমতি নেই"})
                return self._json(200, {"token": token})
            # চাবি মিলিয়ে তবেই অনুরোধের মূল অংশ পড়া — নইলে যে-কেউ ৬৪ MB করে মেমরি ভরাতে পারত
            if not _same(self.headers.get("X-Josna-Token") or "", state.token):
                return self._refuse(length)
            # পুরো অনুরোধটা পড়ে নেওয়া, যাতে একই সংযোগের পরের অনুরোধ গুলিয়ে না যায়
            body = self.rfile.read(length) if length else b""
            route = routes.get(name)
            if not route:
                return self._json(404, {"error_bn": "অজানা কাজ"})
            try:
                req = json.loads(body or b"{}")
                if not isinstance(req, dict):
                    raise ValueError("অনুরোধটি ঠিক নয়")
                state.last_seen = time.time()
                reply = route(state, req)
                state.last_seen = time.time()
                self._json(200, reply)
            except ApiError as e:
                self._json(200, {"error_bn": str(e)})
            except (OSError, ValueError, KeyError) as e:
                self._json(200, {"error_bn": f"কাজটি করা যায়নি: {e}"})
            except Exception as e:  # noqa: BLE001
                self._json(500, {"error_bn": f"{type(e).__name__}: {e}"})

    return Handler


def _find_browser() -> str | None:
    """Edge বা Chrome — "অ্যাপ জানালা" (ঠিকানার পট্টি ছাড়া) খোলার জন্য।"""
    if os.name != "nt":
        for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
            path = shutil.which(name)
            if path:
                return path
        return None
    bases = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    for base in bases:
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            path = os.path.join(base, rel)
            if base and os.path.isfile(path):
                return path
    return None


def open_window(url: str) -> None:
    browser = _find_browser()
    if browser and not os.environ.get("JOSNA_IDE_TAB"):
        try:
            subprocess.Popen([browser, f"--app={url}", "--window-size=1400,900"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            pass
    import webbrowser
    webbrowser.open(url)


def main(args: list[str] | None = None) -> int:
    args = list(args or [])
    no_open = "--no-open" in args
    port = 0
    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--port" and i + 1 < len(args):
            port = int(args[i + 1]); i += 2; continue
        if not a.startswith("--"):
            rest.append(a)
        i += 1
    if rest:
        root = os.path.abspath(rest[0])
    else:
        root = default_workspace()
        if not os.path.isdir(root):
            os.makedirs(root, exist_ok=True)
            with open(os.path.join(root, "স্বাগতম.jn"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(WELCOME)
    if not os.path.isdir(root):
        print(f"ফোল্ডারটি পাওয়া যায়নি: {root}", file=sys.stderr)
        return 1
    if not os.path.isfile(os.path.join(STATIC, "index.html")):
        print("এডিটরের ফাইল পাওয়া যায়নি (josna/ide/static)। জোছনা আবার ইনস্টল করুন।", file=sys.stderr)
        return 1

    state = State(root)
    port_box = [0]
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state, port_box))
    server.daemon_threads = True
    port_box[0] = server.server_address[1]
    url = f"http://127.0.0.1:{port_box[0]}/#b={state.boot_code}"
    threading.Thread(target=_warm, args=(state,), daemon=True).start()

    print(f"জোছনা এডিটর চলছে: http://127.0.0.1:{port_box[0]}/   (ফোল্ডার: {root})", flush=True)
    print("এই জানালাটি খোলা রাখুন। এডিটর বন্ধ করলে কিছুক্ষণ পর এটা নিজেই বন্ধ হবে। (থামাতে Ctrl+C)")
    if not no_open:
        threading.Timer(0.3, open_window, args=(url,)).start()
    else:
        print(url, flush=True)
        print("(এই ঠিকানা একবারই খোলা যায়। একই ট্যাবে পাতা আবার লোড করা চলে; অন্য ট্যাব বা ব্রাউজারে "
              "খুলতে আবার josna ide চালান।)", flush=True)

    def watchdog():
        # কোনো জানালা না থাকলে (ping আসছে না) নিজে বন্ধ; প্রোগ্রাম চলতে থাকলে বেশি সময় দেওয়া হয়
        while True:
            before = time.time()
            time.sleep(5)
            if time.time() - before > 30:
                state.last_seen = time.time()  # কম্পিউটার ঘুমিয়ে ছিল — জানালা আবার ping দেওয়ার সময় পাক
            busy = any(r.code is None for r in list(state.runs.values()))
            if time.time() - state.last_seen > (IDLE_EXIT_BUSY if busy else IDLE_EXIT):
                server.shutdown()
                return

    threading.Thread(target=watchdog, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for r in list(state.runs.values()):
            r.stop()
        server.server_close()
    print("জোছনা এডিটর বন্ধ হলো।")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
