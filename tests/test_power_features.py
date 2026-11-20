"""১.০.০ এর শক্তি: গতি, লো-লেভেল, DSA, এআই, নতুন লেখার নিয়ম, যেকোনো জায়গায় চালানো।
চালাতে:  python -m unittest discover -s tests -v"""

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import run_source  # noqa: E402
from josna.errors import format_error  # noqa: E402

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=ROOT, JOSNA_COLOR="0")


def have(name):
    return importlib.util.find_spec(name) is not None


def run(source):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ns = run_source(source, "<জোছনা-পরীক্ষা>")
    return ns, out.getvalue()


def error_of(source):
    try:
        run(source)
    except BaseException as e:  # noqa: BLE001
        return format_error(e, e.__traceback__)
    raise AssertionError("ত্রুটি হওয়ার কথা ছিল")


def run_file(text, *args, timeout=120):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "প্রোগ্রাম.jn")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        p = subprocess.run([sys.executable, "-m", "josna", *args, path], capture_output=True, env=ENV, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


# ═══════════════════ ধাপ ১: গতি আর লো-লেভেল ═══════════════════
class SpeedTest(unittest.TestCase):
    SRC = ("@দ্রুত\nকাজ যোগফল_বর্গ(ন):\n    মোট = ০\n    প্রতিটি ক মধ্যে পরিসর(ন):\n        মোট += ক * ক\n"
           "    ফেরত মোট\nফল = যোগফল_বর্গ(১০০)\n")

    def test_fast_gives_same_answer(self):
        ns, _ = run(self.SRC)
        self.assertEqual(ns["ফল"], sum(k * k for k in range(100)))

    def test_without_numba_falls_back(self):
        from josna import speed
        with mock.patch.object(speed, "available", return_value=False), \
                contextlib.redirect_stderr(io.StringIO()):
            ns, _ = run(self.SRC)
        self.assertEqual(ns["ফল"], 328350)
        self.assertFalse(ns["যোগফল_বর্গ"].দ্রুত_কিনা)

    @unittest.skipUnless(have("numba"), "numba নেই")
    def test_numba_compiles_and_falls_back_on_unsupported_code(self):
        ns, _ = run(self.SRC + "@দ্রুত\nকাজ অভিধান_বানাও(ক):\n    ফেরত {লেখা(ক): ক}\n")
        self.assertTrue(ns["যোগফল_বর্গ"].দ্রুত_কিনা)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ns["অভিধান_বানাও"](3), {"3": 3})


class LowLevelTest(unittest.TestCase):
    def test_bits_bytes_struct_memory(self):
        ns, _ = run('আমদানি নিম্নস্তর হিসেবে ন\n'
                    'ক = (ন.বাইনারি(৪২), ন.বিট_গণনা(২৫৫), ন.দুইয়ের_ঘাত_কিনা(৬৪), ন.ঘোরাও(১, ১, ৮))\n'
                    'খ = ন.খোলো("পূর্ণ৩২ দশমিক৬৪ লেখা৫", ন.বাঁধো("পূর্ণ৩২ দশমিক৬৪ লেখা৫", ৭, ৩.৫, b"hello"))\n'
                    'ব = ন.বাফার(৮); দ = ন.দৃশ্য(ব, "পূর্ণ৩২"); দ[১] = ২৫৬\n'
                    'গ = (ন.সংখ্যায়(ন.বাইটে(১০২৪, ৪)), ন.হেক্স(ব))\n')
        self.assertEqual(ns["ক"], ("00101010", 8, True, 2))
        self.assertEqual(ns["খ"], (7, 3.5, b"hello"))
        self.assertEqual(ns["গ"], (1024, "00 00 00 00 00 01 00 00"))

    def test_call_c_library(self):
        ns, _ = run('আমদানি নিম্নস্তর হিসেবে ন\nসি = ন.সি_লাইব্রেরি("c")\nফল = সি.ডাকো("abs", -৫)\n')
        self.assertEqual(ns["ফল"], 5)

    def test_parallel_map_in_separate_processes(self):
        code, out, err = run_file(
            "আমদানি সমান্তরাল\nকাজ বর্গ(ক):\n    ফেরত ক * ক\nদেখাও('শুরু')\n"
            "দেখাও(সমান্তরাল.ম্যাপ(বর্গ, পরিসর(৮), প্রক্রিয়া=২))\n"
            "দেখাও(সমান্তরাল.সুতো_ম্যাপ(বর্গ, [১, ২]))\n", timeout=240)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("শুরু"), 1)  # নতুন প্রক্রিয়ায় উপরের কোড আবার চলেনি
        self.assertIn("[০, ১, ৪, ৯, ১৬, ২৫, ৩৬, ৪৯]", out)

    def test_benchmark_growth(self):
        ns, out = run("আমদানি মাপকাঠি\nকাজ বর্গ_লুপ(ত):\n    প্রতিটি ক মধ্যে ত:\n        প্রতিটি খ মধ্যে ত:\n"
                      "            পাস\nফল = মাপকাঠি.বৃদ্ধি(বর্গ_লুপ, লাম্বডা ন: তালিকা(পরিসর(ন)), [১০০, ২০০, ৪০০], দেখাবে=মিথ্যা)\n")
        self.assertGreater(ns["ফল"]["ঘাত"], 1.5)


