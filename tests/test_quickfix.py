"""ভুল ঠিক করার (josna/quickfix.py) পরীক্ষা।

প্রতিটি ভুল প্রোগ্রামের জন্য ঠিক কোন কোডটা পাওয়া উচিত, তা লেখা আছে; আর ঠিক বা
দ্ব্যর্থবোধক প্রোগ্রামে কোনো "নিশ্চিত" সমাধান দেওয়া চলবে না।
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from josna import quickfix
from josna.quickfix import suggest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def L(*lines) -> str:
    return "\n".join(lines) + "\n"


# (নাম, ভুল কোড, ঠিক কোড, চলার সময়ের ত্রুটির বার্তা)
WRONG = [
    ("if_colon", L("ক = ৫", "যদি ক > ৩", "    দেখাও(ক)"), L("ক = ৫", "যদি ক > ৩:", "    দেখাও(ক)"), ""),
    ("else_colon", L("যদি সত্য:", "    পাস", "নাহলে", "    পাস"), L("যদি সত্য:", "    পাস", "নাহলে:", "    পাস"), ""),
    ("def_colon", L("কাজ যোগ(ক, খ)", "    ফেরত ক + খ"), L("কাজ যোগ(ক, খ):", "    ফেরত ক + খ"), ""),
    ("for_colon", L("প্রতিটি i মধ্যে পরিসর(৩)  # তিনবার", "    দেখাও(i)"),
     L("প্রতিটি i মধ্যে পরিসর(৩):  # তিনবার", "    দেখাও(i)"), ""),
    ("while_danda", L("ক = ০", "যতক্ষণ ক < ৩।", "    ক += ১"), L("ক = ০", "যতক্ষণ ক < ৩:", "    ক += ১"), ""),
    ("if_then", L("ক = ১", "যদি ক > ০ তাহলে", "    দেখাও(ক)"), L("ক = ১", "যদি ক > ০:", "    দেখাও(ক)"), ""),
    ("class_colon", L("শ্রেণী কুকুর", "    পাস"), L("শ্রেণী কুকুর:", "    পাস"), ""),
    ("two_colons", L("ক = ১", "যদি ক > ০", "    দেখাও(ক)", "নাহলে", "    দেখাও(০)"),
     L("ক = ১", "যদি ক > ০:", "    দেখাও(ক)", "নাহলে:", "    দেখাও(০)"), ""),
    ("close_paren", L('দেখাও("আমি"', "দেখাও(১)"), L('দেখাও("আমি")', "দেখাও(১)"), ""),
    ("close_paren_two", L("দেখাও(লেখা(৫)", "দেখাও(১)"), L("দেখাও(লেখা(৫))", "দেখাও(১)"), ""),
    ("close_square", L("ফল = [১, ২, ৩", "দেখাও(ফল)"), L("ফল = [১, ২, ৩]", "দেখাও(ফল)"), ""),
    ("close_brace", L('দাম = {"আম": ১০', "দেখাও(দাম)"), L('দাম = {"আম": ১০}', "দেখাও(দাম)"), ""),
    ("paren_before_colon", L("ক = [১]", "যদি যেকোনো(ক:", "    পাস"), L("ক = [১]", "যদি যেকোনো(ক):", "    পাস"), ""),
    ("extra_paren", L('দেখাও("ক"))'), L('দেখাও("ক")'), ""),
    ("wrong_bracket", L("ক = [১, ২)"), L("ক = [১, ২]"), ""),
    ("open_quote", L('দেখাও("নমস্কার)'), L('দেখাও("নমস্কার")'), ""),
    ("open_quote_value", L('নাম = "রিনা', "দেখাও(নাম)"), L('নাম = "রিনা"', "দেখাও(নাম)"), ""),
    ("curly_quote", L('দেখাও("আমি”)'), L('দেখাও("আমি")'), ""),
    ("mixed_quote", L("দেখাও('আমি\")"), L("দেখাও('আমি')"), ""),
    ("keyword_if", L("ক = ৫", "যদ ক > ৩:", "    দেখাও(ক)"), L("ক = ৫", "যদি ক > ৩:", "    দেখাও(ক)"), ""),
    ("keyword_else", L("যদি সত্য:", "    পাস", "নাহল:", "    পাস"), L("যদি সত্য:", "    পাস", "নাহলে:", "    পাস"), ""),
    ("name_spelling", L("মোট_দাম = ১০", "দেখাও(মোট_দম)"), L("মোট_দাম = ১০", "দেখাও(মোট_দাম)"), ""),
    ("builtin_spelling", L('দেখও("ক")'), L('দেখাও("ক")'), ""),
    ("unexpected_indent", L("ক = ১", "    দেখাও(ক)"), L("ক = ১", "দেখাও(ক)"), ""),
    ("unindent", L("যদি সত্য:", "    দেখাও(১)", "   দেখাও(২)", "দেখাও(৩)"),
     L("যদি সত্য:", "    দেখাও(১)", "    দেখাও(২)", "দেখাও(৩)"), ""),
    ("missing_block", L("যদি সত্য:", "দেখাও(১)"), L("যদি সত্য:", "    দেখাও(১)"), ""),
    ("missing_block_else", L("যদি সত্য:", "দেখাও(১)", "দেখাও(২)", "নাহলে:", "    দেখাও(৩)"),
     L("যদি সত্য:", "    দেখাও(১)", "    দেখাও(২)", "নাহলে:", "    দেখাও(৩)"), ""),
    ("tabs", L("যদি সত্য:", "\tদেখাও(১)", "    দেখাও(২)"), L("যদি সত্য:", "    দেখাও(১)", "    দেখাও(২)"), ""),
    ("equals", L("ক = ৫", "যদি ক = ৫:", "    দেখাও(ক)"), L("ক = ৫", "যদি ক == ৫:", "    দেখাও(ক)"), ""),
    ("equals_and", L("ক = ৫", "যতক্ষণ ক = ৫ এবং ক = ৫:", "    থামো"),
     L("ক = ৫", "যতক্ষণ ক == ৫ এবং ক == ৫:", "    থামো"), ""),
    ("less_equal", L("ক = ৫", "যদি ক =< ৫:", "    পাস"), L("ক = ৫", "যদি ক <= ৫:", "    পাস"), ""),
    ("else_if", L("ক = ১", "যদি ক > ০:", "    পাস", "else if ক < ০:", "    পাস"),
     L("ক = ১", "যদি ক > ০:", "    পাস", "elif ক < ০:", "    পাস"), ""),
    ("and_sign", L("ক = ১", "যদি ক > ০ && ক < ৫:", "    পাস"), L("ক = ১", "যদি ক > ০ এবং ক < ৫:", "    পাস"), ""),
    ("plus_plus", L("ক = ১", "ক++", "দেখাও(ক)"), L("ক = ১", "ক += ১", "দেখাও(ক)"), ""),
    ("slash_comment", L("// শুরু", "দেখাও(১)"), L("# শুরু", "দেখাও(১)"), ""),
    ("print_no_paren", L('দেখাও "নমস্কার"'), L('দেখাও("নমস্কার")'), ""),
    ("range_no_paren", L("প্রতিটি i মধ্যে পরিসর ৫:", "    দেখাও(i)"), L("প্রতিটি i মধ্যে পরিসর(৫):", "    দেখাও(i)"), ""),
    ("missing_in", L("প্রতিটি i পরিসর(৫):", "    দেখাও(i)"), L("প্রতিটি i মধ্যে পরিসর(৫):", "    দেখাও(i)"), ""),
    ("missing_comma", L("ফল = [১, ২ ৩]"), L("ফল = [১, ২, ৩]"), ""),
    ("space_in_name", L("মোট_দাম = ৫", "দেখাও(মোট দাম)"), L("মোট_দাম = ৫", "দেখাও(মোট_দাম)"), ""),
    ("braces", L("ক = ৫", "if ক > ৩ {", "    দেখাও(ক)", "} else {", "    দেখাও(০)", "}"),
     L("ক = ৫", "if ক > ৩:", "    দেখাও(ক)", "else:", "    দেখাও(০)"), ""),
    ("inner_else", L("ক = ৫", "যদি ক > ৩:", "    দেখাও(ক)", "    নাহলে:", "        দেখাও(০)"),
     L("ক = ৫", "যদি ক > ৩:", "    দেখাও(ক)", "নাহলে:", "    দেখাও(০)"), ""),
    ("for_word", L("জন্য i মধ্যে পরিসর(৩):", "    দেখাও(i)"), L("প্রতিটি i মধ্যে পরিসর(৩):", "    দেখাও(i)"), ""),
    ("function_word", L("function যোগ(ক):", "    ফেরত ক"), L("কাজ যোগ(ক):", "    ফেরত ক"), ""),
    ("foreign_true", L("ক = true", "দেখাও(ক)"), L("ক = সত্য", "দেখাও(ক)"), ""),
    ("text_plus_number", L("বয়স = ১২", 'দেখাও("বয়স: " + বয়স)'), L("বয়স = ১২", 'দেখাও("বয়স: " + লেখা(বয়স))'), ""),
    ("input_number", L('বয়স = ইনপুট("বয়স? ")', "দেখাও(বয়স + ১)"),
     L('বয়স = পূর্ণসংখ্যা(ইনপুট("বয়স? "))', "দেখাও(বয়স + ১)"), ""),
    ("input_compare", L('নম্বর = ইনপুট("? ")', "যদি নম্বর >= ৩৩:", '    দেখাও("পাস")'),
     L('নম্বর = পূর্ণসংখ্যা(ইনপুট("? "))', "যদি নম্বর >= ৩৩:", '    দেখাও("পাস")'), ""),
    ("input_float", L('দাম = ইনপুট("দাম? ")', "দেখাও(দাম * ১.৫)"),
     L('দাম = দশমিক(ইনপুট("দাম? "))', "দেখাও(দাম * ১.৫)"), ""),
    ("input_inline", L("দেখাও(ইনপুট() + ১)"), L("দেখাও(পূর্ণসংখ্যা(ইনপুট()) + ১)"), ""),
    ("import_math", L('"""হিসাব"""', "", "দেখাও(গণিত.বর্গমূল(১৬))"),
     L('"""হিসাব"""', "আমদানি গণিত", "", "দেখাও(গণিত.বর্গমূল(১৬))"), ""),
    ("import_spelling", L("আমদানি গনিত", "দেখাও(গনিত.পাই)"), L("আমদানি গণিত", "দেখাও(গণিত.পাই)"), ""),
    ("loop_number", L("প্রতিটি i মধ্যে ৫:", "    দেখাও(i)"), L("প্রতিটি i মধ্যে পরিসর(৫):", "    দেখাও(i)"), ""),
    ("global", L("মোট = ০", "কাজ বাড়াও():", "    মোট += ১", "বাড়াও()"),
     L("মোট = ০", "কাজ বাড়াও():", "    বৈশ্বিক মোট", "    মোট += ১", "বাড়াও()"), ""),
    ("attribute", L("ফল = []", "ফল.যোগকর(১)"), L("ফল = []", "ফল.যোগকরো(১)"),
     "বৈশিষ্ট্য-ত্রুটি (AttributeError): 'list' object has no attribute 'যোগকর'"),
    ("runtime_text", L("কাজ f(ক):", '    ফেরত "মান " + ক', "দেখাও(f(৫))"),
     L("কাজ f(ক):", '    ফেরত "মান " + লেখা(ক)', "দেখাও(f(৫))"),
     'ফাইল "x.jn", লাইন ২\n  (মূল বার্তা: TypeError: can only concatenate str (not "int") to str)'),
]

# (নাম, কোড, ত্রুটির বার্তা) — এখানে কোনো নিশ্চিত সমাধান দেওয়া যাবে না
SAFE = [
    ("correct", L("ক = ৫", "যদি ক > ৩:", '    দেখাও("বড় " + লেখা(ক))'), ""),
    ("repeat_text", L('দেখাও("-" * ২০)', "ক = ইনপুট()", "দেখাও(ক * ৩)"), ""),
    ("later_name", L("কাজ দেখা():", "    দেখাও(পরে)", "পরে = ১", "দেখা()"), ""),
    ("join_input", L("ক = ইনপুট()", 'দেখাও("নাম " + ক + "!")'), ""),
    ("converted_input", L("ক = পূর্ণসংখ্যা(ইনপুট())", "দেখাও(ক + ১)"), ""),
    ("keyword_argument", L("ত = [২, ১]", "যদি সাজাও(ত, reverse=সত্য):", "    পাস"), ""),
    ("broken_text_in_comment", L("# যদি ক = ৫", 'দেখাও("যদি ক = ৫ (")'), ""),
    ("unknown_name", L("দেখাও(সম্পূর্ণ_অচেনা_জিনিস)"), ""),
    ("two_candidates", L("দাম১ = ১", "দাম২ = ২", "দেখাও(দাম)"), ""),
    ("half_expression", L("ক = ৫ +"), ""),
    ("half_assignment", L("ক ="), ""),
    ("off_by_one", L("ত = [১, ২, ৩]", "দেখাও(ত[৩])"),
     'ফাইল "x.jn", লাইন ২\n(মূল বার্তা: IndexError: list index out of range)'),
    ("mixed_list", L("ক = ১", 'ক = "এক"', 'দেখাও("ক " + ক)'), ""),
    ("number_add", L("ক = ১.৫", "খ = ২", "দেখাও(ক + খ, ক * খ)"), ""),
    ("multiline", L("ত = [", "    ১,", "    ২,", "]", 'লেখাটা = """', "যদি x", "(", '"""', "দেখাও(ত, লেখাটা)"), ""),
    ("local_counter", L("কাজ f():", "    ক = ০", "    ক += ১", "    ফেরত ক", "ক = ৫", "দেখাও(f() + ক)"), ""),
    ("indent_between", L("যদি সত্য:", "    দেখাও(১)", "  দেখাও(২)", "দেখাও(৩)"), ""),
    ("nonsense", L("))) ??? (((  এটা কোড নয়"), ""),
]


class WrongPrograms(unittest.TestCase):
    maxDiff = None

    def test_line_slipped_out_of_a_block_is_only_a_guess(self):
        code = "কাজ ক():\n    দেখাও(১)\nদেখাও(২)\n    দেখাও(৩)\n"
        fixes = suggest(code)
        self.assertEqual(fixes[0]["new_source"], "কাজ ক():\n    দেখাও(১)\n    দেখাও(২)\n    দেখাও(৩)\n")
        self.assertFalse(any(f["sure"] for f in fixes))

    def test_expected_fixes(self):
        for name, bad, good, error in WRONG:
            with self.subTest(name):
                fixes = suggest(bad, "x.jn", error=error)
                self.assertTrue(fixes, "কোনো সমাধান নেই")
                self.assertLessEqual(len(fixes), 3)
                self.assertEqual(fixes[0]["new_source"], good)
                self.assertTrue(fixes[0]["sure"], "নিশ্চিত হওয়া উচিত")

    def test_count(self):
        self.assertGreaterEqual(len(WRONG), 30)
        self.assertGreaterEqual(len(SAFE), 15)


class SafePrograms(unittest.TestCase):
    def test_nothing_sure(self):
        for name, code, error in SAFE:
            with self.subTest(name):
                sure = [f["new_source"] for f in suggest(code, "x.jn", error=error) if f["sure"]]
                self.assertEqual(sure, [])

    def test_examples_have_no_fix(self):
        """ভাণ্ডারের সব ঠিক প্রোগ্রামে কোনো সমাধান প্রস্তাব করা যাবে না।"""
        for folder in ("examples", os.path.join("josna", "stdlib")):
            base = os.path.join(ROOT, folder)
            for name in sorted(os.listdir(base)):
                if name.endswith(".jn"):
                    with self.subTest(name):
                        with open(os.path.join(base, name), encoding="utf-8-sig") as fh:
                            fixes = suggest(fh.read(), os.path.join(base, name))
                        self.assertEqual([f["title"] for f in fixes if f["sure"]], [])


class Properties(unittest.TestCase):
    def check_shape(self, source, fixes):
        old = source.split("\n")
        for fix in fixes:
            self.assertEqual(set(fix), {"id", "title", "line", "before", "after", "new_source", "sure"})
            new = fix["new_source"].split("\n")
            # line থেকে before এর জায়গায় after বসালেই new_source; বাকি সব লাইন হুবহু আগের মতো
            before = fix["before"].split("\n") if fix["before"] else []
            after = fix["after"].split("\n") if fix["after"] else []
            start = fix["line"] - 1
            self.assertEqual(old[start:start + len(before)], before, fix)
            self.assertEqual(old[:start] + after + old[start + len(before):], new, fix)

    def test_only_listed_lines_change(self):
        for name, bad, _, error in WRONG:
            with self.subTest(name):
                self.check_shape(bad, suggest(bad, error=error))

    def test_never_raises_on_damaged_code(self):
        """ঠিক কোড থেকে একটা করে অক্ষর মুছে বা বসিয়ে: কখনো ত্রুটি নয়, ফলও ঠিক গড়নের।"""
        base = L("আমদানি গণিত", "", "কাজ ক্ষেত্রফল(ব):", '    """বৃত্ত"""', "    ফেরত গণিত.পাই * ব ** ২", "",
                 "ত = [১, ২]", "প্রতিটি ব মধ্যে ত:", "    যদি ব > ১:", '        দেখাও(f"মান {ক্ষেত্রফল(ব)}")  # দেখাও')
        os.environ["JOSNA_DEBUG"] = "1"  # ভিতরের ত্রুটি চাপা না পড়ুক
        try:
            for i in range(0, len(base), 3):
                for damaged in (base[:i] + base[i + 1:], base[:i] + "(" + base[i:], base[:i] + '"' + base[i:]):
                    with self.subTest(at=i):
                        self.check_shape(damaged, suggest(damaged, "x.jn"))
        finally:
            del os.environ["JOSNA_DEBUG"]

    def test_fix_one_line_only(self):
        """এক লাইনের ভুলে অন্য কোনো লাইন বদলায় না।"""
        for name, bad, good, error in WRONG:
            old, new = bad.split("\n"), good.split("\n")
            if len(old) == len(new) and sum(a != b for a, b in zip(old, new)) == 1:
                with self.subTest(name):
                    got = suggest(bad, error=error)[0]["new_source"].split("\n")
                    self.assertEqual(sum(a != b for a, b in zip(old, got)), 1)

    def test_crlf_and_bom_kept(self):
        source = "﻿ক = ১\r\nযদি ক = ১:\r\n    পাস\r\n"
        fix = suggest(source)[0]
        self.assertEqual(fix["new_source"], "﻿ক = ১\r\nযদি ক == ১:\r\n    পাস\r\n")
        self.assertEqual((fix["line"], fix["before"], fix["after"]), (2, "যদি ক = ১:", "যদি ক == ১:"))

    def test_hint_only(self):
        fixes = suggest(L("ত = [১, ২, ৩]", "দেখাও(ত[দৈর্ঘ্য(ত)])"))
        self.assertEqual(fixes[0]["new_source"], L("ত = [১, ২, ৩]", "দেখাও(ত[দৈর্ঘ্য(ত) - ১])"))
        self.assertFalse(fixes[0]["sure"])

    def test_limits(self):
        self.assertEqual(suggest(""), [])
        self.assertEqual(suggest("ক = (\n" * 100000), [])


class Command(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = quickfix.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_show_and_write_keeps_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ভুল.jn")
            original = "ক = ৫\r\nযদি ক = ৫\r\n    দেখাও(ক)\r\n".encode("utf-8")
            with open(path, "wb") as fh:
                fh.write(original)
            with open(path + ".bak", "wb") as fh:
                fh.write(b"mine")
            code, out, _ = self.run_main(path)
            self.assertEqual(code, 0)
            self.assertIn("যদি ক == ৫:", out)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), original)  # --লেখো ছাড়া কিছু বদলায় না
            code, out, _ = self.run_main(path, "--লেখো")
            self.assertEqual(code, 0)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), "ক = ৫\r\nযদি ক == ৫:\r\n    দেখাও(ক)\r\n".encode("utf-8"))
            with open(path + ".bak2", "rb") as fh:
                self.assertEqual(fh.read(), original)
            with open(path + ".bak", "rb") as fh:
                self.assertEqual(fh.read(), b"mine")  # আগের .bak অক্ষত

    def test_json_stdin(self):
        proc = subprocess.run(
            [sys.executable, "-m", "josna", "fix", "--json", "--stdin", "নতুন.jn", "--line", "2"],
            input="ক = ১\nযদি ক > ০\n    পাস\n".encode("utf-8"), capture_output=True, cwd=ROOT, timeout=60,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        data = json.loads(proc.stdout.decode("utf-8"))
        self.assertEqual(data["fixes"][0]["after"], "যদি ক > ০:")

    def test_errors(self):
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main("নেই_এমন.jn")[0], 2)
        self.assertEqual(self.run_main("a.jn", "--অচেনা")[0], 2)
        self.assertEqual(self.run_main("a.jn", "--লাইন", "অ")[0], 2)


if __name__ == "__main__":
    unittest.main()
