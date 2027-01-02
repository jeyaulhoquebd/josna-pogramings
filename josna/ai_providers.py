"""এআই সেবা: Gemini, Groq, OpenRouter, Grok, OpenAI, Mistral, Cerebras, নিজের কম্পিউটারের Ollama, বা অন্য যেকোনোটা।

এডিটরের সহকারী (assistant.py) আর `আমদানি চ্যাট` দুটোই এখান থেকে সেবা, চাবি আর মডেল জানে।
Claude ছাড়া সবগুলো একই নিয়মে কথা বলে (OpenAI-সামঞ্জস্যপূর্ণ /chat/completions), তাই কোনো লাইব্রেরি
ইনস্টল করা লাগে না। Claude চলে Anthropic এর নিজের লাইব্রেরি দিয়ে (assistant.py আর চ্যাট.jn এ)।

চাবি খোঁজা হয় এই ক্রমে: পরিবেশ চলক (যেমন GEMINI_API_KEY), তারপর ~/.josna/config.json।
চাবি শুধু সেই সেবার নিজের ঠিকানাতেই যায়: অন্য ঠিকানায় ঘুরিয়ে দেওয়া (redirect) মানা হয় না।
"""

from __future__ import annotations

import http.client
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from ._version import __version__

TIMEOUT = 120
_MAX_BODY = 30 * 1024 * 1024

# free: সত্যিই ফ্রিতে শুরু করা যায়; auto: পরিবেশ চলকে চাবি থাকলে নিজে থেকেই বেছে নেওয়া যায়
# (যেগুলোতে টাকা কাটে সেগুলো ব্যবহারকারী নিজে বেছে না নিলে কখনও ব্যবহার হয় না)
PROVIDERS = {
    "gemini": {
        "name": "Google Gemini (জেমিনি)", "free": True, "auto": True,
        "base": "https://generativelanguage.googleapis.com/v1beta/openai", "env": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        "model": "gemini-3.8-flash", "key_url": "https://aistudio.google.com/apikey",
        "about": "ফ্রি চাবি পাওয়া যায়, শুধু Google একাউন্ট লাগে। ফ্রি ব্যবহারে পাঠানো লেখা Google তাদের সেবা উন্নত করতে কাজে লাগায়, "
                 "তাই ব্যক্তিগত তথ্য লিখবেন না।",
    },
    "groq": {
        "name": "Groq", "free": True, "auto": True,
        "base": "https://api.groq.com/openai/v1", "env": ("GROQ_API_KEY",),
        "model": "openai/gpt-oss-120b", "key_url": "https://console.groq.com/keys",
        "about": "ফ্রি চাবি পাওয়া যায়, উত্তর খুব দ্রুত আসে। মিনিটে আর দিনে প্রশ্নের সীমা আছে। (এটা xAI এর Grok নয়।)",
    },
    "openrouter": {
        "name": "OpenRouter (ওপেন রাউটার)", "free": True, "auto": True,
        "base": "https://openrouter.ai/api/v1", "env": ("OPENROUTER_API_KEY",),
        "model": "openrouter/free", "key_url": "https://openrouter.ai/settings/keys", "check": "/key",
        "about": "এক চাবিতে অনেক কোম্পানির মডেল। যেগুলোর নামের শেষে :free আছে সেগুলো ফ্রি (দিনে প্রায় ৫০টি প্রশ্ন)।",
    },
    "ollama": {
        "name": "Ollama (নিজের কম্পিউটারে)", "free": True, "auto": False, "no_key": True,
        "base": "http://localhost:11434/v1", "env": (), "model": "", "key_url": "https://ollama.com/download",
        "about": "ফ্রি, ইন্টারনেট আর চাবি ছাড়াই চলে, লেখা কোথাও যায় না। আগে Ollama ইনস্টল করে একটা মডেল নামান:  ollama pull qwen3:8b",
    },
    "anthropic": {
        "name": "Anthropic Claude (ক্লড)", "free": False, "auto": True,
        "base": "", "env": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
        "model": "claude-opus-5-5", "key_url": "https://platform.claude.com/settings/keys",
        "about": "ব্যবহার অনুযায়ী টাকা লাগে। একবার চালাতে হবে:  pip install anthropic",
    },
    "grok": {
        "name": "xAI Grok (গ্রক)", "free": False, "auto": False,
        "base": "https://api.grok.com/v1", "env": ("XAI_API_KEY",),
        "model": "grok-4.7", "key_url": "https://console.x.ai",
        "about": "ব্যবহার অনুযায়ী টাকা লাগে।",
    },
    "openai": {
        "name": "OpenAI (ChatGPT এর কোম্পানি)", "free": False, "auto": False,
        "base": "https://api.openai.com/v1", "env": ("OPENAI_API_KEY",),
        "model": "gpt-6-luna", "key_url": "https://platform.openai.com/api-keys",
        "about": "ব্যবহার অনুযায়ী টাকা লাগে। ChatGPT এর সাবস্ক্রিপশন থেকে এটা আলাদা।",
    },
    "mistral": {
        "name": "Mistral (মিস্ট্রাল)", "free": False, "auto": False,
        "base": "https://api.mistral.ai/v1", "env": ("MISTRAL_API_KEY",),
        "model": "mistral-small-latest", "key_url": "https://console.mistral.ai/api-keys",
        "about": "খরচ আর ফ্রি সীমার কথা তাদের সাইটে দেখে নিন।",
    },
    "cerebras": {
        "name": "Cerebras (সেরেব্রাস)", "free": False, "auto": False,
        "base": "https://api.cerebras.ai/v1", "env": ("CEREBRAS_API_KEY",),
        "model": "gpt-oss-120b", "key_url": "https://cloud.cerebras.ai",
        "about": "উত্তর খুব দ্রুত আসে। শুরুতে অল্প ট্রায়াল ক্রেডিট থাকে, তবে পেমেন্টের তথ্য দিতে হয়।",
    },
    "custom": {
        "name": "অন্য সেবা (নিজে ঠিকানা দিন)", "free": False, "auto": False, "no_key": True,
        "base": "", "env": (), "model": "", "key_url": "",
        "about": "যে সেবা OpenAI এর নিয়মে চলে তার ঠিকানা দিন, যেমন https://example.com/v1 । LM Studio হলে http://localhost:1234/v1",
    },
}

