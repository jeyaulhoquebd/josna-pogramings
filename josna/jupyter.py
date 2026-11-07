"""`josna jupyter`: Jupyter এ "জোছনা" কার্নেল ইনস্টল করা।

কার্নেলটি আসলে সাধারণ IPython কার্নেল, যেটা শুরুতেই `josna` এক্সটেনশন
লোড করে নেয়। দরকার:  pip install ipykernel
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

KERNEL_NAME = "josna"


def _kernel_spec() -> dict:
    return {
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}", "--ext=josna"],
        "display_name": "জোছনা (Josna)",
        "language": "python",
        "metadata": {"debugger": True},
    }


def _fallback_dir() -> str:
    if sys.platform == "win32":
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "jupyter")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Jupyter")
    else:
        base = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "jupyter")
    return os.path.join(base, "kernels", KERNEL_NAME)


def install_kernel() -> int:
    try:
        import ipykernel  # noqa: F401
    except ImportError:
        print("Jupyter কার্নেলের জন্য ipykernel দরকার। ইনস্টল করুন:  pip install ipykernel")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "kernel.json"), "w", encoding="utf-8") as f:
            json.dump(_kernel_spec(), f, ensure_ascii=False, indent=2)
        try:
            from jupyter_client.kernelspec import KernelSpecManager
            dest = KernelSpecManager().install_kernel_spec(tmp, KERNEL_NAME, user=True, replace=True)
        except ImportError:
            dest = _fallback_dir()
            os.makedirs(dest, exist_ok=True)
            shutil.copy(os.path.join(tmp, "kernel.json"), os.path.join(dest, "kernel.json"))
    print(f"জোছনা কার্নেল ইনস্টল হয়েছে: {dest}")
    print("Jupyter Notebook বা VS Code এ কার্নেল হিসেবে \"জোছনা (Josna)\" বেছে নিন।")
    return 0
