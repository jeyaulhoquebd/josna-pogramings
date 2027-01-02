"""এডিটরের সার্ভার: প্রকাশ আর শেয়ারের রাস্তা।

জমা রাখা Netlify টোকেন কখনো ব্রাউজারে পাঠানো হয় না; শুধু আছে কি নেই সেটুকু।
"""

from __future__ import annotations

import atexit
import functools
import os
import secrets
import threading

from .. import packages, publish, share

_MAX_PLANS = 2
_PLANS: dict = {}          # id → পরিকল্পনা (অস্থায়ী ফোল্ডারে তৈরি সাইট)
_LOCK = threading.Lock()


def _errors(fn):
    """লাইব্রেরির বাংলা ভুলগুলো এডিটরের ভুল বার্তা হিসেবে পাঠানো।"""
    @functools.wraps(fn)
    def wrapped(state, req):
        try:
            return fn(state, req)
        except (share.ShareError, publish.PublishError, packages.PackageError) as e:
            from .server import ApiError          # এখানে আমদানি, নাহলে চক্রাকার আমদানি হয়
            raise ApiError(str(e)) from None
    return wrapped


def _text(req: dict, key: str) -> str:
    value = req.get(key)
    return value if isinstance(value, str) else ""


def _relative(state, path: str) -> str:
    return os.path.relpath(path, state.root).replace("\\", "/")


# ─────────────────────────── শেয়ার ───────────────────────────
@_errors
def share_link(state, req):
    link, warning = share.make_link(_text(req, "source"))
    return {"link": link, "warning": warning}


@_errors
def share_project(state, req):
    return share.project_submission(_text(req, "source"), _text(req, "title"), _text(req, "summary"),
                                    _text(req, "author"), _text(req, "kind"))


@_errors
def share_package(state, req):
    folder = state.inside(_text(req, "folder"))
    state.inside(os.path.join(folder, "dist"))     # dist যদি বাইরের লিংক হয়, সেখানে লেখা হবে না
    info = packages.submission(folder)
    info["zip"] = _relative(state, info["zip"])
    return info


# ─────────────────────────── প্রকাশ ───────────────────────────
def _drop(keep: int) -> None:
    """পুরনো পরিকল্পনার অস্থায়ী ফোল্ডার মোছা (চলছে এমনটা বাদে)।"""
    with _LOCK:
        for ident in [i for i, p in _PLANS.items() if not p["busy"].locked()][:max(0, len(_PLANS) - keep)]:
            publish.discard(_PLANS.pop(ident))


atexit.register(_drop, 0)


@_errors
def publish_plan(state, req):
    """প্রথম ধাপ: সাইট তৈরি করে কোন কোন ফাইল যাবে তা দেখানো। কিছু তোলা হয় না।"""
    plan = publish.prepare(state.inside(_text(req, "path")))
    plan["busy"] = threading.Lock()
    ident = secrets.token_urlsafe(12)
    _drop(_MAX_PLANS - 1)
    with _LOCK:
        _PLANS[ident] = plan
    try:
        github = publish.github_target(plan["folder"])
        github = {"url": github["url"], "pages": github["pages"]}
    except publish.PublishError as e:
        github = {"error": str(e)}
    return {
        "plan": ident,
        "program": _relative(state, plan["program"]) if plan["program"] else "",
        "files": [[rel, publish.size_text(size)] for rel, size in plan["files"][:200]],
        "count": len(plan["files"]),
        "total": publish.size_text(plan["size"]),
        "skipped": plan["skipped"][:100],
        "warnings": plan["warnings"][:30],
        "github": github,
        "netlify": {"hasToken": bool(publish.saved_token()), "site": publish.saved_site(plan["folder"]).get("url", ""),
                    "tokenPage": publish.NETLIFY_TOKENS},
    }


@_errors
def publish_run(state, req):
    """দ্বিতীয় ধাপ: ব্যবহারকারী তালিকা দেখে রাজি হওয়ার পর।"""
    plan = _PLANS.get(_text(req, "plan"))
    if not plan or not os.path.isdir(plan["stage"]):
        raise publish.PublishError("তালিকাটি পুরনো হয়ে গেছে। \"ইন্টারনেটে তুলুন\" আবার চালান।")
    state.inside(plan["folder"])        # এর মধ্যে অন্য ফোল্ডার খোলা হয়ে থাকতে পারে
    if not plan["busy"].acquire(blocking=False):
        raise publish.PublishError("এই সাইটটি তোলা চলছে। একটু অপেক্ষা করুন।")
    try:
        target = _text(req, "target")
        if target == "zip":
            return {"zip": _relative(state, publish.make_zip(plan)), "drop": publish.NETLIFY_DROP,
                    "hint": publish.DROP_HINT}
        if target == "netlify":
            token = _text(req, "token").strip() or publish.saved_token()
            if not token:
                return {"needToken": True}
            return publish.netlify_publish(plan, token, remember=bool(req.get("remember") and _text(req, "token")))
        if target == "github":
            try:
                result = publish.github_publish(plan, replace=bool(req.get("replace")))
            except publish.NeedConfirm as e:
                return {"confirm": str(e)}
            result["setting"] = publish.PAGES_SETTING if result["pages"] else publish.NOT_GITHUB
            return result
        raise publish.PublishError("কোথায় তুলবেন বেছে নিন।")
    finally:
        plan["busy"].release()


@_errors
def publish_forget(state, req):
    return {"removed": publish.forget_token()}


ROUTES = {
    "share/link": share_link,
    "share/project": share_project,
    "share/package": share_package,
    "publish/plan": publish_plan,
    "publish/run": publish_run,
    "publish/forget": publish_forget,
}
