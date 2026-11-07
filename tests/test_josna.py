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


class ExampleTests(unittest.TestCase):
    """examples/ ফোল্ডারের প্রোগ্রামগুলো ত্রুটি ছাড়া চলে কিনা।"""

    def test_examples_run(self):
        folder = os.path.join(ROOT, "examples")
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".jn") or name == "game.jn":  # game.jn ইনপুট চায়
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
