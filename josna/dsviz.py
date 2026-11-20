"""ডেটা স্ট্রাকচার আঁকা: ট্রি আর গ্রাফের ছবি (SVG) আর টার্মিনালের জন্য লেখায় আঁকা গাছ।

জোছনার `ডেটাকাঠামো` লাইব্রেরি এগুলো ব্যবহার করে (.আঁকো() আর .দেখাও())।
ছবি দেখায় জোছনা এডিটর / VS Code প্যানেলে, নোটবুকে, নাহলে ব্রাউজারে (josna.rich)।
"""

from __future__ import annotations

import html
import math

from . import output, rich

FONT = "'Nirmala UI','Noto Sans Bengali','Hind Siliguri',sans-serif"
NODE = "#3b6fd8"
NODE_HI = "#e0a21b"
INK = "#1f2430"


def _label(v) -> str:
    return html.escape(output.format_value(v))


def ascii_tree(root, children, label) -> str:
    """├── └── দিয়ে লেখায় আঁকা গাছ।"""
    if root is None:
        return "(খালি)"
    lines = [output.format_value(label(root))]

    def walk(node, prefix):
        kids = [c for c in children(node)]
        for i, (tag, kid) in enumerate(kids):
            last = i == len(kids) - 1
            head = f"{tag}: " if tag else ""
            if kid is None:
                lines.append(f"{prefix}{'└── ' if last else '├── '}{head}·")
                continue
            lines.append(f"{prefix}{'└── ' if last else '├── '}{head}{output.format_value(label(kid))}")
            walk(kid, prefix + ("    " if last else "│   "))

    walk(root, "")
    return "\n".join(lines)


def tree_svg(root, children, label, title: str = "", highlight=()) -> str:
    """গাছের ছবি। children(নোড) → [(ট্যাগ, শিশু বা None), ...]।"""
    if root is None:
        return _frame(200, 80, '<text x="100" y="45" text-anchor="middle">(খালি)</text>', title)
    pos, edges = {}, []
    counter = [0]
    depth_max = [0]

    def place(node, depth):
        depth_max[0] = max(depth_max[0], depth)
        kids = list(children(node))
        if len(kids) == 2:
            # বাইনারি ট্রি: ক্রমে (in-order) সাজানো — বাম শিশু বাঁয়ে, ডান শিশু ডানে
            left, right = kids[0][1], kids[1][1]
            if left is not None:
                place(left, depth + 1)
                edges.append((node, left))
            x = counter[0]
            counter[0] += 1
            if right is not None:
                place(right, depth + 1)
                edges.append((node, right))
        else:
            real = [k for _, k in kids if k is not None]
            if not real:
                x = counter[0]
                counter[0] += 1
            else:
                for k in real:
                    place(k, depth + 1)
                    edges.append((node, k))
                x = (pos[id(real[0])][0] + pos[id(real[-1])][0]) / 2
        pos[id(node)] = (x, depth, node)

    place(root, 0)
    gap, level, r = 64, 72, 20
    width = max(160, int((counter[0] + 1) * gap))
    height = (depth_max[0] + 1) * level + 40 + (30 if title else 0)
    top = 40 + (30 if title else 0)
    xy = {k: (30 + x * gap, top + d * level) for k, (x, d, _) in pos.items()}
    parts = []
    for a, b in edges:
        (x1, y1), (x2, y2) = xy[id(a)], xy[id(b)]
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#8a94a6" stroke-width="2"/>')
    hi = set(highlight)
    for k, (x, d, node) in pos.items():
        cx, cy = xy[k]
        text = _label(label(node))
        w = max(r * 2, 12 + 9 * len(text))
        fill = NODE_HI if label(node) in hi else NODE
        parts.append(f'<rect x="{cx - w / 2:.1f}" y="{cy - r:.1f}" width="{w:.1f}" height="{2 * r}" rx="{r}" fill="{fill}"/>'
                     f'<text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" fill="#fff" font-size="15">{text}</text>')
    return _frame(width + 20, height, "".join(parts), title)


def graph_svg(nodes, edges, directed=False, title: str = "", highlight=()) -> str:
    """গ্রাফের ছবি: শীর্ষগুলো বৃত্তে সাজানো। edges → [(ক, খ, ওজন বা None)]।"""
    nodes = list(nodes)
    n = max(1, len(nodes))
    size = max(260, min(720, 90 * n))
    cx = cy = size / 2
    rad = size / 2 - 50
    top = 30 if title else 0
    xy = {}
    for i, v in enumerate(nodes):
        a = -math.pi / 2 + 2 * math.pi * i / n
        xy[v] = (cx + rad * math.cos(a), top + cy + rad * math.sin(a))
    hi = set(highlight)
    path_edges = set(zip(highlight, list(highlight)[1:])) if highlight else set()
    parts = ['<defs><marker id="তীর" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" markerHeight="7" '
             'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#8a94a6"/></marker></defs>']
    r = 20
    for a, b, w in edges:
        (x1, y1), (x2, y2) = xy[a], xy[b]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1
        sx, sy = x1 + dx / dist * r, y1 + dy / dist * r
        ex, ey = x2 - dx / dist * (r + 2), y2 - dy / dist * (r + 2)
        on_path = (a, b) in path_edges or (not directed and (b, a) in path_edges)
        color = NODE_HI if on_path else "#8a94a6"
        marker = ' marker-end="url(#তীর)"' if directed else ""
        parts.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{color}" '
                     f'stroke-width="{4 if on_path else 2}"{marker}/>')
        if w is not None:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            parts.append(f'<rect x="{mx - 14:.1f}" y="{my - 11:.1f}" width="28" height="20" rx="5" fill="#fff" stroke="#c9d0dc"/>'
                         f'<text x="{mx:.1f}" y="{my + 4:.1f}" text-anchor="middle" font-size="12" fill="{INK}">{_label(w)}</text>')
    for v in nodes:
        x, y = xy[v]
        fill = NODE_HI if v in hi else NODE
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"/>'
                     f'<text x="{x:.1f}" y="{y + 5:.1f}" text-anchor="middle" fill="#fff" font-size="14">{_label(v)}</text>')
    return _frame(size, size + top, "".join(parts), title)


def _frame(w, h, body, title) -> str:
    head = (f'<text x="{w / 2:.1f}" y="24" text-anchor="middle" font-size="17" font-weight="600" fill="{INK}">'
            f'{html.escape(title)}</text>') if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}" '
            f'font-family="{FONT}"><rect width="100%" height="100%" fill="#ffffff"/>{head}{body}</svg>')


def show(svg: str, title: str = ""):
    return rich.show_svg(svg, title)
