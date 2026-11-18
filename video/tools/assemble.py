"""শেষ ধাপ: ১১টি দৃশ্য জোড়া লাগানো + ভয়েস (আওয়াজ ইউটিউবের মাপে) + বাংলা সাবটাইটেল (.srt)

ফল: video/output/জোছনা_ইনস্টল_থেকে_প্রথম_কোড.mp4  আর  .srt
"""
import json
import os
import subprocess

VIDEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REN = os.path.join(VIDEO, "hf", "renders")
OUT = os.path.join(VIDEO, "output")
NAME = "জোছনা_ইনস্টল_থেকে_প্রথম_কোড"
os.makedirs(OUT, exist_ok=True)
timing = json.load(open(os.path.join(VIDEO, "timing.json"), encoding="utf-8"))


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout)


# ১. প্রতিটি দৃশ্যকে ঠিক তার নির্ধারিত দৈর্ঘ্যে কেটে একই রূপে আনা (ভয়েসের সাথে মিল যেন না সরে)
parts = []
for sc in timing["scenes"]:
    src = os.path.join(REN, f"s{sc['id']:02d}.mp4")
    want = sc["end"] - sc["start"]
    norm = os.path.join(REN, f"n{sc['id']:02d}.mp4")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-vf",
                    f"fps=30,tpad=stop_mode=clone:stop_duration=1,format=yuv420p", "-t", f"{want:.3f}", "-an",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p", norm], check=True)
    parts.append(norm)
    print(f"দৃশ্য {sc['id']:>2}: {dur(src):6.2f} → {want:6.2f} সে")

lst = os.path.join(REN, "concat.txt")
with open(lst, "w", encoding="utf-8") as fh:
    for p in parts:
        fh.write(f"file '{p.replace(os.sep, '/')}'\n")
silent = os.path.join(REN, "all_silent.mp4")
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)

# ২. ভয়েস: আওয়াজ -১৪ LUFS (ইউটিউবের মাপ), শুরু ঠিক ০ তে, শেষে নীরবতা দিয়ে ভিডিওর সমান
total = dur(silent)
final = os.path.join(OUT, NAME + ".mp4")
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", silent, "-i", os.path.join(VIDEO, "voice.mp3"),
                "-filter_complex", f"[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:{total:.3f}[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                "-metadata", "title=জোছনা প্রোগ্রামিং: ইনস্টল থেকে প্রথম কোড", "-metadata", "artist=জিয়াউল হক", final], check=True)


# ৩. বাংলা সাবটাইটেল
def ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


caps = timing["captions"]
with open(os.path.join(OUT, NAME + ".srt"), "w", encoding="utf-8-sig", newline="\r\n") as fh:
    for k, c in enumerate(caps, start=1):
        end = min(c["end"] + 0.12, caps[k]["start"] - 0.04) if k < len(caps) else c["end"] + 0.5
        fh.write(f"{k}\n{ts(c['start'])} --> {ts(end)}\n{c['text']}\n\n")

print(f"তৈরি: {final}  ({total / 60:.1f} মিনিট, {os.path.getsize(final) / 1024 / 1024:.0f} MB)")
