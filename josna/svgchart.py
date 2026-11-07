"""জোছনার চার্ট ইঞ্জিন: বার, রেখা, বিন্দু, পাই আর হিস্টোগ্রাম চার্ট SVG হিসেবে আঁকে।

কোনো বাইরের লাইব্রেরি লাগে না। লেখাগুলো আঁকে ব্রাউজার বা VS Code, তাই বাংলা
যুক্তাক্ষর নিখুঁত দেখায় (matplotlib এ বাংলা ভেঙে যায়)।
এই ফাইলটি ভিতরের কাজ; ব্যবহারকারীরা ব্যবহার করবেন `আমদানি চার্ট`।
"""

from __future__ import annotations

import html
import math

from . import output, rich

FONT = "'Nirmala UI','Noto Sans Bengali','Kalpurush','SolaimanLipi',sans-serif"
PALETTE = ["#4f7cff", "#ff8a3d", "#2fbf71", "#e64980", "#8e5cf7", "#f2b705", "#17a2b8", "#7d8597",
           "#c2410c", "#0f766e"]
W, H = 720, 440


def _num(v) -> float:
    if hasattr(v, "item"):
        v = v.item()
    return float(v)


def _list(values):
    if values is None:
        return []
    if hasattr(values, "tolist"):
        return values.tolist()
    return list(values)


def fmt(v) -> str:
    """অক্ষের সংখ্যা: পূর্ণসংখ্যা হলে দশমিক ছাড়া, বাংলা আউটপুট চালু থাকলে বাংলা অঙ্কে।"""
    v = _num(v)
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e15:
        text = str(int(round(v)))
    else:
        text = f"{v:.2f}".rstrip("0").rstrip(".") if abs(v) >= 0.01 else f"{v:.3g}"
    return output.bn_text(text) if output.is_bangla() else text


def nice_ticks(lo: float, hi: float, count: int = 5):
    if hi == lo:
        hi = lo + 1 if lo == 0 else lo + abs(lo) * 0.5
        lo = lo - (hi - lo) if lo != 0 else lo
    span = hi - lo
    raw = span / max(1, count)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=10 * mag)
    start = math.floor(lo / step) * step
    ticks = []
    t = start
    while t <= hi + step * 0.5 and len(ticks) < 50:
        ticks.append(round(t, 10))
        t += step
    if ticks[-1] < hi:
        ticks.append(round(ticks[-1] + step, 10))
    return ticks


def _crowded(labels) -> bool:
    labels = [str(s) for s in labels]
    return len(labels) > 8 or max((len(s) for s in labels), default=0) * len(labels) > 70


def _t(x, y, text, size=13, anchor="middle", color="#333", weight="normal", rotate=None):
    rot = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
            f'font-weight="{weight}"{rot}>{html.escape(str(text))}</text>')


