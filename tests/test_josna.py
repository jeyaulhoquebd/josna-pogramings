"""জোছনার পরীক্ষা (tests)। চালাতে:  python -m unittest discover -s tests -v"""

import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import output, run_file, run_source, translate  # noqa: E402
from josna.builtins_bn import BN_BUILTINS  # noqa: E402
from josna.errors import format_error  # noqa: E402
from josna.keywords import ALIASES, KEYWORDS  # noqa: E402

FILENAME = "<জোছনা-পরীক্ষা>"


def _have_module(name):
    import importlib.util
    return importlib.util.find_spec(name) is not None


def run(source):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ns = run_source(source, FILENAME)
    return ns, out.getvalue()


def error_text(source):
    try:
        run(source)
    except BaseException as e:  # noqa: BLE001
        return format_error(e, e.__traceback__)
    raise AssertionError("ত্রুটি হওয়ার কথা ছিল")


class TranslatorTests(unittest.TestCase):
    def test_keywords(self):
        self.assertEqual(translate("যদি ক এবং না খ:\n    ফেরত সত্য\n"),
                         "if ক and not খ:\n    return True\n")

    def test_else_if_phrases(self):
        self.assertEqual(translate("নাহলে যদি ক:"), "elif ক:")
        self.assertEqual(translate("না হলে যদি ক:"), "elif ক:")
        self.assertEqual(translate("নাহলেযদি ক:"), "elif ক:")
        self.assertEqual(translate("না হলে:"), "else:")
        self.assertEqual(translate("নাহলে:"), "else:")

    def test_not_in_and_is_not(self):
        self.assertEqual(translate("ক না মধ্যে খ"), "ক not in খ")
        self.assertEqual(translate("ক হলো না কিছুনা"), "ক is not None")

    def test_strings_and_comments_untouched(self):
        src = 'দেখাও("যদি না ফেরত ১২৩")  # যদি ১২৩\n'
        self.assertEqual(translate(src), src)

    def test_fstring_inner_code(self):
        self.assertEqual(translate('f"{সত্য} এবং {ক যদি খ নাহলে গ}"'),
                         'f"{True} এবং {ক if খ else গ}"')
        self.assertEqual(translate('f"{{যদি}} {১০০:.২f}"'), 'f"{{যদি}} {100:.2f}"')

    def test_bangla_digits(self):
        self.assertEqual(translate("ক = ১২৩ + ৪.৫ - ০.০৫"), "ক = 123 + 4.5 - 0.05")

    def test_bom_ignored(self):
        self.assertEqual(translate("﻿যদি সত্য:"), "if True:")

    def test_danda(self):
        self.assertEqual(translate("দেখাও(১)।"), "দেখাও(1);")

    def test_attribute_after_dot_not_translated(self):
        self.assertEqual(translate("ক.সত্য"), "ক.সত্য")

    def test_aliases_everywhere(self):
        self.assertEqual(translate("ক.যোগকরো(১)"), "ক.append(1)")
        self.assertEqual(translate("কাজ __শুরু__(নিজ):"), "def __init__(নিজ):")
        self.assertEqual(translate("অভিভাবক().__শুরু__()"), "super().__init__()")

    def test_relative_import(self):
        self.assertEqual(translate("থেকে . আমদানি ক"), "from . import ক")

    def test_keyword_inside_longer_word(self):
        self.assertEqual(translate("যদিও = ১"), "যদিও = 1")
        self.assertEqual(translate("নাম = নাহলেও"), "নাম = নাহলেও")

    def test_line_count_preserved(self):
        src = "যদি সত্য:\n    দেখাও('''এক\nদুই''')\nনাহলে  যদি মিথ্যা:\n    পাস\n"
        self.assertEqual(src.count("\n"), translate(src).count("\n"))

    def test_english_python_unchanged(self):
        src = "if x:\n    print('hi')\nelse:\n    pass\n"
        self.assertEqual(translate(src), src)

    def test_no_name_overlap(self):
        self.assertFalse(set(KEYWORDS) & set(ALIASES))
        self.assertFalse(set(KEYWORDS) & set(BN_BUILTINS))
        self.assertFalse(set(ALIASES) & set(BN_BUILTINS))


class RuntimeTests(unittest.TestCase):
    def test_print(self):
        _, out = run('দেখাও("হ্যালো", ৫)')
        self.assertEqual(out, "হ্যালো ৫\n")

    def test_recursion(self):
        ns, _ = run("কাজ ফ(ন):\n    যদি ন <= ১:\n        ফেরত ১\n    ফেরত ন * ফ(ন - ১)\nফল = ফ(৫)\n")
        self.assertEqual(ns["ফল"], 120)

    def test_class_and_super(self):
        ns, _ = run(
            "শ্রেণী ক:\n"
            "    কাজ __শুরু__(নিজ, মান):\n"
            "        নিজ.মান = মান\n"
            "শ্রেণী খ(ক):\n"
            "    কাজ __শুরু__(নিজ):\n"
            "        অভিভাবক().__শুরু__(৭)\n"
            "    কাজ __লেখা__(নিজ):\n"
            "        ফেরত f\"মান={নিজ.মান}\"\n"
            "ফল = লেখা(খ())\n"
        )
        self.assertEqual(ns["ফল"], "মান=7")

    def test_try_except(self):
        ns, _ = run("চেষ্টা:\n    ক = ১ / ০\nধরো শূন্যভাগত্রুটি:\n    ক = -১\nঅবশেষে:\n    খ = সত্য\n")
        self.assertEqual(ns["ক"], -1)
        self.assertIs(ns["খ"], True)

    def test_method_aliases(self):
        ns, _ = run('ত = [৩, ১, ২]\nত.ক্রমেসাজাও()\nত.যোগকরো(৪)\nল = "-".জুড়ে(["ক", "খ"])\n')
        self.assertEqual(ns["ত"], [1, 2, 3, 4])
        self.assertEqual(ns["ল"], "ক-খ")

    def test_stdlib_math(self):
        ns, _ = run("আমদানি গণিত\nক = গণিত.মৌলিক_কিনা(৭)\nখ = গণিত.ফিবোনাচি(৬)\n")
        self.assertIs(ns["ক"], True)
        self.assertEqual(ns["খ"], [0, 1, 1, 2, 3, 5])

    def test_stdlib_data_structures(self):
        ns, _ = run("আমদানি ডেটাকাঠামো\nস = ডেটাকাঠামো.স্ট্যাক()\nস.রাখো(১)\nস.রাখো(২)\nফ = স.বেরকরো()\n"
                    "ঘ = ডেটাকাঠামো.বাইনারি_সার্চ([১, ৩, ৫, ৭], ৫)\n")
        self.assertEqual(ns["ফ"], 2)
        self.assertEqual(ns["ঘ"], 2)

    def test_import_local_jn_module(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "সহায়ক.jn"), "w", encoding="utf-8") as f:
                f.write("কাজ দ্বিগুণ(ক):\n    ফেরত ক * ২\n")
            main = os.path.join(folder, "প্রধান.jn")
            with open(main, "w", encoding="utf-8") as f:
                f.write("আমদানি সহায়ক\nফল = সহায়ক.দ্বিগুণ(২১)\n")
            ns = run_file(main)
            sys.modules.pop("সহায়ক", None)
            sys.path.remove(folder)
        self.assertEqual(ns["ফল"], 42)