_NAMES = {
    "জেমিনি": "gemini", "জেমিনাই": "gemini", "গুগল": "gemini", "google": "gemini",
    "ওপেনরাউটার": "openrouter", "ওপেন রাউটার": "openrouter", "ওলামা": "ollama", "ওল্লামা": "ollama",
    "ক্লড": "anthropic", "ক্লাউড": "anthropic", "অ্যানথ্রোপিক": "anthropic", "অ্যান্থ্রোপিক": "anthropic", "claude": "anthropic",
    "xai": "grok", "ওপেনএআই": "openai", "চ্যাটজিপিটি": "openai", "chatgpt": "openai",
    "মিস্ট্রাল": "mistral", "সেরেব্রাস": "cerebras", "অন্য": "custom",
}


class AIError(Exception):
    """এআই থেকে উত্তর আনা যায়নি (বার্তা বাংলায়)। kind: key, credit, limit, model, size, network, server, setup"""

    def __init__(self, message: str, kind: str = "server"):
        super().__init__(message)
        self.kind = kind


def resolve(name: str) -> str:
    """"জেমিনি", "Gemini" … → "gemini"।"""
    from .keywords import normalize_word
    key = normalize_word(str(name)).strip().lower()
    if key in PROVIDERS:
        return key
    if key in (normalize_word("গ্রক"), normalize_word("গ্রোক")):
        raise AIError('কোন গ্রক? ফ্রি চাবির Groq হলে লিখুন "groq", আর xAI এর Grok হলে লিখুন "grok"।', "setup")
    for bn, pid in _NAMES.items():
        if normalize_word(bn) == key:
            return pid
    raise AIError(f"'{name}' নামের এআই সেবা চেনা নেই। যেগুলো আছে: {', '.join(PROVIDERS)}", "setup")


