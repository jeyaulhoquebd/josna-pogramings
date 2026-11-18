"""১১টি দৃশ্যের HyperFrames কম্পোজিশন লেখা (video/hf/compositions/sNN.html)।
প্রতিটি অ্যানিমেশন ভয়েসের নির্দিষ্ট বাক্যের (timing.json এর ক্যাপশন) সাথে বাঁধা।

চালান:  python tools/build_scenes.py [দৃশ্যের নম্বর...]
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import (ASSETS, CLIPS_SRC, HF, RECTS, SK, STAGE, Scene, bn, copy_img, esc, ffprobe_duration,  # noqa: E402
                  fit_clip, still_clip)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDE = RECTS["ide"]
LOGO = open(os.path.join(ROOT, "docs", "logo.svg"), encoding="utf-8").read().split("?>")[-1]
MOON = """<svg viewBox="0 0 200 200" width="100%" height="100%"><defs>
<radialGradient id="mg" cx="100" cy="100" r="100" gradientUnits="userSpaceOnUse"><stop offset=".45" stop-color="#ffd978" stop-opacity=".30"/><stop offset="1" stop-color="#ffd978" stop-opacity="0"/></radialGradient>
<linearGradient id="mm" x1="0" y1="0" x2="1" y2="1"><stop offset=".1" stop-color="#fff0b8"/><stop offset=".55" stop-color="#ffd978"/><stop offset="1" stop-color="#e9a92c"/></linearGradient>
<mask id="mc"><rect width="200" height="200" fill="#fff"/><circle cx="126" cy="78" r="56" fill="#000"/></mask></defs>
<circle cx="100" cy="100" r="100" fill="url(#mg)"/><circle cx="100" cy="100" r="62" fill="url(#mm)" mask="url(#mc)"/></svg>"""
CURSOR_SVG = '<svg viewBox="0 0 24 24" width="44" height="44"><path d="M4 2.5 L4 19.5 L8.6 15.2 L11.6 21.6 L14.4 20.3 L11.4 14 L17.6 14 Z" fill="#fff" stroke="#111" stroke-width="1.3" stroke-linejoin="round"/></svg>'


def img(name):
    return copy_img(os.path.join(ASSETS, name))


def stage_rect(r):
    """রেকর্ডিংয়ের পিক্সেল → ১৯২০x১০৮০ ভিডিওর পিক্সেল (মঞ্চের ভিতরে)"""
    x, y, w, h = r
    return STAGE["x"] + x * SK, STAGE["y"] + y * SK, w * SK, h * SK


def cursor(sc, moves, start_xy=(1500, 700), hide_at=None):
    """moves: [(সময়, x, y, ক্লিক?)] — ১৯২০x১০৮০ এর পিক্সেলে, কার্সরের ডগার জায়গা"""
    cid = sc.uid("cur")
    rid = sc.uid("rp")
    sc.add(f'<div id="{cid}" class="cursor o0">{CURSOR_SVG}</div><div id="{rid}" class="ripple"></div>')
    x0, y0 = start_xy
    first = moves[0][0]
    sc.tl(f'tl.set("#{cid}",{{x:{x0 - 6},y:{y0 - 4}}},0);')
    sc.tl(f'tl.to("#{cid}",{{opacity:1,duration:0.3}},{max(0, first - 1.0):.3f});')
    prev_t = max(0, first - 0.9)
    for t, x, y, clk in moves:
        dur = max(0.45, min(1.1, t - prev_t))
        sc.tl(f'tl.to("#{cid}",{{x:{x - 6:.0f},y:{y - 4:.0f},duration:{dur:.2f},ease:"power2.inOut"}},{t - dur:.3f});')
        if clk:
            n = 2 if clk == 2 else 1
            for k in range(n):
                tt = t + 0.05 + k * 0.22
                sc.tl(f'tl.set("#{rid}",{{x:{x:.0f},y:{y:.0f}}},{tt:.3f});')
                sc.tl(f'tl.fromTo("#{rid}",{{opacity:1,scale:0.3}},{{opacity:0,scale:1.4,duration:0.45,ease:"power2.out"}},{tt:.3f});')
                sc.tl(f'tl.fromTo("#{cid}",{{scale:1}},{{scale:0.85,duration:0.08,yoyo:true,repeat:1}},{tt:.3f});')
        prev_t = t
    if hide_at is not None:
        sc.tl(f'tl.to("#{cid}",{{opacity:0,duration:0.3}},{hide_at:.3f});')
    return cid


def graphemes(s):
    out = []
    for ch in s:
        if out and (0x0981 <= ord(ch) <= 0x0983 or 0x09BC <= ord(ch) <= 0x09D7 or ch in "‌‍" or (out[-1].endswith("্"))):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def type_in(sc, container_html_id, text, t, cps=10.0):
    """container এ লেখাটা টাইপ হয়: প্রতিটি অংশ আলাদা span, সময়মতো দেখা যায়।"""
    parts = graphemes(text)
    spans = []
    for k, g in enumerate(parts):
        sid = f"{container_html_id}_{k}"
        spans.append(f'<span id="{sid}" class="o0">{esc(g)}</span>')
        sc.tl(f'tl.set("#{sid}",{{opacity:1}},{t + k / cps:.3f});')
    return "".join(spans), t + len(parts) / cps


# ───────────────────────── দৃশ্য ১: শুরু ─────────────────────────
def s01():
    sc = Scene(1)
    sc.add(f'<div id="moon" class="abs" style="left:1210px;top:120px;width:520px;height:520px">{MOON}</div>')
    sc.add('<div id="t1" class="abs title o0" style="left:200px;top:300px;font-size:190px;line-height:1.1;color:#fff">জোছনা</div>')
    sc.add('<div id="t2" class="abs o0" style="left:210px;top:530px;font-size:50px;color:var(--gold2);font-weight:600">বাংলায় প্রোগ্রামিং — ইনস্টল থেকে প্রথম কোড</div>')
    sc.tl('tl.fromTo("#moon",{opacity:0,scale:0.6,rotation:-20},{opacity:1,scale:1,rotation:0,duration:2.2,ease:"power3.out"},0.2);')
    sc.show("#t1", 0.6, "up", 0.9)
    sc.show("#t2", 1.4, "up", 0.8)
    # "যদি", "নাহলে", "দেখাও"
    words = [("যদি", 300), ("নাহলে", 640), ("দেখাও", 1030)]
    base = sc.cap(2)
    for k, (w, x) in enumerate(words):
        wid = sc.uid("kw")
        sc.add(f'<div id="{wid}" class="abs card code o0" style="left:{x}px;top:690px;padding:18px 38px;font-size:64px;color:var(--gold2);border-color:rgba(242,193,78,.4)">{w}</div>')
        sc.show(f"#{wid}", base + 0.15 + k * 0.85, "pop", 0.5, hide=sc.cap(3) + 0.1)
    # সূচি: কী কী দেখব
    sc.tl(f'tl.to("#t1",{{scale:0.55,x:-250,y:-230,duration:0.9,ease:"power3.inOut"}},{sc.cap(3) + 0.2:.3f});')
    sc.tl(f'tl.to("#t2",{{opacity:0,duration:0.4}},{sc.cap(3) + 0.2:.3f});')
    sc.tl(f'tl.to("#moon",{{scale:0.55,x:250,y:-120,duration:0.9,ease:"power3.inOut"}},{sc.cap(3) + 0.2:.3f});')
    items = [(4, "⬇", "ইনস্টল করা"), (5, "▶", "জোছনা এডিটরে প্রথম কোড"), (6, "⌨", "ভিজ্যুয়াল স্টুডিও কোডে জোছনা"), (7, "📖", "বই পড়ে পড়ে শেখা")]
    for k, (ci, ic, txt) in enumerate(items):
        iid = sc.uid("ag")
        sc.add(f'<div id="{iid}" class="abs card o0" style="left:300px;top:{330 + k * 140}px;width:1100px;height:112px;display:flex;align-items:center;gap:30px;padding:0 36px">'
               f'<span style="width:68px;height:68px;border-radius:50%;background:var(--gold);color:#1a1405;display:grid;place-items:center;font-size:34px;font-weight:700">{bn(k + 1)}</span>'
               f'<span style="font-size:50px;font-weight:600">{txt}</span></div>')
        sc.show(f"#{iid}", sc.cap(ci), "left", 0.6)
    sc.add('<div id="go" class="abs o0" style="left:300px;top:900px;font-size:44px;color:var(--gold2);font-weight:700">একদম শুরু থেকে, ধাপে ধাপে →</div>')
    sc.show("#go", sc.cap(8), "up", 0.5)
    return sc.write()


# ───────────────────────── দৃশ্য ২: জোছনা কী ─────────────────────────
def s02():
    sc = Scene(2)
    sc.badge("জোছনা কী?", "পরিচয়")
    sc.add('<div id="h" class="abs title o0" style="left:200px;top:110px;font-size:72px">বাংলায় লিখুন, পাইথনে চলে</div>')
    sc.show("#h", sc.cap(10), "up")
    jn = ('<div style="font-size:24px;color:var(--muted);margin-bottom:14px">জোছনা</div>'
          '<div class="code" style="font-size:40px;line-height:1.7"><span class="k">যদি</span> <span class="v">নম্বর</span> &gt; <span class="n">৫০</span>:<br>'
          '&nbsp;&nbsp;&nbsp;&nbsp;<span class="b">দেখাও</span>(<span class="s">"পাস"</span>)<br><span class="k">নাহলে</span>:<br>'
          '&nbsp;&nbsp;&nbsp;&nbsp;<span class="b">দেখাও</span>(<span class="s">"আবার চেষ্টা"</span>)</div>')
    py = ('<div style="font-size:24px;color:var(--muted);margin-bottom:14px">পাইথন</div>'
          '<div class="code" style="font-size:40px;line-height:1.7"><span class="pk">if</span> <span class="v">নম্বর</span> &gt; <span class="n">50</span>:<br>'
          '&nbsp;&nbsp;&nbsp;&nbsp;<span class="f">print</span>(<span class="s">"পাস"</span>)<br><span class="pk">else</span>:<br>'
          '&nbsp;&nbsp;&nbsp;&nbsp;<span class="f">print</span>(<span class="s">"আবার চেষ্টা"</span>)</div>')
    sc.add(f'<div id="cj" class="abs card o0" style="left:200px;top:250px;width:660px;height:360px;padding:34px 40px;background:#1e1e1e">{jn}</div>')
    sc.add('<div id="ar" class="abs o0" style="left:900px;top:380px;font-size:90px;color:var(--gold)">➜</div>')
    sc.add(f'<div id="cp" class="abs card o0" style="left:1060px;top:250px;width:660px;height:360px;padding:34px 40px;background:#1e1e1e">{py}</div>')
    sc.show("#cj", sc.cap(11), "left")
    sc.show("#ar", sc.cap(11) + 1.6, "pop")
    sc.show("#cp", sc.cap(11) + 2.2, "right")
    sc.add('<div id="pyw" class="abs o0" style="left:1060px;top:640px;width:660px;font-size:34px;line-height:1.5;color:var(--muted)">পৃথিবীর সবচেয়ে জনপ্রিয় ভাষাগুলোর একটি — এআই এর বেশিরভাগ কাজ পাইথনেই</div>')
    sc.show("#pyw", sc.cap(12), "up")
    chips = ["কৃত্রিম বুদ্ধিমত্তা", "ডেটা বিজ্ঞান", "মেশিন লার্নিং", "চ্যাটবট"]
    chip_ids = []
    for k, c in enumerate(chips):
        cid = sc.uid("ch")
        chip_ids.append("#" + cid)
        sc.add(f'<div id="{cid}" class="abs o0" style="left:{200 + k * 300}px;top:760px;padding:10px 24px;border-radius:999px;background:rgba(76,141,255,.18);border:1px solid rgba(76,141,255,.5);font-size:30px;font-weight:600">{c}</div>')
        sc.show(f"#{cid}", sc.cap(13) + k * 0.3, "pop", 0.45)
    sc.add('<div id="door" class="abs o0" style="left:200px;top:850px;font-size:44px;font-weight:700;color:var(--gold2)">জোছনা শিখলে খুলে যায় পাইথনের পুরো জগৎ ✨</div>')
    sc.show("#door", sc.cap(14), "up")
    # সব আগের জিনিস সরিয়ে বৈশিষ্ট্যের কার্ড
    t_out = sc.cap(16) - 0.4
    for sel in ["#h", "#cj", "#ar", "#cp", "#pyw", "#door"] + chip_ids:
        sc.tl(f'tl.to("{sel}",{{opacity:0,y:-30,duration:0.4}},{t_out:.3f});')
    feats = [
        (16, "১২৩", "বাংলা অঙ্কে সংখ্যা", "<span class='code' style='font-size:34px'>দেখাও(১০ + ২০) → ৩০</span>"),
        (17, "!", "বাংলায় ভুলের বার্তা", "<span style='font-size:28px;color:#ff9b9b'>'নমা' নামে কিছু নেই — আপনি কি 'নাম' লিখতে চেয়েছেন?</span>"),
        (18, "১৫", "১৫টি বাংলা পাঠ", "<span style='font-size:28px;color:var(--muted)'>প্রথম প্রোগ্রাম থেকে চ্যাটবট</span>"),
        (18, "📖", "একটি সম্পূর্ণ বই", "<span style='font-size:28px;color:var(--muted)'>এআই এর যুগে জোছনা প্রোগ্রামিং</span>"),
        (19, "▶", "নিজস্ব এডিটর", "<span style='font-size:28px;color:var(--muted)'>ভিজ্যুয়াল স্টুডিও কোডের মতো</span>"),
    ]
    pos = [(200, 150), (980, 150), (200, 430), (980, 430), (590, 700)]
    for k, ((ci, ic, ttl, sub), (x, y)) in enumerate(zip(feats, pos)):
        fid = sc.uid("ft")
        sc.add(f'<div id="{fid}" class="abs card o0" style="left:{x}px;top:{y}px;width:740px;height:230px;padding:30px 36px;display:flex;gap:28px;align-items:center">'
               f'<div style="flex:none;width:110px;height:110px;border-radius:24px;background:var(--gold);color:#1a1405;display:grid;place-items:center;font-size:48px;font-weight:700">{ic}</div>'
               f'<div><div style="font-size:46px;font-weight:700;margin-bottom:10px">{ttl}</div>{sub}</div></div>')
        sc.show(f"#{fid}", sc.cap(ci) + (0.9 if k == 3 else 0), "up", 0.55)
    return sc.write()


# ───────────────────────── দৃশ্য ৩: ডাউনলোড ─────────────────────────
BROWSER = dict(x=240, y=60, w=1440, h=874)
BSCALE = BROWSER["w"] / 1920  # ভিতরের পাতা ১৯২০ চওড়া রেকর্ডিং থেকে


def browser_frame(sc, addr_id, content_html, tab_title="নতুন ট্যাব"):
    b = BROWSER
    sc.add(f'<div class="browser" style="left:{b["x"]}px;top:{b["y"]}px;width:{b["w"]}px;height:{b["h"]}px">'
           f'<div class="bar"><div class="dots"><i></i><i></i><i></i></div>'
           f'<div style="font:400 22px/1 \'Segoe UI\',var(--ui);color:#e8eaed;background:#202124;padding:12px 22px;border-radius:12px 12px 0 0;margin-top:20px;max-width:330px;white-space:nowrap;overflow:hidden" id="{addr_id}_tab">{esc(tab_title)}</div>'
           f'<div class="addr"><span class="lock">🔒</span><span id="{addr_id}"></span><span class="caret" id="{addr_id}_caret"></span></div></div>'
           f'<div class="loadbar" id="{addr_id}_load"></div>'
           f'<div class="content" id="{addr_id}_content">{content_html}</div></div>')


def content_xy(rx, ry):
    """ভিতরের পাতার রেকর্ডিং-পিক্সেল → ভিডিওর পিক্সেল"""
    return BROWSER["x"] + rx * BSCALE, BROWSER["y"] + 64 + ry * BSCALE


def s03():
    sc = Scene(3)
    sc.badge("josna.pages.dev থেকে ডাউনলোড", "ধাপ ১")
    hero = img("site_hero.png")
    t_site = sc.cap(24) - 0.2
    t_clip = sc.cap(25) + 0.7
    clip_len = sc.cap(27) - t_clip + 0.5
    clip = fit_clip("site_download", "s03_download", clip_len, mode="hold")
    inner = (f'<div id="ntp" style="inset:0;background:#202124;display:grid;place-items:center;color:#9aa0a6;font:400 34px \'Segoe UI\',var(--ui)">নতুন ট্যাব</div>'
             f'<img id="hero" class="o0" src="{hero}" style="left:0;top:0;width:100%;height:auto">'
             f'<video class="clip" src="{clip}" data-start="{t_clip:.3f}" data-duration="{sc.dur - t_clip:.3f}" muted style="left:0;top:0;width:100%;height:auto"></video>')
    browser_frame(sc, "ad", inner)
    spans, t_end = type_in(sc, "ty", "josna.pages.dev", sc.cap(22) + 1.4, cps=7)
    sc.pre(f'document.getElementById("ad").innerHTML = {spans!r};')
    sc.keycap("Enter", sc.cap(23) + 0.1, sc.cap(23) + 1.4, x=960, y=500)
    sc.tl(f'tl.fromTo("#ad_load",{{width:0,opacity:1}},{{width:{BROWSER["w"]},duration:1.2,ease:"power2.out"}},{sc.cap(23) + 0.3:.3f});')
    sc.tl(f'tl.to("#ad_load",{{opacity:0,duration:0.3}},{sc.cap(23) + 1.6:.3f});')
    sc.tl(f'tl.to("#hero",{{opacity:1,duration:0.4}},{t_site:.3f});')
    sc.tl(f'tl.to("#ntp",{{opacity:0,duration:0.3}},{t_site:.3f});')
    sc.tl(f'tl.set("#ad_caret",{{opacity:0}},{sc.cap(23) + 0.2:.3f});')
    sc.pre(f'document.getElementById("ad_tab").textContent = "নতুন ট্যাব";')
    # ডাউনলোড বোতাম
    dx, dy, dw, dh = RECTS["site"]["download"]
    X, Y = content_xy(dx, dy)
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{X - 10:.0f}px;top:{Y - 10:.0f}px;width:{dw * BSCALE + 20:.0f}px;height:{dh * BSCALE + 20:.0f}px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.3}},{{opacity:1,scale:1,duration:0.45}},{sc.cap(25) + 0.4:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{sc.cap(26) + 1.0:.3f});')
    sc.add(f'<div class="lbwrap" style="left:{X + dw * BSCALE + 40:.0f}px;top:{Y + 8:.0f}px"><div id="dlb" class="lb">এই বোতাম<small>Windows এর জন্য ডাউনলোড</small></div></div>')
    sc.tl(f'tl.fromTo("#dlb",{{opacity:0,x:-20}},{{opacity:1,x:0,duration:0.4}},{sc.cap(25) + 0.6:.3f});')
    sc.tl(f'tl.to("#dlb",{{opacity:0,duration:0.3}},{sc.cap(26) + 1.0:.3f});')
    # ডাউনলোডের ছোট জানালা (ব্রাউজারের উপরে ডানে)
    fx = BROWSER["x"] + BROWSER["w"] - 560
    sc.add(f'<div id="dl" class="abs o0" style="left:{fx}px;top:{BROWSER["y"] + 70}px;width:540px;background:#2d2e31;border-radius:12px;box-shadow:0 20px 50px rgba(0,0,0,.6);padding:22px 24px;font-family:\'Segoe UI\',var(--ui);z-index:400">'
           f'<div style="font-size:22px;color:#e8eaed;font-weight:600;margin-bottom:16px">ডাউনলোড</div>'
           f'<div style="display:flex;gap:16px;align-items:center"><div style="width:60px;height:60px;flex:none">{LOGO.replace("width=\"256\" height=\"256\"", "width=\"60\" height=\"60\"")}</div>'
           f'<div style="flex:1"><div id="dlname" style="font-size:25px;color:#fff;font-weight:600">JosnaSetup-0.8.0.exe</div>'
           f'<div style="font-size:20px;color:#9aa0a6;margin:4px 0 8px"><span style="position:relative;display:inline-block;min-width:260px"><span id="dlst1">২.০ MB · নামছে…</span><span id="dlst2" class="o0" style="position:absolute;left:0;top:0;color:#81c995;white-space:nowrap">২.০ MB · সম্পন্ন ✓</span></span></div>'
           f'<div style="height:6px;background:#3c4043;border-radius:3px;overflow:hidden"><div id="dlbar" style="height:100%;width:0;background:#8ab4f8"></div></div></div></div>'
           f'<div style="font-size:20px;color:#8ab4f8;margin-top:14px">ফোল্ডারে দেখুন (Downloads)</div></div>')
    sc.show("#dl", sc.cap(27), "up", 0.45)
    sc.tl(f'tl.to("#dlbar",{{width:"100%",duration:1.8,ease:"power1.inOut"}},{sc.cap(27) + 0.4:.3f});')
    sc.tl(f'tl.to("#dlst1",{{opacity:0,duration:0.2}},{sc.cap(27) + 2.2:.3f});')
    sc.tl(f'tl.to("#dlst2",{{opacity:1,duration:0.2}},{sc.cap(27) + 2.2:.3f});')
    hn = sc.uid("hl")
    sc.add(f'<div id="{hn}" class="hl" style="left:{fx + 98}px;top:{BROWSER["y"] + 116}px;width:340px;height:48px;border-radius:10px;z-index:402"></div>')
    sc.tl(f'tl.fromTo("#{hn}",{{opacity:0,scale:1.2}},{{opacity:1,scale:1,duration:0.4}},{sc.cap(28):.3f});')
    sc.tl(f'tl.to("#{hn}",{{opacity:0,duration:0.3}},{sc.cap(29) + 2.5:.3f});')
    # শুধু Windows / Mac-মোবাইলে ব্রাউজারে
    sc.add('<div id="note" class="abs card o0" style="left:430px;top:300px;width:1060px;padding:44px 56px;background:rgba(7,13,31,.94);z-index:500">'
           '<div style="display:flex;gap:30px;align-items:center;margin-bottom:34px"><div style="display:grid;grid-template-columns:42px 42px;gap:6px">'
           '<i style="width:42px;height:42px;background:#4cc2ff;display:block"></i><i style="width:42px;height:42px;background:#4cc2ff;display:block"></i>'
           '<i style="width:42px;height:42px;background:#4cc2ff;display:block"></i><i style="width:42px;height:42px;background:#4cc2ff;display:block"></i></div>'
           '<div><div style="font-size:48px;font-weight:700">ইনস্টলার শুধু Windows এর জন্য</div><div style="font-size:30px;color:var(--muted)">Windows ১০ বা ১১</div></div></div>'
           '<div id="note2" class="o0" style="display:flex;gap:30px;align-items:center;border-top:1px solid var(--line);padding-top:30px">'
           '<div style="font-size:70px">📱</div><div><div style="font-size:42px;font-weight:700;color:var(--gold2)">Mac বা মোবাইল? চিন্তা নেই</div>'
           '<div style="font-size:30px;color:var(--muted)">ইনস্টল ছাড়াই ব্রাউজারে জোছনা — ভিডিওর শেষে দেখাব</div></div></div></div>')
    sc.show("#note", sc.cap(30), "zoom", 0.5)
    sc.show("#note2", sc.cap(31), "up", 0.5)
    cursor(sc, [(sc.cap(22) + 0.8, 900, 95, 1)], start_xy=(1100, 500), hide_at=sc.cap(23) + 0.6)
    return sc.write()


# ───────────────────────── দৃশ্য ৪: ইনস্টল ─────────────────────────
def s04():
    sc = Scene(4)
    sc.badge("জোছনা ইনস্টল করা", "ধাপ ২")
    # Downloads ফোল্ডার
    t_ss = sc.cap(36) - 0.2
    sc.add(f'<div id="fe" class="win" style="left:330px;top:150px;width:1260px;height:640px">'
           f'<div class="wbar">📁 <b style="font-weight:600">Downloads</b><span class="sp"></span><span class="ctl">— ☐ ✕</span></div>'
           f'<div style="padding:18px 30px;font-size:22px;color:#666;border-bottom:1px solid #eee;display:flex"><span style="width:640px">নাম</span><span style="width:260px">ধরন</span><span>মাপ</span></div>'
           f'<div id="ferow" style="margin:10px 14px;padding:14px 16px;border-radius:8px;font-size:28px;display:flex;align-items:center">'
           f'<span style="width:626px;display:flex;align-items:center;gap:16px"><span style="width:44px;height:44px;display:inline-block">{LOGO.replace("width=\"256\" height=\"256\"", "width=\"44\" height=\"44\"")}</span>JosnaSetup-0.8.0.exe</span>'
           f'<span style="width:260px;color:#555">Application</span><span style="color:#555">২.০ MB</span></div></div>')
    sc.show("#fe", 0.2, "zoom", 0.5)
    sc.tl(f'tl.to("#ferow",{{backgroundColor:"#cce8ff",duration:0.2}},{sc.cap(35) + 1.0:.3f});')
    sc.tl(f'tl.to("#fe",{{opacity:0,scale:0.96,duration:0.35}},{t_ss:.3f});')
    # SmartScreen
    sc.add('<div id="ss" class="abs o0" style="left:430px;top:110px;width:1060px;height:760px;background:#1167b1;color:#fff;font-family:\'Segoe UI\',var(--ui);box-shadow:0 30px 80px rgba(0,0,0,.6);padding:70px 80px">'
           '<div style="position:absolute;right:30px;top:20px;font-size:30px">✕</div>'
           '<div style="font-size:66px;font-weight:300;margin-bottom:40px">Windows protected your PC</div>'
           '<div style="font-size:30px;line-height:1.5;max-width:880px">Microsoft Defender SmartScreen prevented an unrecognized app from starting. Running this app might put your PC at risk.</div>'
           '<div id="more" style="font-size:30px;margin-top:22px;text-decoration:underline">More info</div>'
           '<div id="ssx" class="o0" style="font-size:30px;line-height:1.6;margin-top:26px">App:&nbsp;&nbsp;JosnaSetup-0.8.0.exe<br>Publisher:&nbsp;&nbsp;Unknown publisher</div>'
           '<div style="position:absolute;right:80px;bottom:60px;display:flex;gap:20px">'
           '<div id="run" class="o0" style="font-size:30px;padding:14px 40px;border:2px solid #fff">Run anyway</div>'
           '<div style="font-size:30px;padding:14px 40px;background:#fff;color:#1167b1;border:2px solid #fff">Don\'t run</div></div></div>')
    sc.show("#ss", t_ss + 0.1, "zoom", 0.45)
    sc.add('<div id="calm" class="abs o0" style="left:1200px;top:860px;z-index:500" ><div class="lb" style="opacity:1;background:#3fb950;color:#04140a">ভয় পাবেন না ✓<small>নতুন সফটওয়্যারে Windows এটা দেখায়</small></div></div>')
    sc.show("#calm", sc.cap(38), "pop", 0.45, hide=sc.cap(40))
    sc.show("#ssx", sc.cap(40) + 1.2, "fade", 0.3)
    sc.show("#run", sc.cap(40) + 1.2, "fade", 0.3)
    t_inst = sc.cap(42) - 0.2
    sc.tl(f'tl.to("#ss",{{opacity:0,duration:0.35}},{t_inst:.3f});')
    # ইনস্টলারের প্রথম পাতা
    p1 = img("installer_page1.png")
    s = 1.55
    IX, IY = (1920 - 776 * s) / 2, 62 + (855 - 539 * s) / 2

    def ir(x, y, w, h):
        return IX + x * s, IY + y * s, w * s, h * s
    sc.add(f'<img id="inst" class="abs o0" src="{p1}" style="left:{IX:.0f}px;top:{IY:.0f}px;width:{776 * s:.0f}px;height:{539 * s:.0f}px;border-radius:10px;box-shadow:0 30px 80px rgba(0,0,0,.6)">')
    sc.show("#inst", t_inst + 0.1, "zoom", 0.5)
    rows = [(44, 165, sc.cap(46) - 0.1, "পাইথন"), (46, 201, sc.cap(48) - 0.1, ".jn ফাইলের আইকন"),
            (48, 235, sc.cap(49), "ডেস্কটপে জোছনা এডিটর"), (49, 269, sc.cap(50) - 0.1, "VS Code এক্সটেনশন"),
            (50, 337, sc.cap(52) - 0.1, "এআই আর ডেটা (চাইলে)")]
    for ci, y, until, label in rows:
        x, yy, w, h = ir(246, y - 17, 470, 34)
        hid = sc.uid("hl")
        sc.add(f'<div id="{hid}" class="hl" style="left:{x:.0f}px;top:{yy:.0f}px;width:{w:.0f}px;height:{h:.0f}px;border-radius:10px"></div>')
        sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.08}},{{opacity:1,scale:1,duration:0.35}},{sc.cap(ci):.3f});')
        sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{until:.3f});')
        lid = sc.uid("lb")
        sc.add(f'<div class="lbwrap" style="left:{IX - 30:.0f}px;top:{yy + h / 2:.0f}px;transform:translate(-100%,-50%)"><div id="{lid}" class="lb">{label}</div></div>')
        sc.tl(f'tl.fromTo("#{lid}",{{opacity:0,x:20}},{{opacity:1,x:0,duration:0.35}},{sc.cap(ci) + 0.1:.3f});')
        sc.tl(f'tl.to("#{lid}",{{opacity:0,duration:0.3}},{until:.3f});')
    # "ইনস্টল করো" ক্লিক
    bx, by, bw, bh = ir(618, 481, 130, 34)
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{bx - 6:.0f}px;top:{by - 6:.0f}px;width:{bw + 12:.0f}px;height:{bh + 12:.0f}px;border-radius:10px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.2}},{{opacity:1,scale:1,duration:0.35}},{sc.cap(52) + 0.3:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{sc.cap(53):.3f});')
    # অগ্রগতি (ইনস্টলারের নিজের ধাপের নাম)
    px, py, pw, ph = ir(234, 40, 530, 450)
    steps = ["পাইথন খোঁজা হচ্ছে", "পরীক্ষার জন্য আলাদা পাইথন পরিবেশ (venv) তৈরি হচ্ছে", "জোছনা ইনস্টল হচ্ছে",
             "এডিটরের সুবিধা (সাজেশন আর ডিবাগার) নামানো হচ্ছে", "`josna` কমান্ড তৈরি হচ্ছে", ".jn ফাইলে জোছনার আইকন বসানো হচ্ছে",
             "স্টার্ট মেনুতে শর্টকাট বানানো হচ্ছে", "VS Code এক্সটেনশন বসানো হচ্ছে", "সব ঠিক আছে কিনা দেখা হচ্ছে"]
    lines = "".join(f'<div id="pl{k}" class="o0">■ {esc(t)}</div>' for k, t in enumerate(steps))
    sc.add(f'<div id="prog" class="abs o0" style="left:{px:.0f}px;top:{py:.0f}px;width:{pw:.0f}px;height:{ph:.0f}px;background:#fff;color:#1b1b1b;padding:20px 26px;font-family:\'Nirmala UI\',var(--ui)">'
           f'<div style="font-size:38px;font-weight:700;margin-bottom:22px">ইনস্টল হচ্ছে…</div>'
           f'<div style="height:24px;background:#e6e6e6;border:1px solid #bbb;margin-bottom:20px"><div id="pbar" style="height:100%;width:0;background:linear-gradient(#2fbf2f,#118a11)"></div></div>'
           f'<div style="font-size:24px;line-height:1.75;color:#333">{lines}</div></div>')
    t_prog = sc.cap(53) - 0.1
    sc.show("#prog", t_prog, "fade", 0.3)
    sc.tl(f'tl.to("#pbar",{{width:"100%",duration:{sc.cap(55) - t_prog - 0.4:.2f},ease:"power1.inOut"}},{t_prog + 0.2:.3f});')
    for k in range(len(steps)):
        sc.tl(f'tl.to("#pl{k}",{{opacity:1,duration:0.2}},{t_prog + 0.3 + k * (sc.cap(55) - t_prog - 0.8) / len(steps):.3f});')
    # শেষ পাতা (লগের জায়গায় পরিষ্কার লেখা)
    done = img("installer_done_raw.png")
    t_done = sc.cap(55) - 0.1
    lx, ly, lw, lh = ir(250, 155, 492, 299)
    log = ["■ জোছনা ইনস্টল হয়েছে!", "", "নতুন একটি টার্মিনাল খুলে লিখুন:", "    josna শেখো        — পাঠশালা",
           "    josna ফাইল.jn     — প্রোগ্রাম চালানো", "    josna ide         — জোছনা এডিটর", "    josna খেলার_মাঠ   — ব্রাউজারে খেলার মাঠ"]
    log_html = "<br>".join(esc(x).replace(" ", "&nbsp;") for x in log)
    sc.add(f'<div id="done" class="abs o0" style="left:{IX:.0f}px;top:{IY:.0f}px;width:{776 * s:.0f}px;height:{539 * s:.0f}px">'
           f'<img src="{done}" style="position:absolute;inset:0;width:100%;height:100%;border-radius:10px;box-shadow:0 30px 80px rgba(0,0,0,.6)">'
           f'<div style="position:absolute;left:{250 * s:.0f}px;top:{156 * s:.0f}px;width:{488 * s:.0f}px;height:{296 * s:.0f}px;background:#f8f9fb;border:1px solid #c8ccd4;padding:{12 * s:.0f}px {10 * s:.0f}px;font:{13.5 * s:.0f}px/1.55 \'Nirmala UI\',var(--ui);color:#222">{log_html}</div></div>')
    sc.show("#done", t_done, "fade", 0.35)
    sc.tl(f'tl.to("#prog",{{opacity:0,duration:0.2}},{t_done + 0.4:.3f});')
    cx, cy, cw, ch = ir(250, 486 - 12, 190, 24)
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{cx - 6:.0f}px;top:{cy - 6:.0f}px;width:{cw + 12:.0f}px;height:{ch + 12:.0f}px;border-radius:10px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.15}},{{opacity:1,scale:1,duration:0.35}},{sc.cap(56) + 0.2:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{sc.cap(56) + 2.6:.3f});')
    fbx, fby, fbw, fbh = ir(618, 481, 130, 34)
    cursor(sc, [(sc.cap(35) + 0.9, 720, 360, 2), (sc.cap(40) + 0.6, 650, 504, 1), (sc.cap(41) + 0.7, 1258, 803, 1),
                (sc.cap(42) + 1.2, 1760, 320, 0), (sc.cap(52) + 1.2, bx + bw / 2, by + bh / 2, 1), (sc.cap(53) + 1.0, 1760, 360, 0),
                (sc.cap(56) + 3.0, fbx + fbw / 2, fby + fbh / 2, 1)], start_xy=(1200, 700))
    return sc.write()


# ───────────────────────── মঞ্চে রেকর্ডিং বসানোর সাহায্য ─────────────────────────
def stage_open(sc):
    sc.add('<div class="stage"><div class="zoom" id="zm">')


def stage_close(sc):
    sc.add('</div></div>')


def beats(sc, items):
    """items: [(ক্লিপ, শুরু, শেষ, আগে_ধরে_রাখা)] → মঞ্চে পরপর ভিডিও"""
    for k, (clip, a, b, lead) in enumerate(items):
        out = f"{sc.cid}_{k:02d}_{clip}"
        src = fit_lead(clip, out, b - a, lead)
        sc.video(src, a, b - a)


def fit_lead(clip, out, target, lead=0.0, mode="auto"):
    """আগে lead সেকেন্ড প্রথম ফ্রেম ধরে রেখে, তারপর ক্লিপ (দরকারে একটু ধীর/দ্রুত), শেষে শেষ ফ্রেম ধরে রাখা।"""
    import subprocess as sp
    from vlib import CLIPS_OUT, FPS
    src = os.path.join(CLIPS_SRC, clip + ".mp4")
    dst = os.path.join(CLIPS_OUT, out + ".mp4")
    d = ffprobe_duration(src)
    room = max(0.3, target - lead)
    factor = max(room / d, 1 / 1.9) if d > room else (1.0 if mode == "hold" else min(room / d, 1.3))
    vf = (f"setpts={factor:.5f}*(PTS-STARTPTS),fps={FPS},tpad=start_mode=clone:start_duration={lead:.3f}:"
          f"stop_mode=clone:stop_duration={target + 1:.2f},format=yuv420p")
    sp.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-vf", vf, "-t", f"{target:.3f}", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-g", "30", dst], check=True)
    return "../assets/clips/" + out + ".mp4"


def zoom(sc, t, region=None, d=0.8):
    """region: রেকর্ডিংয়ের (x, y, w) — ১৬:৯ জায়গা; None হলে পুরোটা"""
    if region is None:
        sc.tl(f'tl.to("#zm",{{scale:1,x:0,y:0,duration:{d},ease:"power2.inOut"}},{t:.3f});')
        return
    x, y, w = region
    s = 1920 / w
    sc.tl(f'tl.to("#zm",{{scale:{s:.4f},x:{-x * SK * s:.1f},y:{-y * SK * s:.1f},duration:{d},ease:"power2.inOut"}},{t:.3f});')


def callout(sc, html_text, t, until, x=1560, y=110, kind="up"):
    cid = sc.uid("co")
    sc.add(f'<div id="{cid}" class="abs o0" style="left:{x}px;top:{y}px;transform:translateX(-50%);z-index:420;background:rgba(7,13,31,.92);border:1px solid rgba(242,193,78,.55);border-radius:16px;padding:14px 26px;font-size:34px;font-weight:600;box-shadow:0 16px 40px rgba(0,0,0,.5);white-space:nowrap">{html_text}</div>')
    sc.show(f"#{cid}", t, kind, 0.45, hide=until)


# ───────────────────────── দৃশ্য ৫: জোছনা এডিটর ─────────────────────────
def s05():
    sc = Scene(5)
    sc.badge("জোছনা এডিটর", "ধাপ ৩")
    welcome = img("ide_welcome.png")
    # ডেস্কটপ
    sc.add(f'<div id="desk" class="abs" style="left:200px;top:62px;width:1520px;height:855px;border-radius:16px;overflow:hidden;background:linear-gradient(135deg,#0b3d91,#1b6fd0 55%,#5aa7ff);box-shadow:0 30px 80px rgba(0,0,0,.55)">'
           f'<div style="position:absolute;left:50px;top:50px;display:flex;flex-direction:column;gap:46px;color:#fff;font-size:30px;text-align:center;text-shadow:0 1px 3px rgba(0,0,0,.6)">'
           f'<div style="width:180px;font-size:30px"><span style="font-size:70px">🗑️</span><br>Recycle Bin</div>'
           f'<div id="dicon" style="width:180px;padding:10px;border-radius:10px"><div style="width:120px;height:120px;margin:0 auto 8px">{LOGO.replace("width=\"256\" height=\"256\"", "width=\"120\" height=\"120\"")}</div>জোছনা এডিটর</div>'
           f'<div style="width:180px"><span style="font-size:70px">📁</span><br>Documents</div></div>'
           f'<div style="position:absolute;left:0;right:0;bottom:0;height:56px;background:rgba(20,20,30,.75)"></div></div>')
    t_dbl = sc.cap(58) + 2.6
    sc.tl(f'tl.to("#dicon",{{backgroundColor:"rgba(255,255,255,.25)",duration:0.15}},{t_dbl:.3f});')
    sc.add(f'<img id="ide" class="abs" src="{welcome}" style="left:200px;top:62px;width:1520px;height:855px;border-radius:16px;opacity:0;box-shadow:0 30px 80px rgba(0,0,0,.55);transform-origin:150px 330px">')
    sc.tl(f'tl.fromTo("#ide",{{opacity:0,scale:0.1}},{{opacity:1,scale:1,duration:0.7,ease:"power3.out"}},{t_dbl + 0.5:.3f});')
    cursor(sc, [(t_dbl, 340, 380, 2)], start_xy=(900, 600), hide_at=t_dbl + 1.0)
    callout(sc, "ভিতরে ভিজ্যুয়াল স্টুডিও কোডের নিজের এডিটর (Monaco)", sc.cap(60), sc.cap(61) - 0.2, x=960, y=420)
    I = IDE
    sc.hl(I["sidebar"], sc.cap(62), sc.cap(63) - 0.1, "এক্সপ্লোরার<small>ফাইল আর ফোল্ডার</small>", "right", pad=-4)
    sc.hl(I["editor"], sc.cap(63), sc.cap(64) - 0.1, "কোড লেখার জায়গা", "inside", pad=-6)
    sc.hl(I["run"], sc.cap(64), sc.cap(65) - 0.1, "চালাও", "below")
    sc.hl(I["panel"], sc.cap(65), sc.cap(66) - 0.1, "টার্মিনাল: ফলাফল এখানে", "above", pad=-4)
    ax, ay, aw, ah = I["activity"]
    sc.hl([ax, 48, aw, 300], sc.cap(66), sc.cap(67) - 0.1, "এক্সপ্লোরার · খোঁজা<small>পাঠশালা · বই</small>", "right")
    callout(sc, "📁 Documents › জোছনা", sc.cap(67), sc.dur, x=960, y=470, kind="pop")
    return sc.write()


# ───────────────────────── দৃশ্য ৬: প্রথম কোড ─────────────────────────
def s06():
    sc = Scene(6)
    sc.badge("প্রথম কোড লেখা আর চালানো", "ধাপ ৪")
    c = sc.cap
    stage_open(sc)
    beats(sc, [
        ("s6_newfile", 0, c(70), c(69) - 0.2),
        ("s6_name", c(70), c(71), 0.2),
        ("s6_de", c(71), c(73), 0.1),
        ("s6_accept", c(73), c(74), 0.1),
        ("s6_text", c(74), c(75), 0.2),
        ("s6_runclick", c(75), c(77), 0.3),
        ("s6_output", c(77), c(80), 0.0),
        ("s6_inputcode", c(80), c(83), max(0.2, c(81) - c(80) - 0.3)),
        ("s6_inputrun", c(83), c(84), 0.1),
        ("s6_inputtype", c(84), c(86), 0.3),
        ("s6_looptype", c(86), c(88), 0.1),
        ("s6_looprun", c(88), sc.dur, 0.1),
    ])
    stage_close(sc)
    ED = (330, 40, 1180)   # কোডের উপরের অংশ বড় করে
    TERM = (330, 440, 1150)  # টার্মিনাল বড় করে
    sc.hl(IDE["newfile"], c(69), c(70), "নতুন ফাইল", "below", pad=10)
    zoom(sc, c(70) + 1.2, ED)
    callout(sc, "লিখতেই সাজেশন: <span style='color:var(--gold2)'>দেখাও</span>", c(72), c(73) + 0.4, x=1200, y=700)
    sc.keycap("Enter", c(73) + 0.05, c(73) + 1.3, x=1200, y=760)
    zoom(sc, c(75) - 0.5, None)
    sc.hl(IDE["run"], c(75), c(76) + 0.4, "চালাও", "below")
    sc.keycap("F5", c(76), c(77), x=1420, y=300)
    sc.hl(IDE["term"], c(77), c(78), "ফলাফল", "above", pad=-4)
    callout(sc, "🎉 অভিনন্দন! প্রথম প্রোগ্রাম চলল", c(78), c(80), x=960, y=420, kind="pop")
    zoom(sc, c(80) + 0.6, ED)
    zoom(sc, c(83) - 0.4, None)
    sc.hl(IDE["stdin"], c(84), c(85), "এখানে নাম লিখে Enter", "above", pad=-4)
    zoom(sc, c(85), TERM)
    zoom(sc, c(86), ED)
    zoom(sc, c(88), TERM)
    zoom(sc, c(89), None)
    sc.hl(IDE["autosave"], c(89) + 0.3, sc.dur - 0.4, "অটো সেভ: চালু", "above", pad=6)
    return sc.write()


# ───────────────────────── দৃশ্য ৭: ভুল ─────────────────────────
def s07():
    sc = Scene(7)
    sc.badge("ভুল হলে কী হয়", "ধাপ ৫")
    c = sc.cap
    stage_open(sc)
    beats(sc, [
        ("s7_type", 0, c(93), c(92) + 0.6),
        ("s7_squiggle", c(93), c(94), 0.0),
        ("s7_hover", c(94), c(96), 0.1),
        ("s7_quickfix", c(96), c(97), 0.1),
        ("s7_fixed", c(97), c(98), 0.3),
        ("s7_runtime", c(98), sc.dur, 0.3),
    ])
    stage_close(sc)
    ED = (330, 60, 1180)
    zoom(sc, c(92), ED)
    callout(sc, "<span style='color:#ff8a8a'>লাল দাগ</span> — চালানোর আগেই ভুল ধরা", c(93), c(94), x=1250, y=740)
    callout(sc, "💡 এক ক্লিকে ঠিক: 'নাম' দিয়ে বদলাও", c(96), c(97) + 1.2, x=1250, y=760)
    zoom(sc, c(98) - 0.4, None)
    sc.hl(IDE["term"], c(98) + 1.4, c(99), "চলার সময়ের ভুলও বাংলায়", "above", pad=-4)
    callout(sc, "বার্তায় ক্লিক → সোজা ভুলের লাইনে", c(99), sc.dur - 0.3, x=1260, y=300)
    return sc.write()


# ───────────────────────── দৃশ্য ৮: বই আর পাঠশালা ─────────────────────────
def s08():
    sc = Scene(8)
    sc.badge("বই পড়া আর অনুশীলন", "ধাপ ৬")
    c = sc.cap
    cover = copy_img(os.path.join(ROOT, "josna", "ide", "static", "book-cover.jpg"), "book-cover.jpg")
    t_ide = c(104) - 0.3
    sc.add(f'<div id="bk" class="abs" style="left:0;top:0;width:1920px;height:1080px">'
           f'<img id="cov" src="{cover}" class="abs o0" style="left:300px;top:150px;width:470px;border-radius:6px 14px 14px 6px;box-shadow:24px 30px 70px rgba(0,0,0,.6)">'
           f'<div id="bt" class="abs title o0" style="left:880px;top:200px;font-size:76px;line-height:1.25">এআই এর যুগে<br>জোছনা প্রোগ্রামিং</div>'
           f'<div id="bs" class="abs o0" style="left:880px;top:430px;display:flex;gap:22px">'
           + "".join(f'<div class="card" style="padding:16px 30px;text-align:center"><div style="font-size:54px;color:var(--gold2);font-family:var(--title)">{a}</div><div style="font-size:26px;color:var(--muted)">{b}</div></div>'
                     for a, b in [("১২৪", "পৃষ্ঠা"), ("২৪", "অধ্যায়"), ("৭০+", "চালিয়ে দেখা উদাহরণ")])
           + '</div><div id="bl" class="abs o0" style="left:880px;top:640px;font-size:34px;line-height:1.7;color:var(--muted)">প্রথম প্রোগ্রাম → লুপ আর কাজ → ডেটা আর চার্ট<br>→ মেশিন লার্নিং → নিউরাল নেটওয়ার্ক → চ্যাটবট</div></div>')
    sc.tl('tl.fromTo("#cov",{opacity:0,rotation:-8,x:-80},{opacity:1,rotation:0,x:0,duration:0.9,ease:"power3.out"},0.3);')
    sc.show("#bt", c(102) - 0.4, "up")
    sc.show("#bs", c(103), "up")
    sc.show("#bl", c(103) + 2.2, "up")
    sc.tl(f'tl.to("#bk",{{opacity:0,duration:0.4}},{t_ide - 0.4:.3f});')
    stage_open(sc)
    beats(sc, [
        ("s8_bookclick", t_ide, c(105), 0.3),
        ("s8_bookopen", c(105), c(106), 0.0),
        ("s8_toc", c(106), c(107), 0.1),
        ("s8_scroll", c(107), c(109), 0.3),
        ("s8_practice", c(109), c(110), 0.4),
        ("s8_typerun", c(110), c(113), 0.2),
        ("s8_lessons", c(113), c(115), 0.3),
        ("s8_lessonopen", c(115), sc.dur, 0.2),
    ])
    stage_close(sc)
    sc.tl(f'tl.fromTo(".stage",{{opacity:0}},{{opacity:1,duration:0.4}},{t_ide - 0.3:.3f});')
    sc.hl(IDE["book"], c(104) + 0.2, c(105) + 0.3, "বই", "below")
    sc.hl([1339, 52, 260, 40], c(106), c(107), "সূচিপত্র", "below")
    callout(sc, "বাঁয়ে কোড ✍️ · ডানে বই 📖", c(107), c(109), x=960, y=460, kind="pop")
    sc.hl([1600, 686, 300, 40], c(109) + 0.2, c(110), "অনুশীলন ফাইল", "above")
    callout(sc, "🌐 বই পড়তে ইন্টারনেট লাগে", c(112), c(113), x=960, y=430, kind="pop")
    sc.hl(IDE["act_lessons"], c(113) + 0.3, c(115), "পাঠশালা: ১৫টি পাঠ", "right")
    return sc.write()


# ───────────────────────── দৃশ্য ৯: VS Code ─────────────────────────
def vscode_mock(sc, t_show):
    """ভিজ্যুয়াল স্টুডিও কোডের মতো জানালা (Dark Modern রং) — এক্সটেনশন খোঁজা আর .jn ফাইলে কোড"""
    c = sc.cap
    L = LOGO.replace('width="256" height="256"', 'width="34" height="34"')
    Ls = LOGO.replace('width="256" height="256"', 'width="22" height="22"')
    icons = ["⧉", "⌕", "⑂", "▷", "▦"]
    act = "".join(f'<div id="va{k}" style="height:76px;display:grid;place-items:center;font-size:40px;color:#858585">{ic}</div>' for k, ic in enumerate(icons))
    sc.add(f'''<div id="vs" class="abs o0" style="left:200px;top:62px;width:1520px;height:855px;background:#1f1f1f;border-radius:12px;overflow:hidden;box-shadow:0 0 0 1px rgba(255,255,255,.14),0 30px 80px rgba(0,0,0,.55);font-family:'Segoe UI',var(--ui);color:#ccc">
  <div style="height:44px;background:#181818;border-bottom:1px solid #2b2b2b;display:flex;align-items:center;padding:0 16px;gap:22px;font-size:20px;color:#ccc">
    <span style="color:#3794ff;font-weight:700">⧗</span><span id="vfile">File</span><span>Edit</span><span>Selection</span><span>View</span><span>Run</span><span style="flex:1"></span><span style="color:#999">Visual Studio Code</span><span style="flex:1"></span><span>— ☐ ✕</span></div>
  <div style="position:absolute;left:0;top:44px;bottom:30px;width:76px;background:#181818;border-right:1px solid #2b2b2b">{act}</div>
  <div id="vside" style="position:absolute;left:76px;top:44px;bottom:30px;width:470px;background:#181818;border-right:1px solid #2b2b2b">
    <div id="vexp" style="padding:16px 22px;font-size:18px;color:#bbb">EXPLORER<div id="vexpfile" class="o0" style="margin-top:22px;font-size:24px;color:#ddd;display:flex;align-items:center;gap:10px">⌄ জোছনা</div>
      <div id="vexpfile2" class="o0" style="margin:10px 0 0 28px;font-size:24px;color:#fff;display:flex;align-items:center;gap:10px;background:#37373d;padding:4px 8px;border-radius:4px">{Ls}<span>হিসাব.jn</span></div></div>
    <div id="vext" class="o0" style="position:absolute;inset:0;background:#181818;padding:16px 20px">
      <div style="font-size:18px;color:#bbb;margin-bottom:14px">EXTENSIONS</div>
      <div style="height:44px;border:1px solid #3c3c3c;background:#313131;border-radius:4px;display:flex;align-items:center;padding:0 12px;font-size:22px;color:#ddd"><span id="vsearch"></span><span id="vsph" style="color:#888">Search Extensions in Marketplace</span></div>
      <div id="vres" class="o0" style="margin-top:20px"><div style="font-size:17px;color:#bbb;margin-bottom:10px">⌄ INSTALLED</div>
        <div id="vitem" style="display:flex;gap:16px;padding:12px;background:#04395e;border-radius:4px">
          <div style="width:62px;height:62px;flex:none">{LOGO.replace('width="256" height="256"', 'width="62" height="62"')}</div>
          <div style="min-width:0"><div style="font-size:23px;color:#fff;font-weight:600">জোছনা (Josna) Language <span style="color:#999;font-weight:400">0.6.0</span></div>
          <div style="font-size:19px;color:#ccc;margin:4px 0">বাংলা প্রোগ্রামিং: সাজেশন, ভুল খোঁজা, ডিবাগার</div>
          <div style="font-size:19px;color:#aaa">josna <span style="float:right;color:#ddd">⚙</span></div></div></div></div></div>
  </div>
  <div id="vmain" style="position:absolute;left:546px;right:0;top:44px;bottom:30px;background:#1f1f1f">
    <div id="vwel" style="position:absolute;inset:0;display:grid;place-items:center;color:#555;font-size:44px">Visual Studio Code</div>
    <div id="vtab" class="o0" style="height:46px;background:#181818;display:flex"><div style="background:#1f1f1f;border-top:2px solid #0078d4;padding:0 20px;display:flex;align-items:center;gap:10px;font-size:21px;color:#fff">{Ls}হিসাব.jn ✕</div></div>
    <div id="vcode" class="o0 code" style="position:absolute;left:0;right:0;top:46px;height:470px;padding:18px 0;font-size:30px;line-height:1.7"></div>
    <div id="vsug" class="o0" style="position:absolute;left:150px;top:116px;width:520px;background:#252526;border:1px solid #454545;box-shadow:0 6px 20px rgba(0,0,0,.5);font-size:23px">
      <div style="background:#04395e;padding:6px 12px;color:#fff">◇ <b style="color:#18a3ff">দে</b>খাও <span style="float:right;color:#aaa;font-size:18px">print — পর্দায় দেখায়</span></div>
      <div style="padding:6px 12px;color:#ccc">◇ দৈর্ঘ্য</div></div>
    <div id="vpanel" class="o0" style="position:absolute;left:0;right:0;bottom:0;height:300px;background:#181818;border-top:1px solid #2b2b2b">
      <div style="height:44px;display:flex;align-items:center;gap:30px;padding:0 22px;font-size:18px;color:#999"><span>PROBLEMS</span><span>OUTPUT</span><span style="color:#fff;border-bottom:1px solid #fff;padding:10px 0">জোছনা আউটপুট</span><span>TERMINAL</span></div>
      <div class="code" style="padding:10px 22px;font-size:25px;line-height:1.6;color:#ddd"><div id="vo1" class="o0" style="color:#89d185">▶ হিসাব.jn</div><div id="vo2" class="o0">আসসালামু আলাইকুম!</div>
        <table id="vtbl" class="o0" style="border-collapse:collapse;margin-top:8px;font-family:var(--ui);font-size:22px"><tr><th style="border:1px solid #444;padding:3px 16px;background:#2a2a2a">পণ্য</th><th style="border:1px solid #444;padding:3px 16px;background:#2a2a2a">দাম</th></tr>
        <tr><td style="border:1px solid #444;padding:3px 16px">চাল</td><td style="border:1px solid #444;padding:3px 16px">৭০</td></tr><tr><td style="border:1px solid #444;padding:3px 16px">ডাল</td><td style="border:1px solid #444;padding:3px 16px">১২০</td></tr></table></div></div>
  </div>
  <div style="position:absolute;left:0;right:0;bottom:0;height:30px;background:#181818;border-top:1px solid #2b2b2b;display:flex;align-items:center;padding:0 16px;gap:26px;font-size:17px;color:#aaa"><span style="flex:1"></span><span>UTF-8</span><span id="vlang">Plain Text</span></div>
  <div id="vfm" class="o0" style="position:absolute;left:60px;top:44px;width:330px;background:#1f1f1f;border:1px solid #454545;box-shadow:0 8px 24px rgba(0,0,0,.6);padding:6px 0;font-size:21px">
    <div style="padding:8px 24px;background:#0078d4;color:#fff">New Text File <span style="float:right;font-size:17px">Ctrl+N</span></div><div style="padding:8px 24px">New File...</div><div style="padding:8px 24px">Open Folder...</div><div style="padding:8px 24px">Save</div></div>
  <div id="vname" class="o0" style="position:absolute;left:560px;top:60px;width:700px;background:#252526;border:1px solid #454545;box-shadow:0 8px 24px rgba(0,0,0,.6);padding:12px;font-size:22px">
    <div style="border:1px solid #0078d4;padding:8px 12px;color:#fff"><span id="vnamet"></span></div><div style="color:#999;font-size:18px;margin-top:8px">ফাইলের নাম লিখে Enter চাপুন</div></div>
</div>''')
    sc.show("#vs", t_show, "zoom", 0.5)
    # এক্সটেনশন আইকনে
    return L


def s09():
    sc = Scene(9)
    sc.badge("ভিজ্যুয়াল স্টুডিও কোডে জোছনা", "ধাপ ৭")
    c = sc.cap
    # শিরোনাম
    sc.add('<div id="vt" class="abs" style="left:0;top:0;width:1920px;height:1080px">'
           '<div id="vt1" class="abs o0" style="left:0;right:0;top:300px;text-align:center;font:600 110px \'Segoe UI\',var(--ui);color:#fff">Visual Studio Code</div>'
           '<div id="vt2" class="abs o0" style="left:0;right:0;top:460px;text-align:center;font-size:46px;color:var(--muted)">বিনামূল্যের · পৃথিবীর সবচেয়ে জনপ্রিয় কোড এডিটর</div>'
           f'<div id="vt3" class="abs o0" style="left:0;right:0;top:600px;display:flex;justify-content:center;gap:24px;align-items:center;font-size:48px;font-weight:700;color:var(--gold2)"><span style="width:80px;height:80px">{LOGO.replace("width=\"256\" height=\"256\"", "width=\"80\" height=\"80\"")}</span>জোছনা এখানেও চমৎকার চলে</div></div>')
    sc.show("#vt1", 0.3, "up", 0.7)
    sc.show("#vt2", c(118), "up")
    sc.show("#vt3", c(119), "pop")
    t_web = c(120) - 0.2
    sc.tl(f'tl.to("#vt",{{opacity:0,duration:0.35}},{t_web - 0.3:.3f});')
    # ডাউনলোড পাতা
    site = img("vscode_site.png")
    sc.add('<div id="vbw" class="o0">')
    browser_frame(sc, "va", f'<div style="inset:0;background:#202124"></div><img id="vsite" class="o0" src="{site}" style="left:0;top:0;width:100%;height:auto">')
    sc.add('</div>')
    sc.show("#vbw", t_web, "fade", 0.35)
    spans, _ = type_in(sc, "vty", "code.visualstudio.com", c(121) + 0.6, cps=9)
    sc.pre(f'document.getElementById("va").innerHTML = {spans!r};')
    sc.tl(f'tl.to("#vsite",{{opacity:1,duration:0.4}},{c(121) + 3.4:.3f});')
    sc.tl(f'tl.set("#va_caret",{{opacity:0}},{c(121) + 3.2:.3f});')
    X, Y = content_xy(1235, 26)
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{X - 8:.0f}px;top:{Y - 8:.0f}px;width:{358 * BSCALE + 16:.0f}px;height:{62 * BSCALE + 16:.0f}px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.3}},{{opacity:1,scale:1,duration:0.4}},{c(122):.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{c(123) - 0.3:.3f});')
    t_ord = c(123) - 0.2
    sc.tl(f'tl.to("#vbw",{{opacity:0,duration:0.35}},{t_ord - 0.2:.3f});')
    # সঠিক ক্রম
    box = lambda n, t, sub, col: (f'<div class="card" style="width:430px;height:250px;padding:28px;text-align:center;border-color:{col}">'  # noqa: E731
                                  f'<div style="width:70px;height:70px;margin:0 auto 14px;border-radius:50%;background:{col};color:#1a1405;display:grid;place-items:center;font-size:38px;font-weight:700">{n}</div>'
                                  f'<div style="font-size:38px;font-weight:700">{t}</div><div style="font-size:26px;color:var(--muted);margin-top:8px">{sub}</div></div>')
    sc.add('<div id="ord" class="abs o0" style="left:0;right:0;top:150px">'
           '<div style="text-align:center;font-size:56px;font-weight:700;margin-bottom:50px;color:var(--gold2)">⚠ সঠিক ক্রম</div>'
           '<div style="display:flex;justify-content:center;align-items:center;gap:40px">'
           + box("১", "VS Code ইনস্টল", "code.visualstudio.com", "#4c8dff") + '<div style="font-size:70px;color:var(--gold)">➜</div>'
           + box("২", "JosnaSetup চালান", "জোছনার ইনস্টলার", "#f2c14e") + '<div style="font-size:70px;color:var(--gold)">➜</div>'
           + box("✓", "এক্সটেনশন নিজেই বসে", "আলাদা কিছু করতে হয় না", "#3fb950")
           + '</div><div id="ord2" class="o0" style="margin:60px auto 0;width:1300px;text-align:center;font-size:40px;line-height:1.5;padding:26px;border-radius:20px;background:rgba(242,193,78,.12);border:1px solid rgba(242,193,78,.45)">'
           'জোছনা আগে ইনস্টল করেছেন? ↻ VS Code ইনস্টলের পর <b style="color:var(--gold2)">JosnaSetup আরেকবার চালান</b></div></div>')
    sc.show("#ord", t_ord, "up")
    sc.show("#ord2", c(125), "up")
    t_vs = c(127) + 0.2
    sc.tl(f'tl.to("#ord",{{opacity:0,duration:0.35}},{t_vs - 0.4:.3f});')
    vscode_mock(sc, t_vs)
    # এক্সটেনশন আইকন (জানালার পিক্সেল থেকে ভিডিওর পিক্সেলে)
    ex_x, ex_y = 200 + 38, 62 + 44 + 4 * 76 + 38
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{ex_x - 40}px;top:{ex_y - 40}px;width:80px;height:80px;border-radius:14px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.4}},{{opacity:1,scale:1,duration:0.4}},{c(129) + 1.5:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{c(130) + 1.2:.3f});')
    sc.add(f'<div class="lbwrap" style="left:{ex_x + 60}px;top:{ex_y}px;transform:translateY(-50%)"><div id="exl" class="lb">Extensions<small>চারটা ছোট বর্গ</small></div></div>')
    sc.tl(f'tl.fromTo("#exl",{{opacity:0,x:-20}},{{opacity:1,x:0,duration:0.4}},{c(129) + 1.7:.3f});')
    sc.tl(f'tl.to("#exl",{{opacity:0,duration:0.3}},{c(130) + 1.2:.3f});')
    sc.tl(f'tl.set("#va4",{{color:"#ffffff"}},{c(130) + 0.9:.3f});')
    sc.tl(f'tl.to("#vext",{{opacity:1,duration:0.25}},{c(130) + 0.9:.3f});')
    sc.keycap("Ctrl+Shift+X", c(130) + 2.2, c(131), x=1150, y=500)
    spans, t_end = type_in(sc, "vs_q", "Josna", c(131) + 0.4, cps=7)
    sc.pre(f'document.getElementById("vsearch").innerHTML = {spans!r};')
    sc.tl(f'tl.set("#vsph",{{opacity:0}},{c(131) + 0.4:.3f});')
    sc.show("#vres", c(131) + 1.4, "up", 0.4)
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{200 + 76 + 10}px;top:{62 + 44 + 120}px;width:450px;height:36px;border-radius:8px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.2}},{{opacity:1,scale:1,duration:0.4}},{c(132) + 2.4:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{c(134):.3f});')
    callout(sc, "✓ Installed — সব প্রস্তুত", c(133) - 0.4, c(134) + 0.2, x=1180, y=420, kind="pop")
    # নতুন ফাইল
    sc.tl(f'tl.to("#vext",{{opacity:0,duration:0.25}},{c(134) + 0.3:.3f});')
    sc.tl(f'tl.set("#va4",{{color:"#858585"}},{c(134) + 0.3:.3f});')
    sc.tl(f'tl.set("#va0",{{color:"#ffffff"}},{c(134) + 0.3:.3f});')
    sc.show("#vfm", c(135) + 0.3, "fade", 0.2, hide=c(135) + 2.0)
    sc.show("#vname", c(135) + 2.1, "fade", 0.2, hide=c(136) - 0.1)
    spans, _ = type_in(sc, "vn", "হিসাব.jn", c(135) + 2.6, cps=6)
    sc.pre(f'document.getElementById("vnamet").innerHTML = {spans!r};')
    sc.show("#vexpfile", c(136), "fade", 0.3)
    sc.show("#vexpfile2", c(136), "fade", 0.3)
    sc.show("#vtab", c(136), "fade", 0.3)
    sc.tl(f'tl.to("#vwel",{{opacity:0,duration:0.3}},{c(136):.3f});')
    sc.pre(f'document.getElementById("vlang").textContent = "জোছনা";')
    hid = sc.uid("hl")
    sc.add(f'<div id="{hid}" class="hl" style="left:{200 + 76 + 28 + 8}px;top:{62 + 44 + 74}px;width:200px;height:50px;border-radius:8px"></div>')
    sc.tl(f'tl.fromTo("#{hid}",{{opacity:0,scale:1.2}},{{opacity:1,scale:1,duration:0.4}},{c(136) + 0.6:.3f});')
    sc.tl(f'tl.to("#{hid}",{{opacity:0,duration:0.3}},{c(137):.3f});')
    # কোড লেখা
    line1, t1 = type_in(sc, "vl1", 'দেখাও("আসসালামু আলাইকুম!")', c(137) + 1.6, cps=12)
    line2, t2 = type_in(sc, "vl2", "দেখাও(নমা)", c(138), cps=10)
    code_html = (f'<div style="display:flex"><span style="width:110px;text-align:right;padding-right:30px;color:#6e7681">1</span><span>{line1}</span></div>'
                 f'<div style="display:flex"><span style="width:110px;text-align:right;padding-right:30px;color:#6e7681">2</span><span id="vl2w" style="text-decoration:underline wavy transparent">{line2}</span></div>')
    sc.pre(f'document.getElementById("vcode").innerHTML = {code_html!r};')
    sc.show("#vcode", c(137), "fade", 0.2)
    sc.show("#vsug", c(137) + 0.6, "fade", 0.2, hide=c(137) + 1.6)
    sc.add(f'<div id="vsq" class="abs o0" style="left:{200 + 546 + 140 + 110}px;top:{62 + 46 + 18 + 51 * 2 + 44}px;width:260px;height:6px;background:repeating-linear-gradient(135deg,#f14c4c 0 6px,transparent 6px 12px);z-index:300"></div>')
    sc.show("#vsq", t2 + 0.3, "fade", 0.2)
    sc.keycap("F5", c(139), c(140), x=1300, y=450)
    sc.show("#vpanel", c(139) + 0.6, "up", 0.4)
    sc.show("#vo1", c(140), "fade", 0.2)
    sc.show("#vo2", c(140) + 0.4, "fade", 0.2)
    sc.show("#vtbl", c(141), "up", 0.4)
    cursor(sc, [(c(129) + 1.2, ex_x, ex_y, 0), (c(130) + 0.8, ex_x, ex_y, 1), (c(131) + 0.2, 200 + 76 + 200, 62 + 44 + 60, 1),
                (c(135) + 0.2, 200 + 40, 62 + 22, 1), (c(135) + 1.8, 200 + 120, 62 + 44 + 60, 1)], start_xy=(1200, 600))
    return sc.write()


# ───────────────────────── দৃশ্য ১০: ব্রাউজারে ─────────────────────────
def s10():
    sc = Scene(10)
    sc.badge("ইনস্টল ছাড়াই ব্রাউজারে", "বোনাস")
    c = sc.cap
    hero = img("site_hero.png")
    t_clip = c(144) + 1.0
    d1 = ffprobe_duration(os.path.join(CLIPS_SRC, "site_try.mp4"))
    try_src = fit_lead("site_try", "s10_try", min(d1, c(145) + 0.6 - t_clip), 0.0)
    t_res = t_clip + min(d1, c(145) + 0.6 - t_clip)
    res_src = fit_lead("site_try_result", "s10_res", sc.dur - t_res, 0.0, mode="hold")
    inner = (f'<img src="{hero}" style="left:0;top:0;width:100%;height:auto">'
             f'<video class="clip" src="{try_src}" data-start="{t_clip:.3f}" data-duration="{t_res - t_clip:.3f}" muted style="left:0;top:0;width:100%;height:auto"></video>'
             f'<video class="clip" src="{res_src}" data-start="{t_res:.3f}" data-duration="{sc.dur - t_res:.3f}" muted style="left:0;top:0;width:100%;height:auto"></video>')
    browser_frame(sc, "bt", inner, "জোছনা — বাংলায় প্রোগ্রামিং")
    sc.pre('document.getElementById("bt").textContent = "josna.pages.dev";')
    sc.tl('tl.set("#bt_caret",{opacity:0},0);')
    callout(sc, "💻 Mac · 📱 মোবাইল · যেকোনো ব্রাউজার", c(142), c(144), x=960, y=640, kind="pop")
    callout(sc, "✓ চালাও চাপলেই চলে — মোবাইল থেকেও", c(145) + 0.8, sc.dur - 0.3, x=960, y=150, kind="pop")
    return sc.write()


# ───────────────────────── দৃশ্য ১১: শেষ ─────────────────────────
def s11():
    sc = Scene(11)
    c = sc.cap
    sc.add('<div id="sum" class="abs" style="left:0;top:0;width:1920px;height:1080px">'
           '<div id="sh" class="abs title o0" style="left:300px;top:120px;font-size:72px">আজ যা শিখলাম</div>')
    items = [(147, "josna.pages.dev থেকে ডাউনলোড"), (147, "JosnaSetup দিয়ে ইনস্টল"), (148, "জোছনা এডিটরে প্রথম কোড"),
             (148, "বই পড়ে পড়ে অনুশীলন"), (149, "ভিজ্যুয়াল স্টুডিও কোডে জোছনা")]
    offs = {147: [0.0, 2.6], 148: [0.0, 2.2], 149: [0.0]}
    used = {}
    for k, (ci, txt) in enumerate(items):
        j = used.get(ci, 0)
        used[ci] = j + 1
        t = c(ci) + offs[ci][j]
        iid = sc.uid("su")
        sc.add(f'<div id="{iid}" class="abs card o0" style="left:300px;top:{250 + k * 118}px;width:1100px;height:96px;display:flex;align-items:center;gap:26px;padding:0 30px">'
               f'<span style="width:56px;height:56px;border-radius:50%;background:#3fb950;color:#04140a;display:grid;place-items:center;font-size:34px;font-weight:700">✓</span>'
               f'<span style="font-size:42px;font-weight:600">{txt}</span></div>')
        sc.show(f"#{iid}", t, "left", 0.5)
    sc.add('<div id="tip" class="abs o0" style="left:300px;top:870px;font-size:40px;color:var(--gold2);font-weight:600">প্রতিদিন অল্প অল্প অনুশীলন · ভুলই নতুন শিক্ষা</div></div>')
    sc.show("#sh", 0.2, "up")
    sc.show("#tip", c(150), "up")
    t_end = c(152) - 0.3
    sc.tl(f'tl.to("#sum",{{opacity:0,duration:0.4}},{t_end - 0.4:.3f});')
    sc.add(f'<div id="moon2" class="abs o0" style="left:780px;top:40px;width:360px;height:360px">{MOON}</div>'
           '<div id="e1" class="abs title o0" style="left:0;right:0;top:420px;text-align:center;font-size:130px;line-height:1.3">জোছনা</div>'
           '<div id="e2" class="abs o0" style="left:0;right:0;top:640px;text-align:center;font-size:58px;font-weight:700;color:var(--gold2)">josna.pages.dev</div>'
           '<div id="e3" class="abs o0" style="left:0;right:0;top:740px;text-align:center;font-size:40px;color:var(--muted)">✉ jeyaulhoque7654@gmail.com</div>'
           '<div id="e4" class="abs o0" style="left:0;right:0;top:820px;text-align:center;font-size:44px;font-weight:600">নিজের ভাষায় প্রোগ্রামিং শুরু হোক আজ থেকেই</div>')
    sc.tl(f'tl.fromTo("#moon2",{{opacity:0,scale:0.6}},{{opacity:1,scale:1,duration:1.2,ease:"power3.out"}},{t_end:.3f});')
    sc.show("#e1", t_end + 0.3, "up", 0.8)
    sc.show("#e2", c(152) + 1.5, "pop")
    sc.show("#e3", c(153), "up")
    return sc.write()


ALL = {1: s01, 2: s02, 3: s03, 4: s04, 5: s05, 6: s06, 7: s07, 8: s08, 9: s09, 10: s10, 11: s11}

if __name__ == "__main__":
    os.makedirs(os.path.join(HF, "compositions"), exist_ok=True)
    os.makedirs(os.path.join(HF, "assets", "clips"), exist_ok=True)
    which = [int(a) for a in sys.argv[1:]] or list(ALL)
    for n in which:
        p = ALL[n]()
        print("লেখা হলো:", os.path.relpath(p, HF))
