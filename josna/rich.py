"""সমৃদ্ধ আউটপুট: টেবিল আর চার্ট সুন্দর করে দেখানো।

কোথায় চলছে তা বুঝে দেখানো হয়:
* VS Code এর "জোছনা আউটপুট" প্যানেল (JOSNA_PANEL=1): একটি বিশেষ চিহ্নসহ
  JSON পাঠানো হয়, প্যানেল সেটাকে আসল টেবিল বা ছবি হিসেবে আঁকে
* Jupyter নোটবুক: নোটবুকের নিজস্ব ছবি/HTML দেখানো
* সাধারণ টার্মিনাল: টেবিল লেখা হিসেবে; চার্ট .html ফাইলে রেখে ব্রাউজারে খোলা
"""

from __future__ import annotations

import html
import json
import os
import sys
import tempfile

START = "\x1eJOSNA:"   # প্যানেলের জন্য চিহ্ন (record separator)
END = "\x1f"


def in_panel() -> bool:
    return os.environ.get("JOSNA_PANEL") == "1"


def in_notebook() -> bool:
    if "IPython" not in sys.modules:
        return False
    try:
        from IPython import get_ipython
        shell = get_ipython()
    except Exception:  # noqa: BLE001
        return False
    return shell is not None and type(shell).__name__ == "ZMQInteractiveShell"


def emit(kind: str, **payload) -> None:
    """প্যানেলে একটি সমৃদ্ধ জিনিস পাঠাও।"""
    payload["kind"] = kind
    sys.stdout.write(START + json.dumps(payload, ensure_ascii=False) + END + "\n")
    sys.stdout.flush()


def table_html(columns, rows, title: str = "") -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>" for row in rows
    )
    cap = f"<caption>{html.escape(title)}</caption>" if title else ""
    return f'<table class="josna-table">{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def show_table(columns, rows, title: str = "", text: str = "") -> bool:
    """টেবিল দেখাও। প্যানেল বা নোটবুকে দেখানো গেলে সত্য।"""
    columns = [str(c) for c in columns]
    rows = [[str(v) for v in row] for row in rows]
    if in_panel():
        emit("table", columns=columns, rows=rows, title=title)
        return True
    if in_notebook():
        from IPython.display import HTML, display
        display(HTML(table_html(columns, rows, title)))
        return True
    return False


def page_html(svg: str, title: str) -> str:
    return (
        "<!doctype html><html lang='bn'><head><meta charset='utf-8'>"
        f"<title>{html.escape(title or 'জোছনা চার্ট')}</title>"
        "<style>body{margin:0;display:flex;justify-content:center;align-items:center;"
        "min-height:100vh;background:#f6f7fb;font-family:'Nirmala UI','Noto Sans Bengali',sans-serif}"
        "svg{max-width:96vw;height:auto;background:#fff;border-radius:12px;"
        "box-shadow:0 2px 12px rgba(0,0,0,.08)}</style></head><body>"
        f"{svg}</body></html>"
    )


_chart_dir = None


def _chart_folder() -> str:
    """চার্টের ফাইল রাখার ফোল্ডার: প্রতি প্রোগ্রামে একটাই, শুধু নিজের পড়া-লেখার (mkdtemp → 0700)।

    সবার জানা নামের ফোল্ডার (/tmp/josna-charts) হলে অন্য ব্যবহারকারী সেটা আগে বানিয়ে রেখে
    ব্রাউজারে খোলার আগেই ফাইল বদলে দিতে পারত।
    """
    global _chart_dir
    if _chart_dir is None or not os.path.isdir(_chart_dir):
        _chart_dir = tempfile.mkdtemp(prefix="josna-charts-")
    return _chart_dir


def show_svg(svg: str, title: str = "") -> str:
    """ছবি (SVG) দেখাও। ফেরত দেয় কোথায় দেখানো হলো: "panel", "notebook" বা ফাইলের পথ।"""
    if in_panel():
        emit("svg", svg=svg, title=title)
        return "panel"
    if in_notebook():
        from IPython.display import SVG, display
        display(SVG(svg))
        return "notebook"
    fd, path = tempfile.mkstemp(suffix=".html", prefix="chart-", dir=_chart_folder())
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(page_html(svg, title))
    if not os.environ.get("JOSNA_NO_BROWSER"):
        import webbrowser
        webbrowser.open("file://" + path.replace(os.sep, "/"))
    print(f"চার্ট খোলা হয়েছে: {path}")
    return path
