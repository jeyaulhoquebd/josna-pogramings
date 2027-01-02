"""দ্বিতীয় দফার রিভিউয়ে পাওয়া সমস্যাগুলোর পরীক্ষা।"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from josna import packages  # noqa: E402
from josna.ide import server as ide  # noqa: E402
from josna.runtime import setup  # noqa: E402
from josna.translator import compile_source  # noqa: E402

setup()


def run(source: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile_source(source, "<পরীক্ষা>"), {"__name__": "__main__"})
    return out.getvalue().strip()


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="josna-review-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, data):
        path = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        import ডেটাবেস
        self.db = ডেটাবেস.খোলো()
        self.addCleanup(self.db.বন্ধ)
        self.db.টেবিল("ছাত্র", নাম="লেখা", বয়স="পূর্ণসংখ্যা")
        self.db.রাখো("ছাত্র", নাম="রহিম", বয়স=12)
        self.db.রাখো("ছাত্র", নাম="করিম", বয়স=None)

    def test_misspelled_column_never_touches_rows(self):
        import sqlite3
        with self.assertRaises(sqlite3.OperationalError):
            self.db.সরিয়ে_ফেলো("ছাত্র", নামম_নয়="রহিম")
        with self.assertRaises(sqlite3.OperationalError):
            self.db.বদলে_রাখো("ছাত্র", {"বয়স": 1}, নামম_নয়="রহিম")
        with self.assertRaises(sqlite3.OperationalError):
            self.db.খুঁজে_আনো("ছাত্র", ক্রম="নামম")
        self.assertEqual(self.db.গুনে_দেখো("ছাত্র"), 2)

    def test_empty_values_and_zero_limit(self):
        self.assertEqual([r["নাম"] for r in self.db.খুঁজে_আনো("ছাত্র", বয়স=None)], ["করিম"])
        self.assertEqual([r["নাম"] for r in self.db.খুঁজে_আনো("ছাত্র", বয়স_নয়=None)], ["রহিম"])
        self.assertEqual(self.db.সব("ছাত্র", সর্বোচ্চ_কয়টি=0), [])
        self.assertEqual(len(self.db.সব("ছাত্র", ক্রম="-বয়স", সর্বোচ্চ_কয়টি=1)), 1)

    def test_column_whose_name_looks_like_a_comparison(self):
        self.db.টেবিল("পণ্য", দাম_কম="পূর্ণসংখ্যা", দাম="পূর্ণসংখ্যা")
        self.db.রাখো("পণ্য", দাম_কম=5, দাম=9)
        self.assertEqual(len(self.db.খুঁজে_আনো("পণ্য", দাম_কম=5)), 1)
        self.assertEqual(len(self.db.খুঁজে_আনো("পণ্য", দাম_বেশি=8)), 1)


class PackageShadowTest(TempDirTest):
    def package(self, **files):
        folder = os.path.join(self.tmp, "src")
        self.write("src/josna.json", json.dumps({"নাম": "আমার_প্যাকেজ"}))
        self.write("src/আমার_প্যাকেজ.jn", "ক = ১\n")
        for name, text in files.items():
            self.write("src/" + name.replace("__", "."), text)
        return folder

    def test_package_may_not_replace_a_josna_library(self):
        with mock.patch.dict(os.environ, {"JOSNA_HOME": os.path.join(self.tmp, "home")}):
            with self.assertRaises(packages.PackageError):
                packages.install_folder(self.package(অ্যালগরিদম__py="ক = 1\n"), quiet=True)
            self.assertEqual(packages.installed(), [])
            os.remove(os.path.join(self.tmp, "src", "অ্যালগরিদম.py"))
            packages.install_folder(self.package(সহায়ক_অংশ__py="ক = 1\n"), quiet=True)
            self.assertEqual(len(packages.installed()), 1)

    def test_manifest_url_needs_a_hash(self):
        self.write("josna.json", json.dumps({"নির্ভরতা": ["https://example.invalid/a.zip"]}))
        here, err = os.getcwd(), io.StringIO()
        os.chdir(self.tmp)
        try:
            with mock.patch.object(packages, "_download", side_effect=AssertionError("নামানো হয়েছে")), \
                    contextlib.redirect_stderr(err):
                self.assertEqual(packages.cmd_install([]), 1)
        finally:
            os.chdir(here)
        self.assertIn("SHA-256", err.getvalue())


class IdeFilesTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, "ws")
        os.makedirs(self.root)
        self.state = ide.State(self.root)

    def test_old_encoding_is_refused_not_corrupted(self):
        raw = "José,Málaga".encode("cp1252")
        path = self.write("ws/a.csv", raw)
        with self.assertRaises(ide.ApiError):
            ide.fs_read(self.state, {"path": path})
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), raw)

    def test_bom_survives_a_save(self):
        path = self.write("ws/b.csv", b"\xef\xbb\xbfa\r\nb\r\n")
        r = ide.fs_read(self.state, {"path": path})
        self.assertEqual(r["text"], "a\nb\n")
        ide.fs_write(self.state, {"path": path, "text": r["text"], "crlf": r["crlf"], "bom": r["bom"]})
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), b"\xef\xbb\xbfa\r\nb\r\n")

    def test_parallel_saves_of_one_file(self):
        path, errors = self.write("ws/c.jn", "ক = ১\n"), []

        def save():
            try:
                for _ in range(20):
                    ide.fs_write(self.state, {"path": path, "text": "ক = ২\n"})
            except OSError as e:
                errors.append(e)
        threads = [threading.Thread(target=save) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(os.listdir(self.root), ["c.jn"])

    def test_root_cannot_be_deleted_by_another_spelling(self):
        other = self.root.swapcase() if os.path.normcase("A") == "a" else os.path.join(self.root, ".")
        with mock.patch.object(ide, "_recycle", side_effect=AssertionError("মোছা হচ্ছে")):
            with self.assertRaises(ide.ApiError):
                ide.fs_delete(self.state, {"path": other})
        self.assertTrue(os.path.isdir(self.root))

    def test_link_out_of_the_workspace(self):
        secret = self.write("outside/secret.txt", "গোপন")
        link = os.path.join(self.root, "link")
        try:
            os.symlink(os.path.dirname(secret), link, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            import _winapi
            _winapi.CreateJunction(os.path.dirname(secret), link)
        with self.assertRaises(ide.ApiError):
            ide.fs_read(self.state, {"path": "link/secret.txt"})
        with self.assertRaises(ide.ApiError):
            ide.fs_write(self.state, {"path": "link/new.txt", "text": "x"})
        self.assertEqual(self.state.inside("link", follow=False), link)

    def test_static_path_on_another_drive(self):
        self.assertFalse(ide._within("Z:\\x" if os.name == "nt" else "/x", ide.STATIC))
        self.assertFalse(ide._within("\\\\localhost\\c$\\x" if os.name == "nt" else "/", ide.STATIC))


class LanguageTest(TempDirTest):
    def test_words_in_a_format_spec_are_not_code(self):
        out = run("""
