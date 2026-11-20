"""জোছনার বাংলা বিল্ট-ইন ফাংশন ও ত্রুটির ধরন।

এগুলো পাইথনের `builtins` মডিউলে যোগ হয়, তাই প্রতিটি জোছনা ফাইল এবং
মডিউল থেকে কোনো আমদানি ছাড়াই ব্যবহার করা যায়। ইংরেজি নামগুলোও
(print, len ...) আগের মতোই কাজ করে।
"""

import builtins
import sys
import unicodedata

from . import output
from . import speed as _speed


def _input(prompt=""):
    """ইনপুট: input এর মতো, তবে শুরুতে আসা অদৃশ্য BOM অক্ষর বাদ দেয়
    (উইন্ডোজ PowerShell থেকে পাইপ করলে এটা আসে)।"""
    return input(prompt).lstrip("﻿")


_RAW = {
    # ইনপুট / আউটপুট
    "দেখাও": output.show,
    "বাংলা_আউটপুট": output.set_bangla,
    "ইনপুট": _input,
    "খোলো": open,
    # ধরন ও রূপান্তর
    "পূর্ণসংখ্যা": int,
    "দশমিক": float,
    "লেখা": str,
    "বুলিয়ান": bool,
    "তালিকা": list,
    "অভিধান": dict,
    "সেট": set,
    "টাপল": tuple,
    "বস্তু": object,
    "ধরন": type,
    # গণনা
    "দৈর্ঘ্য": len,
    "পরিসর": range,
    "যোগফল": sum,
    "সর্বোচ্চ": max,
    "সর্বনিম্ন": min,
    "পরম": abs,
    "গোল": round,
    "ঘাত": pow,
    # তালিকা নিয়ে কাজ
    "সাজাও": sorted,
    "উল্টাও": reversed,
    "গণনা": enumerate,
    "জোড়া": zip,
    "মানচিত্র": map,
    "ছাঁকো": filter,
    "সব": all,
    "যেকোনো": any,
    "পরবর্তী": next,
    "পুনরাবৃত্তিকারী": iter,
    # অক্ষর
    "অক্ষর": chr,
    "অক্ষরকোড": ord,
    # গতি (@দ্রুত — josna/speed.py)
    "দ্রুত": _speed.fast,
    "সমান্তরাল_পরিসর": _speed.prange,
    # বস্তু পরীক্ষা
    "উদাহরণকিনা": isinstance,
    "বৈশিষ্ট্যআছে": hasattr,
    # অন্যান্য
    "সাহায্য": getattr(builtins, "help", None),
    "প্রস্থান": sys.exit,
    # ত্রুটির ধরন
    "ত্রুটি": Exception,
    "মানত্রুটি": ValueError,
    "ধরনত্রুটি": TypeError,
    "সূচকত্রুটি": IndexError,
    "চাবিত্রুটি": KeyError,
    "শূন্যভাগত্রুটি": ZeroDivisionError,
    "ফাইলনেইত্রুটি": FileNotFoundError,
    "নামত্রুটি": NameError,
    "বৈশিষ্ট্যত্রুটি": AttributeError,
    "আমদানিত্রুটি": ImportError,
    "রানটাইমত্রুটি": RuntimeError,
    "এখনওবানানোহয়নি": NotImplementedError,
}

from .keywords import normalize_word  # noqa: E402

BN_BUILTINS = {
    normalize_word(name): value
    for name, value in _RAW.items()
    if value is not None
}


def install():
    """বাংলা নামগুলো পাইথনের builtins এ যোগ করে।"""
    for name, value in BN_BUILTINS.items():
        setattr(builtins, name, value)
    # জোছনার নিজস্ব নিয়মের (transform.py) চলার সময়ের সাহায্যকারী
    from . import transform
    builtins.__josna_run_parallel__ = transform.run_parallel
    builtins.__josna_check_arg__ = transform.check_arg
    builtins.__josna_check_return__ = transform.check_return
    builtins.__josna_check_var__ = transform.check_var
