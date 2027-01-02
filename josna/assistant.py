"""জোছনা এডিটরের এআই সহকারী: ভুল বুঝিয়ে বলে, ইঙ্গিত দেয় — পুরো সমাধান লিখে দেয় না।

সেটিংসে যে সেবা বাছা আছে সেটা দিয়ে চলে: Gemini, Groq, OpenRouter (ফ্রি চাবি), নিজের কম্পিউটারের Ollama,
Claude, Grok, OpenAI … (তালিকা আর চাবির নিয়ম: ai_providers.py)। শুধু Claude এর জন্য লাগে:  pip install anthropic

চাবি না থাকলেও সহকারী একেবারে চুপ থাকে না: জোছনার নিজের ব্যাখ্যা (josna ব্যাখ্যা) দেখায়।
"""

from __future__ import annotations

import base64
import os

from . import ai_providers
from .ai_providers import AIError
from .keywords import KEYWORDS

MODEL = ai_providers.PROVIDERS["anthropic"]["model"]
# যে মডেলগুলো effort আর fallbacks বোঝে; তালিকার বাইরের (পুরনো বা ছোট) মডেলে এগুলো ছাড়াই পাঠানো হয়
_FULL_REQUEST = {MODEL, "claude-opus-5-6", "claude-opus-5", "claude-sonnet-5-6", "claude-sonnet-5-5", "claude-fable-5-2"}

_MODES = {
    "hint": "শিক্ষার্থী আটকে গেছে। পুরো সমাধান দেবে না। শুধু একটি বা দুটি ছোট ইঙ্গিত দাও, যাতে সে নিজে পরের ধাপটা ভাবতে পারে।",
    "error": "শিক্ষার্থীর প্রোগ্রামে ভুল হয়েছে। ভুলটা কী, কেন হলো, আর কোন লাইনে কী দেখতে হবে — সহজ ভাষায় বলো। "
             "পুরো ঠিক করা প্রোগ্রাম লিখবে না; দরকার হলে শুধু সংশ্লিষ্ট এক-দুই লাইন দেখাও।",
    "explain": "শিক্ষার্থী কোডটা বুঝতে চায়। কোডটা ধাপে ধাপে, লাইন ধরে সহজ বাংলায় বুঝিয়ে বলো।",
    "ask": "শিক্ষার্থী তার কোড নিয়ে একটা প্রশ্ন করেছে। প্রশ্নের উত্তর দাও। পুরো সমাধান চাইলে আগে নিজে চেষ্টা করতে উৎসাহ দাও, তারপর ইঙ্গিত দাও।",
}

# আগের কথা কতটুকু পাঠানো হবে
HISTORY_TURNS = 12
HISTORY_CHARS = 40000
_NO_ANSWER = "উত্তর পাওয়া যায়নি।"
_REFUSAL = "দুঃখিত, এই প্রশ্নের উত্তর দেওয়া যাচ্ছে না।"
_OLD_SDK = "anthropic প্যাকেজটি পুরনো। হালনাগাদ করুন:  pip install -U anthropic"
_BROKEN = "উত্তর মাঝপথে থেমে গেছে। যতটুকু এসেছে রাখা হলো।"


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


def _saved_key() -> str:
    return ai_providers.saved_key("anthropic")


def save_key(key: str, provider: str = "anthropic") -> dict:
    """এডিটর থেকে দেওয়া API চাবি এই কম্পিউটারেই রাখা (খালি দিলে মুছে ফেলা), আর সেবাটি বেছে নেওয়া।"""
    ai_providers.configure(provider, key=key)
    return status()


