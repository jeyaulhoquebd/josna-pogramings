"""জোছনা — বাংলায় লেখা যায় এমন পাইথন-ভিত্তিক প্রোগ্রামিং ভাষা।"""

from ._version import __version__
from .translator import compile_source, translate
from .runtime import run_file, run_source, setup

__all__ = ["__version__", "translate", "compile_source", "run_file", "run_source", "setup"]


def load_ipython_extension(ipython):
    """IPython / Jupyter এ `%load_ext josna` লিখলে জোছনা কোড চালানো যায়।"""
    from .ipython import load
    load(ipython)


def unload_ipython_extension(ipython):
    from .ipython import unload
    unload(ipython)
