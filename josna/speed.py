"""`@দ্রুত`: জোছনার কাজকে মেশিন কোডে কম্পাইল করে প্রায় C এর গতিতে চালানো।

    @দ্রুত
    কাজ মৌলিক_গণনা(ন):
        গণনা = ০
        প্রতিটি ক মধ্যে পরিসর(২, ন):
            ...
        ফেরত গণনা

    @দ্রুত(সমান্তরাল=সত্য)              # সব CPU কোরে
    কাজ যোগফল(ক):
        মোট = ০.০
        প্রতিটি ই মধ্যে সমান্তরাল_পরিসর(দৈর্ঘ্য(ক)):
            মোট += ক[ই]
        ফেরত মোট

ভিতরে Numba (pip install numba)। সংখ্যা, numpy অ্যারে আর লুপের হিসাবে সবচেয়ে বেশি লাভ।
Numba না থাকলে, অথবা কাজটা কম্পাইল করা না গেলে (যেমন লেখা বা অভিধান নিয়ে জটিল কাজ),
কোনো ভুল হয় না — কাজটি সাধারণ গতিতেই চলে, আর একবার বাংলায় জানিয়ে দেয় কেন।
"""

from __future__ import annotations

import functools
import os
import sys
import warnings

_warned: set = set()


def _say(key: str, text: str) -> None:
    if key in _warned or os.environ.get("JOSNA_QUIET_FAST"):
        return
    _warned.add(key)
    sys.stderr.write(f"জোছনা @দ্রুত: {text}\n")


def available() -> bool:
    try:
        import numba  # noqa: F401
        return True
    except ImportError:
        return False


def _short_reason(e: BaseException) -> str:
    text = str(e).strip().splitlines()
    for line in text:
        line = line.strip()
        if line and not line.startswith(("During:", "File ", "^", "-")):
            return line[:160]
    return type(e).__name__


def fast(fn=None, *, সমান্তরাল: bool = False, parallel: bool | None = None, ক্যাশ: bool = True, cache: bool | None = None):
    """কাজকে মেশিন কোডে কম্পাইল করো (Numba njit)। না পারলে সাধারণ গতিতে চালাও।"""
    par = সমান্তরাল if parallel is None else parallel
    use_cache = ক্যাশ if cache is None else cache

    def wrap(func):
        name = getattr(func, "__name__", "কাজ")
        if not available():
            _say("numba", "Numba ইনস্টল নেই, তাই কাজগুলো সাধারণ গতিতে চলছে। দ্রুত করতে:  pip install numba")
            func.দ্রুত_কিনা = False
            return func
        import builtins

        import numba
        # কাজের ভিতরে সমান্তরাল_পরিসর যেন Numba নিজের prange হিসেবে চেনে
        builtins.সমান্তরাল_পরিসর = numba.prange

        filename = getattr(getattr(func, "__code__", None), "co_filename", "")
        can_cache = use_cache and os.path.isfile(filename)
        try:
            jitted = numba.njit(cache=can_cache, parallel=par)(func)
        except Exception as e:  # noqa: BLE001
            _say(f"wrap:{name}", f"'{name}' কম্পাইল করা গেল না ({_short_reason(e)}); সাধারণ গতিতে চলছে।")
            func.দ্রুত_কিনা = False
            return func

        state = {"ok": None}

        @functools.wraps(func)
        def run(*args, **kwargs):
            if state["ok"] is False:
                return func(*args, **kwargs)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")  # Numba এর ইংরেজি সতর্কবার্তা নয়
                    result = jitted(*args, **kwargs)
                state["ok"] = True
                return result
            except (numba.core.errors.TypingError, numba.core.errors.UnsupportedError,
                    numba.core.errors.LoweringError, NotImplementedError) as e:
                if state["ok"] is None:
                    state["ok"] = False
                    _say(f"run:{name}", f"'{name}' মেশিন কোডে চালানো গেল না ({_short_reason(e)}); "
                                        "সাধারণ গতিতে চলছে। সংখ্যা, তালিকা আর numpy অ্যারে নিয়ে কাজ হলে সবচেয়ে ভালো হয়।")
                    return func(*args, **kwargs)
                raise

        run.দ্রুত_কিনা = True
        run.মূল_কাজ = func
        run.py_func = func
        return run

    if fn is not None and callable(fn):
        return wrap(fn)
    return wrap


# সমান্তরাল_পরিসর: শুরুতে সাধারণ পরিসর; প্রথম @দ্রুত এর সময় Numba এর prange দিয়ে বদলায়
prange = range
