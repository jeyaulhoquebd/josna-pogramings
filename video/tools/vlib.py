"""ভিডিও বানানোর সাধারণ অংশ: ক্লিপ সময়মতো মেলানো, কম্পোজিশন লেখা, ক্যাপশন, হাইলাইট।"""
from __future__ import annotations

import html
import json
import os
import shutil
import subprocess

VIDEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HF = os.path.join(VIDEO, "hf")
ASSETS = os.path.join(VIDEO, "assets")
CLIPS_SRC = os.path.join(ASSETS, "clips")
CLIPS_OUT = os.path.join(HF, "assets", "clips")
IMG = os.path.join(HF, "assets", "img")
FPS = 30

TIMING = json.load(open(os.path.join(VIDEO, "timing.json"), encoding="utf-8"))
RECTS = json.load(open(os.path.join(ASSETS, "rects.json"), encoding="utf-8"))
SCENES = TIMING["scenes"]
CAPS = TIMING["captions"]

# মঞ্চ: রেকর্ডিং (১৯২০x১০৮০) এখানে ছোট করে বসে, নিচে ক্যাপশনের জায়গা
STAGE = dict(x=200, y=62, w=1520, h=855)
SK = STAGE["w"] / 1920


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def bn(n) -> str:
    return str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def ffprobe_duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def fit_clip(name: str, out_name: str, target: float, mode: str = "auto", max_speed: float = 1.9,
             max_slow: float = 1.35, trim_start: float = 0.0) -> str:
    """ক্লিপকে ঠিক target সেকেন্ডের বানানো: দরকারে একটু ধীর/দ্রুত, তারপর শেষ ফ্রেম ধরে রাখা।"""
    src = os.path.join(CLIPS_SRC, name + ".mp4")
    dst = os.path.join(CLIPS_OUT, out_name + ".mp4")
    d = ffprobe_duration(src) - trim_start
    if d > target:
        factor = max(target / d, 1 / max_speed)  # দ্রুত
    elif mode == "hold":
        factor = 1.0
    else:
        factor = min(target / d, max_slow)  # একটু ধীর
    vf = f"setpts={factor:.5f}*(PTS-STARTPTS),fps={FPS},tpad=stop_mode=clone:stop_duration={target + 1:.2f},format=yuv420p"
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if trim_start:
        args += ["-ss", f"{trim_start:.3f}"]
    args += ["-i", src, "-vf", vf, "-t", f"{target:.3f}", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
             "-g", "30", dst]
    subprocess.run(args, check=True)
    return "../assets/clips/" + out_name + ".mp4"


def still_clip(png: str, out_name: str, target: float) -> str:
    dst = os.path.join(CLIPS_OUT, out_name + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-i", png, "-t", f"{target:.3f}",
                    "-vf", f"fps={FPS},scale=1920:1080,format=yuv420p", "-c:v", "libx264", "-crf", "14", dst], check=True)
    return "../assets/clips/" + out_name + ".mp4"


def copy_img(src: str, name: str | None = None) -> str:
    name = name or os.path.basename(src)
    os.makedirs(IMG, exist_ok=True)
    shutil.copy(src, os.path.join(IMG, name))
    return "../assets/img/" + name