def status() -> dict:
    """এখন কোন সেবা চলছে আর কোনগুলো আছে। চাবি নিজে কখনও এতে থাকে না।"""
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except ImportError:
        has_sdk = False
    pid = ai_providers.active() or ("anthropic" if has_sdk and _has_cli_profile() else "")
    return {"provider": pid, "sdk": has_sdk, "key": ai_providers.key_of(pid)[1] if pid else "",
            "ready": bool(pid) and (ai_providers.ready(pid) or (pid == "anthropic" and _has_cli_profile())),
            "model": ai_providers.model_of(pid) if pid else "", "providers": ai_providers.describe()}


def models(provider: str) -> list:
    """সেবাটির মডেলের তালিকা; একই সাথে চাবিটা ঠিক আছে কিনা তার যাচাই। সমস্যা হলে AIError।"""
    if provider != "anthropic":
        return ai_providers.models(provider)
    try:
        import anthropic
    except ImportError:
        raise AIError("Claude এর জন্য একবার চালান:  pip install anthropic", "setup") from None
    try:
        return [m.id for m in _client().models.list(limit=100)]
    except (anthropic.AnthropicError, TypeError) as e:
        raise AIError(_bangla_error(e), "key") from None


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
    if not error:
        return "এআই সহকারী চালু নেই, তাই এই প্রশ্নের উত্তর দেওয়া যাচ্ছে না।"
    return "এআই সহকারী চালু নেই, আর এই ভুলের তৈরি ব্যাখ্যা পাওয়া যায়নি।"


def _setup_note(st: dict) -> str:
    pid = st.get("provider", "anthropic")
    if not pid:
        return "এআই সহকারী চালু করতে সেটিংসে একটা চাবি দিন। Gemini, Groq আর OpenRouter এ ফ্রি চাবি পাওয়া যায়।"
    if pid == "anthropic" and not st["sdk"]:
        return "Claude এর জন্য একবার চালান:  pip install anthropic  (অথবা সেটিংসে ফ্রি চাবির Gemini, Groq বা OpenRouter নিন)"
    if pid == "custom":
        return "সেটিংসে সেবাটির ঠিকানা দিন।"
    return f"এআই সহকারীর জন্য সেটিংসে {ai_providers.PROVIDERS[pid]['name']} এর API চাবি দিন।"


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


_IMAGE_TEXT = 7 * 1024 * 1024  # ৫ মেগাবাইট ছবির base64


def request_fields(req: dict) -> dict:
    """এডিটর বা VS Code থেকে আসা অনুরোধ থেকে ask()/stream() এর ঘরগুলো, মাপে ছেঁটে।
    ছবি আসে base64 লেখা (বা data: ঠিকানা) হয়ে; ঠিক না হলে AIError।"""
    def text(key, limit, default=""):
        value = req.get(key)
        return (value if isinstance(value, str) else default)[:limit]

    messages = req.get("messages")
    fields = {"mode": text("mode", 20, "hint"), "code": text("code", 60000), "error": text("error", 8000),
              "question": text("question", 4000), "name": text("name", 200),
              "messages": messages if isinstance(messages, list) else [], "image": None}
    image = req.get("image")
    if image:
        if not isinstance(image, str) or len(image) > _IMAGE_TEXT:
            raise AIError("ছবিটি ৫ মেগাবাইটের চেয়ে বড়। ছোট ছবি দিন।", "image")
        if image.startswith("data:"):
            image = image.partition(",")[2]
        try:
            fields["image"] = base64.b64decode(image, validate=True)
        except ValueError:
            raise AIError("ছবিটি পড়া যায়নি। আবার জুড়ুন।", "image") from None
        ai_providers.image_part(fields["image"])  # ধরন আর মাপ আগেই যাচাই
    return fields


