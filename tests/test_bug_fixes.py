"""বাগ-সংশোধনের পরীক্ষা: পাইপলাইন, সমান্তরাল লুপ, REPL, ক্যাশ, রূপান্তর, সাজানো, বিল্ড, বিসর্গ।"""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from josna.runtime import setup  # noqa: E402
from josna.translator import compile_source, translate  # noqa: E402

setup()

DOUBLE = "কাজ দ্বিগুণ(x):\n    ফেরত x * ২\n"


def run(source: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile_source(source, "<পরীক্ষা>"), {"__name__": "__main__"})
    return out.getvalue().strip()


class PipelineTest(unittest.TestCase):
    def test_pipe_inside_fstring(self):
        # আগে f-লেখার ভিতরের |> চুপচাপ বিটের "অথবা" (|) হয়ে যেত
        self.assertEqual(run(DOUBLE + 'দেখাও(f"{৫ |> দ্বিগুণ} আর {৫ |> দ্বিগুণ |> দ্বিগুণ:>৪}")'), "১০ আর   ২০")

    def test_nested_fstring_pipe(self):
        self.assertEqual(run(DOUBLE + "দেখাও(f\"{f'{৩ |> দ্বিগুণ}'}\")"), "৬")

    def test_format_spec_with_pipe_chars_is_untouched(self):
        self.assertEqual(run('দেখাও(f"{৫:|>৪}")'), "|||৫")

    def test_right_side_must_be_callable(self):
        for bad in ("ক = ৫ |> ৩", DOUBLE + "ক = ৫ |> দ্বিগুণ + ১", 'ক = ৫ |> "লেখা"'):
            with self.assertRaises(SyntaxError) as ctx:
                compile_source(bad, "<পরীক্ষা>")
            self.assertIn("ডান পাশে", str(ctx.exception))

    def test_normal_pipes_still_work(self):
        self.assertEqual(run(DOUBLE + "দেখাও([১, ২] |> যোগফল |> দ্বিগুণ)"), "৬")
        self.assertEqual(run("কাজ যোগ(ক, খ):\n    ফেরত ক + খ\nদেখাও((৫ |> যোগ(৩)) + ১)"), "৯")


class ParallelLoopTest(unittest.TestCase):
    def test_local_accumulator_is_allowed(self):
        # আগে লুপের ভিতরেই শুরু করা চলকে += দিলেও ভুল ধরা হতো
        source = ("ফল = []\nপ্রতিটি সারি মধ্যে [[১, ২], [৩, ৪]] সমান্তরালে:\n    মোট = ০\n"
                  "    প্রতিটি x মধ্যে সারি:\n        মোট += x\n    ফল.যোগকরো(মোট)\nদেখাও(sorted(ফল))")
        self.assertEqual(run(source), "[৩, ৭]")

    def test_outer_accumulator_is_a_clear_error(self):
        for body in ("মোট += x", "মোট = মোট + x", "যদি x > মোট:\n        মোট = x"):
            with self.assertRaises(SyntaxError) as ctx:
                compile_source(f"মোট = ০\nপ্রতিটি x মধ্যে [১, ২] সমান্তরালে:\n    {body}\n", "<পরীক্ষা>")
            self.assertIn("মোট", str(ctx.exception))

    def test_previous_value_idiom_inside_inner_loop(self):
        source = ("ফল = []\nপ্রতিটি সারি মধ্যে [[১, ২, ৩]] সমান্তরালে:\n    প্রতিটি i মধ্যে সারি:\n"
                  "        যদি i > ১:\n            ফল.যোগকরো(আগের)\n        আগের = i\nদেখাও(ফল)")
        self.assertEqual(run(source), "[১, ২]")

    def test_declared_global_is_shared(self):
        self.assertEqual(run("মোট = ০\nপ্রতিটি x মধ্যে [৫] সমান্তরালে:\n    বৈশ্বিক মোট\n    মোট = মোট + x\nদেখাও(মোট)"), "৫")


