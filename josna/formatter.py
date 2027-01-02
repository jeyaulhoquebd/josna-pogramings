"""জোছনা কোড সুন্দর করে সাজানো (`josna fmt`)।

যা করে:
* ইন্ডেন্ট সবসময় ৪টি স্পেস (ট্যাব বা ২ স্পেস থাকলেও)
* লাইনের শেষের অদরকারি ফাঁকা জায়গা মোছা, ফাইলের শেষে ঠিক একটি নতুন লাইন
* কমার পরে একটি স্পেস: f(ক,খ) → f(ক, খ)
* তুলনা আর মান-রাখার চিহ্নের দুই পাশে স্পেস: ক=১ → ক = ১,  ক==খ → ক == খ
  (তবে কাজের ভিতরের নামযুক্ত মান f(sep="") এর = এর পাশে স্পেস থাকে না)
* পরপর অনেক ফাঁকা লাইন হলে কমিয়ে আনা; প্রধান কাজ/শ্রেণীর আগে দুটি ফাঁকা লাইন

যা কখনও বদলায় না: লেখা (string), মন্তব্য, কোডের অর্থ।
নিরাপত্তা: সাজানোর পরে কোডের অর্থ একই আছে কিনা মিলিয়ে দেখা হয়; না মিললে আগের মতোই রাখা হয়।
"""

from __future__ import annotations

import ast
import io
import re
import tokenize

from .translator import translate

# তিন অক্ষরেরগুলো আগে মেলানো হয়: নইলে `ক <<= ২` এর ভিতরের `<=` ধরা পড়ে `ক < <= ২` হয়ে যেত
_TWO_SIDED = ("==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "->", ":=",
              "<<=", ">>=", "&=", "|=", "^=", "@=")
_BLOCK_START = re.compile(r"^(?:@|(?:অসমলয়\s+)?(?:কাজ|ফাংশন|শ্রেণী|শ্রেণি|def|class|async\s+def)\b)")


def _logical_lines(python: str):
    """প্রতিটি লাইনের ইন্ডেন্ট-স্তর, আর কোন লাইনগুলো লম্বা লেখার (string) ভিতরে।"""
    levels = {}
    inside_string = set()
    continuation = set()
    level = 0
    starts = set()
    toks = list(tokenize.generate_tokens(io.StringIO(python).readline))
    expect_start = True
    for tok in toks:
        if tok.type == tokenize.INDENT:
            level += 1
        elif tok.type == tokenize.DEDENT:
            level -= 1
        elif tok.type in (tokenize.NEWLINE,):
            expect_start = True
        elif tok.type in (tokenize.NL, tokenize.COMMENT, tokenize.ENCODING, tokenize.ENDMARKER):
            if tok.type == tokenize.COMMENT and expect_start and tok.start[0] not in levels:
                levels[tok.start[0]] = None  # শুধু মন্তব্যের লাইন: আশেপাশের স্তরে বসবে
        else:
            if expect_start:
                levels[tok.start[0]] = level
                starts.add(tok.start[0])
                expect_start = False
            if tok.start[0] != tok.end[0]:
                for row in range(tok.start[0] + 1, tok.end[0] + 1):
                    inside_string.add(row)
            for row in range(tok.start[0], tok.end[0] + 1):
                if row not in starts:
                    continuation.add(row)
    # বন্ধনীর ভিতরের শুধু-মন্তব্য লাইনও আগের বাক্যেরই অংশ
    depth, first = 0, 0
    for tok in toks:
        if tok.type == tokenize.OP and tok.string in "([{":
            depth += 1
            if depth == 1:
                first = tok.start[0]
        elif tok.type == tokenize.OP and tok.string in ")]}":
            depth -= 1
        elif tok.type == tokenize.COMMENT and depth > 0 and tok.start[0] != first and tok.start[0] not in starts:
            continuation.add(tok.start[0])
            levels.pop(tok.start[0], None)
    return levels, inside_string, continuation - inside_string


class _Text(str):
    """লম্বা লেখার (string) ভিতরের লাইন — সাজানোর নিয়ম এতে খাটে না।"""


def _blank(line) -> bool:
    return line == "" and not isinstance(line, _Text)


def _space_code(segment: str, depth: int):
    """একটি কোড-অংশে (লেখা/মন্তব্য বাদে) স্পেস ঠিক করা। ফেরত: (নতুন অংশ, নতুন গভীরতা)।"""
    out = []
    i, n = 0, len(segment)
    while i < n:
        c = segment[i]
        two = segment[i:i + 3] if segment[i:i + 3] in _TWO_SIDED else segment[i:i + 2]
        if two in _TWO_SIDED:
            while out and out[-1] == " ":
                out.pop()
            out.append(" " + two + " ")
            i += len(two)
            while i < n and segment[i] == " ":
                i += 1
            continue
        if c == ":" and depth == 0:
            while out and out[-1] == " ":
                out.pop()  # "যদি ক :" → "যদি ক:"
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth = max(0, depth - 1)
        if c == ",":
            while out and out[-1] == " ":
                out.pop()
            out.append(",")
            i += 1
            if i < n and segment[i] not in " )]}\n":
                out.append(" ")
            continue
        if c == "=" and depth == 0 and (i == 0 or segment[i - 1] not in "=!<>+-*/%&|^:~@") \
                and (i + 1 >= n or segment[i + 1] != "="):
            while out and out[-1] == " ":
                out.pop()
            out.append(" = ")
            i += 1
            while i < n and segment[i] == " ":
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out), depth