# ─────────────────────────── সেটিং আর চাবি (~/.josna/config.json) ───────────────────────────
def config_path() -> str:
    base = os.environ.get("JOSNA_HOME") or os.path.join(os.path.expanduser("~"), ".josna")
    return os.path.join(base, "config.json")


def _load() -> dict:
    try:
        with open(config_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict) -> None:
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # ফাইলটা তৈরিই হয় শুধু-নিজের-জন্য (0600) অনুমতিতে, যাতে একই কম্পিউটারের অন্য কেউ মাঝপথেও চাবি পড়তে না পারে
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp, 0o600)  # ফাইলটা আগে থেকে থাকলে তার পুরনো অনুমতি ঠিক করা
    except OSError:
        pass
    os.replace(tmp, path)


def _section(data: dict, name: str) -> dict:
    """data["ai"][name] — হাতে বদলানো ফাইলে ভুল ধরনের মান থাকলেও অভিধানই দেয়।"""
    ai = data.get("ai")
    if not isinstance(ai, dict):
        ai = data["ai"] = {}
    part = ai.get(name)
    if not isinstance(part, dict):
        part = ai[name] = {}
    return part


def saved_key(pid: str) -> str:
    data = _load()
    if pid == "anthropic":  # আগের সংস্করণের জায়গাতেই থাকে
        return str(data.get("anthropic_api_key") or "")
    return str(_section(data, "keys").get(pid) or "")


def key_of(pid: str) -> tuple:
    """(চাবি, কোথা থেকে): "env", "saved" বা ""।"""
    for var in PROVIDERS[pid]["env"]:
        if os.environ.get(var, "").strip():
            return os.environ[var].strip(), "env"
    key = saved_key(pid)
    return key, ("saved" if key else "")


def _check_key_text(key: str) -> None:
    if not re.fullmatch(r"[\x21-\x7e]+", key):
        raise AIError("চাবিতে ফাঁকা জায়গা বা বাংলা অক্ষর আছে। সাইট থেকে পুরো চাবিটা আবার কপি করুন।", "key")


def check_base(url: str) -> str:
    """নিজের দেওয়া ঠিকানা: https, অথবা শুধু এই কম্পিউটারের http।"""
    url = url.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        url = url[:-len("/chat/completions")]
    try:
        parts = urlsplit(url)
        local = parts.hostname in ("localhost", "127.0.0.1", "::1")
        ok = bool(parts.hostname) and (parts.scheme == "https" or (parts.scheme == "http" and local))
        ok = ok and not (parts.username or parts.password or parts.query or parts.fragment)
        parts.port  # noqa: B018 — ভুল পোর্ট হলে ValueError
    except ValueError:
        ok = False
    if not ok or not re.fullmatch(r"[\x21-\x7e]+", url):
        raise AIError("ঠিকানাটি https:// দিয়ে শুরু হতে হবে (নিজের কম্পিউটারের হলে http://localhost:…)।", "setup")
    return url


def configure(pid: str, key=None, model=None, base=None) -> None:
    """চাবি, মডেল বা ঠিকানা রাখা আর সেবাটিকে বেছে নেওয়া। key="" মানে রাখা চাবি মুছে ফেলা; None মানে যেমন আছে।"""
    if pid not in PROVIDERS:
        raise AIError(f"'{pid}' নামের এআই সেবা চেনা নেই।", "setup")
    data = _load()
    if base is not None and pid == "custom":
        new = check_base(base) if base.strip() else ""
        custom = _section(data, "custom")
        if custom.get("base") != new and key is None:
            _section(data, "keys").pop("custom", None)  # পুরনো সেবার চাবি যেন নতুন ঠিকানায় না যায়
        custom["base"] = new
    if key is not None:
        key = key.strip()
        if key and pid != "anthropic":
            _check_key_text(key)
        store, slot = (data, "anthropic_api_key") if pid == "anthropic" else (_section(data, "keys"), pid)
        if key:
            store[slot] = key
        else:
            store.pop(slot, None)
    if model is not None:
        models = _section(data, "models")
        if model.strip():
            models[pid] = model.strip()
        else:
            models.pop(pid, None)
    _section(data, "keys")  # data["ai"] আছে তা নিশ্চিত করা
    data["ai"]["provider"] = pid
    _save(data)