class ReplTest(unittest.TestCase):
    def _session(self, lines):
        from josna import output
        from josna.repl import JosnaConsole
        console = JosnaConsole()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch.object(sys, "displayhook", output.displayhook):
            for line in lines:
                console.push(line)
        return out.getvalue()

    def test_pipeline_and_parallel_loop(self):
        text = self._session(["কাজ দ্বিগুণ(x):", "    ফেরত x * ২", "", "৫ |> দ্বিগুণ", "ফল = []",
                              "প্রতিটি x মধ্যে [১, ২, ৩] সমান্তরালে:", "    ফল.যোগকরো(x |> দ্বিগুণ)", "",
                              "sorted(ফল)"])
        self.assertIn("১০", text)
        self.assertIn("[২, ৪, ৬]", text)
        self.assertNotIn("ত্রুটি", text)

    def test_strict_types_stay_on(self):
        text = self._session(["# জোছনা: কঠোর_ধরন", "কাজ চ(ক: পূর্ণসংখ্যা):", "    ফেরত ক", "", "চ('লেখা')"])
        self.assertIn("পূর্ণসংখ্যা হওয়ার কথা", text)

    def test_incomplete_input_waits(self):
        from josna.repl import JosnaConsole
        console = JosnaConsole()
        self.assertTrue(console.push("ক = [১, ২] |> ("))
        console.resetbuffer()


class IPythonTest(unittest.TestCase):
    def test_cells_keep_lines_and_use_josna_rules(self):
        try:
            from IPython.core.interactiveshell import InteractiveShell
        except ImportError:
            self.skipTest("IPython নেই")
        from josna import ipython
        shell = InteractiveShell.instance()
        ipython.load(shell)
        try:
            self.assertEqual(ipython.transform_lines(["# মন্তব্য\n", "ক = ৫ |> চ\n"]),
                             ["# মন্তব্য\n", "ক = 5 |__josna_pipe__| চ\n"])
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                shell.run_cell(DOUBLE)
                shell.run_cell('দেখাও(৫ |> দ্বিগুণ, f"{৩ |> দ্বিগুণ}")\n')
                shell.run_cell("মোট = ০\nপ্রতিটি x মধ্যে [১, ২] সমান্তরালে:\n    মোট += x\n")
                shell.run_cell("দেখাও(২ |> দ্বিগুণ)\n")  # ভুলের পরেও ধাপটা চালু থাকে
            text = out.getvalue()
            self.assertIn("১০ ৬", text)
            self.assertIn("জমানো যায় না", text)
            self.assertIn("লাইন ৩", text)
            self.assertTrue(text.rstrip().endswith("৪"))
            self.assertIn(ipython._ast_pass, shell.ast_transformers)
        finally:
            ipython.unload(shell)
        self.assertNotIn(ipython._ast_pass, shell.ast_transformers)


class CacheTest(unittest.TestCase):
    def test_strict_mode_does_not_reuse_lax_cache(self):
        from josna import cache
        folder = tempfile.mkdtemp(prefix="josna-cache-test-")
        try:
            path = os.path.join(folder, "নমুনা.jn")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("কাজ চ(ক: পূর্ণসংখ্যা):\n    ফেরত ক\nফল = চ('লেখা')\n")
            env = {k: v for k, v in os.environ.items() if k not in ("JOSNA_STRICT_TYPES", "JOSNA_NO_CACHE")}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "dont_write_bytecode", False):
                ns = {}
                exec(cache.load_code(path), ns)
                self.assertEqual(ns["ফল"], "লেখা")
                self.assertTrue(os.path.isfile(cache.cache_path(path)))
                os.environ["JOSNA_STRICT_TYPES"] = "1"
                with self.assertRaises(TypeError):
                    exec(cache.load_code(path), {})
        finally:
            shutil.rmtree(folder, ignore_errors=True)


class ConvertTest(unittest.TestCase):
    def test_star_import_keeps_builtin_names(self):
        from josna.convert import python_to_josna
        self.assertEqual(python_to_josna("from numpy import *\nprint(sum([1, 2]))\n"),
                         "থেকে numpy আমদানি *\nprint(sum([1, 2]))\n")
        self.assertEqual(python_to_josna("print(sum([1, 2]))\n"), "দেখাও(যোগফল([1, 2]))\n")


class FormatterTest(unittest.TestCase):
    def test_shift_and_bitwise_assignments(self):
        from josna.formatter import format_source
        self.assertEqual(format_source("ক<<=২\nখ>>=১\nগ|=৩\nঘ&=১\nঙ^=২\n"),
                         "ক <<= ২\nখ >>= ১\nগ |= ৩\nঘ &= ১\nঙ ^= ২\n")


class BuilderTest(unittest.TestCase):
    def test_runtime_import_goes_after_docstring(self):
        from josna.builder import HEADER, to_python
        python = to_python('"""মডিউলের ব্যাখ্যা"""\nফল = __doc__\n')
        self.assertEqual(python.splitlines(keepends=True)[1], HEADER)
        ns = {}
        exec(compile(python, "<বিল্ড>", "exec"), ns)
        self.assertEqual(ns["ফল"], "মডিউলের ব্যাখ্যা")

    def test_after_future_import_and_shebang(self):
        from josna.builder import HEADER, to_python
        lines = to_python('#!/usr/bin/env josna\n"""ক\nখ"""\nfrom __future__ import annotations\nদেখাও(১)').splitlines(True)
        self.assertEqual(lines.index(HEADER), 4)
        compile("".join(lines), "<বিল্ড>", "exec")
        self.assertEqual(to_python("দেখাও(১)\n").splitlines(True)[0], HEADER)


