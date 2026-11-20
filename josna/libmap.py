"""অনুবাদ-তালিকা: পাইথনের যেকোনো লাইব্রেরি বাংলা নামে, কোড না লিখেই।

josna/maps/<বাংলা_নাম>.json:
    {
      "নাম": "পরিসংখ্যান",
      "মডিউল": ["statistics"],                    # এক বা একাধিক পাইথন মডিউল
      "বিবরণ": "গড়, মধ্যমা, প্রচুরক …",
      "নামগুলো": {"mean": ["গড়", "গড় (mean)"], "median": ["মধ্যমা", "মাঝের মান"], …}
    }

`আমদানি পরিসংখ্যান` লিখলে পাইথনের পুরো statistics আসে — ইংরেজি নামেও (statistics.mean এর মতো),
বাংলা নামেও (পরিসংখ্যান.গড়)। নতুন বাংলা নাম যোগ করতে শুধু তালিকায় এক লাইন লিখলেই হয়।
জোছনায় লেখা লাইব্রেরিও (যেমন গণিত.jn) শেষে `তালিকা_থেকে_যোগ(...)` ডেকে তালিকার নামগুলো পায়।
"""

from __future__ import annotations

import importlib
import json
import os
import types

MAPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "maps")
_cache: dict = {}


def _norm(name: str) -> str:
    from .keywords import normalize_word
    return normalize_word(name)


def load_map(name: str):
    """বাংলা নামের তালিকা (json), না থাকলে None।"""
    name = _norm(name)
    if name in _cache:
        return _cache[name]
    found = None
    if os.path.isdir(MAPS_DIR):
        for file in os.listdir(MAPS_DIR):
            if file.endswith(".json") and _norm(file[:-5]) == name:
                with open(os.path.join(MAPS_DIR, file), encoding="utf-8") as fh:
                    found = json.load(fh)
                break
    _cache[name] = found
    return found


def all_maps() -> list:
    out = []
    if os.path.isdir(MAPS_DIR):
        for file in sorted(os.listdir(MAPS_DIR)):
            if file.endswith(".json"):
                m = load_map(file[:-5])
                if m:
                    out.append(m)
    return out


def fill(namespace: dict, table: dict) -> list:
    """তালিকার পাইথন মডিউলগুলোর সব কিছু namespace এ — ইংরেজি নামে (যা আগে নেই) আর বাংলা নামে।
    বাংলা নামগুলোর তালিকা ফেরত দেয়।"""
    added = []
    for module_name in table.get("মডিউল", []):
        module = importlib.import_module(module_name)
        for attr in dir(module):
            if attr.startswith("_"):
                continue
            namespace.setdefault(attr, getattr(module, attr))
        for en, info in table.get("নামগুলো", {}).items():
            bn = _norm(info[0] if isinstance(info, list) else info)
            if hasattr(module, en) and bn not in namespace:
                namespace[bn] = getattr(module, en)
                added.append(bn)
    return added


def তালিকা_থেকে_যোগ(namespace: dict, name: str) -> list:
    """জোছনায় লেখা লাইব্রেরির শেষে: তালিকা_থেকে_যোগ(globals(), "গণিত")"""
    table = load_map(name)
    return fill(namespace, table) if table else []


def make_module(name: str):
    """শুধু তালিকা দিয়ে তৈরি বাংলা মডিউল (জোছনার আমদানি এখান থেকে নেয়)।"""
    table = load_map(name)
    if not table:
        return None
    module = types.ModuleType(_norm(name), table.get("বিবরণ", ""))
    module.__file__ = os.path.join(MAPS_DIR, _norm(name) + ".json")
    fill(module.__dict__, table)
    return module


def docs(name: str) -> dict:
    """এডিটরের ব্যাখ্যার জন্য: {বাংলা_নাম: (ইংরেজি_নাম, ব্যাখ্যা)}।"""
    table = load_map(name) or {}
    out = {}
    for en, info in table.get("নামগুলো", {}).items():
        if isinstance(info, list):
            out[_norm(info[0])] = (en, info[1] if len(info) > 1 else "")
        else:
            out[_norm(info)] = (en, "")
    return out