class BanglaOutputTests(unittest.TestCase):
    def tearDown(self):
        output.set_bangla(True)

    def test_values_in_bangla(self):
        _, out = run('দেখাও(১০২৪, ৭৫.০, সত্য, মিথ্যা, কিছুনা)')
        self.assertEqual(out, "১০২৪ ৭৫.০ সত্য মিথ্যা কিছুনা\n")

    def test_containers(self):
        _, out = run('দেখাও([১, সত্য, "ক"], (২,), {"রোল": ৭, "পাস": কিছুনা})')
        self.assertEqual(out, "[১, সত্য, 'ক'] (২,) {'রোল': ৭, 'পাস': কিছুনা}\n")

    def test_numbers_inside_text(self):
        _, out = run('ক = ১৫৭৫.৫\nদেখাও(f"ব্যালেন্স: {ক} টাকা, ফাইল file2.txt, 0x1f")')
        self.assertEqual(out, "ব্যালেন্স: ১৫৭৫.৫ টাকা, ফাইল file2.txt, 0x1f\n")

    def test_computation_unchanged(self):
        ns, _ = run("ক = লেখা(৫)\n")
        self.assertEqual(ns["ক"], "5")

    def test_print_stays_english(self):
        _, out = run("print(৫, সত্য)")
        self.assertEqual(out, "5 True\n")

    def test_switch_off(self):
        _, out = run("বাংলা_আউটপুট(মিথ্যা)\nদেখাও(৫, সত্য)")
        self.assertEqual(out, "5 True\n")

    def test_format_value(self):
        self.assertEqual(output.format_value(-3.5), "-৩.৫")
        self.assertEqual(output.format_value(1e-05), "১e-০৫")
        self.assertEqual(output.format_value(set()), "set()")


class ErrorMessageTests(unittest.TestCase):
    def test_type_names_in_bangla(self):
        msg = error_text('ক = ৫ + "টাকা"\n')
        self.assertIn("পূর্ণসংখ্যা", msg)
        self.assertIn("লেখা", msg)

    def test_unpack_message(self):
        msg = error_text("ক, খ = [১, ২, ৩]\n")
        self.assertIn("মান বেশি হয়ে গেছে", msg)

    def test_name_error_in_bangla(self):
        msg = error_text("দেখাও(অজানা)\n")
        self.assertIn("নাম-ত্রুটি", msg)
        self.assertIn("অজানা", msg)
        self.assertIn("লাইন ১", msg)

    def test_suggestion(self):
        msg = error_text("দেখাউ(১)\n")
        self.assertIn("দেখাও", msg)

    def test_syntax_error_shows_original_line(self):
        msg = error_text("যদি ক > ১\n    পাস\n")
        self.assertIn("বাক্যগঠন-ত্রুটি", msg)
        self.assertIn("যদি ক > ১", msg)

    def test_zero_division(self):
        msg = error_text("ক = ১\nখ = ক / ০\n")
        self.assertIn("শূন্য দিয়ে ভাগ করা যায় না", msg)
        self.assertIn("লাইন ২", msg)


def _write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _quiet(fn, *args, **kwargs):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        result = fn(*args, **kwargs)
    return result, out.getvalue()


class CacheTests(unittest.TestCase):
    def setUp(self):
        self._saved = sys.dont_write_bytecode
        sys.dont_write_bytecode = False  # PYTHONDONTWRITEBYTECODE সেট থাকলেও পরীক্ষা চলুক

    def tearDown(self):
        sys.dont_write_bytecode = self._saved

    def test_cache_respects_dont_write_bytecode(self):
        from josna.cache import cache_path, load_code
        sys.dont_write_bytecode = True
        with tempfile.TemporaryDirectory() as folder:
            path = _write(folder, "খ.jn", "ক = ১\n")
            load_code(path)
            self.assertFalse(os.path.exists(cache_path(path)))

    def test_cache_written_and_invalidated(self):
        from josna.cache import cache_path, load_code
        with tempfile.TemporaryDirectory() as folder:
            path = _write(folder, "মডিউল.jn", "ক = ১\n")
            ns = {}
            exec(load_code(path), ns)
            self.assertEqual(ns["ক"], 1)
            self.assertTrue(os.path.isfile(cache_path(path)))
            # ফাইল বদলালে পুরনো ক্যাশ ব্যবহার হবে না
            _write(folder, "মডিউল.jn", "ক = ২২\n")
            os.utime(path, ns=(1, 1))
            ns = {}
            exec(load_code(path), ns)
            self.assertEqual(ns["ক"], 22)


class CheckerTests(unittest.TestCase):
    def test_clean_file(self):
        from josna.checker import check_source
        self.assertEqual(check_source("ক = ১\nদেখাও(ক)\n", "x.jn"), [])

    def test_syntax_error(self):
        from josna.checker import check_source
        problems = check_source("ক = ১\nযদি ক > ১\n    পাস\n", "x.jn")
        self.assertEqual([(p.severity, p.line) for p in problems], [("error", 2)])

    def test_typo_warning_with_suggestion(self):
        from josna.checker import check_source
        problems = check_source("মোট = ৫\nদেখাও(মোঠ)\n", "x.jn")
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0].severity, "warning")
        self.assertIn("মোট", problems[0].message)

    def test_names_from_all_scopes_are_known(self):
        from josna.checker import check_source
        src = ("আমদানি os\nকাজ ফ(ক, *খ, **গ):\n    ফেরত [x প্রতিটি x মধ্যে খ]\n"
               "চেষ্টা:\n    পাস\nধরো ত্রুটি হিসেবে ভুল:\n    দেখাও(ভুল, os)\n")
        self.assertEqual(check_source(src, "x.jn"), [])

    def test_run_check_exit_codes(self):
        from josna.checker import run_check
        with tempfile.TemporaryDirectory() as folder:
            _write(folder, "ভালো.jn", "দেখাও(১)\n")
            self.assertEqual(_quiet(run_check, [folder])[0], 0)
            _write(folder, "খারাপ.jn", "যদি\n")
            code, out = _quiet(run_check, [folder], machine=True)
            self.assertEqual(code, 1)
            self.assertRegex(out, r"খারাপ\.jn:1:\d+: error: ")

    def _span(self, src):
        from josna.checker import check_source
        p = check_source(src, "x.jn")[0]
        return p.severity, p.line, src.splitlines()[p.line - 1][p.col:p.end_col]

    def test_exact_columns_for_red_underline(self):
        # কিওয়ার্ড রূপান্তরে (যদি → if) কলাম বদলায়, তবু দাগ পড়বে ঠিক শব্দটির নিচে
        self.assertEqual(self._span("নাম = ১\nযদি সত্য এবং নাম:\n    দেখাও(নমা)\n"),
                         ("warning", 3, "নমা"))
        # পাইথন ৩.৯ ভুলের শেষটা জানায় না (দাগ শুধু প্রথম শব্দে), আর কোন বন্ধনী খোলা রয়ে গেছে তাও বলে না
        whole, bracket = ("ফেরত ৫", "(") if sys.version_info >= (3, 10) else ("ফেরত", "২")
        self.assertEqual(self._span("দেখাও('ক')\nফেরত ৫\n"), ("error", 2, whole))
        self.assertEqual(self._span("ফল = যোগফল(১, ২\n"), ("error", 1, bracket))
        self.assertEqual(self._span("যদি সত্য:\nদেখাও(১)\n")[:2], ("error", 2))

    def test_suggests_own_names_first(self):
        from josna.checker import check_source
        p = check_source("নাম = 'ক'\nদেখাও(নমা)\n", "x.jn")[0]
        self.assertIn("'নাম'", p.message)

    def test_source_map(self):
        from josna.translator import translate_with_map
        src = "যদি ক এবং না খ:\n    দেখাও(মোট)\n"
        py, smap = translate_with_map(src)
        self.assertEqual(py.splitlines()[0], "if ক and not খ:")
        self.assertEqual(smap.to_source(1, py.index("খ")), (1, src.index("খ")))
        line2 = py.splitlines()[1]
        self.assertEqual(smap.to_source(2, line2.index("মোট")), (2, src.splitlines()[1].index("মোট")))

    def test_json_and_serve(self):
        import json
        from josna.checker import run_check, serve
        with tempfile.TemporaryDirectory() as folder:
            _write(folder, "খারাপ.jn", "দেখাও(অজানা)\n")
            code, out = _quiet(run_check, [folder], as_json=True)
            self.assertEqual(code, 0)
            found = json.loads(out)
            self.assertEqual(found[0]["code"], "undefined-name")
            self.assertEqual((found[0]["col"], found[0]["end_col"]), (6, 11))
        stdin = io.StringIO(json.dumps({"id": 3, "path": "a.jn", "source": "যদি\n"}) + "\nভাঙা\n")
        stdout = io.StringIO()
        serve(stdin, stdout)
        replies = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(replies[0]["id"], 3)
        self.assertEqual(replies[0]["problems"][0]["severity"], "error")
        self.assertIn("error", replies[1])  # ভাঙা অনুরোধেও পরীক্ষক বন্ধ হয় না