def model_of(pid: str) -> str:
    return str(_section(_load(), "models").get(pid) or PROVIDERS[pid]["model"])


def base_of(pid: str) -> str:
    if pid == "custom":
        return str(_section(_load(), "custom").get("base") or "")
    return PROVIDERS[pid]["base"]


def ready(pid: str) -> bool:
    """চাবি (বা দরকারি ঠিকানা) আছে কিনা।"""
    if pid == "custom":
        return bool(base_of(pid))
    return bool(PROVIDERS[pid].get("no_key") or key_of(pid)[0])


def chosen() -> str:
    """ব্যবহারকারী নিজে যে সেবা বেছেছেন, না বাছলে ""।"""
    ai = _load().get("ai")
    pid = ai.get("provider") if isinstance(ai, dict) else ""
    return pid if isinstance(pid, str) and pid in PROVIDERS else ""


def active() -> str:
    """এখন কোন সেবা চলবে। নিজে বাছা থাকলে সেটাই (চাবি না থাকলেও — চুপচাপ অন্য কোম্পানিতে কোড পাঠানো হয় না);
    নইলে যেটার চাবি পাওয়া যায়। কিছু না থাকলে ""।"""
    pid = chosen()
    if pid:
        return pid
    for pid in ["anthropic"] + [p for p in PROVIDERS if p != "anthropic"]:
        if PROVIDERS[pid]["auto"] and key_of(pid)[0]:
            return pid
    return ""


def describe() -> list:
    """এডিটরের সেটিংসের জন্য সব সেবার তালিকা। চাবি নিজে কখনও এতে থাকে না।"""
    return [{"id": pid, "name": p["name"], "free": p["free"], "about": p["about"], "key_url": p["key_url"],
             "needs_key": not p.get("no_key"), "key": key_of(pid)[1], "env": (p["env"] or ("",))[0],
             "model": model_of(pid), "default_model": p["model"], "base": base_of(pid) if pid == "custom" else ""}
            for pid, p in PROVIDERS.items()]


