"""বইয়ের উদাহরণ চালানোর জন্য: ইনপুট দেওয়া হলে টার্মিনালের মতো টাইপ করা লেখাটাও দেখায়।"""
import sys
import unicodedata

from josna import builtins_bn as b


def _echo(prompt=""):
    value = input(prompt).lstrip("﻿")
    print(value)
    return value


b.BN_BUILTINS[unicodedata.normalize("NFKC", "ইনপুট")] = _echo

from josna.cli import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