# ═══════════════════ ধাপ ২: DSA ═══════════════════
class DataStructureTest(unittest.TestCase):
    def test_structures(self):
        ns, out = run(
            "আমদানি ডেটাকাঠামো হিসেবে ড\nআমদানি random\nrandom.seed(২)\n"
            "ব = ড.বাইনারি_সার্চ_ট্রি(ভারসাম্য=সত্য); মা = সেট()\n"
            "প্রতিটি _ মধ্যে পরিসর(১৫০০):\n    ম = random.randint(০, ৩০০)\n"
            "    যদি random.random() < ০.৬:\n        ব.ঢোকাও(ম); মা.add(ম)\n    নাহলে:\n        ব.মোছো(ম); মা.discard(ম)\n"
            "এভিএল = (ব.ক্রমে() == sorted(মা), ব.উচ্চতা())\n"
            "গ = ড.গ্রাফ()\nগ.ধার_যোগ('ক', 'খ', ১); গ.ধার_যোগ('খ', 'গ', ২); গ.ধার_যোগ('ক', 'গ', ৫)\n"
            "পথ = গ.সংক্ষিপ্ত_পথ('ক', 'গ')\n"
            "দ = ড.গ্রাফ(দিকসহ=সত্য); দ.ধার_যোগ(১, ২); দ.ধার_যোগ(২, ৩)\nক্রম = দ.টপোলজিক্যাল_সাজানো()\n"
            "ট = ড.ট্রাই(['আম', 'আমড়া', 'জাম']).শুরু_হয়('আম')\n"
            "ল = ড.LRU_ক্যাশ(২); ল.রাখো(১, ১); ল.রাখো(২, ২); ল.পাও(১); ল.রাখো(৩, ৩)\n"
            "সে = ড.সেগমেন্ট_ট্রি([৫, ২, ৮, ১], ধরন='সর্বনিম্ন').পরিসরের_ফল(০, ২)\n"
            "লি = ড.লিংকড_লিস্ট([১, ২, ৩]); লি.উল্টাও()\n"
            "হ = ড.হ্যাশ_টেবিল()\nপ্রতিটি ই মধ্যে পরিসর(৫০):\n    হ.রাখো(ই, ই * ২)\n")
        self.assertTrue(ns["এভিএল"][0])
        self.assertLessEqual(ns["এভিএল"][1], 12)
        self.assertEqual(ns["পথ"], (3, ["ক", "খ", "গ"]))
        self.assertEqual(ns["ক্রম"], [1, 2, 3])
        self.assertEqual(ns["ট"], ["আম", "আমড়া"])
        self.assertEqual(ns["ল"].keys(), [1, 3])  # চাবিগুলো = keys (বাংলা মেথডের নাম)
        self.assertEqual(ns["সে"], 2)
        self.assertEqual(list(ns["লি"]), [3, 2, 1])
        self.assertEqual((ns["হ"].get(49), len(ns["হ"])), (98, 50))  # পাও = get

    def test_drawings(self):
        ns, out = run("আমদানি ডেটাকাঠামো হিসেবে ড\nগাছ = ড.বাইনারি_সার্চ_ট্রি([৫০, ৩০, ৭০])\nগাছ.দেখাও()\n")
        self.assertIn("├── বাম: ৩০", out)
        from josna import dsviz
        svg = dsviz.graph_svg(["ক", "খ"], [("ক", "খ", 3)], directed=True, title="গ্রাফ")
        self.assertTrue(svg.startswith("<svg") and "marker-end" in svg)

    def test_algorithms(self):
        ns, _ = run("আমদানি অ্যালগরিদম হিসেবে অ\nআমদানি random\nrandom.seed(১)\n"
                    "ত = [random.randint(-৯, ৯) প্রতিটি _ মধ্যে পরিসর(৬০)]\n"
                    "ঠিক = সব(ক(ত) == sorted(ত) প্রতিটি ক মধ্যে [অ.বাবল_সর্ট, অ.নির্বাচন_সর্ট, অ.সন্নিবেশ_সর্ট, "
                    "অ.মার্জ_সর্ট, অ.কুইক_সর্ট, অ.হিপ_সর্ট, অ.গণনা_সর্ট])\n"
                    "অন্য = (অ.ন_রানি(৬, সব=সত্য), অ.সম্পাদনা_দূরত্ব('kitten', 'sitting'), অ.মুদ্রা_ভাংতি([১, ৫, ১০], ১৮), "
                    "অ.ন্যাপস্যাক([১, ৩, ৪, ৫], [১, ৪, ৫, ৭], ৭)[০], দৈর্ঘ্য(অ.মৌলিক_সংখ্যাগুলো(১০০)))\n")
        self.assertTrue(ns["ঠিক"])
        self.assertEqual(ns["অন্য"], (4, 3, 5, 9, 25))

    def test_new_exercises_solutions(self):
        from josna.practice import find, grade, load
        items = load()
        self.assertEqual(len(items), 35)
        with tempfile.TemporaryDirectory() as tmp:
            for n in (21, 29, 35):
                ex = find(items, n)
                path = os.path.join(tmp, f"{n}.jn")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(ex["solution"])
                self.assertTrue(all(r["ok"] for r in grade(path, ex)), n)


