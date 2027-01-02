"""`josna new`: নতুন প্রোজেক্ট, চাইলে তৈরি নমুনা থেকে।"""

from __future__ import annotations

import sys


def run_new(args) -> int:
    from .scaffold import new_project
    if not args:
        sys.stderr.write("ত্রুটি: প্রোজেক্টের নাম দিন, যেমন:  josna new আমার_প্রোজেক্ট\n")
        return 2
    return new_project(args[0])
