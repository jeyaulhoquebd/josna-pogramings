"""প্রোগ্রাম শেয়ার করার লিংক।

    josna শেয়ার ফাইল.jn                প্রোগ্রামটার লিংক বানাও
    josna শেয়ার ফাইল.jn --json         যন্ত্রের জন্য একই জিনিস: {"link", "warning"}
    josna শেয়ার --খোলো <লিংক> [-o নাম] লিংকের কোড নতুন ফাইলে রাখো (চালানো হয় না)
    josna শেয়ার --প্রদর্শনী ফাইল.jn    প্রজেক্ট প্রদর্শনীতে পাঠানোর ফর্ম খোলো
        --শিরোনাম, --বিবরণ, --লেখক, --ধরন   না দিলে প্রশ্ন করে নেয়
        --ব্রাউজার-ছাড়া                    ঠিকানা শুধু ছাপাও

লিংকের বিন্যাস:  https://josna.pages.dev/playground.html#jn1=<কোড>
<কোড> = UTF-8 লেখা → raw deflate → base64url (শেষের = ছাড়া)। '#' এর পরের অংশ ব্রাউজার সার্ভারে
পাঠায় না, তাই কোড কোনো সার্ভারে জমা হয় না।

প্রদর্শনীর তালিকা (ওয়েবসাইটের projects/index.json, প্যাকেজ-তালিকার পাশেই):
    {"projects": [{"শিরোনাম": "…", "বিবরণ": "…", "লেখক": "…", "লিংক": "https://…#jn1=…", "ধরন": "খেলা"}]}
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import zlib

from .errors import bn_num
from .keywords import normalize_word

PLAYGROUND = "https://josna.pages.dev/playground.html"
REPO = "https://github.com/jeyaulhoquebd/josna-pogramings"
WARN_LINK = 8000
MAX_LINK = 60000
MAX_SOURCE = 1024 * 1024        # খুলে যত বড় হতে পারে (ছোট লিংকে বিশাল লেখা ভরে মেমরি শেষ করা আটকাতে)
MAX_ISSUE_URL = 7500            # GitHub খুব লম্বা ঠিকানা নেয় না (414)

PRIVACY_NOTE = ("কোডটা আছে লিংকের # এর পরের অংশে। ব্রাউজার এই অংশ সার্ভারে পাঠায় না। "
                "তবে লিংকটা যার কাছে যাবে, সে পুরো কোড পড়তে পারবে।")


class ShareError(Exception):
    """বাংলা বার্তাসহ শেয়ারের ভুল।"""


# ─────────────────────────── গোপন জিনিস চেনা ───────────────────────────
# পরিচিত সেবাগুলোর চাবির শুরুটা নির্দিষ্ট, তাই এগুলো প্রায় নিশ্চিতভাবে চেনা যায়
_KEY_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(?:"
    r"sk-(?:ant-|proj-|or-v1-|svcacct-)?[A-Za-z0-9_-]{20,}"        # OpenAI, Anthropic, OpenRouter
    r"|(?:gsk_|xai-|csk-)[A-Za-z0-9_-]{20,}"                       # Groq, xAI, Cerebras
    r"|AIza[0-9A-Za-z_-]{30,}"                                     # Google
    r"|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|(?:hf|nfp|npm)_[A-Za-z0-9]{30,}"                            # Hugging Face, Netlify, npm
    r"|AKIA[0-9A-Z]{16}"                                           # AWS
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"                               # Slack
    r"|[0-9]{8,10}:AA[A-Za-z0-9_-]{32,}"                           # Telegram বট
    r")|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
# নাম দেখে আন্দাজ: পাসওয়ার্ড = "…" — অনুশীলনের কোডেও থাকে, তাই এটায় শুধু সতর্ক করা হয়
_PASSWORD_RE = re.compile(
    normalize_word(r"(?:password|passwd|secret|api_?key|token|পাসওয়ার্ড|পাস_ওয়ার্ড|গোপন|চাবি|টোকেন)")
    + r"""[^\s=:'"()\[\]{},]*["']?\s*[:=](?!=)\s*[rRbBuU]{0,2}(["'])[^"'\n]{4,}\1""",
    re.IGNORECASE)


def _lines_matching(pattern, text: str) -> list:
    return sorted({text.count("\n", 0, m.start()) + 1 for m in pattern.finditer(text)})


def find_keys(text: str) -> list:
    """যেসব লাইনে API চাবি বা গোপন টোকেন আছে মনে হয়, তাদের নম্বর।"""
    return _lines_matching(_KEY_RE, text)


def find_passwords(text: str) -> list:
    return _lines_matching(_PASSWORD_RE, normalize_word(text))


def _line_list(lines: list) -> str:
    shown = ", ".join(bn_num(n) for n in lines[:5])
    return shown + (" …" if len(lines) > 5 else "")


# ─────────────────────────── লিংক বানানো আর খোলা ───────────────────────────
def encode(source: str) -> str:
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)    # -15: zlib এর মাথা ছাড়া (raw deflate)
    packed = packer.compress(source.encode("utf-8")) + packer.flush()
    return PLAYGROUND + "#jn1=" + base64.urlsafe_b64encode(packed).rstrip(b"=").decode("ascii")


