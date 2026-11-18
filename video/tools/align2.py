"""স্ক্রিপ্টের প্রতিটি বাক্য আর ক্যাপশনের টুকরো ভয়েসের কোন সময়ে, তা বের করা।

Whisper (small, বাংলা) কথাকে রোমান হরফে লেখে, শব্দ ধরে ধরে সময়সহ (whisper_words.json)।
স্ক্রিপ্টের বাংলা লেখা আর Whisper এর রোমান লেখা — দুটোকেই শুধু ব্যঞ্জনবর্ণের "কঙ্কালে" এনে
(যেমন "কম্পিউটার" → kmptr, "komputere" → kmptr) অক্ষর ধরে মেলানো হয়।
ফল: timing.json — দৃশ্য, বাক্য আর ক্যাপশন, সেকেন্ডে।
"""
import difflib
import json
import re
import sys

HERE = sys.argv[1] if len(sys.argv) > 1 else "."
DURATION = float(sys.argv[2]) if len(sys.argv) > 2 else 545.071

BN = {
    "ক": "k", "খ": "k", "গ": "g", "ঘ": "g", "ঙ": "n", "চ": "c", "ছ": "c", "জ": "j", "ঝ": "j", "ঞ": "n",
    "ট": "t", "ঠ": "t", "ড": "d", "ঢ": "d", "ণ": "n", "ত": "t", "থ": "t", "দ": "d", "ধ": "d", "ন": "n",
    "প": "p", "ফ": "p", "ব": "b", "ভ": "b", "ম": "m", "য": "j", "র": "r", "ল": "l", "শ": "s", "ষ": "s",
    "স": "s", "ড়": "r", "ঢ়": "r", "ৎ": "t", "ং": "n",
}


def skel_bn(word: str) -> str:
    out = []
    for ch in word:
        if ch in BN:
            out.append(BN[ch])
        elif "a" <= ch.lower() <= "z":
            out.append(ch.lower())
    s = "".join(out)
    return skel_latin(s) if re.search(r"[a-z]", "".join(c for c in word if c.isascii())) else s


def skel_latin(word: str) -> str:
    w = word.lower()
    for a, b in (("ch", "c"), ("sh", "s"), ("ph", "p"), ("th", "t"), ("dh", "d"), ("kh", "k"), ("gh", "g"), ("bh", "b")):
        w = w.replace(a, b)
    w = w.replace("f", "p").replace("v", "b").replace("z", "j").replace("q", "k").replace("x", "ks")
    return re.sub(r"[^bcdgjklmnprst]", "", w)


md = open(HERE + "/voiceover_scenes.md", encoding="utf-8").read()
scenes = []
for block in re.split(r"(?m)^## ", md)[1:]:
    title = block.split("\n", 1)[0].strip()
    m = re.search(r"\*\*ভয়েস:\*\*\n(.*?)(?=\n## |\Z)", block, re.S)
    if m:
        scenes.append({"title": title, "text": m.group(1).strip()})

# ক্যাপশনের টুকরো: বাক্য, লম্বা হলে কমা/ড্যাশে ভাগ (সর্বোচ্চ ~৭০ অক্ষর)
chunks = []
for si, sc in enumerate(scenes):
    for para in sc["text"].split("\n"):
        for sent in re.findall(r"[^।?!]+[।?!]*", para.strip()):
            sent = sent.strip()
            if not sent:
                continue
            parts = [sent]
            if len(sent) > 70:
                parts, cur = [], ""
                for piece in re.split(r"(?<=[,—:])\s+", sent):
                    if cur and len(cur) + len(piece) > 70:
                        parts.append(cur.strip()); cur = piece
                    else:
                        cur = (cur + " " + piece).strip()
                if cur:
                    parts.append(cur.strip())
            for k, p in enumerate(parts):
                chunks.append({"scene": si, "text": p, "sentence_start": k == 0})

# স্ক্রিপ্টের কঙ্কাল, প্রতিটি অক্ষর কোন টুকরোর
S, owner = [], []
for ci, ch in enumerate(chunks):
    for w in re.findall(r"[\wঀ-৿]+", ch["text"]):
        for c in skel_bn(w):
            S.append(c); owner.append(ci)