class Chart:
    """একটি চার্ট। .svg তে ছবির লেখা, .দেখাও() তে দেখানো, .সংরক্ষণ() তে ফাইলে রাখা।"""

    def __init__(self, kind, title="", x_title="", y_title="", width=W, height=H, **data):
        self.kind = kind
        self.title = str(title or "")
        self.x_title = str(x_title or "")
        self.y_title = str(y_title or "")
        self.width, self.height = int(width), int(height)
        self.data = data

    # ── সাধারণ অংশ ──
    def _frame(self, body: str) -> str:
        w, h = self.width, self.height
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
                 f'font-family="{FONT}">',
                 f'<rect width="{w}" height="{h}" fill="#ffffff" rx="10"/>']
        if self.title:
            parts.append(_t(w / 2, 32, self.title, 19, color="#1f2937", weight="bold"))
        parts.append(body)
        parts.append("</svg>")
        return "\n".join(parts)

    def _legend(self, names, x, y):
        out = []
        for i, name in enumerate(names):
            yy = y + i * 22
            out.append(f'<rect x="{x}" y="{yy - 10}" width="14" height="14" rx="3" fill="{PALETTE[i % len(PALETTE)]}"/>')
            out.append(_t(x + 20, yy + 2, name, 13, anchor="start"))
        return "".join(out)

    def _axes(self, plot, y_ticks, y_scale, x_labels=None, x_positions=None, x_ticks=None, x_scale=None):
        left, top, right, bottom = plot
        out = []
        for t in y_ticks:
            y = y_scale(t)
            out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#e5e7eb"/>')
            out.append(_t(left - 8, y + 4, fmt(t), 12, anchor="end", color="#6b7280"))
        out.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#9ca3af"/>')
        if x_labels is not None:
            crowded = _crowded(x_labels)
            for label, x in zip(x_labels, x_positions):
                if crowded:
                    out.append(_t(x, bottom + 16, label, 12, anchor="end", color="#4b5563", rotate=-35))
                else:
                    out.append(_t(x, bottom + 20, label, 13, color="#4b5563"))
        if x_ticks is not None:
            for t in x_ticks:
                x = x_scale(t)
                out.append(f'<line x1="{x:.1f}" y1="{bottom}" x2="{x:.1f}" y2="{bottom + 5}" stroke="#9ca3af"/>')
                out.append(_t(x, bottom + 20, fmt(t), 12, color="#6b7280"))
        if self.x_title:
            out.append(_t((left + right) / 2, self.height - 12, self.x_title, 14, color="#374151"))
        if self.y_title:
            out.append(_t(18, (top + bottom) / 2, self.y_title, 14, color="#374151", rotate=-90))
        return "".join(out)

    def _plot_box(self, legend: bool, labels=None):
        left = 78 if self.y_title else 62
        right = self.width - (150 if legend else 28)
        top = 58 if self.title else 28
        bottom = self.height - (62 if self.x_title else 46)
        if labels is not None and _crowded(labels):  # হেলানো লেবেলের জন্য জায়গা
            longest = max((len(str(s)) for s in labels), default=0)
            bottom -= min(70, 8 + longest * 5)
        return left, top, right, bottom

    @staticmethod
    def _series(values):
        if isinstance(values, dict):
            return {str(k): [_num(v) for v in _list(vs)] for k, vs in values.items()}
        return {"": [_num(v) for v in _list(values)]}

    # ── চার্টের ধরন ──
    def _bar(self):
        labels = [str(x) for x in _list(self.data["labels"])]
        series = self._series(self.data["values"])
        names = [n for n in series if n]
        plot = self._plot_box(bool(names), labels)
        left, top, right, bottom = plot
        all_values = [v for vs in series.values() for v in vs] or [0]
        ticks = nice_ticks(min(0, min(all_values)), max(0, max(all_values)))
        lo, hi = ticks[0], ticks[-1]
        ys = lambda v: bottom - (v - lo) / (hi - lo) * (bottom - top)  # noqa: E731
        n = max(1, len(labels))
        slot = (right - left) / n
        group = slot * 0.72
        bar_w = group / max(1, len(series))
        out = []
        xs = []
        for i, label in enumerate(labels):
            x0 = left + i * slot + (slot - group) / 2
            xs.append(left + (i + 0.5) * slot)
            for j, (name, vs) in enumerate(series.items()):
                if i >= len(vs):
                    continue
                v = vs[i]
                y, y0 = ys(v), ys(0)
                color = self.data.get("color") or PALETTE[j % len(PALETTE)] if names else (
                    self.data.get("color") or PALETTE[0])
                out.append(f'<rect x="{x0 + j * bar_w + 1:.1f}" y="{min(y, y0):.1f}" width="{max(1, bar_w - 2):.1f}" '
                           f'height="{abs(y0 - y):.1f}" rx="3" fill="{color}"><title>{html.escape(label)}: {fmt(v)}</title></rect>')
                if len(series) == 1 and n <= 14:
                    out.append(_t(x0 + bar_w / 2, min(y, y0) - 6, fmt(v), 12, color="#374151"))
        axes = self._axes(plot, ticks, ys, labels, xs)
        legend = self._legend(names, right + 22, top + 10) if names else ""
        return axes + "".join(out) + legend

    def _line(self, points_only=False):
        xs_raw = _list(self.data.get("x"))
        series = self._series(self.data["y"])
        groups = self.data.get("groups")
        if points_only and groups is not None:
            groups = [str(g) for g in _list(groups)]
            ys_all = series[""]
            series = {}
            xs_by = {}
            for x, y, g in zip(xs_raw, ys_all, groups):
                series.setdefault(g, []).append(y)
                xs_by.setdefault(g, []).append(x)
        else:
            xs_by = None
        names = [n for n in series if n]
        numeric = bool(xs_raw) and all(isinstance(x, (int, float)) or hasattr(x, "item") for x in xs_raw)
        plot = self._plot_box(bool(names), None if numeric else xs_raw)
        left, top, right, bottom = plot
        all_y = [v for vs in series.values() for v in vs] or [0]
        ticks = nice_ticks(min(all_y), max(all_y))
        lo, hi = ticks[0], ticks[-1]
        ys = lambda v: bottom - (v - lo) / (hi - lo) * (bottom - top)  # noqa: E731
        out = []
        if numeric:
            xv = [_num(x) for x in xs_raw]
            xticks = nice_ticks(min(xv), max(xv), 6)
            xl, xh = xticks[0], xticks[-1]
            xscale = lambda v: left + (v - xl) / (xh - xl) * (right - left)  # noqa: E731
            axes = self._axes(plot, ticks, ys, x_ticks=xticks, x_scale=xscale)
        else:
            count = max((len(v) for v in series.values()), default=1)
            labels = [str(x) for x in xs_raw] or [fmt(i + 1) for i in range(count)]
            step = (right - left) / max(1, len(labels))
            positions = [left + (i + 0.5) * step for i in range(len(labels))]
            xscale = lambda i: positions[int(i)] if int(i) < len(positions) else right  # noqa: E731
            xv = list(range(len(labels)))
            axes = self._axes(plot, ticks, ys, labels, positions)
        for j, (name, vs) in enumerate(series.items()):
            color = (self.data.get("color") if not names else None) or PALETTE[j % len(PALETTE)]
            px = xs_by[name] if xs_by else None
            pts = []
            for k, v in enumerate(vs):
                xval = _num(px[k]) if px else xv[k] if k < len(xv) else k
                pts.append((xscale(xval), ys(v)))
            if not points_only and len(pts) > 1:
                d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
                out.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="2.5" '
                           f'stroke-linejoin="round" stroke-linecap="round"/>')
            if points_only or len(pts) <= 40:
                r = 4.5 if points_only else 3.5
                for (x, y), v in zip(pts, vs):
                    out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" '
                               f'fill-opacity="{0.75 if points_only else 1}" stroke="#fff" stroke-width="1">'
                               f'<title>{fmt(v)}</title></circle>')
        legend = self._legend(names, right + 22, top + 10) if names else ""
        return axes + "".join(out) + legend

    def _pie(self):
        labels = [str(x) for x in _list(self.data["labels"])]
        values = [max(0.0, _num(v)) for v in _list(self.data["values"])]
        total = sum(values) or 1
        cx, cy = (self.width - 170) / 2 + 10, (self.height + (40 if self.title else 0)) / 2
        r = min(cx - 30, cy - (50 if self.title else 20), (self.height - 80) / 2)
        out, angle = [], -math.pi / 2
        for i, (label, v) in enumerate(zip(labels, values)):
            frac = v / total
            end = angle + frac * 2 * math.pi
            color = PALETTE[i % len(PALETTE)]
            if frac >= 0.9999:
                out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>')
            elif frac > 0:
                x1, y1 = cx + r * math.cos(angle), cy + r * math.sin(angle)
                x2, y2 = cx + r * math.cos(end), cy + r * math.sin(end)
                large = 1 if frac > 0.5 else 0
                out.append(f'<path d="M{cx:.1f},{cy:.1f} L{x1:.1f},{y1:.1f} A{r:.1f},{r:.1f} 0 {large} 1 {x2:.1f},{y2:.1f} Z" '
                           f'fill="{color}" stroke="#fff" stroke-width="2"><title>{html.escape(label)}: {fmt(v)}</title></path>')
            if frac >= 0.04:
                mid = (angle + end) / 2
                tx, ty = cx + r * 0.65 * math.cos(mid), cy + r * 0.65 * math.sin(mid)
                pct = fmt(round(frac * 100, 1)) + "%"
                out.append(_t(tx, ty + 5, pct, 13, color="#fff", weight="bold"))
            angle = end
        out.append(self._legend(labels, self.width - 160, cy - len(labels) * 11 + 6))
        return "".join(out)

    def _hist(self):
        values = [_num(v) for v in _list(self.data["values"])]
        bins = max(1, int(self.data.get("bins") or 10))
        lo, hi = (min(values), max(values)) if values else (0, 1)
        if hi == lo:
            hi = lo + 1
        width = (hi - lo) / bins
        counts = [0] * bins
        for v in values:
            k = min(bins - 1, int((v - lo) / width))
            counts[k] += 1
        plot = self._plot_box(False)
        left, top, right, bottom = plot
        ticks = nice_ticks(0, max(counts) if counts else 1)
        ys = lambda c: bottom - c / ticks[-1] * (bottom - top)  # noqa: E731
        xticks = nice_ticks(lo, hi, 6)
        xl, xh = min(xticks[0], lo), max(xticks[-1], hi)
        xticks = [t for t in xticks if xl <= t <= xh]
        xs = lambda v: left + (v - xl) / (xh - xl) * (right - left)  # noqa: E731
        out = []
        color = self.data.get("color") or PALETTE[0]
        for k, c in enumerate(counts):
            x0, x1 = xs(lo + k * width), xs(lo + (k + 1) * width)
            out.append(f'<rect x="{x0 + 0.5:.1f}" y="{ys(c):.1f}" width="{max(1, x1 - x0 - 1):.1f}" '
                       f'height="{bottom - ys(c):.1f}" fill="{color}"><title>{fmt(lo + k * width)}–'
                       f'{fmt(lo + (k + 1) * width)}: {fmt(c)}</title></rect>')
        return self._axes(plot, ticks, ys, x_ticks=xticks, x_scale=xs) + "".join(out)

    # ── বাইরের ব্যবহার ──
    @property
    def svg(self) -> str:
        body = {"bar": self._bar, "line": self._line, "scatter": lambda: self._line(points_only=True),
                "pie": self._pie, "hist": self._hist}[self.kind]()
        return self._frame(body)

    def _repr_svg_(self):
        return self.svg

    def show(self):
        return rich.show_svg(self.svg, self.title)

    def save(self, path: str) -> str:
        text = self.svg
        if str(path).lower().endswith((".html", ".htm")):
            text = rich.page_html(text, self.title)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def __repr__(self):
        return f"<চার্ট: {self.title or self.kind}>"