def trim_history(messages) -> list:
    """এডিটর বা কমান্ডের পাঠানো আগের কথা [{"role", "text"}] থেকে পাঠানোর মতো বার্তা।
    শুধু সাদা লেখা নেওয়া হয়; শেষ ১২টি, মোট ৪০,০০০ অক্ষরের বেশি হলে পুরনোটা আগে বাদ।"""
    items = []
    for m in messages if isinstance(messages, list) else []:
        if not isinstance(m, dict):
            continue
        role, text = m.get("role"), m.get("text")
        if role in ("user", "assistant") and isinstance(text, str) and text.strip():
            items.append((role, text.strip()))
    items = items[-HISTORY_TURNS:]
    while items and (items[0][0] != "user" or sum(len(t) for _, t in items) > HISTORY_CHARS):
        items.pop(0)  # Claude এর কথোপকথন ব্যবহারকারীর কথা দিয়ে শুরু হতে হয়
    out = []
    for role, text in items:
        if out and out[-1]["role"] == role:  # কিছু মডেল পরপর একই জনের দুটি বার্তা নেয় না
            out[-1]["content"] += "\n\n" + text
        else:
            out.append({"role": role, "content": text})
    return out


def _messages(mode, code, error, question, history, image) -> list:
    parts = [_MODES[mode], "", "শিক্ষার্থীর কোড:", "```jn", code.strip() or "(খালি)", "```"]
    if error:
        parts += ["", "ভুলের বার্তা:", "```", error.strip(), "```"]
    if question:
        parts += ["", "শিক্ষার্থীর প্রশ্ন: " + question.strip()]
    if mode == "ask" and not code.strip() and not error:  # কোড ছাড়া সাধারণ প্রশ্ন (কমান্ড থেকে)
        parts = ["প্রশ্নের উত্তর দাও।", "", "শিক্ষার্থীর প্রশ্ন: " + question.strip()]
    if image:
        parts += ["", "শিক্ষার্থী সাথে একটি ছবিও দিয়েছে। ছবিটি দেখে উত্তর দাও।"]
    text = "\n".join(parts)
    messages = trim_history(history)
    if messages and messages[-1]["role"] == "user":  # আগের প্রশ্নের উত্তর আসেনি
        text = messages.pop()["content"] + "\n\n" + text
    content = [image, {"type": "text", "text": text}] if image else text
    return messages + [{"role": "user", "content": content}]


def usable(st: dict) -> bool:
    """status() এর ফল অনুযায়ী এখন সত্যিই উত্তর আনা যাবে কিনা।"""
    if st.get("provider", "anthropic") == "anthropic":
        return bool(st["sdk"] and (st["key"] or _has_cli_profile()))
    return bool(st.get("ready"))