class VisargaTest(unittest.TestCase):
    def test_block_lines_get_a_colon(self):
        self.assertEqual(translate("যদি ক > ৫ঃ\n    পাস\nনাহলেঃ\n    পাস\n"), "if ক > 5:\n    pass\nelse:\n    pass\n")
        self.assertEqual(translate("কাজ চ(ক)ঃ\n    পাস\n"), "def চ(ক):\n    pass\n")
        self.assertEqual(translate("যদি ক == খঃ\n    পাস\n"), "if ক == খ:\n    pass\n")
        self.assertEqual(translate("না হলেঃ\n"), "else:\n")

    def test_word_ending_in_visarga_is_kept(self):
        self.assertEqual(translate("ফল = ক্রমশঃ\n"), "ফল = ক্রমশঃ\n")
        self.assertEqual(run("ক্রমশঃ = ৩\nফল = ক্রমশঃ\nদেখাও(ফল)"), "৩")


class AssistantTest(unittest.TestCase):
    def test_old_sdk_or_missing_credentials_do_not_crash(self):
        try:
            import anthropic
        except ImportError:
            self.skipTest("anthropic নেই")
        from josna import assistant
        for error in (TypeError("unexpected keyword argument 'fallbacks'"), anthropic.AnthropicError("চাবি নেই")):
            client = mock.Mock()
            client.beta.messages.create.side_effect = error
            with mock.patch.object(assistant, "_client", return_value=client), \
                    mock.patch.object(assistant, "status", return_value={"sdk": True, "key": "env", "model": "x"}):
                answer = assistant.ask("hint", "দেখাও(১)")
            self.assertFalse(answer["ai"])
            self.assertTrue(answer["note"])


