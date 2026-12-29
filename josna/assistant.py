"""জোছনা এডিটরের এআই সহকারী: ভুল বুঝিয়ে বলে, ইঙ্গিত দেয় — পুরো সমাধান লিখে দেয় না।

ভিতরে Claude (Anthropic API)। দরকার:  pip install anthropic   আর একটি API চাবি:
  * ANTHROPIC_API_KEY পরিবেশ চলকে, অথবা `ant auth login`, অথবা
  * এডিটরের সেটিংসে দেওয়া চাবি (~/.josna/config.json এ শুধু এই কম্পিউটারে থাকে)

চাবি না থাকলেও সহকারী একেবারে চুপ থাকে না: জোছনার নিজের ব্যাখ্যা (josna ব্যাখ্যা) দেখায়।
"""

from __future__ import annotations

import json
import os

from .keywords import KEYWORDS

MODEL = "claude-opus-5-5"

_MODES = {
    "hint": "শিক্ষার্থী আটকে গেছে। পুরো সমাধান দেবে না। শুধু একটি বা দুটি ছোট ইঙ্গিত দাও, যাতে সে নিজে পরের ধাপটা ভাবতে পারে।",
    "error": "শিক্ষার্থীর প্রোগ্রামে ভুল হয়েছে। ভুলটা কী, কেন হলো, আর কোন লাইনে কী দেখতে হবে — সহজ ভাষায় বলো। "
             "পুরো ঠিক করা প্রোগ্রাম লিখবে না; দরকার হলে শুধু সংশ্লিষ্ট এক-দুই লাইন দেখাও।",
    "explain": "শিক্ষার্থী কোডটা বুঝতে চায়। কোডটা ধাপে ধাপে, লাইন ধরে সহজ বাংলায় বুঝিয়ে বলো।",
    "ask": "শিক্ষার্থী তার কোড নিয়ে একটা প্রশ্ন করেছে। প্রশ্নের উত্তর দাও। পুরো সমাধান চাইলে আগে নিজে চেষ্টা করতে উৎসাহ দাও, তারপর ইঙ্গিত দাও।",
}


def _system_prompt() -> str:
    pairs = [f"{bn} = {en}" for bn, en in KEYWORDS.items()
             if en.isidentifier() and not en.startswith("__") and len(bn) < 14][:70]
    return (
        "তুমি 'জোছনা' প্রোগ্রামিং ভাষার একজন ধৈর্যশীল শিক্ষক। জোছনা হলো বাংলা কিওয়ার্ডে লেখা পাইথন: "
        "লেখা হয় বাংলায়, ভিতরে পাইথনে রূপান্তর হয়ে চলে। শিক্ষার্থীরা নতুন, অনেকে স্কুলের ছাত্রছাত্রী।\n\n"
        "নিয়ম:\n"
        "- উত্তর দাও সহজ, শুদ্ধ, প্রমিত বাংলায়। ছোট বাক্য। কঠিন ইংরেজি শব্দ এড়িয়ে চলো।\n"
        "- কোড দেখালে জোছনায় লেখো (বাংলা কিওয়ার্ড, বাংলা অঙ্ক), পাইথনে নয়। কোড ```jn ব্লকে রাখো।\n"
        "- শেখানোই লক্ষ্য: নিজে থেকে পুরো প্রোগ্রাম বা পুরো সমাধান লিখে দেবে না।\n"
        "- উত্তর ছোট রাখো: সাধারণত ৩–৮ লাইন।\n\n"
        "জোছনার কিছু কিওয়ার্ড: " + ", ".join(pairs) + "। "
        "বিল্ট-ইন: দেখাও=print, ইনপুট=input, দৈর্ঘ্য=len, পরিসর=range, পূর্ণসংখ্যা=int, দশমিক=float, লেখা=str, "
        "তালিকা=list, অভিধান=dict। মেথড: .যোগকরো()=append, .ভাগকরো()=split, .পাও()=get।"
    )


def _config_path() -> str:
    base = os.environ.get("JOSNA_HOME") or os.path.join(os.path.expanduser("~"), ".josna")
    return os.path.join(base, "config.json")


def _saved_key() -> str:
    try:
        with open(_config_path(), encoding="utf-8") as fh:
            return str(json.load(fh).get("anthropic_api_key", ""))
    except (OSError, ValueError):
        return ""


def save_key(key: str) -> dict:
    """এডিটর থেকে দেওয়া API চাবি এই কম্পিউটারেই রাখা (খালি দিলে মুছে ফেলা)।"""
    path = _config_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    key = key.strip()
    if key:
        data["anthropic_api_key"] = key
    else:
        data.pop("anthropic_api_key", None)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # ফাইলটা তৈরিই হয় শুধু-নিজের-জন্য (0600) অনুমতিতে। আগে সাধারণ অনুমতিতে লিখে পরে chmod করা
    # হতো — মাঝের মুহূর্তে একই কম্পিউটারের অন্য ব্যবহারকারী চাবিটা পড়ে ফেলতে পারত।
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp, 0o600)  # ফাইলটা আগে থেকে থাকলে তার পুরনো অনুমতি ঠিক করা
    except OSError:
        pass
    os.replace(tmp, path)
    return status()


