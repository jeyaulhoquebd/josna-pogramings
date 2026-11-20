"""`josna doctor`: জোছনা চালানোর জন্য কম্পিউটারে সব ঠিক আছে কিনা পরীক্ষা।"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys

from ._version import __version__

_OPTIONAL = [
    # (আমদানির নাম, pip নাম, কী কাজে লাগে)
    ("numpy", "numpy", "সংখ্যার হিসাব, এআই এর ভিত্তি (পাঠ ৪–১০)"),
    ("sklearn", "scikit-learn", "মেশিন লার্নিং — এআই মডিউল (পাঠ ৫–১০)"),
    ("pandas", "pandas", "টেবিল আকারের ডেটা বিশ্লেষণ (CSV, Excel)"),
    ("matplotlib", "matplotlib", "গ্রাফ আঁকা"),
    ("ipykernel", "ipykernel", "Jupyter নোটবুকে জোছনা"),
    ("jedi", "jedi", "VS Code এ numpy সহ পাইথন লাইব্রেরির সাজেশন"),
    ("torch", "torch", "ডিপ লার্নিং — গভীর_শিক্ষা (PyTorch)"),
    ("numba", "numba", "@দ্রুত — কাজ মেশিন কোডে কম্পাইল, প্রায় C এর গতি"),
    ("transformers", "transformers", "তৈরি এআই মডেল — ট্রান্সফর্মার (অনুবাদ, সারাংশ, শূন্যস্থান)"),
    ("anthropic", "anthropic", "Claude এআই — চ্যাট, এজেন্ট আর এডিটরের সহকারী"),
    ("PyInstaller", "pyinstaller", "josna build --exe — পাইথন ছাড়াই চলে এমন প্রোগ্রাম"),
]


def _ok(msg):
    print(f"  ✓ {msg}")


def _warn(msg, fix=None):
    print(f"  ⚠ {msg}")
    if fix:
        print(f"      সমাধান: {fix}")


def _bad(msg, fix=None):
    print(f"  ✗ {msg}")
    if fix:
        print(f"      সমাধান: {fix}")


def _ai_hardware() -> None:
    """এআই কোথায় চলবে: NVIDIA/Apple/AMD GPU নাকি CPU।"""
    import os
    _ok(f"CPU: {os.cpu_count()} থ্রেড — সব এআই কাজ CPU তে চলে")
    if importlib.util.find_spec("torch") is None:
        _warn("PyTorch নেই, তাই GPU দেখা হয়নি", "pip install torch --index-url https://download.pytorch.org/whl/cpu")
        return
    try:
        import torch
        if torch.cuda.is_available():
            _ok(f"NVIDIA GPU: {torch.cuda.get_device_name(0)} — গভীর_শিক্ষা নিজেই এটা ব্যবহার করবে")
            return
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            _ok("Apple GPU (Metal) — গভীর_শিক্ষা নিজেই এটা ব্যবহার করবে")
            return
    except Exception as e:  # noqa: BLE001
        _warn(f"PyTorch চালু করা যায়নি: {e}")
        return
    if importlib.util.find_spec("torch_directml") is not None:
        _ok("DirectML পাওয়া গেছে — Windows এ AMD/Intel GPU ব্যবহার হবে")
    elif sys.platform == "win32":
        _warn("NVIDIA GPU নেই; AMD/Intel GPU ব্যবহার করতে পারেন (পরীক্ষামূলক)", "pip install torch-directml")
    else:
        _warn("GPU পাওয়া যায়নি — CPU তেই চলবে (ছোট মডেলের জন্য যথেষ্ট)")


def run_doctor() -> int:
    problems = 0
    print(f"জোছনা ডাক্তার — সংস্করণ {__version__}\n")

    print("মূল জিনিস:")
    if sys.version_info >= (3, 9):
        _ok(f"পাইথন {sys.version.split()[0]} ({sys.executable})")
    else:
        problems += 1
        _bad(f"পাইথন {sys.version.split()[0]} — অন্তত ৩.৯ দরকার", "https://www.python.org/downloads/")

    encoding = (getattr(sys.stdout, "encoding", "") or "").lower()
    if "utf" in encoding:
        _ok(f"আউটপুটের এনকোডিং {encoding}")
    else:
        _warn(f"আউটপুটের এনকোডিং {encoding or 'অজানা'} — বাংলা ভেঙে যেতে পারে",
              "পরিবেশ চলক PYTHONIOENCODING=utf-8 দিন (josna কমান্ড নিজে থেকেই ঠিক করে নেয়)")

    josna_cmd = shutil.which("josna")
    if josna_cmd:
        _ok(f"josna কমান্ড পাওয়া গেছে ({josna_cmd})")
    else:
        _warn("josna কমান্ড PATH এ নেই — 'python -m josna' দিয়ে চালাতে হবে",
              "জোছনার ফোল্ডারে চালান: pip install -e .  তারপর Scripts ফোল্ডারটি PATH এ যোগ করুন")

    print("\nঐচ্ছিক লাইব্রেরি:")
    for module, pip_name, purpose in _OPTIONAL:
        if importlib.util.find_spec(module) is not None:
            _ok(f"{pip_name} — {purpose}")
        else:
            _warn(f"{pip_name} নেই — {purpose}", f"pip install {pip_name}")

    print("\nএআই চালানোর যন্ত্র:")
    _ai_hardware()

    print("\nএডিটর:")
    code = shutil.which("code")
    if not code:
        _warn("VS Code এর 'code' কমান্ড পাওয়া যায়নি", "https://code.visualstudio.com থেকে VS Code ইনস্টল করুন")
    else:
        try:
            result = subprocess.run([code, "--list-extensions"], capture_output=True, text=True, timeout=20,
                                    shell=sys.platform == "win32")
            installed = "josna.josna-language" in result.stdout
        except (OSError, subprocess.SubprocessError):
            installed = None
        if installed:
            _ok("VS Code এ জোছনা এক্সটেনশন ইনস্টল আছে (F5 চাপলে নিখুঁত বাংলা আউটপুট)")
        elif installed is False:
            _warn("VS Code এ জোছনা এক্সটেনশন নেই",
                  "code --install-extension editors/josna-language-<সংস্করণ>.vsix")
        else:
            _warn("VS Code এক্সটেনশন পরীক্ষা করা গেল না")

    if os.environ.get("JOSNA_NO_CACHE"):
        print("\nনোট: JOSNA_NO_CACHE চালু আছে — .jn মডিউল প্রতিবার নতুন করে কম্পাইল হবে।")

    print()
    if problems:
        print(f"{problems}টি জরুরি সমস্যা আছে। উপরের সমাধান দেখুন।")
        return 1
    print("সব ঠিক আছে! শুরু করতে:  josna শেখো")
    return 0