def make_link(source: str):
    """(লিংক, সতর্কবার্তা)। চাবি থাকলে বা কোড বেশি বড় হলে ShareError।"""
    source = source.replace("\r\n", "\n")
    if not source.strip():
        raise ShareError("ফাইলটি খালি, তাই শেয়ার করার কিছু নেই।")
    if len(source.encode("utf-8", "replace")) > MAX_SOURCE:
        raise ShareError("কোডটা ১ MB এর বেশি, লিংক বানানো যাবে না। ফাইলটি সরাসরি পাঠান।")
    keys = find_keys(source)
    if keys:
        raise ShareError(f"{_line_list(keys)} নম্বর লাইনে API চাবি বা গোপন টোকেনের মতো লেখা আছে। লিংকে সেটাও চলে যেত, "
                         "তাই লিংক বানানো হলো না। চাবিটা কোড থেকে সরিয়ে পরিবেশ চলকে রাখুন, তারপর আবার চেষ্টা করুন।")
    try:
        link = encode(source)
    except UnicodeEncodeError:
        raise ShareError("কোডে একটা ভাঙা অক্ষর আছে, তাই লিংক বানানো যায়নি। ফাইলটি UTF-8 এ আবার সেভ করুন।") from None
    if len(link) > MAX_LINK:
        raise ShareError(f"কোডটা লিংকের জন্য অনেক বড় ({bn_num(len(link))} অক্ষর, সীমা {bn_num(MAX_LINK)})। "
                         "ফাইলটি সরাসরি পাঠান অথবা GitHub এ রাখুন।")
    notes = []
    passwords = find_passwords(source)
    if passwords:
        notes.append(f"সাবধান: {_line_list(passwords)} নম্বর লাইনে পাসওয়ার্ডের মতো কিছু আছে। "
                     "আসল পাসওয়ার্ড হলে লিংকটি কাউকে দেবেন না।")
    if len(link) > WARN_LINK:
        notes.append(f"লিংকটি লম্বা ({bn_num(len(link))} অক্ষর)। কোনো কোনো অ্যাপে পাঠালে কেটে যেতে পারে।")
    notes.append(PRIVACY_NOTE)
    return link, "\n".join(notes)


def decode(link: str) -> str:
    """শেয়ার-লিংক (বা শুধু #jn1=… অংশ) থেকে কোড।"""
    broken = "লিংকটি অসম্পূর্ণ বা নষ্ট। পুরো লিংকটি আবার কপি করে দিন।"
    link = "".join(link.split())          # চ্যাট অ্যাপ থেকে কপি করলে মাঝে নতুন লাইন ঢুকে যেতে পারে
    if len(link) > 2 * MAX_SOURCE:
        raise ShareError("লিংকটি অনেক বড়, খোলা হলো না।")
    match = re.search(r"(?:^|#)jn1=([^&]*)", link)
    if not match:
        raise ShareError("এটা জোছনার শেয়ার-লিংক নয়। লিংকে #jn1= থাকার কথা। "
                         "টার্মিনালে লিংকটি উদ্ধৃতিচিহ্নের ভিতরে দিন।")
    payload = match.group(1).rstrip("=")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", payload) or len(payload) % 4 == 1:
        raise ShareError(broken)
    unpacker = zlib.decompressobj(-15)
    try:
        data = unpacker.decompress(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)), MAX_SOURCE + 1)
    except (zlib.error, ValueError):
        raise ShareError(broken) from None
    if len(data) > MAX_SOURCE:
        raise ShareError("লিংকের কোড খুললে ১ MB এর বেশি হয়, তাই খোলা হলো না।")
    if not unpacker.eof or unpacker.unused_data or b"\0" in data:
        raise ShareError(broken)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ShareError(broken) from None


