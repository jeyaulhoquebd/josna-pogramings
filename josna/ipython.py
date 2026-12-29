"""IPython / Jupyter Notebook এ জোছনা।

নোটবুকের প্রথম সেলে লিখুন:
    %load_ext josna
এরপর প্রতিটি সেলে বাংলায় কোড লেখা যাবে। ইংরেজি পাইথনও চলবে।

অথবা `josna jupyter` চালিয়ে "জোছনা" নামে আলাদা কার্নেল ইনস্টল করুন।

যা যা হয়:
* সেলের কোড পাইথনে রূপান্তর হয়ে চলে
* সেলের ফল বাংলায় দেখায় (১৪৪, সত্য, [১, ২]), `বাংলা_আউটপুট(মিথ্যা)` দিলে ইংরেজিতে
* ত্রুটির বার্তা বাংলায় দেখায়
"""

from __future__ import annotations

import ast

from . import output
from .errors import format_error
from .runtime import setup

_BANGLA_TYPES = (int, float, complex, bool, list, tuple, dict, set, frozenset)
_state = {"ast_hook": False, "strict": False}


def transform_lines(lines):
    """IPython এর input transformer: একটি সেলের লাইনগুলো পাইথনে রূপান্তর।"""
    if not lines:
        return lines
    source = "".join(lines)
    if _state["ast_hook"]:
        # লাইন আর মন্তব্য হুবহু থাকে (ভুলের বার্তায় সেলের ঠিক লাইন দেখায়); জোছনার নিজস্ব নিয়মগুলো
        # (|>, সমান্তরালে, কঠোর ধরন) পরের ধাপে _AstPass গাছে বদলায়
        from . import transform
        from .translator import translate_marked
        _state["strict"] = transform.wants_strict(source)
        return translate_marked(source).splitlines(keepends=True)
    from .translator import to_python_source
    return to_python_source(source).splitlines(keepends=True)


class _AstPass:
    """IPython এর AST transformer: |>, সমান্তরালে আর কঠোর ধরন কে আসল রূপ দেয়।"""

    def visit(self, node):
        from . import transform
        try:
            return transform.transform(node, set(), _state["strict"], "<জোছনা>")
        except SyntaxError as e:
            # এখান থেকে ভুল তুললে IPython এই ধাপটাকেই বাদ দিয়ে দেয়; তাই ভুলটা সেলের কোড হয়ে ওঠে
            node.body = ast.parse(f"raise SyntaxError({e.msg!r}, ({e.filename!r}, {e.lineno!r}, "
                                  f"{e.offset!r}, {e.text!r}))").body
            return ast.fix_missing_locations(node)


_ast_pass = _AstPass()


def _pretty(obj, printer, cycle):
    if output.is_bangla():
        printer.text(output.format_value(obj, inner=True))
    else:
        printer.text(repr(obj))


def _show_error(shell, etype, value, tb, tb_offset=None):
    """IPython এর custom exception handler: ত্রুটি বাংলায় দেখায়।

    IPython এই কাজের ফেরত দেওয়া মান নিজে দেখায় না, তাই _showtraceback দিয়ে
    নিজেরাই পাঠাই। Jupyter এ এটা নোটবুকের লাল ত্রুটি-বাক্স হয়ে দেখায়।
    """
    stb = format_error(value, tb).rstrip("\n").splitlines()
    shell._showtraceback(etype, value, stb)
    return stb


def load(ipython):
    setup()
    transformers = ipython.input_transformers_cleanup
    if transform_lines not in transformers:
        transformers.append(transform_lines)
    ast_passes = getattr(ipython, "ast_transformers", None)
    if ast_passes is not None and _ast_pass not in ast_passes:
        ast_passes.append(_ast_pass)
    _state["ast_hook"] = ast_passes is not None

    formatters = getattr(getattr(ipython, "display_formatter", None), "formatters", None)
    if formatters and "text/plain" in formatters:
        plain = formatters["text/plain"]
        for kind in _BANGLA_TYPES:
            plain.for_type(kind, _pretty)

    if hasattr(ipython, "set_custom_exc"):
        ipython.set_custom_exc((Exception,), _show_error)


def unload(ipython):
    transformers = ipython.input_transformers_cleanup
    if transform_lines in transformers:
        transformers.remove(transform_lines)
    ast_passes = getattr(ipython, "ast_transformers", None)
    if ast_passes is not None and _ast_pass in ast_passes:
        ast_passes.remove(_ast_pass)
    _state["ast_hook"] = False

    formatters = getattr(getattr(ipython, "display_formatter", None), "formatters", None)
    if formatters and "text/plain" in formatters:
        plain = formatters["text/plain"]
        for kind in _BANGLA_TYPES:
            if plain.type_printers.get(kind) is _pretty:
                plain.pop(kind, None)

    if hasattr(ipython, "set_custom_exc"):
        ipython.set_custom_exc((), None)