class IntelliSenseTests(unittest.TestCase):
    def _complete(self, src, trigger=""):
        from josna.complete import complete
        lines = src.split("\n")
        items = complete(src, len(lines), len(lines[-1]), "x.jn", trigger)["items"]
        return [i["label"] for i in sorted(items, key=lambda i: (i["sort"], i["label"]))]

    def test_block_followers_come_first(self):
        self.assertEqual(set(self._complete("যদি ক:\n    পাস\nন")[:2]), {"নাহলে", "নাহলে যদি"})
        self.assertEqual(set(self._complete("চেষ্টা:\n    পাস\nধ")[:2]), {"ধরো", "অবশেষে"})

    def test_next_word_after_space(self):
        self.assertEqual(self._complete("প্রতিটি ফল ", " "), ["মধ্যে"])
        self.assertEqual(self._complete("থেকে গণিত ", " "), ["আমদানি"])
        self.assertEqual(self._complete("নাহলে ", " "), ["যদি"])
        self.assertEqual(self._complete("ক = ১ ", " "), [])  # সাধারণ স্পেসে কিছু ভেসে উঠবে না

    def test_english_and_roman_find_bangla_keywords(self):
        from josna.complete import complete
        items = {i["label"]: i for i in complete("i", 1, 1, "x.jn")["items"]}
        self.assertIn("if", items["যদি"]["filter"])
        self.assertIn("jodi", items["যদি"]["filter"])
        self.assertIn("print", items["দেখাও"]["filter"])
        self.assertEqual(items["দেখাও"]["insert"], "দেখাও($0)")

    def test_own_names_and_nothing_in_strings(self):
        labels = self._complete("মোট = ০\nকাজ যোগ(ক, খ):\n    ফেরত ক\nদেখাও(ম")
        self.assertIn("মোট", labels)
        self.assertIn("যোগ", labels)
        self.assertEqual(self._complete("দেখাও('দে"), [])
        self.assertEqual(self._complete("# মন্তব্য দে"), [])

    def test_josna_module_and_self_members(self):
        labels = self._complete("আমদানি গণিত\nগণিত.")
        self.assertIn("ফ্যাক্টরিয়াল", labels)
        self.assertIn("মৌলিক_কিনা", labels)
        src = "শ্রেণী ছাত্র:\n    কাজ __শুরু__(নিজ, নাম):\n        নিজ.নাম = নাম\n    কাজ ক(নিজ):\n        ফেরত নিজ."
        self.assertEqual(set(self._complete(src)), {"নাম", "ক"})

    def test_import_suggests_josna_libraries(self):
        labels = self._complete("আমদানি ", " ")
        for name in ("গণিত", "বাংলা", "এআই"):
            self.assertIn(name, labels)

    @unittest.skipUnless(_have_module("jedi"), "jedi নেই")
    def test_list_methods_in_bangla(self):
        labels = self._complete("ফল = [১, ২]\nফল.যো")
        self.assertIn("যোগকরো", labels)

    def test_signature_help(self):
        from josna.complete import signature
        s = signature("দেখাও('ক', ", 1, 11, "x.jn")
        self.assertEqual(s["params"][0], "*মানগুলো")
        self.assertEqual(s["active"], 0)
        s = signature("দেখাও('ক', sep=", 1, 15, "x.jn")
        self.assertEqual(s["active"], 1)
        src = "কাজ যোগ(ক, খ=২):\n    ফেরত ক\nযোগ(১, "
        s = signature(src, 3, 7, "x.jn")
        self.assertEqual((s["label"], s["active"]), ("যোগ(ক, খ=2)", 1))
        self.assertIsNone(signature("ক = ১", 1, 5, "x.jn"))

    def test_hover_in_bangla(self):
        from josna.complete import hover
        self.assertIn("`if`", hover("যদি সত্য:", 1, 1, "x.jn")["md"])
        self.assertIn("elif", hover("নাহলে যদি ক:", 1, 7, "x.jn")["md"])
        h = hover("কাজ যোগ(ক):\n    '''যোগ করে'''\n    ফেরত ক\nযোগ(১)", 4, 1, "x.jn")
        self.assertIn("যোগ করে", h["md"])

    def test_server_handles_complete(self):
        import json
        from josna.checker import serve
        req = {"id": 1, "op": "complete", "path": "x.jn", "source": "প্রতিটি ক ", "line": 1, "col": 11,
               "trigger": " "}
        out = io.StringIO()
        serve(io.StringIO(json.dumps(req) + "\n"), out)
        reply = json.loads(out.getvalue())
        self.assertEqual([i["label"] for i in reply["items"]], ["মধ্যে"])


