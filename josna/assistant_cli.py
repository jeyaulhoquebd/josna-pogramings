"""টার্মিনাল আর VS Code থেকে এআই সহকারী:  josna সহকারী  (বা josna ai)

--json অবস্থাটা VS Code এক্সটেনশন ব্যবহার করে, তাই এর ঘর আর লাইনের আকার বদলানো যাবে না:
stdin থেকে একটি JSON অবজেক্ট {mode, code, error, question, name, messages, image?}, উত্তরে প্রতি লাইনে একটি JSON:
{"type":"delta","text"} …, তারপর {"type":"done","text","ai","by","note"} অথবা {"type":"error","message"}।
"""

from __future__ import annotations

import json
import os
import sys

from . import ai_providers, assistant
from .ai_providers import AIError
from .keywords import normalize_word

_HELP = """ব্যবহার:
  josna সহকারী "প্রশ্ন"          একটি প্রশ্ন; উত্তর আসতে আসতে দেখায়
  josna সহকারী                   কথোপকথন (/মোছো = নতুন করে শুরু, /বের = বন্ধ)
      --ফাইল কোড.jn  (--file)      ফাইলের কোডসহ প্রশ্ন
      --ছবি ছবি.png  (--image)     ছবিসহ প্রশ্ন
      --status  (--অবস্থা)         কোন সেবা চালু আছে
      --json                       প্রোগ্রাম থেকে ডাকার জন্য (stdin এ JSON)"""
_KEY_HINT = "চাবি রাখতে  josna এডিটর  চালিয়ে সহকারীর ⚙ বোতাম চাপুন।"
_REQUEST_LIMIT = 12 * 1024 * 1024
_FILE_LIMIT = 200_000
_CLEAR = {"/মোছো", "/clear"}
_QUIT = {"/বের", "/exit", "/quit"}


class _Usage(Exception):
    pass


def _options(args) -> dict:
    """কমান্ডের অপশন আলাদা করা; বাকি সব শব্দ মিলে প্রশ্ন।"""
    names = {"--ফাইল": "file", "--file": "file", "--ছবি": "image", "--image": "image"}
    flags = {"--json": "json", "--status": "status", "--অবস্থা": "status",
             "--help": "help", "--সাহায্য": "help", "-h": "help"}
    names = {normalize_word(k): v for k, v in names.items()}
    flags = {normalize_word(k): v for k, v in flags.items()}
    out = {"file": "", "image": "", "json": False, "status": False, "help": False}
    words, rest = [], list(args)
    while rest:
        arg = rest.pop(0)
        option = normalize_word(arg)
        if option in names:
            if not rest:
                raise _Usage(f"{arg} এর পরে ফাইলের নাম দিন।")
            out[names[option]] = rest.pop(0)
        elif option in flags:
            out[flags[option]] = True
        elif arg.startswith("--"):
            raise _Usage(f"অচেনা অপশন: {arg}")
        else:
            words.append(arg)
    out["question"] = " ".join(words).strip()
    return out


def _read_code(path: str) -> str:
    if not path:
        return ""
    try:
        if os.path.getsize(path) > _FILE_LIMIT:
            raise _Usage("ফাইলটি বেশি বড়। ছোট ফাইল দিন।")
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        raise _Usage(f"ফাইলটি পড়া যায়নি: {path}") from None


def _status(as_json: bool) -> int:
    st = assistant.status()
    if as_json:
        print(json.dumps(st, ensure_ascii=False), flush=True)
        return 0
    pid = st.get("provider", "")
    if pid and assistant.usable(st):
        print(f"এআই সহকারী চালু আছে: {ai_providers.PROVIDERS[pid]['name']} ({st.get('model', '')})")
    else:
        print("এআই সহকারী চালু নেই।")
        print(_KEY_HINT)
    return 0


def _answer(question: str, code: str, history: list, image=None) -> dict:
    """একটি উত্তর টার্মিনালে দেখাতে দেখাতে আনা। শেষের done ঘটনাটি ফেরত দেয়।"""
    done = {}
    events = assistant.stream("ask", code, question=question, messages=history, image=image)
    try:
        for event in events:
            if event["type"] == "delta":
                print(event["text"], end="", flush=True)
            else:
                done = event
    finally:
        events.close()
        print(flush=True)
    if done.get("note"):
        print(f"({done['note']})", file=sys.stderr, flush=True)
    return done


def _chat(path: str, image: str) -> int:
    """প্রশ্নের পর প্রশ্ন; আগের কথা মনে থাকে।"""
    if not assistant.usable(assistant.status()):
        print("এআই সহকারী চালু নেই।", file=sys.stderr)
        print(_KEY_HINT, file=sys.stderr)
        return 1
    if not sys.stdin.isatty() and hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
    print("জোছনা সহকারী। প্রশ্ন লিখে Enter চাপুন।   /মোছো = নতুন করে শুরু, /বের = বন্ধ")
    history = []
    while True:
        try:
            question = input("\nআপনি> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not question:
            continue
        command = normalize_word(question)
        if command in {normalize_word(c) for c in _QUIT}:
            return 0
        if command in {normalize_word(c) for c in _CLEAR}:
            history = []
            print("নতুন কথোপকথন শুরু হলো।")
            continue
        try:
            done = _answer(question, _read_code(path), history, image or None)
        except KeyboardInterrupt:
            print("\n(থামানো হলো)")
            continue
        except (AIError, _Usage) as e:
            print(e, file=sys.stderr)
            continue
        if done.get("ai"):
            image = ""  # ছবি একবারই যায়
            history += [{"role": "user", "text": question}, {"role": "assistant", "text": done["text"]}]
            history = history[-assistant.HISTORY_TURNS:]


def _emit(event: dict) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _json_mode() -> int:
    try:
        raw = sys.stdin.buffer.read(_REQUEST_LIMIT + 1)
        if len(raw) > _REQUEST_LIMIT:
            _emit({"type": "error", "message": "অনুরোধটি বেশি বড়।"})
            return 1
        try:
            request = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            request = None
        if not isinstance(request, dict):
            _emit({"type": "error", "message": "অনুরোধটি বোঝা যায়নি: একটি JSON অবজেক্ট দিন।"})
            return 1
        events = assistant.stream(**assistant.request_fields(request))
        try:
            for event in events:
                _emit(event)
        finally:
            events.close()
    except AIError as e:
        _emit({"type": "error", "message": str(e)})
        return 1
    except (BrokenPipeError, KeyboardInterrupt):
        return 1  # যে পড়ছিল সে আর নেই
    except Exception as e:  # যে পড়ছে সে JSON ছাড়া কিছু বোঝে না
        _emit({"type": "error", "message": f"অপ্রত্যাশিত সমস্যা হয়েছে: {e}"})
        return 1
    return 0


def main(args) -> int:
    try:
        options = _options(args)
        if options["help"]:
            print(_HELP)
            return 0
        if options["status"]:
            return _status(options["json"])
        if options["json"]:
            return _json_mode()
        code = _read_code(options["file"])
        if options["image"]:
            ai_providers.image_part(options["image"])  # প্রশ্ন নেওয়ার আগেই ছবিটা যাচাই
        if not options["question"]:
            return _chat(options["file"], options["image"])
        done = _answer(options["question"], code, [], options["image"] or None)
        if not done.get("ai"):
            print(_KEY_HINT, file=sys.stderr)
        return 0 if done.get("ai") else 1
    except _Usage as e:
        print(e, file=sys.stderr)
        print(_HELP, file=sys.stderr)
        return 2
    except AIError as e:
        print(e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n(থামানো হলো)")
        return 130