def status() -> dict:
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except ImportError:
        has_sdk = False
    source = ("env" if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
              else "saved" if _saved_key() else "")
    return {"sdk": has_sdk, "key": source, "model": MODEL}


def _client():
    import anthropic
    key = "" if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN") else _saved_key()
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


def _fallback(mode: str, error: str, name: str) -> str:
    """এআই ছাড়া: জোছনার নিজের ব্যাখ্যা থেকে যতটুকু বলা যায়।"""
    from .explain import EXPLAIN, find, render
    hit = find(name) if name else None
    if not hit and error:
        for en, info in EXPLAIN.items():
            if en in error or info["bn"] in error:
                hit = (en, info)
                break
    if hit:
        return render(*hit)
    if mode == "hint":
        return ("এআই সহকারী চালু নেই। নিজে চেষ্টার কিছু উপায়:\n"
                "• সমস্যাটা ছোট ছোট ধাপে ভাগ করুন, প্রতিটা ধাপ আলাদা লাইনে লিখুন।\n"
                "• মাঝে মাঝে দেখাও() দিয়ে চলকের মান দেখুন।\n"
                "• \"কোড চলার ছবি\" বা ডিবাগার (F10) দিয়ে ধাপে ধাপে দেখুন।")
    return "এআই সহকারী চালু নেই, আর এই ভুলের তৈরি ব্যাখ্যা পাওয়া যায়নি।"


def _setup_note(st: dict) -> str:
    if not st["sdk"]:
        return "এআই সহকারীর জন্য একবার চালান:  pip install anthropic"
    return "এআই সহকারীর জন্য সেটিংসে Anthropic API চাবি দিন (অথবা ANTHROPIC_API_KEY পরিবেশ চলক)।"


def _bangla_error(e) -> str:
    import anthropic
    if isinstance(e, anthropic.AuthenticationError):
        return "API চাবি ঠিক নেই। সেটিংসে সঠিক চাবি দিন।"
    if isinstance(e, anthropic.PermissionDeniedError):
        return "এই চাবি দিয়ে মডেলটি ব্যবহারের অনুমতি নেই।"
    if isinstance(e, anthropic.RateLimitError):
        return "এখন অনেক বেশি অনুরোধ যাচ্ছে। একটু পরে আবার চেষ্টা করুন।"
    if isinstance(e, anthropic.APIStatusError):
        return f"এআই সার্ভারের ত্রুটি ({e.status_code})। একটু পরে আবার চেষ্টা করুন।"
    if isinstance(e, anthropic.APIConnectionError):
        return "ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না।"
    return f"এআই থেকে উত্তর আনা যায়নি: {e}"


def ask(mode: str, code: str, error: str = "", question: str = "", name: str = "") -> dict:
    """{"text": উত্তর, "ai": এআই থেকে এসেছে কিনা, "note"?: চালু করার উপায়}"""
    mode = mode if mode in _MODES else "hint"
    st = status()
    if not st["sdk"] or (not st["key"] and not _has_cli_profile()):
        return {"text": _fallback(mode, error, name), "ai": False, "note": _setup_note(st)}
    parts = [_MODES[mode], "", "শিক্ষার্থীর কোড:", "```jn", code.strip() or "(খালি)", "```"]
    if error:
        parts += ["", "ভুলের বার্তা:", "```", error.strip(), "```"]
    if question:
        parts += ["", "শিক্ষার্থীর প্রশ্ন: " + question.strip()]
    try:
        import anthropic
        client = _client()
        # নিরাপত্তার কারণে মডেল উত্তর দিতে না চাইলে সার্ভার নিজেই অন্য মডেলে চেষ্টা করে
        msg = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=_system_prompt(),
            messages=[{"role": "user", "content": "\n".join(parts)}],
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except ImportError:
        return {"text": _fallback(mode, error, name), "ai": False, "note": _setup_note(st)}
    except anthropic.APIError as e:
        return {"text": _fallback(mode, error, name), "ai": False, "note": _bangla_error(e)}
    except anthropic.AnthropicError as e:  # চাবি বা সাইন-ইন খুঁজে পাওয়া যায়নি ইত্যাদি (APIError নয়)
        return {"text": _fallback(mode, error, name), "ai": False, "note": _bangla_error(e)}
    except TypeError:  # পুরনো anthropic প্যাকেজ output_config / fallbacks চেনে না
        return {"text": _fallback(mode, error, name), "ai": False,
                "note": "anthropic প্যাকেজটি পুরনো। হালনাগাদ করুন:  pip install -U anthropic"}
    if msg.stop_reason == "refusal":
        return {"text": "দুঃখিত, এই প্রশ্নের উত্তর দেওয়া যাচ্ছে না।", "ai": True}
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    return {"text": text or "উত্তর পাওয়া যায়নি।", "ai": True}


def _has_cli_profile() -> bool:
    """`ant auth login` করা থাকলে চাবি ছাড়াও SDK চলে।"""
    base = os.environ.get("ANTHROPIC_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".config", "anthropic")
    return os.path.isdir(base) and any(os.scandir(base))
