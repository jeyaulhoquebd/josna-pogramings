"""জোছনা — বাংলায় লেখা যায় এমন পাইথন-ভিত্তিক প্রোগ্রামিং ভাষা।"""

__version__ = "0.1.0"

from .translator import compile_source, translate  # noqa: E402
from .runtime import run_file, run_source, setup  # noqa: E402

__all__ = ["__version__", "translate", "compile_source", "run_file", "run_source", "setup"]