# ─────────────────────────── HTTP ───────────────────────────
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib ঘুরিয়ে দেওয়া ঠিকানাতেও Authorization পাঠায় — তাই একেবারেই ঘোরা হয় না।"""

    def redirect_request(self, *args, **kwargs):
        return None


def _open(pid: str, path: str, payload=None, key=None):
    base = base_of(pid)
    if not base:
        raise AIError("সেবাটির ঠিকানা দেওয়া নেই।", "setup")
    if key is None:
        key = key_of(pid)[0]
    headers = {"User-Agent": f"josna/{__version__}", "Accept": "application/json"}
    if key:
        _check_key_text(key)
        headers["Authorization"] = "Bearer " + key
    elif not PROVIDERS[pid].get("no_key"):
        raise AIError(f"{PROVIDERS[pid]['name']} এর API চাবি দেওয়া নেই। এখান থেকে নিন: {PROVIDERS[pid]['key_url']}", "key")
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8", "replace")
        headers["Content-Type"] = "application/json"
    handlers = [_NoRedirect()]
    if urlsplit(base).scheme == "http":  # নিজের কম্পিউটার: প্রক্সির ভিতর দিয়ে নয়
        handlers.append(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(base + path, data=body, headers=headers)
    try:
        return urllib.request.build_opener(*handlers).open(req, timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        try:
            text = e.read(100_000).decode("utf-8", "replace")
        except (OSError, http.client.HTTPException):
            text = ""
        finally:
            e.close()
        raise _http_error(pid, e.code, text, key) from None
    except (OSError, http.client.HTTPException, ValueError) as e:
        raise _network_error(pid, e) from None


def _network_error(pid: str, e: Exception) -> AIError:
    if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) or "timed out" in str(e):
        return AIError("অনেকক্ষণেও উত্তর আসেনি। একটু পরে আবার চেষ্টা করুন।", "network")
    if pid == "ollama":
        return AIError("Ollama চলছে না। আগে Ollama ইনস্টল করে চালু করুন: https://ollama.com/download", "network")
    if urlsplit(base_of(pid)).scheme == "http":
        return AIError("নিজের কম্পিউটারের ওই ঠিকানায় কোনো এআই সার্ভার চলছে না।", "network")
    return AIError("ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না।", "network")


def _message_in(data) -> str:
    """একেক সেবা একেক ভাবে ভুলের বার্তা দেয়।"""
    if isinstance(data, list) and data:
        data = data[0]
    if not isinstance(data, dict):
        return ""
    err = data.get("error")
    if isinstance(err, dict):
        return str(err.get("message") or "")
    return str(err or data.get("message") or data.get("detail") or "")


def _http_error(pid: str, code: int, text: str, key: str = "") -> AIError:
    try:
        msg = _message_in(json.loads(text))
    except ValueError:
        msg = ""
    if key:
        msg = msg.replace(key, "…")
    msg = re.sub(r"\b(sk|gsk|xai|csk|AIza)[-_A-Za-z0-9*]{8,}", "…", msg)[:300]
    low = msg.lower()
    site = PROVIDERS[pid]["key_url"]
    if code == 401 or (code in (400, 403) and ("api key" in low or "api_key" in low)):
        return AIError("API চাবি ঠিক নেই। সঠিক চাবি দিন।" + (f" নতুন চাবি: {site}" if site else ""), "key")
    if code == 402 or "credit" in low or "insufficient_quota" in text or "billing" in low:
        return AIError("এই একাউন্টে ক্রেডিট বা টাকা নেই। ফ্রি মডেল বা অন্য সেবা বেছে নিন।", "credit")
    if code == 413 or "too large" in low or "context length" in low or "context_length" in text:
        return AIError("লেখা বা কোড এই মডেলের জন্য বেশি লম্বা। ছোট অংশ দিয়ে চেষ্টা করুন, অথবা অন্য মডেল নিন।", "size")
    if code == 429:
        return AIError("প্রশ্নের সীমা শেষ বা অনুরোধ বেশি দ্রুত যাচ্ছে। একটু পরে আবার চেষ্টা করুন, অথবা অন্য মডেল বা সেবা নিন।", "limit")
    if code == 403:
        return AIError("এই চাবি বা এলাকা থেকে সেবাটি ব্যবহারের অনুমতি নেই।" + (f" ({msg})" if msg else ""), "key")
    if code == 404 or (code == 400 and "model" in low):
        return AIError("মডেলটি পাওয়া যায়নি বা বন্ধ হয়ে গেছে। তালিকা থেকে অন্য মডেল নিন।" + (f" ({msg})" if msg else ""), "model")
    if code >= 500:
        return AIError(f"{PROVIDERS[pid]['name']} এর সার্ভারে এখন সমস্যা ({code})। একটু পরে আবার চেষ্টা করুন।", "server")
    return AIError(f"এআই অনুরোধটি নেয়নি ({code})" + (f": {msg}" if msg else "।"), "server")


def _read_json(pid: str, resp):
    try:
        with resp:
            return json.loads(resp.read(_MAX_BODY).decode("utf-8", "replace"))
    except (OSError, http.client.HTTPException) as e:
        raise _network_error(pid, e) from None
    except ValueError:
        raise AIError("এআই সার্ভারের উত্তর বোঝা যায়নি।", "server") from None


_NOT_CHAT = re.compile(r"whisper|embed|tts|speech|image|imagen|veo|sora|dall-e|guard|moderation|transcri|realtime|"
                       r"audio|orpheus|rerank|robotics|-live|aqa|ocr|lyria", re.I)


def models(pid: str, key=None) -> list:
    """সেবাটির কথা-বলা মডেলগুলোর নাম (ফ্রিগুলো আগে)। চাবি ভুল হলে AIError।"""
    check = PROVIDERS[pid].get("check")
    if check:  # এই সেবার মডেলের তালিকা চাবি ছাড়াও খোলে, তাই চাবিটা আলাদা করে যাচাই
        _read_json(pid, _open(pid, check, key=key))
    data = _read_json(pid, _open(pid, "/models", key=key))
    items = data.get("data") if isinstance(data, dict) else data
    out = []
    for m in items if isinstance(items, list) else []:
        name = m.get("id") if isinstance(m, dict) else None
        if not isinstance(name, str) or _NOT_CHAT.search(name):
            continue
        arch = m.get("architecture")
        if isinstance(arch, dict) and "text" not in (arch.get("output_modalities") or ["text"]):
            continue
        out.append(name[7:] if name.startswith("models/") else name)
    return sorted(set(out), key=lambda n: (not (n.endswith(":free") or n == "openrouter/free"), n.lower()))


def _pick_model(pid: str, model: str) -> str:
    model = model or model_of(pid)
    if not model:
        names = models(pid)
        if not names:
            raise AIError("কোনো মডেল নেই।" + (" একটা নামান:  ollama pull qwen3:8b" if pid == "ollama" else ""), "model")
        model = names[0]
    return model


_CUT = "\n[উত্তর অনেক লম্বা হওয়ায় মাঝপথে থেমেছে]"
_REFUSED = "দুঃখিত, এই প্রশ্নের উত্তর দেওয়া যাচ্ছে না।"


def _skip_thinking(pieces):
    """কিছু খোলা মডেল উত্তরের আগে <think>…</think> এ নিজের ভাবনা লেখে — সেটা বাদ।"""
    buf, state = "", "start"
    for piece in pieces:
        if state == "text":
            yield piece
            continue
        buf += piece
        if state == "start":
            head = buf.lstrip()
            if head.startswith("<think>"):
                state = "think"
            elif not "<think>".startswith(head):
                state = "text"
                yield buf
                continue
        if state == "think" and "</think>" in buf:
            buf = buf.split("</think>", 1)[1].lstrip()
            state = "text"
            if buf:
                yield buf
    if state == "start" and buf.strip():
        yield buf


def stream(pid: str, messages: list, model: str = ""):
    """উত্তরটা টুকরো টুকরো করে দেয়। messages: [{"role": …, "content": …}] (system সহ)।"""
    if pid == "anthropic":
        raise AIError("Claude এখান দিয়ে চলে না।", "setup")
    payload = {"model": _pick_model(pid, model), "messages": messages, "stream": True}
    resp = _open(pid, "/chat/completions", payload)
    yield from _skip_thinking(_events(pid, resp))


def _events(pid: str, resp):
    if "json" in (resp.headers.get("Content-Type") or ""):  # ধারা না দিয়ে একবারে দিলে
        yield from _pieces(pid, _read_json(pid, resp))
        return
    try:
        with resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                line = line[5:].strip()
                if line == "[DONE]":
                    return
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                yield from _pieces(pid, data)
    except (OSError, http.client.HTTPException) as e:
        raise _network_error(pid, e) from None


def _pieces(pid: str, data):
    if not isinstance(data, dict):
        return
    if data.get("error"):  # মাঝপথের ভুল HTTP 200 এর ভিতরেই আসে
        err = data["error"]
        code = err.get("code") if isinstance(err, dict) else None
        raise _http_error(pid, code if isinstance(code, int) else 500, json.dumps(data))
    for choice in (data.get("choices") or [])[:1]:
        part = choice.get("delta") or choice.get("message") or {}
        text = part.get("content")
        if isinstance(text, list):  # কিছু সেবা টুকরোর তালিকা দেয়
            text = "".join(t.get("text", "") for t in text if isinstance(t, dict) and isinstance(t.get("text"), str))
        if text:
            yield text
        reason = choice.get("finish_reason")
        if reason == "length":
            yield _CUT
        elif reason == "content_filter":
            yield _REFUSED


def chat(pid: str, messages: list, model: str = "") -> str:
    """পুরো উত্তর একবারে।"""
    return "".join(stream(pid, messages, model)).strip()