# ═══════════════════ ধাপ ৩: এআই ═══════════════════
class AiTest(unittest.TestCase):
    def test_autograd_and_xor(self):
        ns, _ = run("আমদানি টেনসর হিসেবে ট\nক = ট.মান(২.০); খ = ট.মান(-৩.০)\nগ = ক * খ + ক ** ২\nগ.পিছনে()\n"
                    "ঢাল = (ক.ঢাল, খ.ঢাল)\nনেট = ট.নেটওয়ার্ক(২, [৮, ১], বীজ=১)\n"
                    "ইতি = ট.শেখাও(নেট, [[০, ০], [০, ১], [১, ০], [১, ১]], [-১, ১, ১, -১], যুগ=১৫০, হার=০.১, দেখাবে=মিথ্যা)\n")
        self.assertEqual(ns["ঢাল"], (1.0, 2.0))
        self.assertLess(ns["ইতি"][-1], 0.05)

    @unittest.skipUnless(have("torch") and have("numpy"), "torch নেই")
    def test_deep_learning(self):
        ns, _ = run("আমদানি গভীর_শিক্ষা হিসেবে গ\nআমদানি numpy হিসেবে np\nগ.বীজ(১)\n"
                    "X = np.concatenate([np.random.randn(৬০, ২) * ০.৫, np.random.randn(৬০, ২) * ০.৫ + ৩])\n"
                    "y = np.array([০] * ৬০ + [১] * ৬০)\n"
                    "ম = গ.মডেল([গ.ঘন(২, ৮), গ.রেলু(), গ.ঘন(৮, ২)])\n"
                    "ম.শেখাও(X, y, যুগ=২০, হার=০.০৫, দেখাবে=মিথ্যা)\nনি = ম.নির্ভুলতা(X, y)\n")
        self.assertGreater(ns["নি"], 0.95)
        self.assertEqual(ns["ম"].কাজের_ধরন, "শ্রেণী")

    def test_transformers_wrapper_with_fake_library(self):
        fake = types.ModuleType("transformers")
        fake.pipeline = lambda task, model=None, **kw: (lambda text, top_k=3: [
            {"token_str": " ঢাকা", "score": 0.91234}, {"token_str": "খুলনা", "score": 0.01}])
        with mock.patch.dict(sys.modules, {"transformers": fake}):
            ns, _ = run("আমদানি ট্রান্সফর্মার হিসেবে ট\nফল = ট.শূন্যস্থান('বাংলাদেশের রাজধানী <mask>।')\n")
        self.assertEqual(ns["ফল"][0], ("ঢাকা", 0.912))

    def test_agent_tool_loop_with_fake_claude(self):
        b = types.SimpleNamespace
        calls = []

        def create(**kw):
            calls.append(kw)
            if len(calls) == 1:
                return b(stop_reason="tool_use", content=[b(type="tool_use", id="t1", name=kw["tools"][0]["name"],
                                                            input={"পণ্য": "চাল"})])
            return b(stop_reason="end_turn", content=[b(type="text", text="উত্তর: ৬৫")])
        client = b(beta=b(messages=b(create=create)))
        # কোডে বাইরের বস্তু (নকল Claude) দিতে run_source এর namespace ব্যবহার
        import builtins
        out = io.StringIO()
        namespace = {"__name__": "__main__", "__builtins__": builtins, "ক্লা": client}
        with contextlib.redirect_stdout(out):
            run_source("আমদানি এজেন্ট\nএ = এজেন্ট.এজেন্ট('হিসাবরক্ষক', ক্লায়েন্ট=ক্লা)\n"
                       "@এ.টুল\nকাজ দাম_বলো(পণ্য: লেখা) -> লেখা:\n    \"\"\"দাম।\"\"\"\n    ফেরত লেখা({'চাল': ৬৫}[পণ্য])\n"
                       "উত্তর = এ.জিজ্ঞেস_করো('চালের দাম?')\n"
                       "ভ = এজেন্ট.জ্ঞানভান্ডার(['পরীক্ষা ১০ ডিসেম্বর', 'লাইব্রেরি সকাল ৯টায় খোলে'])\n"
                       "খোঁজ = ভ.খোঁজো('লাইব্রেরি কখন')[০][০]\n", "<জোছনা-পরীক্ষা>", namespace)
        self.assertEqual(namespace["উত্তর"], "উত্তর: ৬৫")
        tool = calls[0]["tools"][0]
        self.assertTrue(tool["name"].isascii())
        self.assertEqual(tool["input_schema"]["required"], ["পণ্য"])
        self.assertEqual(calls[1]["messages"][2]["content"][0]["content"], "65")  # টুলের ফল
        self.assertIn("লাইব্রেরি", namespace["খোঁজ"])