class ChartTests(unittest.TestCase):
    def setUp(self):
        from josna.runtime import setup
        setup()
        os.environ["JOSNA_NO_BROWSER"] = "1"

    def test_all_chart_kinds_make_valid_svg(self):
        import xml.dom.minidom
        _, out = run(
            "আমদানি চার্ট\n"
            "ফল = [চার্ট.বার(['ক', 'খ'], [৩, ৫], শিরোনাম='বার'),\n"
            "      চার্ট.বার(['ক', 'খ'], {'২০২৪': [১, ২], '২০২৫': [৩, ৪]}),\n"
            "      চার্ট.রেখা([১, ২, ৩], [২, ৪, ৩], x_নাম='দিন'),\n"
            "      চার্ট.রেখা(['জানু', 'ফেব্রু'], {'চাল': [১, ২], 'ডাল': [২, ১]}),\n"
            "      চার্ট.বিন্দু([১, ২, ৩], [৩, ১, ২], দল=['ক', 'খ', 'ক']),\n"
            "      চার্ট.পাই(['ক', 'খ', 'গ'], [১, ১, ২]),\n"
            "      চার্ট.হিস্টোগ্রাম([১, ২, ২, ৩, ৩, ৩, ৪], ভাগ=৪)]\n"
            "প্রতিটি চ মধ্যে ফল:\n    দেখাও(চ.ছবি)\n"
        )
        svgs = [s for s in out.split("\n<svg")]
        self.assertEqual(out.count("<svg "), 7)
        for block in out.split("</svg>")[:-1]:
            xml.dom.minidom.parseString(block[block.index("<svg"):] + "</svg>")
        self.assertIn("বার", out)
        self.assertIn("২০২৫", out)  # দলের নাম লেজেন্ডে
        self.assertTrue(svgs)

    def test_panel_mode_emits_marker(self):
        from josna import rich
        old = os.environ.get("JOSNA_PANEL")
        os.environ["JOSNA_PANEL"] = "1"
        try:
            _, out = run("আমদানি চার্ট\nচার্ট.পাই(['ক'], [১], শিরোনাম='শি').দেখাও()\n")
        finally:
            if old is None:
                os.environ.pop("JOSNA_PANEL")
        self.assertTrue(out.startswith(rich.START))
        import json
        payload = json.loads(out[len(rich.START):out.index(rich.END)])
        self.assertEqual((payload["kind"], payload["title"]), ("svg", "শি"))

    def test_nice_ticks(self):
        from josna.svgchart import nice_ticks
        self.assertEqual(nice_ticks(0, 95), [0, 20, 40, 60, 80, 100])
        self.assertEqual(nice_ticks(5, 5)[0] <= 5 <= nice_ticks(5, 5)[-1], True)


@unittest.skipUnless(_have_module("pandas"), "pandas নেই")
class DataModuleTests(unittest.TestCase):
    def setUp(self):
        from josna.runtime import setup
        setup()

    def test_analysis(self):
        ns, out = run(
            "আমদানি ডেটা\n"
            "ট = ডেটা.নমুনা('ছাত্র')\n"
            "গ = ট.গড়('গণিত')\n"
            "ভালো = ট.যেখানে('গণিত', '>=', ৯০)\n"
            "নাম = ভালো.কলাম('নাম')\n"
            "দল = ট.দলে_ভাগ('শাখা').গণনা()\n"
            "ট.নতুন_কলাম('মোট', লাম্বডা স: স['গণিত'] + স['বাংলা'])\n"
            "শীর্ষ = ট.শীর্ষ('মোট', ১).কলাম('নাম')[০]\n"
            "বিবরণ = ট.বিবরণ().কলাম('মাপ')\n"
            "মধ্যে_আছে = ট.যেখানে('শাখা', 'মধ্যে', ['বাণিজ্য']).সারি_সংখ্যা\n"
            "দেখাও(ট.প্রথম(২))\n"
        )
        self.assertAlmostEqual(ns["গ"], 76.6)
        self.assertEqual(ns["নাম"], ["সুমি", "তানিয়া"])
        self.assertEqual(dict(zip(ns["দল"].কলাম("শাখা"), ns["দল"].কলাম("সংখ্যা"))),
                         {"বাণিজ্য": 3, "বিজ্ঞান": 4, "মানবিক": 3})
        self.assertEqual(ns["শীর্ষ"], "তানিয়া")
        self.assertIn("গড়", ns["বিবরণ"])
        self.assertEqual(ns["মধ্যে_আছে"], 3)
        self.assertIn("রহিম", out)
        self.assertIn("৮৫", out)  # বাংলা অঙ্কে

    def test_save_and_open_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext in ("csv", "json", "xlsx"):
                if ext == "xlsx" and not _have_module("openpyxl"):
                    continue
                path = os.path.join(folder, f"ক.{ext}").replace("\\", "/")
                ns, _ = run(
                    "আমদানি ডেটা\n"
                    f"ডেটা.নতুন({{'নাম': ['ক', 'খ'], 'বয়স': [১০, ১২]}}).সংরক্ষণ('{path}')\n"
                    f"ফেরত_আসা = ডেটা.খোলো('{path}').কলাম('বয়স')\n"
                )
                self.assertEqual(ns["ফেরত_আসা"], [10, 12], ext)

    def test_panel_table(self):
        from josna import rich
        os.environ["JOSNA_PANEL"] = "1"
        try:
            _, out = run("আমদানি ডেটা\nদেখাও(ডেটা.নমুনা('আবহাওয়া'))\n")
        finally:
            os.environ.pop("JOSNA_PANEL")
        import json
        payload = json.loads(out[len(rich.START):out.index(rich.END)])
        self.assertEqual(payload["kind"], "table")
        self.assertEqual(payload["columns"][0], "শহর")
        self.assertEqual(payload["rows"][0][1], "৩২.৫")


class LanguageModuleTests(unittest.TestCase):
    def setUp(self):
        from josna.runtime import setup
        setup()

    def test_transliteration(self):
        from josna.bnlp import to_bangla
        cases = {"ami bhalo achi": "আমি ভালো আছি", "pakhi": "পাখি", "chhobi": "ছবি", "shikkhok": "শিক্ষক",
                 "biggan": "বিজ্ঞান", "bakyo": "বাক্য", "Thakur": "ঠাকুর", "2024 sal": "2024 সাল"}
        for latin, bangla in cases.items():
            self.assertEqual(to_bangla(latin), bangla, latin)

    def test_sentiment(self):
        ns, _ = run(
            "আমদানি ভাষা\n"
            "ক = ভাষা.মনোভাব('খাবারটা খুব মজার ছিল')\n"
            "খ = ভাষা.মনোভাব('সিনেমাটা ভালো না')\n"
            "গ = ভাষা.মনোভাব('ঢাকা বাংলাদেশের রাজধানী')\n"
            "ঘ = ভাষা.মনোভাব('সে খুশি নয়')\n"
            "শব্দ = ভাষা.বেশি_আসা_শব্দ('আমি ভাত খাই। ভাত ভালো।', ১)\n"
        )
        self.assertEqual((ns["ক"], ns["খ"], ns["গ"], ns["ঘ"]), ("ইতিবাচক", "নেতিবাচক", "নিরপেক্ষ", "নেতিবাচক"))
        self.assertEqual(ns["শব্দ"], [("ভাত", 2)])

    @unittest.skipUnless(_have_module("sklearn"), "scikit-learn নেই")
    def test_text_classifier(self):
        ns, _ = run(
            "আমদানি ভাষা\n"
            "বাক্য, উত্তর = ভাষা.নমুনা_বাক্য()\n"
            "ম = ভাষা.লেখা_শ্রেণীবিভাজক().শেখো(বাক্য, উত্তর)\n"
            "ফল = ম.অনুমান(['আজকের খাবার দারুণ মজার', 'বাসটা দেরিতে এলো, খুব বিরক্ত'])\n"
            "নি = ম.নির্ভুলতা(বাক্য, উত্তর)\n"
        )
        self.assertEqual(ns["ফল"], ["ইতিবাচক", "নেতিবাচক"])
        self.assertGreater(ns["নি"], 0.9)


