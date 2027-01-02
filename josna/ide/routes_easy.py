"""এডিটরের সার্ভার: নমুনা আর ভুল ঠিক করার রাস্তা।"""

from __future__ import annotations

import os

_BAD_NAME = '<>:"|?*/\\'


def _api_error(message: str):
    from .server import ApiError  # চক্র এড়াতে এখানে
    return ApiError(message)


def template_list(state, req: dict) -> dict:
    from .. import templates
    return {"templates": templates.templates()}


def template_new(state, req: dict) -> dict:
    """খোলা ফোল্ডারের ভিতরে নমুনা থেকে নতুন ফোল্ডার।"""
    from .. import templates
    item = templates.find(str(req.get("template") or ""))
    if item is None:
        raise _api_error("নমুনাটি পাওয়া যায়নি। তালিকা থেকে একটি বেছে নিন।")
    name = str(req.get("name") or "").strip()
    if not name:
        raise _api_error("ফোল্ডারের একটি নাম লিখুন।")
    if len(name) > 80 or name.startswith(".") or name.endswith(".") or any(c in _BAD_NAME or c < " " for c in name):
        raise _api_error('নামটি ঠিক নয়। ছোট নাম দিন; শুরুতে বা শেষে বিন্দু আর < > : " | ? * / \\ চিহ্ন চলে না।')
    folder = state.inside(name, allow_root=False)
    try:
        templates.create(item["id"], folder)
    except FileExistsError:
        raise _api_error(f"'{name}' নামে আগেই একটি ফাইল বা ফোল্ডার আছে। অন্য নাম দিন।") from None
    # এডিটরের পথ সবসময় খোলা ফোল্ডার থেকে, "/" দিয়ে
    rel = os.path.relpath(folder, state.root).replace("\\", "/")
    return {"folder": rel, "main": f"{rel}/{templates.MAIN_FILE}"}


def fix_suggest(state, req: dict) -> dict:
    """এডিটরের কোড (না রাখা বদলসহ) থেকে সম্ভাব্য সমাধান।"""
    from .. import quickfix
    source = req.get("source")
    if not isinstance(source, str):
        raise _api_error("কোড পাওয়া যায়নি।")
    if len(source) > quickfix.MAX_SOURCE:
        raise _api_error("ফাইলটি অনেক বড়, তাই নিজে থেকে ঠিক করা গেল না।")
    # পথটা শুধু পাশের ফাইলের নাম জানার জন্য; ফোল্ডারের বাইরের হলে ধরা হয় না
    filename = ""
    if req.get("path"):
        try:
            filename = state.inside(req.get("path"), allow_root=False)
        except Exception:  # noqa: BLE001
            filename = ""
    line = req.get("line")
    return {"fixes": quickfix.suggest(source, filename, error=str(req.get("error") or "")[:20000],
                                      line=line if isinstance(line, int) and line > 0 else None)}


ROUTES = {"easy/templates": template_list, "easy/new": template_new, "easy/fix": fix_suggest}