def _format_line_spacing(line: str, depth: int):
    """লেখা আর মন্তব্য বাদ দিয়ে লাইনের কোড-অংশে স্পেস ঠিক করা।"""
    pieces = []
    code_start = 0
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == "#":
            raw = line[code_start:i]
            seg, depth = _space_code(raw, depth)
            gap = len(raw) - len(raw.rstrip(" "))
            pieces.append(seg.rstrip())
            if "".join(pieces).strip():
                # লাইনের শেষের মন্তব্যের আগে অন্তত দুটি স্পেস (সাজিয়ে রাখা মন্তব্য অক্ষত)
                pieces.append(" " * max(2, gap))
            pieces.append(line[i:])
            return "".join(pieces), depth
        if c in "'\"":
            # উপসর্গসহ লেখা (f"", r'') পুরোটা অক্ষত রাখো
            j = i
            while j > code_start and line[j - 1].isalpha() and line[j - 1].lower() in "rbfu":
                j -= 1
            seg, depth = _space_code(line[code_start:j], depth)
            pieces.append(seg)
            quote = c * 3 if line.startswith(c * 3, i) else c
            k = i + len(quote)
            while k < n and not line.startswith(quote, k):
                k += 2 if line[k] == "\\" else 1
            k = min(n, k + len(quote))
            pieces.append(line[j:k])
            i = code_start = k
            continue
        i += 1
    seg, depth = _space_code(line[code_start:], depth)
    pieces.append(seg)
    return "".join(pieces), depth


def format_source(source: str) -> str:
    """জোছনা কোড সাজিয়ে ফেরত দেয়। ভুল থাকলে (পার্স না হলে) যেমন আছে তেমন ফেরত দেয়।"""
    return format_checked(source)[0]


def format_checked(source: str):
    """(সাজানো কোড, সত্যিই সাজানো গেছে কিনা)। না গেলে কোড যেমন ছিল তেমন।"""
    if source.startswith("﻿"):
        source = source[1:]
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    from .typing_fix import normalize
    source, _ = normalize(source)  # josna fmt বাঁকা উদ্ধৃতিচিহ্ন, বিসর্গ-কোলন ইত্যাদি স্থায়ীভাবে ঠিক করে
    python = translate(source)
    try:
        original_ast = ast.dump(ast.parse(python))
        levels, inside_string, continuation = _logical_lines(python)
    except (SyntaxError, tokenize.TokenError, IndentationError):
        return source, False

    lines = source.split("\n")
    out = []
    text_rows = set()  # out এর কোন লাইনগুলো লম্বা লেখার ভিতরে: ওগুলোর ফাঁকা লাইন বা শুরুর অক্ষর কোড নয়
    depth = 0
    shift = 0
    for row, line in enumerate(lines, start=1):
        if row in inside_string:
            text_rows.add(len(out))
            out.append(line)
            continue
        stripped = line.strip()
        if not stripped:
            out.append("")
            continue
        expanded = line.expandtabs(4)
        old_indent = len(expanded) - len(expanded.lstrip())
        if row in continuation:
            new_indent = max(0, old_indent + shift)
        else:
            level = levels.get(row)
            if level is None:
                # শুধু মন্তব্যের লাইন: পরের কোড-লাইনের স্তরে বসে (যার কথা মন্তব্যটি বলছে)
                level = next((levels[r] for r in range(row + 1, len(lines) + 1)
                              if levels.get(r) is not None), 0)
            new_indent = level * 4
            shift = new_indent - old_indent
        body, depth = _format_line_spacing(stripped.rstrip(), depth if row in continuation else 0)
        # এই লাইনে শুরু হওয়া লেখা পরের লাইনেও চললে শেষের ফাঁকা অংশটুকু লেখারই
        tail = line[len(line.rstrip()):] if row + 1 in inside_string else ""
        out.append(" " * new_indent + body.rstrip() + tail)

    # ফাঁকা লাইন: সর্বোচ্চ দুটি; প্রধান কাজ/শ্রেণীর আগে ঠিক দুটি, ভিতরে সর্বোচ্চ একটি
    result = []  # লেখার ভিতরের লাইন _Text হিসেবে, যাতে "" এর সাথে না মেলে
    for idx, line in enumerate(out):
        if idx in text_rows:
            result.append(_Text(line))
            continue
        if not line and len(result) >= 2 and _blank(result[-1]) and _blank(result[-2]):
            continue
        result.append(line)
    final = []
    in_block = False  # এইমাত্র একটি প্রধান কাজ/শ্রেণী শেষ হলো কিনা
    for idx, line in enumerate(result):
        if isinstance(line, _Text):
            final.append(line)
            continue
        top_level = bool(line) and not line[0].isspace()
        top_level_block = top_level and _BLOCK_START.match(line)
        if top_level and not top_level_block and in_block and not line.startswith(("#", ")", "]", "}")):
            while final and _blank(final[-1]):
                final.pop()
            final.extend(["", ""])
        if top_level:
            in_block = bool(top_level_block)
        if top_level_block and final:
            prev_code = next((l for l in reversed(final) if l.strip()), "")
            if not prev_code.startswith("@") and not prev_code.lstrip().startswith("#"):
                while final and _blank(final[-1]):
                    final.pop()
                if final:
                    final.extend(["", ""])
        elif line and line[0].isspace() and final and _blank(final[-1]) and len(final) >= 2 and _blank(final[-2]):
            final.pop()  # ব্লকের ভিতরে পরপর দুটি ফাঁকা লাইন নয়
        final.append(line)
    while final and _blank(final[-1]):
        final.pop()
    formatted = "\n".join(final) + "\n"

    from .transform import wants_strict
    try:
        same = ast.dump(ast.parse(translate(formatted))) == original_ast and wants_strict(formatted) == wants_strict(source)
    except SyntaxError:
        same = False
    return (formatted, True) if same else (source, False)