# ═══════════════════ ধাপ ৪: নতুন লেখার নিয়ম ═══════════════════
class SyntaxTest(unittest.TestCase):
    def test_pipeline(self):
        ns, _ = run("কাজ দ্বিগুণ(ক):\n    ফেরত ক * ২\nকাজ যোগ(ক, খ):\n    ফেরত ক + খ\n"
                    "ক = [১, ২, ৩] |> যোগফল |> দ্বিগুণ\nখ = ৫ |> যোগ(১০) |> দ্বিগুণ\nগ = ২ | ১\n")
        self.assertEqual((ns["ক"], ns["খ"], ns["গ"]), (12, 30, 3))

    def test_parallel_loop(self):
        ns, _ = run("ফল = []\nপ্রতিটি ক মধ্যে পরিসর(২০) সমান্তরালে:\n    ফল.যোগকরো(ক * ক)\n")
        self.assertEqual(sorted(ns["ফল"]), [k * k for k in range(20)])
        self.assertIn("জমানো যায় না", error_of("মোট = ০\nপ্রতিটি ক মধ্যে পরিসর(৩) সমান্তরালে:\n    মোট += ক\n"))
        self.assertIn("থামো", error_of("প্রতিটি ক মধ্যে পরিসর(৩) সমান্তরালে:\n    থামো\n"))
        # ভিতরের সাধারণ লুপের থামো চলবে
        run("প্রতিটি ক মধ্যে পরিসর(৩) সমান্তরালে:\n    প্রতিটি খ মধ্যে পরিসর(৩):\n        থামো\n")

    def test_strict_types(self):
        src = ("# জোছনা: কঠোর_ধরন\nকাজ গড়(ন: তালিকা[দশমিক]) -> দশমিক:\n    ফেরত যোগফল(ন) / দৈর্ঘ্য(ন)\n"
               "ফল = গড়([১, ২.৫])\n")
        ns, _ = run(src)
        self.assertEqual(ns["ফল"], 1.75)
        self.assertIn("ভিতরের উপাদান দশমিক", error_of(src + "গড়([১, 'দুই'])\n"))
        self.assertIn("ফেরত মান লেখা", error_of("# জোছনা: কঠোর_ধরন\nকাজ ক(খ) -> লেখা:\n    ফেরত ৫\nক(১)\n"))
        run("কাজ ক(খ: পূর্ণসংখ্যা):\n    ফেরত খ\nক('কঠোর নয় বলে চলে')\n")

    def test_keyword_used_as_name_hint(self):
        self.assertIn("'অপেক্ষা' জোছনার নিজের শব্দ", error_of("অপেক্ষা = ৫\n"))
        from josna.checker import check_source
        msg = check_source('কাজ ক(থেকে="ক"):\n    পাস\n', "<t>")[0].message
        self.assertIn("'থেকে' জোছনার নিজের শব্দ", msg)

    def test_candrabindu_order_does_not_matter(self):
        ns, _ = run('ক = "আমজাম".খোঁজো("জা")\nখ = "আমজাম".খঁোজো("জা")\n')
        self.assertEqual((ns["ক"], ns["খ"]), (2, 2))

    def test_python_view_shows_transformed_code(self):
        from josna.translator import to_python_source
        self.assertIn("দ্বিগুণ(যোগফল([1, 2]))", to_python_source("ক = [১, ২] |> যোগফল |> দ্বিগুণ\n"))