শ্রেণী ত:
    কাজ __format__(নিজ, নকশা):
        ফেরত নকশা
দেখাও(f"{ত():যদি এবং ১০}|{৫:>৪}|{৫:>{২ + ২}}")
""")
        self.assertEqual(out, "যদি এবং ১০|   ৫|   ৫")

    def test_code_right_after_a_backslash(self):
        src = 'দেখাও(rf"\\{১ এবং ২}|\\{{ক}}|\\\\{১ অথবা ২}", f"\\N{BULLET}{১ এবং ২}")\n'
        self.assertEqual(run(src), "\\২|\\{ক}|\\\\১ •২")

    def test_strict_pragma_after_a_long_header(self):
        from josna.transform import wants_strict
        head = "# মন্তব্য\n" * 9
        self.assertTrue(wants_strict(head + "# জোছনা: কঠোর_ধরন\nক = ১\n"))
        self.assertFalse(wants_strict(head + "ক = ১\n# জোছনা: কঠোর_ধরন\n"))

    def test_strict_mode_accepts_a_none_default(self):
        src = "# জোছনা: কঠোর_ধরন\nকাজ চ(ক: পূর্ণসংখ্যা = কিছুনা):\n    ফেরত ক\nদেখাও(চ(), চ(৩))\n"
        self.assertEqual(run(src), "কিছুনা ৩")
        with self.assertRaises(TypeError):
            run(src + "চ('লেখা')\n")

    def test_escaped_triple_quotes(self):
        from josna.typing_fix import normalize
        src = 'ক = """ \\""" “ভিতরে” """\n'
        self.assertEqual(normalize(src)[0], src)

    def test_errors_about_errors(self):
        from josna.errors import format_error
        for src, want in (("{'ক': ১}[[১]]", "TypeError"),
                          ("শ্রেণী ভুল(KeyError):\n    পাস\nতথ্য = {'ক': ১}\nতোলো ভুল([১])", "ভুল"),
                          ("শ্রেণী ভুল(Exception):\n    কাজ __str__(নিজ):\n        ফেরত ১/০\nতোলো ভুল()", "ভুল")):
            try:
                run(src)
            except Exception as e:  # noqa: BLE001
                self.assertIn(want, format_error(e, e.__traceback__))
            else:
                self.fail("ভুল হওয়ার কথা")