class _FakeStream:
    def __init__(self, text, record):
        self.text, self.record = text, record

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    @property
    def text_stream(self):
        yield from (self.text[:3], self.text[3:])

    def get_final_message(self):
        import types
        block = types.SimpleNamespace(type="text", text=self.text)
        return types.SimpleNamespace(content=[block], stop_reason="end_turn")


class ChatModuleTests(unittest.TestCase):
    def test_assistant_keeps_history_and_uses_fallbacks(self):
        import types
        from josna.runtime import setup
        setup()
        calls = []

        def stream(**kwargs):
            calls.append(kwargs)
            return _FakeStream(f"উত্তর {len(calls)}", calls)

        client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(stream=stream)))
        import builtins
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ns = run_source(
                "আমদানি চ্যাট\n"
                "বট = চ্যাট.সহকারী('তুমি শিক্ষক', চিন্তা='কম', ক্লায়েন্ট=নকল)\n"
                "প্রথম = বট.বলো('হ্যালো')\n"
                "দ্বিতীয় = বট.জিজ্ঞেস_করো('আবার')\n",
                FILENAME, {"নকল": client, "__builtins__": builtins, "__name__": "__main__"},
            )
        self.assertEqual((ns["প্রথম"], ns["দ্বিতীয়"]), ("উত্তর 1", "উত্তর 2"))
        self.assertIn("উত্তর 1", buf.getvalue())       # বলো() লেখা দেখায়
        self.assertNotIn("উত্তর 2", buf.getvalue())    # জিজ্ঞেস_করো() চুপচাপ
        second = calls[1]
        self.assertEqual(second["model"], "claude-opus-5-5")
        self.assertEqual(second["fallbacks"], "default")
        self.assertEqual(second["betas"], ["server-side-fallback-2026-07-01"])
        self.assertEqual(second["output_config"], {"effort": "low"})
        self.assertEqual([m["role"] for m in second["messages"]], ["user", "assistant", "user"])
        self.assertIn("তুমি শিক্ষক", second["system"])


def _tk_available():
    try:
        import tkinter
        root = tkinter.Tk()
        root.destroy()
        return True
    except Exception:  # noqa: BLE001 — ডিসপ্লে নেই (যেমন CI সার্ভার)
        return False


@unittest.skipUnless(_tk_available(), "ডিসপ্লে নেই")
class GuiModuleTests(unittest.TestCase):
    def test_window_widgets(self):
        ns, _ = run(
            "আমদানি জানালা\n"
            "জ = জানালা.জানালা('পরীক্ষা')\n"
            "লে = জ.লেবেল('শুরু')\n"
            "বা = জ.ইনপুট_বাক্স('১২')\n"
            "টি = জ.টিক_বক্স('রাজি', শুরুতে=সত্য)\n"
            "তা = জ.বাছাই_তালিকা(['ক', 'খ'])\n"
            "ড্র = জ.ড্রপডাউন(['এক', 'দুই'])\n"
            "চাপ = []\n"
            "বো = জ.বোতাম('চাপো', লাম্বডা: চাপ.append(বা.সংখ্যা))\n"
            "লে.মান = ৪২\n"
            "বো.tk.invoke()\n"
            "তা.রাখো('গ')\n"
            "ফল = (লে.মান, চাপ, টি.মান, তা.সব, ড্র.মান)\n"
            "জ.বন্ধ_করো()\n"
        )
        self.assertEqual(ns["ফল"], ("৪২", [12], True, ["ক", "খ", "গ"], "এক"))

    def test_game_engine_steps(self):
        ns, _ = run(
            "আমদানি খেলা\n"
            "খ = খেলা.খেলা('পরীক্ষা', প্রস্থ=২০০, উচ্চতা=১০০)\n"
            "বল = খ.বৃত্ত(৫০, ৫০, ব্যাসার্ধ=১০).গতি(৫, ০)\n"
            "দেয়াল = খ.আয়তক্ষেত্র(৮০, ৩০, প্রস্থ=১০, উচ্চতা=৪০)\n"
            "লেগেছে = []\n"
            "খ.প্রতি_ধাপে(লাম্বডা: লেগেছে.append(খ.ধাপ) যদি বল.ছুঁয়েছে(দেয়াল) নাহলে কিছুনা)\n"
            "প্রতিটি _ মধ্যে পরিসর(১০):\n    খ._ধাপ()\n"
            "বলের_x = বল.x\n"
            "খ._চাপা_কী.add('Left')\n"
            "বাম = খ.চাপা('বাম')\n"
            "খ.শেষ('শেষ')\n"
            "খ._ধাপ()\n"
            "শেষের_ধাপ = খ.ধাপ\n"
            "খ.বন্ধ_করো()\n"
        )
        self.assertEqual(ns["বলের_x"], 100)
        self.assertIn(ns["লেগেছে"][0], (4, 5))  # tk এর সীমায় ১ পিক্সেল বাড়তি থাকে
        self.assertTrue(ns["বাম"])
        self.assertEqual(ns["শেষের_ধাপ"], 10)  # শেষ() এর পরে খেলা থামে


class WebsiteModuleTests(unittest.TestCase):
    def test_routes_and_server(self):
        ns, _ = run(
            "আমদানি ওয়েবসাইট\n"
            "সা = ওয়েবসাইট.সাইট()\n"
            "@সা.পাতা('/হ্যালো/<নাম>')\n"
            "কাজ হ্যালো(অ, নাম):\n    ফেরত ওয়েবসাইট.নকশা('<p>{{ নাম }}</p>', নাম=নাম)\n"
            "@সা.পাতা('/বর্গ/<সংখ্যা:ন>')\n"
            "কাজ বর্গ(অ, ন):\n    ফেরত {'ফল': ন * ন}\n"
            "@সা.পাতা('/যোগ', পদ্ধতি=['POST'])\n"
            "কাজ যোগ(অ):\n    ফেরত {'ফল': অ.জেসন['ক'] + অ.জেসন['খ']}\n"
            "@সা.পাতা('/ফর্ম', পদ্ধতি=['POST'])\n"
            "কাজ ফর্ম(অ):\n    ফেরত অ.ফর্ম['নাম']\n"
            "ক = সা.পরীক্ষা('/হ্যালো/<রহিম>')\n"
            "খ = সা.পরীক্ষা('/বর্গ/১২')\n"
            "গ = সা.পরীক্ষা('/যোগ', 'POST', তথ্য={'ক': ২, 'খ': ৩})\n"
            "ঘ = সা.পরীক্ষা('/ফর্ম', 'POST', ফর্ম={'নাম': 'জোছনা'})\n"
            "ঙ = (সা.পরীক্ষা('/যোগ')[০], সা.পরীক্ষা('/নেই')[০])\n"
            "সার্ভার = সা.সার্ভার(পোর্ট=০)\n"
        )
        self.assertEqual(ns["ক"], (200, "<p>&lt;রহিম&gt;</p>"))
        self.assertEqual(ns["খ"], (200, '{"ফল": 144}'))
        self.assertEqual(ns["গ"], (200, '{"ফল": 5}'))
        self.assertEqual(ns["ঘ"], (200, "জোছনা"))
        self.assertEqual(ns["ঙ"], (405, 404))

        import threading
        import urllib.parse
        import urllib.request
        server = ns["সার্ভার"]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            port = server.server_address[1]
            url = f"http://127.0.0.1:{port}/" + urllib.parse.quote("বর্গ/৯")
            with urllib.request.urlopen(url) as resp:
                self.assertEqual(resp.read().decode("utf-8"), '{"ফল": 81}')
        finally:
            server.shutdown()
            server.server_close()