def save_new(text: str, target: str | None = None) -> str:
    """কোডটি নতুন ফাইলে রাখা। আগের কোনো ফাইলের ওপর কখনো লেখা হয় না।"""
    names = [target] if target else ["শেয়ার.jn"] + [f"শেয়ার-{bn_num(n)}.jn" for n in range(2, 1000)]
    for name in names:
        try:
            with open(name, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            return name
        except FileExistsError:
            continue
        except OSError as e:
            raise ShareError(f"'{name}' ফাইলটি বানানো যায়নি: {e.strerror or e}") from None
    raise ShareError(f"'{names[0]}' নামে আগে থেকেই ফাইল আছে। -o দিয়ে অন্য নাম দিন।")


# ─────────────────────────── GitHub এর ফর্ম ───────────────────────────
def issue_url(template: str, title: str, fields: dict):
    """আগে থেকে ভরা issue ফর্মের ঠিকানা আর যে ঘরগুলো ঠিকানায় ধরেনি তাদের তালিকা।

    ব্যবহারকারী পাতাটি খুলে নিজে দেখে জমা দেন; জোছনা নিজে কিছু পাঠায় না।
    """
    fields = {k: v for k, v in fields.items() if v}
    omitted = []
    while True:
        query = urllib.parse.urlencode({"template": template, "title": title, **fields})
        url = f"{REPO}/issues/new?{query}"
        if len(url) <= MAX_ISSUE_URL or not fields:
            return url, omitted
        longest = max(fields, key=lambda k: len(urllib.parse.quote_plus(fields[k])))
        omitted.append(longest)
        del fields[longest]


def open_url(url: str, enabled: bool = True) -> None:
    if not enabled or os.environ.get("JOSNA_NO_BROWSER"):
        return
    import webbrowser
    webbrowser.open(url)


def project_submission(source: str, title: str, description: str, author: str, kind: str = "") -> dict:
    """প্রদর্শনীতে পাঠানোর ফর্ম: {"url", "link", "omitted", "warning"}।"""
    title, description, author, kind = (unicodedata.normalize("NFC", str(v)).strip()
                                        for v in (title, description, author, kind))
    for value, label, limit in ((title, "শিরোনাম", 100), (description, "বিবরণ", 1000), (author, "নাম", 80),
                                (kind, "ধরন", 40)):
        if not value and label != "ধরন":
            raise ShareError(f"{label} লিখুন।")
        if len(value) > limit:
            raise ShareError(f"{label} {bn_num(limit)} অক্ষরের মধ্যে রাখুন।")
        if find_keys(value):
            raise ShareError(f"{label} এর ঘরে API চাবির মতো লেখা আছে, সরিয়ে দিন।")
    link, warning = make_link(source)
    url, omitted = issue_url("new-project.yml", f"প্রদর্শনী: {title}",
                             {"project": title, "summary": description, "author": author,
                              "kind": kind or "প্রোগ্রাম", "link": link})
    return {"url": url, "link": link, "omitted": omitted, "warning": warning}


# ─────────────────────────── কমান্ড ───────────────────────────
_OPTIONS = {"--খোলো": "--open", "--প্রদর্শনী": "--showcase", "--শিরোনাম": "--title", "--বিবরণ": "--description",
            "--লেখক": "--author", "--ধরন": "--kind", "--ব্রাউজার-ছাড়া": "--no-browser"}
_WITH_VALUE = ("--title", "--description", "--author", "--kind", "-o")

USAGE = """ব্যবহার:
  josna শেয়ার ফাইল.jn                  প্রোগ্রামের লিংক বানান
  josna শেয়ার --খোলো "<লিংক>"          লিংকের কোড নতুন ফাইলে রাখুন
  josna শেয়ার --প্রদর্শনী ফাইল.jn      প্রজেক্ট প্রদর্শনীতে পাঠান"""


def _parse(args):
    """(ফ্ল্যাগ, মানসহ অপশন, বাকি)। বাংলা আর ইংরেজি দুই নামই চলে।"""
    table = {normalize_word(k): v for k, v in _OPTIONS.items()}
    flags, values, rest = set(), {}, []
    items = iter(args)
    for arg in items:
        name = table.get(normalize_word(arg), arg) if arg.startswith("-") else arg
        if name in _WITH_VALUE:
            values[name] = next(items, "")
        elif name.startswith("-"):
            flags.add(name)
        else:
            rest.append(arg)
    return flags, values, rest


def _read(path: str) -> str:
    from .files import read_source
    try:
        if os.path.getsize(path) > MAX_SOURCE:
            raise ShareError("ফাইলটি ১ MB এর বেশি, লিংক বানানো যাবে না।")
        return read_source(path)
    except UnicodeDecodeError:
        raise ShareError(f"'{path}' ফাইলটি UTF-8 এ লেখা নয়।") from None
    except OSError:
        raise ShareError(f"'{path}' ফাইলটি পাওয়া যায়নি বা পড়া যায়নি।") from None


def _showcase(path: str, values: dict, browser: bool) -> int:
    source = _read(path)
    make_link(source)                       # প্রশ্ন করার আগেই দেখে নেওয়া, কোডটা পাঠানো যায় কিনা
    answers = []
    for key, question in (("--title", "প্রজেক্টের শিরোনাম: "), ("--description", "এক-দুই বাক্যে বিবরণ: "),
                          ("--author", "আপনার যে নাম দেখানো হবে: ")):
        value = values.get(key)
        if value is None:
            if not sys.stdin.isatty():
                raise ShareError("শিরোনাম, বিবরণ আর নাম দিন:  --শিরোনাম … --বিবরণ … --লেখক …")
            value = input(question)
        answers.append(value)
    result = project_submission(source, *answers, kind=values.get("--kind", ""))
    print("\nGitHub এর ফর্মটি খুলে দেখে নিন, তারপর নিজে জমা দিন:\n")
    print(result["url"])
    if "link" in result["omitted"]:
        print("\nলিংকটি লম্বা বলে ফর্মে আগে থেকে বসানো গেল না। এটি কপি করে \"লিংক\" ঘরে বসান:\n")
        print(result["link"])
    print("\n" + result["warning"])
    open_url(result["url"], browser)
    return 0


def main(args) -> int:
    if {"-h", "--help"} & set(args):
        print(__doc__.split("\n\nলিংকের বিন্যাস")[0])
        return 0
    flags, values, rest = _parse(args)
    as_json = "--json" in flags
    unknown = flags - {"--json", "--open", "--showcase", "--no-browser"}
    if unknown or len(rest) != 1:
        if as_json:
            print(json.dumps({"link": "", "warning": "একটি .jn ফাইলের নাম দিন।"}, ensure_ascii=False))
        else:
            if unknown:
                sys.stderr.write(f"অচেনা অপশন: {', '.join(sorted(unknown))}\n")
            sys.stderr.write(USAGE + "\n")
        return 2
    try:
        if "--open" in flags:
            name = save_new(decode(rest[0]), values.get("-o"))
            print(f"কোডটি রাখা হলো: {name}")
            print("অন্যের পাঠানো কোড চালানোর আগে পড়ে দেখুন। চালাতে:  josna " + name)
            return 0
        if "--showcase" in flags:
            return _showcase(rest[0], values, "--no-browser" not in flags)
        link, warning = make_link(_read(rest[0]))
    except ShareError as e:
        if as_json:
            print(json.dumps({"link": "", "warning": str(e)}, ensure_ascii=False))
        else:
            sys.stderr.write(f"ভুল: {e}\n")
        return 1
    except EOFError:
        sys.stderr.write("\nবাতিল করা হলো।\n")
        return 1
    if as_json:
        print(json.dumps({"link": link, "warning": warning}, ensure_ascii=False))
    else:
        print(link)
        sys.stdout.flush()
        sys.stderr.write("\n" + warning + "\n")     # লিংকটা আলাদা থাকে, তাই ফাইলে বা পাইপে নেওয়া সহজ
    return 0