def _claude_request(messages: list) -> dict:
    model = ai_providers.model_of("anthropic")
    request = {"model": model, "max_tokens": 16000, "system": _system_prompt(),
               "messages": [dict(m, content=ai_providers.claude_content(m["content"])) for m in messages]}
    if model in _FULL_REQUEST:
        # নিরাপত্তার কারণে মডেল উত্তর দিতে না চাইলে সার্ভার নিজেই অন্য মডেলে চেষ্টা করে
        request.update(output_config={"effort": "low"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    return request


def ask(mode: str, code: str, error: str = "", question: str = "", name: str = "", messages=None, image=None) -> dict:
    """{"text": উত্তর, "ai": এআই থেকে এসেছে কিনা, "by"?: কোন সেবা, "note"?: চালু করার উপায়}
    messages: আগের কথা [{"role", "text"}]; image: ছবির পথ বা বাইট (ছবি ঠিক না হলে AIError)।"""
    mode = mode if mode in _MODES else "hint"
    picture = ai_providers.image_part(image) if image else None
    st = status()
    pid = st.get("provider", "anthropic")

    def local(note):
        return {"text": _fallback(mode, error, name), "ai": False, "note": note}

    if not usable(st):
        return local(_setup_note(st))
    turns = _messages(mode, code, error, question, messages, picture)
    if pid != "anthropic":
        try:
            text = ai_providers.chat(pid, [{"role": "system", "content": _system_prompt()}] + turns)
        except AIError as e:
            return local(str(e))
        return {"text": text or _NO_ANSWER, "ai": True, "by": ai_providers.PROVIDERS[pid]["name"]}
    try:
        import anthropic
        msg = _client().beta.messages.create(**_claude_request(turns))
    except ImportError:
        return local(_setup_note(st))
    except anthropic.AnthropicError as e:  # API এর ভুল, বা চাবি/সাইন-ইন খুঁজে না পাওয়া
        return local(_bangla_error(e))
    except TypeError:  # পুরনো anthropic প্যাকেজ output_config / fallbacks চেনে না
        return local(_OLD_SDK)
    if msg.stop_reason == "refusal":
        return {"text": _REFUSAL, "ai": True}
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    return {"text": text or _NO_ANSWER, "ai": True, "by": ai_providers.PROVIDERS[pid]["name"]}


def _claude_pieces(messages: list):
    """Claude এর উত্তর টুকরো টুকরো করে; সব ধরনের ভুল AIError হয়ে বের হয়।"""
    try:
        import anthropic
    except ImportError:
        raise AIError("Claude এর জন্য একবার চালান:  pip install anthropic", "setup") from None
    try:
        with _client().beta.messages.stream(**_claude_request(messages)) as reply:
            yield from reply.text_stream
            final = reply.get_final_message()
    except anthropic.AnthropicError as e:
        raise AIError(_bangla_error(e)) from None
    except (TypeError, AttributeError):
        raise AIError(_OLD_SDK, "setup") from None
    except Exception:  # ধারার মাঝখানে সংযোগ কাটলে নিচের লাইব্রেরির ত্রুটি আসে
        raise AIError("সংযোগ কেটে গেছে।", "network") from None
    if final.stop_reason == "refusal":
        yield "\n" + _REFUSAL
    elif final.stop_reason == "max_tokens":
        yield ai_providers.CUT


def stream(mode: str, code: str, error: str = "", question: str = "", name: str = "", messages=None, image=None,
           stopped=None):
    """উত্তর আসতে থাকে: {"type": "delta", "text": …} …, শেষে {"type": "done", "text", "ai", "by", "note"}।
    done এর text সবসময় delta গুলোর জোড়া। stopped() সত্য হলে থেমে যায়। ছবি ঠিক না হলে AIError।"""
    mode = mode if mode in _MODES else "hint"
    picture = ai_providers.image_part(image) if image else None
    st = status()
    pid = st.get("provider", "anthropic")

    def local(note):
        text = _fallback(mode, error, name)
        yield {"type": "delta", "text": text}
        yield {"type": "done", "text": text, "ai": False, "by": "", "note": note}

    if not usable(st):
        yield from local(_setup_note(st))
        return
    turns = _messages(mode, code, error, question, messages, picture)
    got, note, pieces = [], "", None
    try:
        if pid == "anthropic":
            pieces = _claude_pieces(turns)
        else:
            pieces = ai_providers.stream(pid, [{"role": "system", "content": _system_prompt()}] + turns)
        for piece in pieces:
            if stopped and stopped():
                break
            piece = piece if got else piece.lstrip()
            if piece:
                got.append(piece)
                yield {"type": "delta", "text": piece}
    except AIError as e:
        if not got:
            yield from local(str(e))
            return
        note = f"{_BROKEN} {e}"
    finally:
        if pieces is not None:
            pieces.close()  # থামালে সংযোগটাও সাথে সাথে বন্ধ
    if not got and not (stopped and stopped()):
        got = [_NO_ANSWER]
        yield {"type": "delta", "text": _NO_ANSWER}
    yield {"type": "done", "text": "".join(got), "ai": True, "by": ai_providers.PROVIDERS[pid]["name"], "note": note}


def _has_cli_profile() -> bool:
    """`ant auth login` করা থাকলে চাবি ছাড়াও SDK চলে।"""
    base = os.environ.get("ANTHROPIC_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".config", "anthropic")
    return os.path.isdir(base) and any(os.scandir(base))
