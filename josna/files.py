"""ফোল্ডার থেকে .jn ফাইল খোঁজার সাধারণ সহায়ক।"""

from __future__ import annotations

import os

SKIP_DIRS = {"__pycache__", ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "build", "dist"}


def iter_jn_files(paths, skip_dirs=SKIP_DIRS):
    """পথগুলোর (ফাইল বা ফোল্ডার) ভিতরের সব .jn ফাইল, সাজানো ক্রমে।"""
    found = []
    for path in paths:
        if os.path.isfile(path):
            if path.endswith(".jn"):
                found.append(os.path.abspath(path))
            continue
        for root, dirs, names in os.walk(path):
            dirs[:] = sorted(d for d in dirs if d not in skip_dirs and not d.startswith("."))
            for name in sorted(names):
                if name.endswith(".jn"):
                    found.append(os.path.abspath(os.path.join(root, name)))
    return found


def read_source(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def display_path(path: str) -> str:
    try:
        rel = os.path.relpath(path)
    except ValueError:
        return path
    return path if rel.startswith("..") else rel
