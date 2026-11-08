"""বই বানানো: "এআই এর যুগে জোছনা প্রোগ্রামিং"

চালান (book ফোল্ডার থেকে):  python build_book.py
ফল: out/এআই-এর-যুগে-জোছনা-প্রোগ্রামিং.pdf  আর  .docx

ধাপ:
  ১. chapters/*.md পড়া (সহজ Markdown: # অধ্যায়, ## অংশ, ```josna run কোড, > [টিপস] বাক্স ...)
  ২. "run" দেওয়া প্রতিটি কোড সত্যিই জোছনায় চালিয়ে আসল ফলাফল বসানো
  ৩. ছবি: figures/*.svg থেকে PNG (Word এর জন্য), কোডের চার্ট থেকে SVG
  ৪. HTML → Microsoft Edge দিয়ে PDF (দুবার: দ্বিতীয়বার সূচিপত্রে পৃষ্ঠা নম্বর বসে)
  ৫. JSON → make_docx.js দিয়ে Word ফাইল
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from josna.builtins_bn import BN_BUILTINS  # noqa: E402
from josna.keywords import KEYWORDS  # noqa: E402

TITLE = "এআই এর যুগে জোছনা প্রোগ্রামিং"
SUBTITLE = "বাংলায় প্রোগ্রামিং শেখা — একদম শুরু থেকে কৃত্রিম বুদ্ধিমত্তা পর্যন্ত"
AUTHOR = "জিয়াউল হক"
EMAIL = "jeyaulhoque7654@gmail.com"
WEBSITE = "https://josna.pages.dev/"
OUT_NAME = "এআই-এর-যুগে-জোছনা-প্রোগ্রামিং"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
CACHE = os.path.join(HERE, ".cache")
GEN = os.path.join(HERE, "figures", "gen")


def bn(x) -> str:
    return str(x).translate(BN)


# ─────────────────────────── কোডের রং ───────────────────────────
_KW = set(KEYWORDS) | {"নাহলে", "যদি"}
_BI = set(BN_BUILTINS)
_PYKW = set("if elif else for while in def return class import from as and or not is None True False try except finally raise with lambda break continue pass".split())
_WORD = re.compile(r"[\w\u0980-\u09FF\u200c\u200d]+")


def tokenize(code: str, lang: str):
    """কোডকে (লেখা, ধরন) টুকরোয় ভাগ: k=কিওয়ার্ড, b=বিল্ট-ইন, s=লেখা, c=মন্তব্য, n=সংখ্যা, f=কাজ"""
    if lang not in ("josna", "python"):
        return [(code, "")]
    out = []
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        if c == "#":
            j = code.find("\n", i)
            j = n if j < 0 else j
            out.append((code[i:j], "c")); i = j
        elif c in "'\"":
            q = c * 3 if code.startswith(c * 3, i) else c
            j = i + len(q)
            while j < n and not code.startswith(q, j) and not (len(q) == 1 and code[j] == "\n"):
                j += 2 if code[j] == "\\" else 1
            j = min(n, j + len(q) if code.startswith(q, j) else j)
            # f"..." এর f আগের টুকরোতে থাকলে সেটাকেও লেখার রঙে
            if out and out[-1][0] in ("f", "r", "b") and out[-1][1] in ("", "f"):
                out[-1] = (out[-1][0], "s")
            out.append((code[i:j], "s")); i = j
        elif c.isdigit() and not (i and (code[i - 1].isalnum() or code[i - 1] == "_")):
            m = re.match(r"[0-9০-৯._]+", code[i:])
            out.append((m.group(0), "n")); i += len(m.group(0))
        else:
            m = _WORD.match(code, i)
            if m:
                w = m.group(0)
                after_dot = i > 0 and code[i - 1] == "."
                k = m.end()
                while k < n and code[k] == " ":
                    k += 1
                kind = ""
                if not after_dot and (w in _KW or (lang == "python" and w in _PYKW)):
                    kind = "k"
                elif not after_dot and w in _BI:
                    kind = "b"
                elif k < n and code[k] == "(":
                    kind = "f"
                out.append((w, kind)); i = m.end()
            else:
                out.append((c, "")); i += 1
    # পাশাপাশি একই ধরনের টুকরো জোড়া লাগানো
    merged = []
    for text, kind in out:
        if merged and merged[-1][1] == kind:
            merged[-1] = (merged[-1][0] + text, kind)
        else:
            merged.append((text, kind))
    return merged


# ─────────────────────────── কোড চালানো ───────────────────────────
MARK = re.compile("\x1eJOSNA:(.*?)\x1f\n?", re.S)


def run_josna(code: str, stdin: str, name: str = "উদাহরণ.jn"):
    key = hashlib.sha256(("v5" + name + code + "\0" + stdin).encode("utf-8")).hexdigest()[:20]
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, key + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as fh:
            return json.load(fh)
    work = tempfile.mkdtemp(prefix="josna-book-")
    path = os.path.join(work, name if name.endswith(".jn") else "উদাহরণ.jn")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(code)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", JOSNA_PANEL="1", JOSNA_NO_BROWSER="1", JOSNA_COLOR="0",
               PYTHONPATH=ROOT)
    # ইনপুট দেওয়া কোডে, টার্মিনালের মতো টাইপ করা লেখাটাও ফলাফলে দেখাতে
    p = subprocess.run([sys.executable, os.path.join(HERE, "_runner.py"), os.path.basename(path)], input=stdin, capture_output=True,
                       text=True, encoding="utf-8", env=env, cwd=work, timeout=300)
    shutil.rmtree(work, ignore_errors=True)
    stdout = p.stdout.replace("\r\n", "\n")
    rich = []
    for m in MARK.finditer(stdout):
        try:
            rich.append(json.loads(m.group(1)))
        except ValueError:
            pass
    stdout = MARK.sub("[[RICH]]\n", stdout)
    result = {"stdout": stdout, "stderr": p.stderr.replace("\r\n", "\n"), "code": p.returncode, "rich": rich}
    with open(cache, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)
    return result


# ─────────────────────────── Markdown পড়া ───────────────────────────
INLINE = re.compile(r"(\*\*(.+?)\*\*|`([^`]+)`|\*(.+?)\*|\[([^\]]+)\]\(([^)]+)\))")


def inlines(text: str):
    """লাইনের ভিতরের সাজ: [(ধরন, লেখা, লিংক)]  ধরন: t, b, i, code, link"""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append(("t", text[pos:m.start()], None))
        if m.group(2):
            out.append(("b", m.group(2), None))
        elif m.group(3):
            out.append(("code", m.group(3), None))
        elif m.group(4):
            out.append(("i", m.group(4), None))
        else:
            out.append(("link", m.group(5), m.group(6)))
        pos = m.end()
    if pos < len(text):
        out.append(("t", text[pos:], None))
    return out


CALLOUTS = {"টিপস": "tip", "সতর্কতা": "warn", "মনে রাখুন": "note", "এআই এর যুগে": "ai", "অনুশীলনী": "ex", "জানেন কি": "fact"}


def parse(md: str, chapter_no, figures_counter):
    blocks = []
    lines = md.replace("\r\n", "\n").split("\n")
    i = 0
    para = []

    def flush():
        if para:
            blocks.append({"t": "p", "c": inlines(" ".join(s.strip() for s in para))})
            para.clear()

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush(); i += 1; continue
        if s.startswith("```"):
            flush()
            info = s[3:].strip()
            lang = (info.split() or ["text"])[0]
            opts = info[len(lang):].strip()
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i]); i += 1
            i += 1
            code = "\n".join(body).rstrip("\n") + "\n"
            title = None
            m = re.search(r'title="([^"]+)"', opts)
            if m:
                title = m.group(1)
            block = {"t": "code", "lang": lang, "code": code, "tokens": tokenize(code, lang), "title": title}
            blocks.append(block)
            if "run" in opts.split() or opts.startswith("run"):
                m = re.search(r"stdin=(\S+)", opts)
                stdin = m.group(1).replace("|", "\n") + "\n" if m else ""
                res = run_josna(code, stdin, title or "উদাহরণ.jn")
                text = res["stdout"]
                parts = text.split("[[RICH]]\n")
                out_text = "".join(parts).rstrip("\n")
                expect_error = "error" in opts.split()
                if res["code"] != 0 and not expect_error:
                    raise SystemExit(f"অধ্যায় {chapter_no}: কোড চলেনি:\n{code}\n{res['stderr']}")
                if res["code"] == 0 and expect_error:
                    raise SystemExit(f"অধ্যায় {chapter_no}: ত্রুটি হওয়ার কথা ছিল:\n{code}")
                err = res["stderr"].rstrip("\n") if res["code"] != 0 else ""
                tables = [r for r in res["rich"] if r.get("kind") == "table"]
                if out_text or err or tables:
                    blocks.append({"t": "output", "text": out_text, "err": err, "tables": tables})
                for r in res["rich"]:
                    if r.get("kind") == "svg":
                        os.makedirs(GEN, exist_ok=True)
                        name = "chart_" + hashlib.sha256(r["svg"].encode()).hexdigest()[:12]
                        svg_path = os.path.join(GEN, name + ".svg")
                        with open(svg_path, "w", encoding="utf-8") as fh:
                            fh.write(r["svg"])
                        figures_counter[0] += 1
                        blocks.append({"t": "figure", "src": "figures/gen/" + name + ".svg",
                                       "caption": r.get("title") or "চার্ট", "num": f"{bn(chapter_no)}.{bn(figures_counter[0])}"})
            continue
        if s.startswith("### "):
            flush(); blocks.append({"t": "h3", "c": inlines(s[4:])}); i += 1; continue
        if s.startswith("## "):
            flush(); blocks.append({"t": "h2", "c": inlines(s[3:])}); i += 1; continue
        if s == "---pagebreak---":
            flush(); blocks.append({"t": "pagebreak"}); i += 1; continue
        m = re.match(r"^!\[(.*)\]\((.+)\)$", s)
        if m:
            flush()
            figures_counter[0] += 1
            num = f"{bn(chapter_no)}.{bn(figures_counter[0])}" if chapter_no else bn(figures_counter[0])
            blocks.append({"t": "figure", "src": "figures/" + m.group(2), "caption": m.group(1), "num": num})
            i += 1; continue
        if s.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip()); i += 1
            kind, label = "note", None
            m = re.match(r"^\[(.+?)\]\s*(.*)$", quote[0])
            if m and m.group(1) in CALLOUTS:
                label = m.group(1); kind = CALLOUTS[label]; quote[0] = m.group(2)
            items, cur = [], []
            for q in quote:
                if q.startswith("- "):
                    if cur:
                        items.append(("p", " ".join(cur))); cur = []
                    items.append(("li", q[2:]))
                elif not q:
                    if cur:
                        items.append(("p", " ".join(cur))); cur = []
                else:
                    cur.append(q)
            if cur:
                items.append(("p", " ".join(cur)))
            blocks.append({"t": "callout", "kind": kind, "label": label,
                           "items": [(k, inlines(v)) for k, v in items if v]})
            continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in row):
                    rows.append([inlines(c) for c in row])
                i += 1
            blocks.append({"t": "table", "rows": rows})
            continue
        if re.match(r"^[-*] ", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*[-*] ", lines[i]):
                items.append(inlines(lines[i].strip()[2:])); i += 1
            blocks.append({"t": "ul", "items": items})
            continue
        if re.match(r"^[0-9০-৯]+\. ", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*[0-9০-৯]+\. ", lines[i]):
                items.append(inlines(re.sub(r"^\s*[0-9০-৯]+\. ", "", lines[i]))); i += 1
            blocks.append({"t": "ol", "items": items})
            continue
        para.append(s)
        i += 1
    flush()
    return blocks


def load_book():
    """chapters/*.md → খণ্ড আর অধ্যায়ের তালিকা"""
    files = sorted(f for f in os.listdir(os.path.join(HERE, "chapters")) if f.endswith(".md"))
    items = []
    chapter_no = 0
    for name in files:
        with open(os.path.join(HERE, "chapters", name), encoding="utf-8") as fh:
            text = fh.read()
        chunks, cur, fence = [], [], False
        for ln in text.splitlines():
            if ln.strip().startswith("```"):
                fence = not fence
            if not fence and (ln.startswith("=== ") or ln.startswith("#! ") or ln.startswith("# ")) and cur:
                chunks.append(chr(10).join(cur)); cur = []
            cur.append(ln)
        chunks.append(chr(10).join(cur))
        for chunk in chunks:
            if not chunk.strip():
                continue
            first, _, rest = chunk.partition("\n")
            if first.startswith("=== "):
                title, _, desc = first[4:].partition("|")
                items.append({"t": "part", "title": title.strip(), "desc": desc.strip(), "intro": rest.strip()})
                continue
            numbered = first.startswith("# ")
            title = first[2:].strip() if numbered else first[3:].strip()
            if numbered:
                chapter_no += 1
            counter = [0]
            items.append({"t": "chapter", "title": title, "num": chapter_no if numbered else None,
                          "blocks": parse(rest, chapter_no if numbered else None, counter)})
    return items


# ─────────────────────────── HTML (PDF এর জন্য) ───────────────────────────
def h_inl(parts):
    out = []
    for kind, text, href in parts:
        t = html.escape(text)
        if kind == "b":
            out.append(f"<strong>{t}</strong>")
        elif kind == "i":
            out.append(f"<em>{t}</em>")
        elif kind == "code":
            out.append(f"<code>{t}</code>")
        elif kind == "link":
            out.append(f'<a href="{html.escape(href)}">{t}</a>')
        else:
            out.append(t)
    return "".join(out)


def h_code(tokens):
    return "".join(f'<span class="{k}">{html.escape(t)}</span>' if k else html.escape(t) for t, k in tokens)


def h_blocks(blocks):
    out = []
    for b in blocks:
        t = b["t"]
        if t == "p":
            out.append(f"<p>{h_inl(b['c'])}</p>")
        elif t == "h2":
            out.append(f"<h2>{h_inl(b['c'])}</h2>")
        elif t == "h3":
            out.append(f"<h3>{h_inl(b['c'])}</h3>")
        elif t == "ul":
            out.append("<ul>" + "".join(f"<li>{h_inl(x)}</li>" for x in b["items"]) + "</ul>")
        elif t == "ol":
            out.append("<ol>" + "".join(f"<li>{h_inl(x)}</li>" for x in b["items"]) + "</ol>")
        elif t == "code":
            cls = "term" if b["lang"] in ("bash", "powershell", "cmd", "text") else "src"
            head = ""
            if b["lang"] == "josna":
                head = f'<div class="code-head"><span class="dot"></span>{html.escape(b["title"] or "জোছনা কোড")}</div>'
            elif cls == "term":
                head = '<div class="code-head term-head">টার্মিনাল</div>' if b["lang"] != "text" else ""
            out.append(f'<div class="code {cls}">{head}<pre>{h_code(b["tokens"])}</pre></div>')
        elif t == "output":
            parts = ['<div class="output"><div class="out-head">ফলাফল</div>']
            if b["text"]:
                parts.append(f"<pre>{html.escape(b['text'])}</pre>")
            for tb in b["tables"]:
                rows = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in tb["rows"])
                headr = "".join(f"<th>{html.escape(c)}</th>" for c in tb["columns"])
                parts.append(f'<table class="otable"><thead><tr>{headr}</tr></thead><tbody>{rows}</tbody></table>')
            if b["err"]:
                parts.append(f'<pre class="err">{html.escape(b["err"])}</pre>')
            parts.append("</div>")
            out.append("".join(parts))
        elif t == "callout":
            label = f'<div class="co-label">{html.escape(b["label"])}</div>' if b["label"] else ""
            body = []
            lis = []
            for kind, inl in b["items"]:
                if kind == "li":
                    lis.append(f"<li>{h_inl(inl)}</li>")
                else:
                    if lis:
                        body.append("<ul>" + "".join(lis) + "</ul>"); lis = []
                    body.append(f"<p>{h_inl(inl)}</p>")
            if lis:
                body.append("<ul>" + "".join(lis) + "</ul>")
            out.append(f'<aside class="callout {b["kind"]}">{label}{"".join(body)}</aside>')
        elif t == "table":
            head, *rest = b["rows"]
            out.append('<table class="tbl"><thead><tr>' + "".join(f"<th>{h_inl(c)}</th>" for c in head) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{h_inl(c)}</td>" for c in r) + "</tr>" for r in rest) + "</tbody></table>")
        elif t == "figure":
            out.append(f'<figure><img src="{html.escape(b["src"])}" alt=""><figcaption><b>চিত্র {b["num"]}:</b> {html.escape(b["caption"])}</figcaption></figure>')
        elif t == "pagebreak":
            out.append('<div class="pb"></div>')
    return "\n".join(out)


COVER_MOON = """<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
<defs><radialGradient id="cg" cx="100" cy="100" r="100" gradientUnits="userSpaceOnUse">
<stop offset=".45" stop-color="#ffd978" stop-opacity=".28"/><stop offset="1" stop-color="#ffd978" stop-opacity="0"/></radialGradient>
<linearGradient id="cm" x1="0" y1="0" x2="1" y2="1"><stop offset=".1" stop-color="#fff0b8"/><stop offset=".55" stop-color="#ffd978"/><stop offset="1" stop-color="#e9a92c"/></linearGradient>
<mask id="cc"><rect width="200" height="200" fill="#fff"/><circle cx="126" cy="78" r="56" fill="#000"/></mask></defs>
<circle cx="100" cy="100" r="100" fill="url(#cg)"/>
<circle cx="100" cy="100" r="62" fill="url(#cm)" mask="url(#cc)"/>
<g fill="none" stroke="#ffd978" stroke-width="1.2" opacity=".55"><path d="M146 132 l8 0 M150 128 l0 8"/><path d="M40 52 l6 0 M43 49 l0 6"/></g>
<g font-family="JetBrains Mono, Consolas, monospace" font-size="9" fill="#ffd978" opacity=".45"><text x="132" y="152">&lt;/&gt;</text></g>
</svg>"""

PART_NAMES = ["প্রথম", "দ্বিতীয়", "তৃতীয়", "চতুর্থ", "পঞ্চম", "ষষ্ঠ"]


def render_html(items, pages=None):
    pages = pages or {}
    with open(os.path.join(HERE, "book.css"), encoding="utf-8") as fh:
        css = fh.read()
    with open(os.path.join(HERE, "figures", "logo.svg"), encoding="utf-8") as fh:
        logo = fh.read().split("?>")[-1]
    body = []
    # কভার
    body.append(f"""<section class="cover">
  <div class="cover-stars"></div>
  <div class="cover-top">জোছনা প্রোগ্রামিং ভাষা · প্রথম সংস্করণ</div>
  <div class="cover-moon">{COVER_MOON}</div>
  <h1 class="cover-title"><span>এআই এর যুগে</span>জোছনা<br>প্রোগ্রামিং</h1>
  <p class="cover-sub">{SUBTITLE}</p>
  <div class="cover-code">যদি <i>শিখতে_চাও</i>:<br>&nbsp;&nbsp;&nbsp;&nbsp;দেখাও(<b>"শুরু করো নিজের ভাষায়"</b>)</div>
  <div class="cover-author">{AUTHOR}</div>
</section>""")
    # শিরোনাম পাতা আর কপিরাইট
    body.append(f"""<section class="plain titlepage"><div class="tp-inner">
  <div class="tp-logo">{logo.replace('width="256" height="256"', 'width="90" height="90"')}</div>
  <h1>{TITLE}</h1><p class="tp-sub">{SUBTITLE}</p><p class="tp-author">{AUTHOR}</p></div></section>
<section class="plain copyright"><div>
  <p><b>{TITLE}</b></p>
  <p>লেখক: {AUTHOR}</p>
  <p>প্রথম প্রকাশ: নভেম্বর ২০২৬</p>
  <p>স্বত্ব © ২০২৬ {AUTHOR}। সর্বস্বত্ব সংরক্ষিত।</p>
  <p>বইটি শুধু জোছনার ওয়েবসাইট ({WEBSITE}) থেকে অনলাইনে বিনামূল্যে পড়া যাবে। লেখকের লিখিত অনুমতি ছাড়া বইটির কোনো অংশ ডাউনলোড, কপি, ছাপা, বিক্রি বা অন্য কোথাও প্রকাশ করা যাবে না।</p>
  <p>জোছনা একটি মুক্ত সফটওয়্যার (MIT লাইসেন্স)। বইয়ের সব উদাহরণ জোছনা ০.৭.১ এ চালিয়ে পরীক্ষা করা, আর প্রতিটি "ফলাফল" আসল চালানোর ফল।</p>
  <p>জোছনার ওয়েবসাইট: {WEBSITE}<br>লেখকের ইমেইল: {EMAIL}</p>
</div></section>""")
    # সূচিপত্র
    toc = ['<section class="toc"><h2 class="toc-title">সূচিপত্র</h2>']
    part_i = 0
    for it in items:
        if it["t"] == "part":
            toc.append(f'<div class="toc-part">{PART_NAMES[part_i]} খণ্ড: {html.escape(it["title"])}</div>')
            part_i += 1
        elif it["t"] == "chapter":
            key = f"CH{it['num']}" if it["num"] else "UN" + hashlib.md5(it["title"].encode()).hexdigest()[:6]
            num = f'<span class="toc-num">{bn(it["num"])}</span>' if it["num"] else '<span class="toc-num"></span>'
            pg = bn(pages.get(key, "০"))
            toc.append(f'<div class="toc-row">{num}<span class="toc-name">{html.escape(it["title"])}</span><span class="toc-dots"></span><span class="toc-pg">{pg}</span></div>')
    toc.append("</section>")
    body.append("".join(toc))
    part_i = 0
    for it in items:
        if it["t"] == "part":
            key = f"PT{part_i}"
            body.append(f"""<section class="part"><div class="part-moon">{COVER_MOON}</div><div class="part-inner"><span class="mk">MK{key}MK</span>
  <div class="part-no">{PART_NAMES[part_i]} খণ্ড</div><h1>{html.escape(it["title"])}</h1>
  <p class="part-desc">{html.escape(it["desc"])}</p>{f'<p class="part-intro">{html.escape(it["intro"])}</p>' if it["intro"] else ""}</div></section>""")
            part_i += 1
            continue
        key = f"CH{it['num']}" if it["num"] else "UN" + hashlib.md5(it["title"].encode()).hexdigest()[:6]
        label = f'<div class="ch-label">অধ্যায় {bn(it["num"])}</div>' if it["num"] else ""
        body.append(f'<section class="chapter{' cont' if it["title"].startswith("পরিশিষ্ট") and not it["title"].startswith("পরিশিষ্ট ক") else ''}"><span class="mk">MK{key}MK</span>{label}<h1 class="ch-title">{html.escape(it["title"])}</h1>'
                    f'<div class="ch-rule"></div>{h_blocks(it["blocks"])}</section>')
    # পিছনের মলাট
    body.append(f"""<section class="backcover"><div class="bc-inner">
  <p class="bc-quote">"নিজের ভাষায় চিন্তা করা যায় সবচেয়ে গভীরভাবে। জোছনা সেই ভাষায় কম্পিউটারের সাথে কথা বলার সুযোগ দেয়।"</p>
  <p>এই বইয়ে আছে প্রোগ্রামিংয়ের একেবারে প্রথম ধাপ থেকে শুরু করে ডেটা বিশ্লেষণ, মেশিন লার্নিং, নিউরাল নেটওয়ার্ক আর চ্যাটবট পর্যন্ত — সব বাংলায়, সব উদাহরণ চালিয়ে দেখা।</p>
  <div class="bc-logo">{logo.replace('width="256" height="256"', 'width="70" height="70"')}</div>
  <p class="bc-links">{WEBSITE}<br>{EMAIL}</p></div></section>""")
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8"><title>{TITLE}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Tiro+Bangla&display=block" rel="stylesheet">
<style>{css}</style></head><body>{''.join(body)}</body></html>"""


def edge(args):
    profile = tempfile.mkdtemp(prefix="edge-book-")
    try:
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                        f"--user-data-dir={profile}", "--virtual-time-budget=20000"] + args,
                       check=True, capture_output=True, timeout=600)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def to_pdf(html_path, pdf_path):
    edge([f"--print-to-pdf={pdf_path}", "--no-pdf-header-footer", "--generate-pdf-document-outline",
          "file:///" + html_path.replace(os.sep, "/")])


def page_markers(pdf_path):
    text = subprocess.run(["pdftotext", "-enc", "UTF-8", pdf_path, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    found = {}
    for no, page in enumerate(text.split("\f"), start=1):
        for m in re.finditer(r"MK([A-Z]{2}[0-9a-f]+)MK", page):
            found.setdefault(m.group(1), no)
    return found, text.count("\f")


def svg_to_png(svg_path, png_path):
    """Word এর জন্য SVG → PNG (Edge দিয়ে ছবি তোলা)"""
    with open(svg_path, encoding="utf-8") as fh:
        svg = fh.read()
    m = re.search(r'viewBox="[\d.\s-]*?([\d.]+)\s+([\d.]+)"', svg)
    w, h = (int(float(m.group(1))), int(float(m.group(2)))) if m else (720, 440)
    wrapper = os.path.join(tempfile.gettempdir(), "josna-svg-wrap.html")
    with open(wrapper, "w", encoding="utf-8") as fh:
        fh.write('<!doctype html><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;600&display=block" rel="stylesheet">'
                 f'<style>html,body{{margin:0;background:#fff}}svg{{display:block;width:{w}px;height:{h}px}}</style>{svg}')
    edge([f"--screenshot={png_path}", f"--window-size={w},{h}", "--force-device-scale-factor=2", "--hide-scrollbars",
          "file:///" + wrapper.replace(os.sep, "/")])
    return w, h


def image_size(path):
    with open(path, "rb") as fh:
        head = fh.read(64 * 1024)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    i = 2
    while i < len(head):  # JPEG
        if head[i] != 0xFF:
            break
        marker = head[i + 1]
        length = int.from_bytes(head[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC2):
            return int.from_bytes(head[i + 7:i + 9], "big"), int.from_bytes(head[i + 5:i + 7], "big")
        i += 2 + length
    return 800, 600


def write_toc(items, pages, count):
    """ওয়েবসাইটের বই-পড়ার পাতার জন্য সূচিপত্র: out/book_toc.json"""
    toc, part_i = [], 0
    for it in items:
        if it["t"] == "part":
            toc.append({"kind": "part", "title": f"{PART_NAMES[part_i]} খণ্ড: {it['title']}", "page": pages.get(f"PT{part_i}")})
            part_i += 1
        else:
            key = f"CH{it['num']}" if it["num"] else "UN" + hashlib.md5(it["title"].encode()).hexdigest()[:6]
            toc.append({"kind": "chapter", "num": it["num"], "title": it["title"], "page": pages.get(key)})
    with open(os.path.join(HERE, "out", "book_toc.json"), "w", encoding="utf-8") as fh:
        json.dump({"title": TITLE, "author": AUTHOR, "pages": count, "toc": toc}, fh, ensure_ascii=False, indent=1)


def main():
    items = load_book()
    if "--toc" in sys.argv:  # শুধু সূচিপত্র, আগের বানানো PDF থেকে
        pages, count = page_markers(os.path.join(HERE, "out", OUT_NAME + ".pdf"))
        write_toc(items, pages, count)
        print("সূচিপত্র লেখা হলো: out/book_toc.json")
        return
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    html_path = os.path.join(HERE, "book.html")
    pdf_path = os.path.join(HERE, "out", OUT_NAME + ".pdf")
    tmp_pdf = os.path.join(HERE, "out", "_pass1.pdf")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(render_html(items))
    print("PDF: প্রথম ধাপ…")
    to_pdf(html_path, tmp_pdf)
    pages, count = page_markers(tmp_pdf)
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(render_html(items, pages))
    print("PDF: সূচিপত্রে পৃষ্ঠা নম্বর বসিয়ে দ্বিতীয় ধাপ…")
    to_pdf(html_path, pdf_path)
    os.remove(tmp_pdf)
    pages2, count2 = page_markers(pdf_path)
    if pages2 != pages:
        print("সতর্কতা: দ্বিতীয় ধাপে পৃষ্ঠা সরে গেছে", {k: (pages[k], pages2.get(k)) for k in pages if pages[k] != pages2.get(k)})
    print(f"PDF তৈরি: {pdf_path} ({bn(count2)} পৃষ্ঠা)")
    write_toc(items, pages2, count2)

    # Word এর জন্য: ছবিগুলো PNG, আর পুরো বই JSON
    for it in items:
        for b in it.get("blocks", []):
            if b["t"] == "figure":
                src = os.path.join(HERE, b["src"])
                if src.endswith(".svg"):
                    png = src[:-4] + ".png"
                    if not os.path.exists(png) or os.path.getmtime(png) < os.path.getmtime(src):
                        svg_to_png(src, png)
                    b["png"] = png
                else:
                    b["png"] = src
                b["size"] = image_size(b["png"])
    cover_png = os.path.join(HERE, "figures", "gen", "cover.png")
    os.makedirs(os.path.dirname(cover_png), exist_ok=True)
    cover_html = os.path.join(HERE, "cover_only.html")
    with open(cover_html, "w", encoding="utf-8") as fh:
        full = render_html(items, pages)
        cover = full.split('<section class="plain titlepage">')[0] + "</body></html>"
        fh.write(cover.replace("<style>", "<style>html,body{width:560px;height:794px;overflow:hidden}.cover{width:560px!important;height:794px!important}"))
    edge([f"--screenshot={cover_png}", "--window-size=560,794", "--force-device-scale-factor=3", "--hide-scrollbars",
          "file:///" + cover_html.replace(os.sep, "/")])
    os.remove(cover_html)
    data = {"title": TITLE, "subtitle": SUBTITLE, "author": AUTHOR, "email": EMAIL, "website": WEBSITE,
            "cover": cover_png, "logo": os.path.join(HERE, "figures", "logo.png"), "parts": PART_NAMES, "items": items}
    json_path = os.path.join(HERE, "book.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    docx_path = os.path.join(HERE, "out", OUT_NAME + ".docx")
    subprocess.run(["node", os.path.join(HERE, "make_docx.js"), json_path, docx_path], check=True)
    print(f"Word তৈরি: {docx_path}")


if __name__ == "__main__":
    main()
