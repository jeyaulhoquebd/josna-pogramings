"""IPython / Jupyter Notebook এ জোছনা।

নোটবুকের প্রথম সেলে লিখুন:
    %load_ext josna
এরপর প্রতিটি সেলে বাংলায় কোড লেখা যাবে। ইংরেজি পাইথনও চলবে।

অথবা `josna jupyter` চালিয়ে "জোছনা" নামে আলাদা কার্নেল ইনস্টল করুন।
"""

from __future__ import annotations

from .runtime import setup
from .translator import translate


def transform_lines(lines):
    """IPython এর input transformer: একটি সেলের লাইনগুলো পাইথনে রূপান্তর।"""
    if not lines:
        return lines
    return translate("".join(lines)).splitlines(keepends=True)


def load(ipython):
    setup()
    transformers = ipython.input_transformers_cleanup
    if transform_lines not in transformers:
        transformers.append(transform_lines)


def unload(ipython):
    transformers = ipython.input_transformers_cleanup
    if transform_lines in transformers:
        transformers.remove(transform_lines)