# Whisper এর কঙ্কাল, প্রতিটি অক্ষরের সময়
words = json.load(open(HERE + "/whisper_words.json", encoding="utf-8"))["transcription"]
T, ttime = [], []
for w in words:
    sk = skel_latin(w["text"])
    a, b = w["offsets"]["from"] / 1000, w["offsets"]["to"] / 1000
    for i, c in enumerate(sk):
        T.append(c); ttime.append(a + (b - a) * (i + 0.5) / max(1, len(sk)))
sm = difflib.SequenceMatcher(None, "".join(S), "".join(T), autojunk=False)
match = [None] * len(S)
for blk in sm.get_matching_blocks():
    for k in range(blk.size):
        match[blk.a + k] = ttime[blk.b + k]
matched = sum(1 for m in match if m is not None)

# প্রতিটি টুকরোর শুরু: তার প্রথম মেলানো অক্ষর থেকে (আগের অমিল অক্ষরের জন্য একটু পিছিয়ে)
CHAR = 0.085
starts = []
for ci in range(len(chunks)):
    idx = [i for i, o in enumerate(owner) if o == ci]
    t = None
    for n, i in enumerate(idx):
        if match[i] is not None:
            t = match[i] - n * CHAR - 0.05
            break
    starts.append(t)
# ফাঁক থাকলে আগে-পরের মাঝে ভাগ করে বসানো, আর ক্রম ঠিক রাখা
for i in range(len(starts)):
    if starts[i] is None:
        j = i + 1
        while j < len(starts) and starts[j] is None:
            j += 1
        a = starts[i - 1] if i else 0.0
        b = starts[j] if j < len(starts) else DURATION
        for k in range(i, j):
            starts[k] = a + (b - a) * (k - i + 1) / (j - i + 1)
for i in range(1, len(starts)):
    if starts[i] <= starts[i - 1] + 0.4:
        starts[i] = starts[i - 1] + 0.4
starts[0] = max(0.0, min(starts[0], 0.3))

# শেষ সময়: পরের টুকরোর শুরুর আগের বিরতির শুরুতে
pauses = []
cur = None
for line in open(HERE + "/silences.txt", encoding="utf-8-sig"):
    line = line.strip()
    if line.startswith("silence_start"):
        cur = float(line.split(":")[1])
    elif line.startswith("silence_end") and cur is not None:
        pauses.append((cur, float(line.split(":")[1].split("|")[0]))); cur = None
for i, ch in enumerate(chunks):
    ch["start"] = round(starts[i], 2)
    nxt = starts[i + 1] if i + 1 < len(starts) else DURATION
    end = nxt - 0.05
    for a, b in pauses:
        if ch["start"] + 0.5 < a < nxt and nxt - a < 1.6:
            end = a + 0.1
    ch["end"] = round(min(end, nxt), 2)
    # পরের টুকরো শুরু ঠিক বিরতির শেষে
for i in range(1, len(chunks)):
    for a, b in pauses:
        if abs(b - chunks[i]["start"]) < 0.6 and b > chunks[i - 1]["end"]:
            chunks[i]["start"] = round(b - 0.05, 2)
            break

out_scenes = []
for si, sc in enumerate(scenes):
    cs = [c for c in chunks if c["scene"] == si]
    out_scenes.append({"id": si + 1, "title": sc["title"], "voice_start": cs[0]["start"], "voice_end": cs[-1]["end"]})
for i, sc in enumerate(out_scenes):
    sc["start"] = 0.0 if i == 0 else round(max(out_scenes[i - 1]["voice_end"], sc["voice_start"] - 0.6), 2)
for i, sc in enumerate(out_scenes):
    sc["end"] = out_scenes[i + 1]["start"] if i + 1 < len(out_scenes) else round(DURATION + 2.0, 2)

json.dump({"duration": DURATION, "scenes": out_scenes, "captions": chunks}, open(HERE + "/timing.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"মিলেছে {matched}/{len(S)} অক্ষর ({100 * matched / len(S):.0f}%), টুকরো {len(chunks)}")
for sc in out_scenes:
    print(f"দৃশ্য {sc['id']:>2}: {sc['start']:7.2f} – {sc['end']:7.2f}  ({sc['end'] - sc['start']:5.1f} সে)")