class SecondPassTest(unittest.TestCase):
    """প্রথম দফার সংশোধনগুলো আবার পড়ে পাওয়া সমস্যা।"""

    COMPOSE = ("শ্রেণী জোড়া:\n    কাজ __init__(নিজ, f):\n        নিজ.f = f\n"
               "    কাজ __rshift__(নিজ, o):\n        ফেরত জোড়া(লাম্বডা x: o.f(নিজ.f(x)))\n"
               "    কাজ __call__(নিজ, x):\n        ফেরত নিজ.f(x)\n"
               "a = জোড়া(লাম্বডা x: x + ১)\nb = জোড়া(লাম্বডা x: x * ২)\n")

    def test_repl_blank_and_comment_lines_with_strict_types(self):
        text = ReplTest._session(self, ["# জোছনা: কঠোর_ধরন", "", "# শুধু মন্তব্য", "   ", "x = ৫", "x",
                                        "# সমান্তরালে শব্দটা মন্তব্যে"])
        self.assertNotIn("ত্রুটি", text)
        self.assertNotIn("Error", text)
        self.assertIn("৫", text)

    def test_visarga_on_header_spread_over_lines(self):
        from josna.typing_fix import normalize
        source = "কাজ হিসাব(ক,\n          খ) -> পূর্ণসংখ্যাঃ\n    ফেরত ক + খ\nদেখাও(হিসাব(১, ২))\n"
        self.assertEqual(run(normalize(source)[0]), "৩")
        source = "ক = ৭\nখ = সত্য\nযদি ক > ৫ এবং \\\n   খঃ\n    দেখাও('হ্যাঁ')\n"
        self.assertEqual(run(normalize(source)[0]), "হ্যাঁ")
        # মানের ভিতরের বিসর্গ, কয়েক লাইনের তালিকাতেও, যেমন ছিল তেমন
        source = "ক্রমশঃ = ৩\nফল = [১,\n  ক্রমশঃ\n]\n"
        self.assertEqual(normalize(source)[0], source)

    def test_pipe_into_parenthesised_operator_expression(self):
        # নিজের অপারেটর দিয়ে জোড়া লাগানো কাজ: বন্ধনীর ভিতরে থাকলে এটা ভুল নয়
        self.assertEqual(run(self.COMPOSE + "দেখাও(৫ |> (a >> b))"), "১২")
        self.assertEqual(run(DOUBLE + "বিকল্প = কিছুনা\nদেখাও(৫ |> (বিকল্প অথবা দ্বিগুণ))"), "১০")
        if sys.version_info >= (3, 12):  # f-লেখার ভিতরের অবস্থান পুরনো পাইথনে নির্ভরযোগ্য নয়
            with self.assertRaises(SyntaxError) as ctx:
                compile_source(DOUBLE + 'ক = ৫\nদেখাও(f"{ক |> দ্বিগুণ + ১}")', "<পরীক্ষা>")
            self.assertIn("ডান পাশে", str(ctx.exception))

    def test_self_documenting_fstring_shows_the_source(self):
        self.assertEqual(run(DOUBLE + 'ক = ৫\nদেখাও(f"{ক |> দ্বিগুণ=}")'), "ক |> দ্বিগুণ=১০")
        self.assertEqual(run('ক = ৫\nদেখাও(f"{ক=}")'), "ক=৫")

    def test_parallel_loop_shared_counter_is_still_an_error(self):
        loop = "প্রতিটি x মধ্যে [১, ২] সমান্তরালে:\n"
        with self.assertRaises(SyntaxError) as ctx:
            compile_source("মোট = ০\n" + loop + "    বৈশ্বিক মোট\n    মোট += x\n", "<পরীক্ষা>")
        self.assertIn("জমানো যায় না", str(ctx.exception))

    def test_parallel_loop_branches_and_other_bindings(self):
        loop = "প্রতিটি x মধ্যে [১, ২] সমান্তরালে:\n"
        # শর্তের ভিতরের (এখানে কখনও না চলা) পড়া নিয়ে আপত্তি নেই
        self.assertEqual(run(loop + "    যদি x > ১০:\n        দেখাও(জ)\n    জ = x\nদেখাও('শেষ')"), "শেষ")
        # আমদানি করা নাম আর `ধরো … হিসেবে e` ও লুপের নিজের চলক
        self.assertEqual(run(loop + "    আমদানি math হিসেবে p\n    খ = p.sqrt(৪)\n    খ += ১\nদেখাও('ঠিক')"), "ঠিক")
        self.assertEqual(run(loop + "    চেষ্টা:\n        ১ / ০\n    ধরো ZeroDivisionError হিসেবে e:\n"
                                    "        গ = str(e)\nদেখাও('ঠিক')"), "ঠিক")

    def test_alias_clash_needs_two_bindings_in_one_scope(self):
        from josna import checker

        def clashes(source):
            return [p for p in checker.check_source(source, "<পরীক্ষা>") if p.code == "alias-clash"]

        # নামযুক্ত আর্গুমেন্ট, শ্রেণীর কাজের নাম আর আলাদা কাজের চলক: সংঘর্ষ নয়
        self.assertEqual(clashes("অবস্থান = ৫\nকাজ চ(**ক):\n    ফেরত ক\nদেখাও(চ(index=[অবস্থান]))\n"), [])
        self.assertEqual(clashes("শ্রেণী থ:\n    কাজ যোগকরো(নিজ, x):\n        ফেরত x\nappend = ১\nদেখাও(append)\n"), [])
        self.assertEqual(clashes("কাজ ক():\n    অবস্থান = ১\n    ফেরত অবস্থান\n"
                                 "কাজ খ():\n    index = ২\n    ফেরত index\n"), [])
        # একই কাজে প্যারামিটার আর চলক; একই ফাইলে দুটো কাজের নাম: সংঘর্ষ
        found = clashes("কাজ ক(অবস্থান):\n    index = ২\n    ফেরত index + অবস্থান\n")
        self.assertEqual([(p.line, p.col) for p in found], [(1, 6)])
        self.assertEqual(len(clashes("কাজ অবস্থান():\n    ফেরত ১\nকাজ index():\n    ফেরত ২\n")), 1)

    def test_build_header_with_form_feed_in_docstring(self):
        import ast
        from josna import builder
        for source in ('"""ব্যাখ্যা\x0cআরও\nশেষ"""\nদেখাও(১)\n', '"""ক\u2028খ"""\nদেখাও(১)\n'):
            tree = ast.parse(builder.to_python(source))
            self.assertNotIn("josna", ast.get_docstring(tree))
            self.assertIsInstance(tree.body[1], (ast.Import, ast.ImportFrom))

    def test_strict_runs_use_their_own_cache_file(self):
        from josna import cache
        with mock.patch.dict(os.environ, {"JOSNA_STRICT_TYPES": ""}):
            normal = cache.cache_path(os.path.join("ক", "খ.jn"))
        with mock.patch.dict(os.environ, {"JOSNA_STRICT_TYPES": "1"}):
            strict = cache.cache_path(os.path.join("ক", "খ.jn"))
        self.assertNotEqual(normal, strict)


if __name__ == "__main__":
    unittest.main()