class Scene:
    def __init__(self, sid: int, cls: str = ""):
        self.sid = sid
        sc = SCENES[sid - 1]
        self.t0 = sc["start"]
        self.dur = round(sc["end"] - sc["start"], 3)
        self.cid = f"s{sid:02d}"
        self.body: list[str] = []
        self.js: list[str] = []
        self.prejs: list[str] = []
        self.cls = cls
        self.n = 0
        self.caps = [(i, c) for i, c in enumerate(CAPS) if c["scene"] == sid - 1]

    # ক্যাপশনের সময় (দৃশ্যের শুরু থেকে)
    def cap(self, i: int) -> float:
        return round(CAPS[i]["start"] - self.t0, 3)

    def cap_end(self, i: int) -> float:
        return round(CAPS[i]["end"] - self.t0, 3)

    def uid(self, p="e") -> str:
        self.n += 1
        return f"{p}{self.n}"

    def add(self, h: str):
        self.body.append(h)

    def tl(self, js: str):
        self.js.append(js)

    def pre(self, js: str):
        """টাইমলাইন বানানোর আগে চালানো (পাতায় জিনিস বসানো)"""
        self.prejs.append(js)

    # উপস্থিত হওয়া আর চলে যাওয়া
    def show(self, sel: str, t: float, kind: str = "up", d: float = 0.55, hide: float | None = None):
        start = {"up": "{opacity:0,y:40}", "fade": "{opacity:0}", "pop": "{opacity:0,scale:0.6}", "left": "{opacity:0,x:-60}",
                 "right": "{opacity:0,x:60}", "zoom": "{opacity:0,scale:1.12}"}[kind]
        end = {"up": "{opacity:1,y:0", "fade": "{opacity:1", "pop": "{opacity:1,scale:1", "left": "{opacity:1,x:0",
               "right": "{opacity:1,x:0", "zoom": "{opacity:1,scale:1"}[kind]
        ease = "back.out(1.7)" if kind == "pop" else "power3.out"
        self.tl(f'tl.fromTo("{sel}",{start},{end},duration:{d},ease:"{ease}"}},{max(0, t):.3f});')
        if hide is not None:
            self.tl(f'tl.to("{sel}",{{opacity:0,duration:0.4,ease:"power2.in"}},{hide:.3f});')

    def video(self, src: str, start: float, dur: float, extra_cls: str = "", parent: list | None = None):
        h = f'<video class="clip vid {extra_cls}" src="{src}" data-start="{start:.3f}" data-duration="{dur:.3f}" muted playsinline></video>'
        (parent if parent is not None else self.body).append(h)

    # মঞ্চের উপর রেকর্ডিংয়ের একটা জায়গায় সোনালি হাইলাইট (রেকর্ডিংয়ের পিক্সেলে)
    def hl(self, rect, t: float, until: float, label: str = "", side: str = "below", pad: int = 8, shape: str = "box"):
        x, y, w, h = rect
        X = STAGE["x"] + x * SK - pad
        Y = STAGE["y"] + y * SK - pad
        W = w * SK + 2 * pad
        H = h * SK + 2 * pad
        hid = self.uid("hl")
        r = "50%" if shape == "circle" else "14px"
        self.add(f'<div id="{hid}" class="hl" style="left:{X:.0f}px;top:{Y:.0f}px;width:{W:.0f}px;height:{H:.0f}px;border-radius:{r}"></div>')
        self.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.25}},{{opacity:1,scale:1,duration:0.45,ease:"power3.out"}},{t:.3f});')
        self.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.35}},{until:.3f});')
        if label:
            lid = self.uid("lb")
            pos = {
                "below": f"left:{X + W / 2:.0f}px;top:{Y + H + 18:.0f}px;transform:translateX(-50%)",
                "above": f"left:{X + W / 2:.0f}px;top:{Y - 18:.0f}px;transform:translate(-50%,-100%)",
                "right": f"left:{X + W + 22:.0f}px;top:{Y + H / 2:.0f}px;transform:translateY(-50%)",
                "left": f"left:{X - 22:.0f}px;top:{Y + H / 2:.0f}px;transform:translate(-100%,-50%)",
                "inside": f"left:{X + W / 2:.0f}px;top:{Y + H / 2:.0f}px;transform:translate(-50%,-50%)",
            }[side]
            self.add(f'<div class="lbwrap" style="{pos}"><div id="{lid}" class="lb">{label}</div></div>')
            self.tl(f'tl.fromTo("#{lid}",{{opacity:0,y:12}},{{opacity:1,y:0,duration:0.4,ease:"power3.out"}},{t + 0.15:.3f});')
            self.tl(f'tl.to("#{lid}",{{opacity:0,duration:0.3}},{until:.3f});')
        return hid

    def keycap(self, keys: str, t: float, until: float, x: int = 960, y: int = 860):
        kid = self.uid("kc")
        parts = "".join(f"<kbd>{esc(k)}</kbd>" for k in keys.split("+"))
        self.add(f'<div class="kcwrap" style="left:{x}px;top:{y}px"><div id="{kid}" class="kc">{parts}</div></div>')
        self.tl(f'tl.fromTo("#{kid}",{{opacity:0,scale:0.7}},{{opacity:1,scale:1,duration:0.35,ease:"back.out(2)"}},{t:.3f});')
        self.tl(f'tl.to("#{kid}",{{opacity:0,duration:0.3}},{until:.3f});')

    def badge(self, text: str, step: str = ""):
        bid = self.uid("bd")
        s = f'<span class="bstep">{esc(step)}</span>' if step else ""
        self.add(f'<div id="{bid}" class="badge">{s}{esc(text)}</div>')
        self.show(f"#{bid}", 0.3, "left", 0.6)

    def captions(self):
        for i, c in self.caps:
            s = max(0.0, c["start"] - self.t0)
            nxt = CAPS[i + 1]["start"] - self.t0 - 0.04 if i + 1 < len(CAPS) else self.dur
            e = min(self.dur, c["end"] - self.t0 + 0.12, nxt)
            if e <= s:
                continue
            self.add(f'<div class="clip capw" data-start="{s:.3f}" data-duration="{e - s:.3f}"><div class="cap">{esc(c["text"])}</div></div>')

    def write(self, extra_head: str = ""):
        self.captions()
        body = "\n".join(self.body)
        js = "\n".join(self.js)
        doc = f"""<!doctype html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1920, height=1080">
<link rel="stylesheet" href="../assets/common.css">
<script src="../assets/gsap.min.js"></script>
{extra_head}
</head>
<body>
<div id="root" class="{self.cls}" data-composition-id="{self.cid}" data-start="0" data-duration="{self.dur:.3f}" data-width="1920" data-height="1080" data-fps="{FPS}">
<div class="bg"><div class="stars"></div><div class="glow" id="glow"></div></div>
{body}
<div class="fadeblk" id="fadein"></div>
<div class="fadeblk" id="fadeout"></div>
</div>
<script>
{chr(10).join(self.prejs)}
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
tl.fromTo("#fadein",{{opacity:1}},{{opacity:0,duration:0.45,ease:"power1.out"}},0);
tl.fromTo("#fadeout",{{opacity:0}},{{opacity:1,duration:0.35,ease:"power1.in"}},{max(0, self.dur - 0.35):.3f});
tl.fromTo("#glow",{{x:-80,y:0}},{{x:80,y:-30,duration:{self.dur:.3f},ease:"none"}},0);
{js}
window.__timelines["{self.cid}"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""
        path = os.path.join(HF, "compositions", self.cid + ".html")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(doc)
        return path