class FormatterTest(unittest.TestCase):
    def test_text_inside_a_long_string_is_untouched(self):
        from josna.formatter import format_checked
        src = 'ক = """এক   \n\n\n\n\nকাজ নয়\n"""\nখ=ক\n'
        out, done = format_checked(src)
        self.assertTrue(done)
        self.assertEqual(out, src.replace("খ=ক", "খ = ক"))

    def test_failure_is_reported(self):
        from josna.formatter import format_checked
        self.assertEqual(format_checked("যদি (\n"), ("যদি (\n", False))

    def test_comment_inside_brackets_keeps_its_place(self):
        from josna.formatter import format_checked
        src = "ক = [\n    ১,\n    # মন্তব্য\n    ২,\n]\n"
        self.assertEqual(format_checked(src), (src, True))


class CheckerTest(TempDirTest):
    def codes(self, source, path="<পরীক্ষা>"):
        from josna.checker import check_source
        return [p.code for p in check_source(source, path)]

    def test_local_name_is_not_the_global_function(self):
        src = ("কাজ চ(ক: পূর্ণসংখ্যা):\n    ফেরত ক\n\n\nকাজ ছ(চ):\n    ফেরত চ('লেখা')\n\n\n"
               "শ্রেণী জ:\n    কাজ ঝ(নিজ):\n        ফেরত __class__\n")
        self.assertEqual(self.codes(src), [])
        self.assertTrue(self.codes("কাজ চ(ক: পূর্ণসংখ্যা):\n    ফেরত ক\n\n\nচ('লেখা')\n"))

    @unittest.skipIf(sys.version_info < (3, 12), "PEP 695")
    def test_type_parameters(self):
        self.assertEqual(self.codes("কাজ প্রথম[T](ক: T) -> T:\n    ফেরত ক\n"), [])

    @unittest.skipIf(sys.version_info < (3, 10), "sys.stdlib_module_names")
    def test_own_file_hidden_by_a_python_module(self):
        self.write("queue.jn", "ক = ১\n")
        main = self.write("main.jn", "আমদানি queue\nআমদানি json\nদেখাও(queue, json)\n")
        self.assertEqual(self.codes("আমদানি queue\nআমদানি json\nদেখাও(queue, json)\n", main), ["shadowed-module"])


class ToolsTest(TempDirTest):
    def cli(self, *args):
        from josna import cli
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_format_goes_on_after_an_unreadable_file(self):
        bad = self.write("a.jn", "দেখাও(১)".encode("utf-16"))
        good = self.write("b.jn", "ক=১\n")
        code, _, err = self.cli("fmt", self.tmp)
        self.assertEqual(code, 1)
        self.assertIn("a.jn", err)
        with open(good, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "ক = ১\n")
        self.assertTrue(os.path.exists(bad))

    def test_to_python_of_a_missing_file(self):
        code, _, err = self.cli("--python", os.path.join(self.tmp, "নেই.jn"))
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def test_no_tests_is_not_success(self):
        self.write("test_x.jn", "ক = ১\n")
        self.assertEqual(self.cli("test", self.tmp)[0], 5)

    def test_moved_folder_shows_the_new_path(self):
        from josna import cache
        old = self.write("old/m.jn", "কাজ চ():\n    ফেরত ১\n")
        with mock.patch.dict(os.environ, {"JOSNA_NO_CACHE": ""}):
            cache.load_code(old)
            new = os.path.join(self.tmp, "new")
            shutil.copytree(os.path.dirname(old), new)
            code = cache.load_code(os.path.join(new, "m.jn"))
        names = {code.co_filename} | {c.co_filename for c in code.co_consts if hasattr(c, "co_filename")}
        self.assertEqual(names, {os.path.join(new, "m.jn")})

    def test_convert_keeps_self_documenting_text(self):
        from josna.convert import python_to_josna
        for src in ('x = [1]\nprint(f"{len(x)=}")\n', "x = 1\n\x0c\ny = 2\nprint(x, y)\n"):
            want = io.StringIO()
            with contextlib.redirect_stdout(want):
                exec(src, {})
            got = python_to_josna(src)
            got = got[0] if isinstance(got, tuple) else got
            with mock.patch.dict(os.environ, {"JOSNA_ENGLISH_DIGITS": "1"}):
                self.assertEqual(run(got).translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")),
                                 want.getvalue().strip())