class ConvertTests(unittest.TestCase):
    PY = (
        "import math\n"
        "class P:\n"
        "    def __init__(self, x):\n"
        "        super().__init__()\n"
        "        self.items = []\n"
        "def main():\n"
        "    nums = [3, 1]\n"
        "    nums.append(2)\n"
        "    for i, n in enumerate(sorted(nums)):\n"
        "        if n > 1 and not n == 5:\n"
        "            print(i, n, sep=': ')\n"
        "        elif n is None:\n"
        "            pass\n"
        "    print(f'{len(nums)} টি')  # মন্তব্য অক্ষত\n"
        "    return ' '.join(['a']).upper()\n"
    )

    def test_converts_and_runs_the_same(self):
        from josna.convert import python_to_josna
        out = python_to_josna(self.PY)
        # পাইথন ৩.১২ এর আগে f-লেখার ভিতরটা টোকেনাইজারে দেখা যায় না, তাই সেখানে নাম ইংরেজিই থাকে (চলে একই)
        in_text = "দৈর্ঘ্য" if sys.version_info >= (3, 12) else "len"
        for bn in ("আমদানি math", "শ্রেণী P", "কাজ __শুরু__(self, x)", "অভিভাবক().__শুরু__()",
                   ".যোগকরো(2)", "প্রতিটি i, n মধ্যে গণনা(সাজাও(nums))", "নাহলে যদি n হলো কিছুনা",
                   "দেখাও(i, n, sep=': ')", f"f'{{{in_text}(nums)}} টি'", "# মন্তব্য অক্ষত", ".জুড়ে(['a']).বড়হাতের()"):
            self.assertIn(bn, out)
        ns, printed = run(out + "ফল = main()\n")
        self.assertEqual(ns["ফল"], "A")
        self.assertEqual(printed, "১: ২\n২: ৩\n৩ টি\n")

    def test_shadowed_builtins_and_digits(self):
        from josna.convert import python_to_josna
        self.assertEqual(python_to_josna("list = [1]\nprint(list)\n"), "list = [1]\nদেখাও(list)\n")
        self.assertEqual(python_to_josna("x = 25 * 0x1F\n", bangla_digits=True), "x = ২৫ * 0x1F\n")
        if sys.version_info >= (3, 10):
            self.assertIn("মিলাও x:", python_to_josna("match x:\n    case 1:\n        pass\n"))
        self.assertIn("match = 3", python_to_josna("match = 3\n"))  # নরম কিওয়ার্ড নাম হিসেবে

    def test_bad_python_gives_bangla_error(self):
        from josna.convert import ConvertError, python_to_josna
        with self.assertRaises(ConvertError) as ctx:
            python_to_josna("def f(:\n")
        self.assertIn("লাইন", str(ctx.exception))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            src = _write(folder, "a.py", "print(len('abc'))\n")
            from josna.cli import main
            code, _ = _quiet(main, ["convert", src])
            self.assertEqual(code, 0)
            with open(os.path.join(folder, "a.jn"), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "দেখাও(দৈর্ঘ্য('abc'))\n")


class FormatterTests(unittest.TestCase):
    def test_formats_and_keeps_meaning(self):
        from josna.formatter import format_source
        messy = ("কাজ যোগ(ক,খ=২):\n  ফল=ক+খ   \n  যদি ফল==৫ :# মন্তব্য\n        দেখাও('ক,খ',sep='')\n"
                 "  ফেরত ফল\n\n\n\n\nদেখাও(যোগ(১,২))")
        expected = ("কাজ যোগ(ক, খ=২):\n    ফল = ক+খ\n    যদি ফল == ৫:  # মন্তব্য\n        দেখাও('ক,খ', sep='')\n"
                    "    ফেরত ফল\n\n\nদেখাও(যোগ(১, ২))\n")
        self.assertEqual(format_source(messy), expected)
        self.assertEqual(format_source(expected), expected)  # দ্বিতীয়বার কিছু বদলায় না

    def test_broken_code_is_left_alone(self):
        from josna.formatter import format_source
        self.assertEqual(format_source("যদি ক\n  দেখাও(১)\n"), "যদি ক\n  দেখাও(১)\n")

    def test_examples_are_stable(self):
        from josna.formatter import format_source
        for name in os.listdir(os.path.join(ROOT, "examples")):
            if name.endswith(".jn"):
                with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
                    once = format_source(fh.read())
                self.assertEqual(format_source(once), once, name)


class NavigateTests(unittest.TestCase):
    SRC = ("মোট = ০\nকাজ যোগ(ক, খ):\n    '''মোট নয়'''\n    ফেরত ক + খ  # মোট\n"
           "শ্রেণী ছাত্র:\n    কাজ __শুরু__(নিজ, নাম):\n        নিজ.নাম = নাম\n    কাজ পরিচয়(নিজ):\n"
           "        ফেরত নিজ.নাম\nমোট = যোগ(মোট, ১)\n")

    def test_definition_references_rename_symbols(self):
        from josna import navigate as nv
        line10 = self.SRC.split("\n")[9]
        self.assertEqual(nv.definition(self.SRC, 10, line10.index("যোগ"))[0]["line"], 2)
        self.assertEqual(nv.definition(self.SRC, 10, line10.rindex("মোট"))[0]["line"], 1)
        self.assertEqual(nv.definition(self.SRC, 9, 18)[0]["line"], 7)  # নিজ.নাম → নিজ.নাম = নাম
        refs = nv.references(self.SRC, 1, 0)
        self.assertEqual([r["line"] for r in refs], [1, 10, 10])  # লেখা আর মন্তব্যের মোট বাদ
        self.assertIn("error_bn", nv.rename(self.SRC, 1, 0, "যদি"))
        self.assertEqual(len(nv.rename(self.SRC, 1, 0, "সমষ্টি")["edits"]), 3)
        syms = nv.symbols(self.SRC)
        self.assertEqual([s["name"] for s in syms], ["মোট", "যোগ", "ছাত্র"])
        self.assertEqual([c["name"] for c in syms[2]["children"]], ["__শুরু__", "পরিচয়"])

    def test_josna_module_definition(self):
        from josna import navigate as nv
        src = "আমদানি গণিত\nগণিত.মৌলিক_কিনা(৭)\n"
        found = nv.definition(src, 2, 7, "x.jn")[0]
        self.assertTrue(found["path"].endswith("গণিত.jn"))