# ═══════════════════ ধাপ ৫: যেকোনো জায়গায় চালানো ═══════════════════
class NativeTest(unittest.TestCase):
    def test_micropython_output_runs_in_simulation(self):
        from josna import native
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "আলো.jn")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("আমদানি বোর্ড\nআলো = বোর্ড.এলইডি()\nআলো.চালু()\nদেখাও('মান', [১, সত্য, কিছুনা], আলো.মান())\n")
            out = os.path.join(tmp, "বোর্ড_ফাইল")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(native.build_micropython(src, out), 0)
            for name in os.listdir(out):
                if name.endswith(".py"):
                    with open(os.path.join(out, name), encoding="utf-8") as fh:
                        text = fh.read()
                    code_only = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
                    # স্ট্রিং বাদে সব নাম ASCII
                    import ast
                    for node in ast.walk(ast.parse(code_only)):
                        for attr in ("id", "name", "arg", "attr"):
                            v = getattr(node, attr, None)
                            if isinstance(v, str):
                                self.assertTrue(v.isascii(), (name, v))
            p = subprocess.run([sys.executable, "main.py"], cwd=out, capture_output=True,
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            text = p.stdout.decode("utf-8")
            self.assertIn("[নকল বোর্ড] পিন LED → চালু", text)
            self.assertIn("মান [১, সত্য, কিছুনা] ১", text)

    @unittest.skipUnless(os.environ.get("JOSNA_TEST_EXE") and have("PyInstaller"), "ধীর: JOSNA_TEST_EXE=1 দিলে চলে")
    def test_build_exe(self):
        from josna import native
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "হ্যালো.jn")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("দেখাও([১, ২] |> যোগফল)\n")
            self.assertEqual(native.build_exe(src, os.path.join(tmp, "dist")), 0)
            exe = os.path.join(tmp, "dist", "hyalo" + (".exe" if os.name == "nt" else ""))
            self.assertIn("৩", subprocess.run([exe], capture_output=True).stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