class LibraryTest(TempDirTest):
    def test_priority_queue_of_text(self):
        import ডেটাকাঠামো as d
        q = d.অগ্রাধিকার_কিউ(বড়_আগে=True)
        for name, rank in (("ক", "a"), ("খ", "c"), ("গ", "b"), ("ঘ", "c")):
            q.রাখো(name, rank)
        str(q)
        self.assertEqual([q.বেরকরো() for _ in range(4)], ["খ", "ঘ", "গ", "ক"])

    def test_segment_tree_order_and_bounds(self):
        import ডেটাকাঠামো as d
        for n in range(1, 10):
            text = "abcdefghij"[:n]
            tree = d.সেগমেন্ট_ট্রি(text, lambda a, b: a + b)
            for i in range(n):
                for j in range(i, n):
                    self.assertEqual(tree.পরিসরের_ফল(i, j), text[i:j + 1])
            for bad in (-1, n):
                with self.assertRaises(IndexError):
                    tree.update(bad, "x")

    def test_trie_with_a_dollar(self):
        import ডেটাকাঠামো as d
        t = d.ট্রাই(["ক$খ"])
        self.assertNotIn("ক", t)
        self.assertIn("ক$খ", t)
        self.assertEqual(t.শুরু_হয়("ক"), ["ক$খ"])

    def test_long_tensor_chain(self):
        import টেনসর
        x = টেনসর.মান(2.0)
        total = x
        for _ in range(5000):
            total = total + x
        total.পিছনে()
        self.assertEqual(x.ঢাল, 5001)
        y = টেনসর.মান(3.0)
        z = y * y + y
        z.পিছনে()
        self.assertEqual(y.ঢাল, 7)

    def test_test_helpers(self):
        import পরীক্ষা
        with self.assertRaises(AssertionError):
            পরীক্ষা.প্রায়_সমান(float("nan"), 1.0)
        পরীক্ষা.প্রায়_সমান(float("inf"), float("inf"))
        পরীক্ষা.প্রায়_সমান(0.1 + 0.2, 0.3)
        with self.assertRaisesRegex(AssertionError, "ValueError বা TypeError"):
            with পরীক্ষা.ত্রুটি_ঘটবে((ValueError, TypeError)):
                pass

    def test_cube_root_and_lcm(self):
        import গণিত
        for n in (0, 1, 2, 27, 1000, 12345, 10 ** 5):
            for sign in (1, -1):
                self.assertEqual(গণিত.ঘনমূল(sign * n ** 3), float(sign * n))
        self.assertAlmostEqual(গণিত.ঘনমূল(2), 2 ** (1 / 3), places=15)
        self.assertEqual(গণিত.ঘনমূল(0.125), 0.5)
        self.assertEqual(গণিত.ঘনমূল(float("-inf")), float("-inf"))
        self.assertEqual((গণিত.লসাগু(4, 6), গণিত.লসাগু(0, 5), গণিত.লসাগু(0, 0)), (12, 0, 0))

    def test_hint_without_the_object(self):
        from josna.errors import _attr_hint
        # পাইথন ৩.৯ এর মতো: ত্রুটিতে .obj আর .name নেই
        self.assertIn(".যোগকরো", _attr_hint(AttributeError("'list' object has no attribute 'যোগকর'")))

    def test_power(self):
        import অ্যালগরিদম as a
        for args in ((5, 0, 1), (2, 10), (3, 200, 13), (3, -1, 7), (2, -2)):
            self.assertEqual(a.দ্রুত_ঘাত(*args), pow(*args))

    def test_bangla_text(self):
        import বাংলা
        self.assertEqual(বাংলা.কমা_দাও(1e16), "১০,০০,০০,০০,০০,০০,০০,০০০")
        self.assertEqual(বাংলা.কমা_দাও(-0.001, 2), "০.০০")
        self.assertEqual(বাংলা.কমা_দাও(-1234567), "-১২,৩৪,৫৬৭")
        self.assertEqual(বাংলা.কমা_দাও(float("-inf")), "-inf")
        self.assertEqual(বাংলা.বাক্যগুলো("আমি যাই।তুমি যাও। সে?"), ["আমি যাই।", "তুমি যাও।", "সে?"])

    def test_both_spellings_of_dotted_letters(self):
        import পঞ্জিকা
        import বাংলা
        import বাংলাদেশ
        one, two = "\u09df", "\u09af\u09bc"
        for ya in (one, two):
            self.assertTrue(বাংলা.ব্যঞ্জনবর্ণ_কিনা(ya))
            self.assertEqual(len(বাংলাদেশ.জেলাগুলো(f"ম{ya}মনসিংহ")), 4)
            self.assertEqual(বাংলাদেশ.কোন_বিভাগ(f"জ{ya}পুরহাট"), "রাজশাহী")
            self.assertEqual(পঞ্জিকা.ইংরেজি_তারিখ(1433, f"অগ্রহা{ya}ণ", 1).month, 11)
        with self.assertRaisesRegex(ValueError, "বাংলা মাস নেই"):
            পঞ্জিকা.ইংরেজি_তারিখ(1433, "জানুয়ারি", 1)
        with self.assertRaises(ValueError):
            পঞ্জিকা.ইংরেজি_তারিখ(1433, 13, 1)

    def test_zip_keeps_files_with_the_same_name(self):
        import সংকোচন
        a, b = self.write("ক/t.txt", "১"), self.write("খ/t.txt", "২")
        target = os.path.join(self.tmp, "ক", "out.zip")
        সংকোচন.জিপ_বানাও(target, [a, b])
        self.assertEqual([n for n, _ in সংকোচন.জিপের_ভিতরে(target)], ["t.txt", "t (2).txt"])
        সংকোচন.জিপ_বানাও(target, os.path.join(self.tmp, "ক"))
        self.assertEqual([n for n, _ in সংকোচন.জিপের_ভিতরে(target)], ["ক/t.txt"])

    def test_query_goes_before_the_fragment(self):
        import ওয়েব
        self.assertEqual(ওয়েব._ঠিকানা_বানাও("http://x/a?b=1#c", {"d": 2}), "http://x/a?b=1&d=2#c")

    def test_site_redirect_in_a_tuple_and_static_names(self):
        import ওয়েবসাইট
        site = ওয়েবসাইট.সাইট()
        site.পাতা("/")(lambda r: (ওয়েবসাইট.ফেরত_পাঠাও("/x"), 303))
        answer = site.সামলাও("GET", "/")
        self.assertEqual((answer.অবস্থা, answer.শিরোনাম), (303, {"Location": "/x"}))
        name = "ছ\u09df ½.txt"
        self.write("s/" + name, "ভিতরে")
        self.write("গোপন.txt", "গোপন")
        site.স্থির_ফোল্ডার(os.path.join(self.tmp, "s"))
        from urllib.parse import quote
        self.assertEqual(site.সামলাও("GET", "/static/" + quote(name)).অবস্থা, 200)
        for bad in ("../গোপন.txt", "..\\গোপন.txt", "\0", ""):
            self.assertEqual(site.সামলাও("GET", "/static/" + quote(bad, safe="")).অবস্থা, 404)

    def test_struct_text(self):
        import struct
        import নিম্নস্তর
        with mock.patch.object(নিম্নস্তর, "_বিন্যাস", return_value="<3sB"):
            self.assertEqual(নিম্নস্তর.বাঁধো("", "ক", 7), struct.pack("<3sB", "ক".encode("utf-8"), 7))

    def test_table_text_and_tsv(self):
        try:
            import pandas  # noqa: F401
        except ImportError:
            self.skipTest("pandas নেই")
        import ডেটা
        t = ডেটা.টেবিল({"নাম": ["NaNo", "খ"], "মান": [1.5, float("nan")]})
        self.assertIn("NaNo", str(t))
        self.assertIn("—", str(t))
        path = os.path.join(self.tmp, "a.tsv")
        t.সংরক্ষণ(path)
        self.assertEqual(ডেটা.খোলো(path).কলাম_সংখ্যা, 2)

    def test_package_zip_leaves_secrets_out(self):
        import zipfile
        self.write("p/josna.json", json.dumps({"নাম": "প", "সংস্করণ": "1.0"}))
        self.write("p/প.jn", "ক = ১\n")
        self.write("p/.env", "TOKEN=x")
        with contextlib.redirect_stdout(io.StringIO()):
            target = packages.build_zip(os.path.join(self.tmp, "p"), os.path.join(self.tmp, "out"))
        with zipfile.ZipFile(target) as zf:
            self.assertEqual(sorted(os.path.basename(n) for n in zf.namelist()), ["josna.json", "প.jn"])


if __name__ == "__main__":
    unittest.main()
