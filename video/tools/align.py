"""ভয়েসের সাথে স্ক্রিপ্ট মেলানো: প্রতিটি বাক্য কখন শুরু-শেষ, আর প্রতিটি দৃশ্যের সময়।

পদ্ধতি: ElevenLabs বাক্যের শেষে থামে। FFmpeg এর silencedetect থেকে পাওয়া বিরতিগুলোর
মধ্যে থেকে, বাক্যের দৈর্ঘ্য (অক্ষর সংখ্যা) অনুযায়ী সবচেয়ে মানানসই বিরতিগুলো বেছে নেওয়া
(ডায়নামিক প্রোগ্রামিং)। ফল: timing.json
"""
import json
import re
import sys

HERE = sys.argv[1] if len(sys.argv) > 1 else "."
SCENES_MD = HERE + "/voiceover_scenes.md"
SIL = HERE + "/silences.txt"
DURATION = float(sys.argv[2]) if len(sys.argv) > 2 else 545.071

md = open(SCENES_MD, encoding="utf-8").read()
scenes = []
for block in re.split(r"(?m)^## ", md)[1:]:
    title = block.split("\n", 1)[0].strip()
    m = re.search(r"\*\*ভয়েস:\*\*\n(.*?)(?=\n## |\Z)", block, re.S)
    if m:
        scenes.append({"title": title, "text": m.group(1).strip()})

# বাক্যে ভাগ
sents = []
for si, sc in enumerate(scenes):
    for para in sc["text"].split("\n"):
        para = para.strip()
        if not para:
            continue
        for s in re.findall(r"[^।?!]+[।?!]*", para):
            s = s.strip()
            if s:
                sents.append({"scene": si, "text": s})

# বিরতি
pauses = []
cur = None
for line in open(SIL, encoding="utf-8-sig"):
    line = line.strip()
    if line.startswith("silence_start"):
        cur = float(line.split(":")[1])
    elif line.startswith("silence_end") and cur is not None:
        end = float(line.split(":")[1].split("|")[0])
        pauses.append((cur, end))
        cur = None
speech_start = pauses[0][1] if pauses and pauses[0][0] < 0.3 else 0.0
speech_end = pauses[-1][0] if pauses and pauses[-1][1] > DURATION - 0.3 else DURATION
inner = [p for p in pauses if p[0] > speech_start + 0.2 and p[1] < speech_end - 0.2]


def weight(s):
    return len(re.sub(r"\s", "", s)) + 6  # প্রতিটি বাক্যে একটু স্থির সময়ও লাগে


W = [weight(s["text"]) for s in sents]
total_w = sum(W)
pause_total = 0.0  # বাক্যের ভিতরের বিরতিও কথার অংশ ধরা হয়
rate = (speech_end - speech_start) / total_w
S, P = len(sents), len(inner)
INF = float("inf")
# best[k][j]: প্রথম k টি বাক্য শেষ, k-তম বাক্যের শেষ সীমানা = বিরতি j
best = [[INF] * P for _ in range(S)]
prev = [[-1] * P for _ in range(S)]


def cost(start, end, w, pause_len):
    exp = w * rate
    d = end - start
    return ((d - exp) ** 2) / max(exp, 0.5) - 0.6 * min(pause_len, 1.2)


for j in range(P):
    best[0][j] = cost(speech_start, inner[j][0], W[0], inner[j][1] - inner[j][0])
for k in range(1, S - 1):
    for j in range(P):
        bj, bi = INF, -1
        for i in range(j):
            if best[k - 1][i] == INF:
                continue
            c = best[k - 1][i] + cost(inner[i][1], inner[j][0], W[k], inner[j][1] - inner[j][0])
            if c < bj:
                bj, bi = c, i
        best[k][j], prev[k][j] = bj, bi
# শেষ বাক্য
bj, bi = INF, -1
for i in range(P):
    if best[S - 2][i] == INF:
        continue
    c = best[S - 2][i] + cost(inner[i][1], speech_end, W[S - 1], 0)
    if c < bj:
        bj, bi = c, i
bounds = [bi]
for k in range(S - 2, 0, -1):
    bounds.append(prev[k][bounds[-1]])
bounds.reverse()

times = []
start = speech_start
for k in range(S):
    if k < S - 1:
        p = inner[bounds[k]]
        end = p[0]
        nxt = p[1]
    else:
        end, nxt = speech_end, speech_end
    times.append((round(start, 3), round(end, 3)))
    start = nxt
for s, (a, b) in zip(sents, times):
    s["start"], s["end"] = a, b

# দৃশ্যের সময়: প্রথম বাক্যের শুরু থেকে পরের দৃশ্যের প্রথম বাক্যের শুরু
out_scenes = []
for si, sc in enumerate(scenes):
    ss = [s for s in sents if s["scene"] == si]
    out_scenes.append({"id": si + 1, "title": sc["title"], "voice_start": ss[0]["start"], "voice_end": ss[-1]["end"]})
for i, sc in enumerate(out_scenes):
    sc["start"] = 0.0 if i == 0 else round((out_scenes[i - 1]["voice_end"] + sc["voice_start"]) / 2, 3)
for i, sc in enumerate(out_scenes):
    sc["end"] = round(out_scenes[i + 1]["start"], 3) if i + 1 < len(out_scenes) else round(DURATION + 1.5, 3)

json.dump({"duration": DURATION, "scenes": out_scenes, "sentences": sents}, open(HERE + "/timing.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"{S} বাক্য, {P} বিরতি, গতি {1 / rate:.1f} অক্ষর/সে")
for sc in out_scenes:
    print(f"দৃশ্য {sc['id']:>2}: {sc['start']:7.2f} – {sc['end']:7.2f}  ({sc['end'] - sc['start']:.1f} সে)  {sc['title'][:30]}")