class ColorAndErrorFileTests(unittest.TestCase):
    def test_no_color_when_not_a_terminal(self):
        from josna import colors
        self.assertEqual(colors.paint("ভুল", "error", io.StringIO()), "ভুল")

    def test_forced_color_and_no_color(self):
        from josna import colors
        old = dict(os.environ)
        try:
            os.environ.pop("NO_COLOR", None)
            os.environ["JOSNA_COLOR"] = "1"
            report = format_error(ZeroDivisionError("division by zero"))
            painted = colors.color_error(report, io.StringIO())
            self.assertIn("\033[1;31m", painted)
            os.environ["NO_COLOR"] = "1"
            self.assertEqual(colors.color_error(report, io.StringIO()), report)
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_error_file_points_at_runtime_error(self):
        import json
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            path = _write(folder, "ভাগ.jn", "কাজ ভাগ(ক, খ):\n    ফেরত ক / খ\nভাগ(১, ০)\n")
            target = os.path.join(folder, "err.json")
            env = dict(os.environ, JOSNA_ERROR_FILE=target, PYTHONIOENCODING="utf-8",
                       PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            subprocess.run([sys.executable, "-m", "josna", path], env=env, capture_output=True)
            with open(target, encoding="utf-8") as fh:
                loc = json.load(fh)
            self.assertEqual(loc["line"], 2)
            if sys.version_info >= (3, 11):  # পুরনো পাইথনে কলাম জানা যায় না
                self.assertEqual("    ফেরত ক / খ"[loc["col"]:loc["end_col"]], "ক / খ")
            self.assertIn("শূন্য দিয়ে ভাগ", loc["message"])


class BuildTests(unittest.TestCase):
    def test_build_runs_with_plain_python(self):
        import subprocess
        from josna.builder import build
        with tempfile.TemporaryDirectory() as folder:
            src = os.path.join(folder, "উৎস")
            _write(src, "সহায়ক.jn", "কাজ দ্বিগুণ(ক):\n    ফেরত ক * ২\n")
            _write(src, "main.jn", "আমদানি সহায়ক\nআমদানি গণিত\nদেখাও(সহায়ক.দ্বিগুণ(২১), গণিত.মৌলিক_কিনা(৭))\n")
            _write(src, "তথ্য.txt", "কিছু তথ্য")
            out = os.path.join(folder, "ফল")
            code, _ = _quiet(build, src, out)
            self.assertEqual(code, 0)
            self.assertTrue(os.path.isfile(os.path.join(out, "তথ্য.txt")))
            env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
            result = subprocess.run([sys.executable, os.path.join(out, "main.py")],
                                    capture_output=True, env=env, cwd=out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(result.stdout.decode("utf-8").strip(), "৪২ সত্য")

    def test_future_import_stays_first(self):
        from josna.builder import HEADER, to_python
        py = to_python("থেকে __future__ আমদানি annotations\nক = ১\n")
        self.assertTrue(py.startswith("from __future__ import annotations\n" + HEADER))


class TestRunnerTests(unittest.TestCase):
    def test_pass_fail_and_error(self):
        from josna.testing import run_tests
        with tempfile.TemporaryDirectory() as folder:
            _write(folder, "test_ভালো.jn", "কাজ পরীক্ষা_ক():\n    নিশ্চিত ১ + ১ == ২\n")
            self.assertEqual(_quiet(run_tests, [folder])[0], 0)
            _write(folder, "পরীক্ষা_খারাপ.jn",
                   "আমদানি পরীক্ষা\nকাজ পরীক্ষা_খ():\n    পরীক্ষা.সমান(১, ২)\n"
                   "কাজ test_গ():\n    ১ / ০\nকাজ সাধারণ_কাজ():\n    তোলো ত্রুটি()\n")
            code, out = _quiet(run_tests, [folder])
            self.assertEqual(code, 1)
            self.assertIn("১টি সফল, ১টি ব্যর্থ, ১টি ত্রুটি", out)
            self.assertIn("প্রত্যাশিত ২", out)

    def test_josna_stdlib_tests(self):
        from josna.testing import run_tests
        code, out = _quiet(run_tests, [os.path.join(ROOT, "tests")])
        self.assertEqual(code, 0, out)

    def test_no_tests_found(self):
        from josna.testing import run_tests
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(_quiet(run_tests, [folder])[0], 5)


class ScaffoldTests(unittest.TestCase):
    def test_new_project_tests_pass(self):
        import json
        from josna.scaffold import new_project
        from josna.testing import run_tests
        with tempfile.TemporaryDirectory() as folder:
            project = os.path.join(folder, "নতুন_প্রোজেক্ট")
            self.assertEqual(_quiet(new_project, project)[0], 0)
            for name in ("main.jn", "test_main.jn", "README.md", os.path.join(".vscode", "tasks.json")):
                self.assertTrue(os.path.isfile(os.path.join(project, name)), name)
            with open(os.path.join(project, ".vscode", "tasks.json"), encoding="utf-8") as f:
                json.load(f)
            code, out = _quiet(run_tests, [project])
            sys.modules.pop("main", None)
            self.assertEqual(code, 0, out)
            self.assertEqual(_quiet(new_project, project)[0], 2)  # আগে থেকেই আছে


class WebTests(unittest.TestCase):
    def test_get_and_post_json(self):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, payload):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._reply({"পথ": self.path})

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self._reply({"পেয়েছি": data})

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/api"
        try:
            ns, _ = run(
                "আমদানি ওয়েব\n"
                f'ক = ওয়েব.জেসন_আনো("{url}", প্রশ্ন={{"পাতা": ২}})\n'
                f'খ = ওয়েব.পাঠাও("{url}", {{"নাম": "রহিম"}})\n'
            )
        finally:
            server.shutdown()
            server.server_close()
        self.assertTrue(ns["ক"]["পথ"].endswith("=2"))
        self.assertEqual(ns["খ"], {"পেয়েছি": {"নাম": "রহিম"}})


class IPythonTests(unittest.TestCase):
    def test_transform_and_register(self):
        from josna import ipython

        class FakeShell:
            input_transformers_cleanup = []

        shell = FakeShell()
        ipython.load(shell)
        ipython.load(shell)  # দুবার লোড করলেও একবারই যোগ হয়
        self.assertEqual(shell.input_transformers_cleanup, [ipython.transform_lines])
        self.assertEqual(ipython.transform_lines(["যদি সত্য:\n", "    দেখাও(১)\n"]),
                         ["if True:\n", "    দেখাও(1)\n"])
        ipython.unload(shell)
        self.assertEqual(shell.input_transformers_cleanup, [])


try:
    import IPython  # noqa: F401
    HAVE_IPYTHON = True
except ImportError:
    HAVE_IPYTHON = False


@unittest.skipUnless(HAVE_IPYTHON, "IPython ইনস্টল নেই")
class RealIPythonTests(unittest.TestCase):
    def setUp(self):
        from IPython.core.interactiveshell import InteractiveShell
        self.shell = InteractiveShell.instance()
        self.shell.run_line_magic("load_ext", "josna")

    def tearDown(self):
        self.shell.run_line_magic("unload_ext", "josna")
        from IPython.core.interactiveshell import InteractiveShell
        InteractiveShell.clear_instance()

    def test_cell_runs_and_result_is_bangla(self):
        result = self.shell.run_cell("কাজ বর্গ(ন):\n    ফেরত ন * ন\nফল = বর্গ(১২)\n")
        self.assertTrue(result.success)
        self.assertEqual(self.shell.user_ns["ফল"], 144)
        text = self.shell.display_formatter.formatters["text/plain"](self.shell.user_ns["ফল"])
        self.assertEqual(text, "১৪৪")

    def test_error_is_bangla(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            result = self.shell.run_cell("দেখাও(অজানা_নাম)\n")
        self.assertFalse(result.success)
        self.assertIn("নাম-ত্রুটি", out.getvalue())


def _have(*modules):
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in modules)


class LearnTests(unittest.TestCase):
    def test_lessons_are_numbered_and_described(self):
        from josna.learn import lessons
        found = lessons()
        self.assertGreaterEqual(len(found), 10)
        self.assertEqual([l.number for l in found], list(range(1, len(found) + 1)))
        for lesson in found:
            self.assertTrue(lesson.title, lesson.path)
            self.assertTrue(lesson.explanation, lesson.path)

    def test_list_and_bad_number(self):
        from josna.learn import run_learn
        self.assertEqual(_quiet(run_learn, [])[0], 0)
        self.assertEqual(_quiet(run_learn, ["৯৯"])[0], 2)
        self.assertEqual(_quiet(run_learn, ["abc"])[0], 2)

    def test_every_lesson_runs(self):
        from josna.learn import lessons, run_learn
        for lesson in lessons():
            with self.subTest(lesson=lesson.number):
                if lesson.missing():
                    self.skipTest(f"লাইব্রেরি নেই: {lesson.missing()}")
                code, out = _quiet(run_learn, [str(lesson.number)])
                self.assertEqual(code, 0, out)
                self.assertIn("ফলাফল", out)

    def test_copy(self):
        from josna.learn import run_learn
        with tempfile.TemporaryDirectory() as folder:
            old = os.getcwd()
            os.chdir(folder)
            try:
                self.assertEqual(_quiet(run_learn, ["১", "--কপি"])[0], 0)
                self.assertTrue(os.path.isfile("পাঠ_১.jn"))
                self.assertEqual(_quiet(run_learn, ["১", "--কপি"])[0], 2)  # আগে থেকেই আছে
            finally:
                os.chdir(old)


@unittest.skipUnless(_have("numpy", "sklearn"), "numpy/scikit-learn নেই")
class AIModuleTests(unittest.TestCase):
    def test_all_methods_and_datasets(self):
        ns, _ = run(
            "আমদানি এআই\n"
            "ত = এআই.ডেটাসেট(\"আইরিস\")\n"
            "ক, খ, গ, ঘ = এআই.প্রশিক্ষণ_পরীক্ষা_ভাগ(ত.X, ত.y)\n"
            "ক, খ = এআই.মাপ_ঠিক_করো(ক, খ)\n"
            "ফল = {প: এআই.শ্রেণীবিভাজক(প).শেখো(ক, গ).নির্ভুলতা(খ, ঘ)\n"
            "      প্রতিটি প মধ্যে [\"বন\", \"গাছ\", \"প্রতিবেশী\", \"লজিস্টিক\", \"নিউরাল\"]}\n"
            "সব_ডেটা = {ন: দৈর্ঘ্য(এআই.ডেটাসেট(ন)) প্রতিটি ন মধ্যে এআই.ডেটাসেটগুলো()}\n"
            "দল = এআই.দল_বিভাজক(৩).শেখো(ত.X).দল(ত.X)\n"
            "রেখা = এআই.রেখা_অনুমানকারী().শেখো([[১], [২], [৩]], [২, ৪, ৬]).অনুমান([[১০]])[০]\n"
            "ব্যাখ্যা = এআই.শ্রেণীবিভাজক(\"নিউরাল\").ব্যাখ্যা()\n"
        )
        for method, accuracy in ns["ফল"].items():
            self.assertGreater(accuracy, 0.85, method)
        self.assertEqual(len(ns["সব_ডেটা"]), 5)
        self.assertEqual(len(set(ns["দল"])), 3)
        self.assertAlmostEqual(ns["রেখা"], 20.0, places=5)
        self.assertIn("নিউরাল", ns["ব্যাখ্যা"])

    def test_untrained_and_bad_method(self):
        msg = error_text("আমদানি এআই\nএআই.শ্রেণীবিভাজক().অনুমান([[১, ২, ৩, ৪]])\n")
        self.assertIn("শেখো", msg)
        msg = error_text("আমদানি এআই\nএআই.শ্রেণীবিভাজক(\"জাদু\")\n")
        self.assertIn("পদ্ধতি নেই", msg)

    def test_numpy_scalars_print_cleanly(self):
        _, out = run("আমদানি numpy হিসেবে np\nদেখাও(np.float64(৭৭.৫), [np.int64(৯), np.bool_(সত্য)])\n")
        self.assertEqual(out, "৭৭.৫ [৯, সত্য]\n")


class DoctorTests(unittest.TestCase):
    def test_runs(self):
        from josna.doctor import run_doctor
        code, out = _quiet(run_doctor)
        self.assertIn(code, (0, 1))
        self.assertIn("পাইথন", out)


class CliTests(unittest.TestCase):
    def test_version_and_help(self):
        from josna.cli import main
        code, out = _quiet(main, ["--version"])
        self.assertEqual(code, 0)
        self.assertIn("জোছনা", out)
        self.assertEqual(_quiet(main, ["--help"])[0], 0)

    def test_missing_file(self):
        from josna.cli import main
        self.assertEqual(_quiet(main, ["নেই.jn"])[0], 2)

    def test_runtime_error_exit_code(self):
        from josna.cli import main
        code, out = _quiet(main, ["-c", "১ / ০"])
        self.assertEqual(code, 1)
        self.assertIn("শূন্য দিয়ে ভাগ", out)


class ExampleTests(unittest.TestCase):
    """examples/ ফোল্ডারের প্রোগ্রামগুলো ত্রুটি ছাড়া চলে কিনা।"""

    def test_examples_run(self):
        folder = os.path.join(ROOT, "examples")
        # এগুলো জানালা খোলে, সার্ভার চালায় বা ইনপুট চায় — আলাদা পরীক্ষায় দেখা হয়
        interactive = {"game.jn", "app_calculator.jn", "game_catch.jn", "turtle_flower.jn", "website.jn"}
        os.environ["JOSNA_NO_BROWSER"] = "1"
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".jn") or name in interactive:
                continue
            if name == "data_chart.jn" and not _have_module("pandas"):
                continue
            with self.subTest(example=name):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    try:
                        run_file(os.path.join(folder, name))
                    except SystemExit as e:  # ai_ml.jn লাইব্রেরি না পেলে প্রস্থান(০) করে
                        self.assertIn(e.code, (0, None))
                self.assertTrue(out.getvalue())


if __name__ == "__main__":
    unittest.main()
