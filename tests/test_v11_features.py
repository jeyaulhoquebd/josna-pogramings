"""১.১.০: বাংলা কিবোর্ডের চিহ্ন, পাইথন পেস্ট, অনুবাদ-তালিকার লাইব্রেরি, নতুন লাইব্রেরি, IoT আর Arduino।
চালাতে:  python -m unittest discover -s tests -v"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import run_source  # noqa: E402


def run(source):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ns = run_source(source, "<জোছনা-পরীক্ষা>")
    return ns, out.getvalue()


class TypingFixTest(unittest.TestCase):
    def test_curly_quotes_visarga_and_symbols(self):
        ns, out = run('দেখাও(”আমি”)\nক = (“তুমি”, ‘সে’)\nখ = ৬ × ২ ÷ ৩ – ১\nযদি খ > ২ঃ\n    গ = "সে বলল “হ্যাঁ”"\nঘ = "দুঃখ"\n')
        self.assertEqual(out, "আমি\n")
        self.assertEqual(ns["ক"], ("তুমি", "সে"))
        self.assertEqual(ns["খ"], 3.0)
        self.assertEqual(ns["গ"], "সে বলল “হ্যাঁ”")   # লেখার ভিতরের চিহ্ন বদলায় না
        self.assertEqual(ns["ঘ"], "দুঃখ")

    def test_positions_stay_the_same(self):
        from josna.typing_fix import normalize
        src = 'দেখাও(”আমি”) # “মন্তব্য”\n'
        fixed, fixes = normalize(src)
        self.assertEqual(len(fixed), len(src))
        self.assertEqual(fixed, 'দেখাও("আমি") # “মন্তব্য”\n')
        self.assertEqual(len(fixes), 2)

    def test_fmt_straightens_permanently(self):
        from josna.formatter import format_source
        self.assertEqual(format_source("যদি ১ > ০ঃ\n    দেখাও(“হ্যাঁ”)\n"), 'যদি ১ > ০:\n    দেখাও("হ্যাঁ")\n')


class PasteConvertTest(unittest.TestCase):
    def test_python_is_detected_and_converted(self):
        from josna.convert import convert_pasted
        ok, text = convert_pasted("for i in range(3):\n    print('Hello', i)\n", True)
        self.assertTrue(ok)
        self.assertIn("প্রতিটি i মধ্যে পরিসর(৩):", text)
        self.assertIn("দেখাও('Hello', i)", text)

    def test_josna_and_prose_are_left_alone(self):
        from josna.convert import convert_pasted
        self.assertFalse(convert_pasted('দেখাও("আমি")')[0])
        self.assertFalse(convert_pasted("just some english words here")[0])
        self.assertFalse(convert_pasted("def broken(:")[0])

    def test_checker_server_paste_op(self):
        from josna.checker import _handle
        r = _handle({"op": "paste", "source": "import math\nprint(len([1, 2]))\n"})
        self.assertTrue(r["python"])
        self.assertIn("দেখাও(দৈর্ঘ্য(", r["text"])


class LibraryMapTest(unittest.TestCase):
    def test_maps_are_valid(self):
        from josna.keywords import ALIASES, KEYWORDS, normalize_word
        from josna.libmap import all_maps
        maps = all_maps()
        self.assertGreaterEqual(len(maps), 7)
        for m in maps:
            for en, info in m["নামগুলো"].items():
                bn = normalize_word(info[0])
                self.assertTrue(bn.isidentifier(), bn)
                self.assertNotIn(bn, KEYWORDS, bn)
                self.assertTrue(bn not in ALIASES or ALIASES[bn] == en, (m["নাম"], bn))

    def test_map_modules_and_full_math(self):
        ns, _ = run("আমদানি গণিত\nআমদানি পরিসংখ্যান হিসেবে প\nআমদানি ছাঁচ\nআমদানি সংগ্রহ\nআমদানি ভগ্নাংশ\n"
                    "ফল = (গণিত.ঘনমূল(২৭), গণিত.সমাবেশ_সংখ্যা(৫, ২), গণিত.মৌলিক_কিনা(৭), গণিত.cos(০), "
                    "প.গড়([১, ২, ৩, ৪]), প.mean([২, ৪]), ছাঁচ.সব_খুঁজে_দাও(r'\\d+', 'ক১২ খ৩'), "
                    "সংগ্রহ.গণক('আআজ').most_common(১), ভগ্নাংশ.ভগ্নাংশ(১, ৩) + ভগ্নাংশ.ভগ্নাংশ(১, ৬))\n")
        self.assertEqual(ns["ফল"][:6], (3.0, 10, True, 1.0, 2.5, 3))
        self.assertEqual(ns["ফল"][6], ["১২", "৩"])
        self.assertEqual(str(ns["ফল"][8]), "1/2")


class NewLibrariesTest(unittest.TestCase):
    def test_calendar(self):
        ns, _ = run("আমদানি পঞ্জিকা\nক = পঞ্জিকা.বাংলা_তারিখ(২০২৬, ১২, ১৬)\nখ = পঞ্জিকা.বাংলা_তারিখ(২০২৬, ২, ২১)\n"
                    "গ = পঞ্জিকা.বাংলা_তারিখ(২০২৬, ৪, ১৪)\nঘ = পঞ্জিকা.ইংরেজি_তারিখ(১৪৩৩, 'পৌষ', ১)\n")
        self.assertEqual((ns["ক"].দিন, ns["ক"].মাস, ns["ক"].সাল), (1, "পৌষ", 1433))      # বিজয় দিবস
        self.assertEqual((ns["খ"].দিন, ns["খ"].মাস), (8, "ফাল্গুন"))                    # ভাষা দিবস
        self.assertEqual(str(ns["গ"]).split(",")[0], "পহেলা বৈশাখ ১৪৩৩")
        self.assertEqual(str(ns["ঘ"]), "2026-12-16")
        # পুরো বছর: প্রতিটি দিন বাংলা → ইংরেজি → বাংলা মেলে
        import datetime
        ns2, _ = run("আমদানি পঞ্জিকা\n")
        for k in range(0, 800, 7):
            d = datetime.date(2025, 1, 1) + datetime.timedelta(days=k)
            b = ns2["পঞ্জিকা"].বাংলা_তারিখ(d)
            self.assertEqual(ns2["পঞ্জিকা"].ইংরেজি_তারিখ(b.সাল, b.মাস_নম্বর, b.দিন), d)

    def test_bangladesh_database_security(self):
        ns, _ = run("আমদানি বাংলাদেশ, ডেটাবেস, নিরাপত্তা হিসেবে নি\n"
                    "ক = (বাংলাদেশ.জেলার_সংখ্যা(), বাংলাদেশ.কোন_বিভাগ('কুমিল্লা'), বাংলাদেশ.মোবাইল_যাচাই('০১৭১১-২২৩৩৪৪')['অপারেটর'])\n"
                    "ভা = ডেটাবেস.খোলো()\nভা.টেবিল('ছাত্র', নাম='লেখা', নম্বর='দশমিক')\n"
                    "ভা.রাখো('ছাত্র', নাম='রহিম', নম্বর=৮৫)\nভা.রাখো('ছাত্র', নাম='করিম', নম্বর=৬০)\n"
                    "খ = [স['নাম'] প্রতিটি স মধ্যে ভা.খুঁজে_আনো('ছাত্র', নম্বর_অন্তত=৮০)]\n"
                    "স = নি.পাসওয়ার্ড_সংরক্ষণ('গোপন')\nগ = (নি.পাসওয়ার্ড_মেলে('গোপন', স), নি.পাসওয়ার্ড_মেলে('ভুল', স))\n")
        self.assertEqual(ns["ক"], (64, "চট্টগ্রাম", "গ্রামীণফোন"))
        self.assertEqual(ns["খ"], ["রহিম"])
        self.assertEqual(ns["গ"], (True, False))

    def test_database_rejects_unsafe_names(self):
        ns, _ = run("আমদানি ডেটাবেস\nভা = ডেটাবেস.খোলো()\n")
        with self.assertRaises(ValueError):
            ns["ভা"].টেবিল('x"; DROP TABLE y; --', নাম="লেখা")


class IotTest(unittest.TestCase):
    def test_sensors_motors_wifi_simulate(self):
        ns, out = run("আমদানি সেন্সর, মোটর, ওয়াইফাই\nম = সেন্সর.মাটির_আর্দ্রতা(৩৪).শতাংশ()\n"
                      "ত = সেন্সর.তাপমাত্রা_আর্দ্রতা(১৫).তাপমাত্রা()\nমোটর.সার্ভো(১৩).কোণ(৯০)\n"
                      "ওয়াইফাই.যুক্ত_হও('বাসা', 'গোপন')\nডাক = ওয়াইফাই.এমকিউটিটি('broker')\nফল = []\n"
                      "ডাক.শোনো('ক/খ', ফল.যোগকরো)\nডাক.নকল_বার্তা('ক/খ', 'হ্যালো')\nডাক.পাঠাও('ক/খ', ১)\n")
        self.assertTrue(0 <= ns["ম"] <= 100)
        self.assertTrue(20 < ns["ত"] < 40)
        self.assertIn("সার্ভো (পিন ১৩) → ৯০°", out)
        self.assertEqual(ns["ফল"], ["হ্যালো"])


SKETCH = """আমদানি বোর্ড, সেন্সর, মোটর
আলো = বোর্ড.এলইডি()
মাটি = সেন্সর.মাটির_আর্দ্রতা(০)
দূর = সেন্সর.দূরত্ব(ট্রিগার=৫, ইকো=৬)
হাত = মোটর.সার্ভো(১০)
ধাপগুলো = [১০০, ২০০]
গণনা = ০

কাজ জ্বালাও(বার: পূর্ণসংখ্যা):
    প্রতিটি ক মধ্যে পরিসর(বার):
        আলো.উল্টাও()
        বোর্ড.থামো_কিছুক্ষণ(০.২)

কাজ গড়_মান(ক: দশমিক, খ: দশমিক):
    ফেরত (ক + খ) / ২

দেখাও("শুরু")
জ্বালাও(৩)
যতক্ষণ সত্য:
    আর্দ্রতা = মাটি.শতাংশ()
    দেখাও(f"মাটি: {আর্দ্রতা}%", দূর.সেন্টিমিটার())
    যদি আর্দ্রতা < ৩০ এবং গণনা % ২ == ০:
        হাত.কোণ(৯০)
    নাহলে:
        হাত.কোণ(০)
    প্রতিটি স মধ্যে ধাপগুলো:
        বোর্ড.থামো_কিছুক্ষণ(স / ১০০০)
    গণনা += ১
    দেখাও(গড়_মান(আর্দ্রতা, ৫০.০))
"""


class ArduinoTest(unittest.TestCase):
    def test_generates_setup_loop_and_devices(self):
        from josna.arduino import to_arduino
        code = to_arduino(SKETCH)
        self.assertIn("void setup() {", code)
        self.assertIn("void loop() {", code)
        self.assertIn("#include <Servo.h>", code)
        self.assertIn("Serial.begin(9600);", code)
        self.assertEqual(code.count(".attach(10);"), 1)
        self.assertIn("digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN))", code)
        self.assertIn("float god_man(float k, float kh)", code)
        self.assertTrue(all(ord(c) < 128 for line in code.splitlines()
                            if not line.lstrip().startswith("//") for c in line.split('String("')[0]))

    def test_unsupported_code_gives_bengali_error(self):
        from josna.arduino import ArduinoError, to_arduino
        with self.assertRaises(ArduinoError) as cm:
            to_arduino('ফল = {"ক": ১}\n')
        self.assertIn("অভিধান বোর্ডে চলে না", str(cm.exception))
        with self.assertRaises(ArduinoError) as cm:
            to_arduino("কাজ চ(ক):\n    ফেরত ক\n")
        self.assertIn("ধরন লিখুন", str(cm.exception))

    @unittest.skipUnless(shutil.which("zig") or __import__("importlib").util.find_spec("ziglang"), "C++ কম্পাইলার নেই")
    def test_generated_cpp_compiles(self):
        from josna.arduino import to_arduino
        stub = os.path.join(ROOT, "tests", "arduino_stub")
        with tempfile.TemporaryDirectory() as tmp:
            cpp = os.path.join(tmp, "sketch.cpp")
            with open(cpp, "w", encoding="utf-8") as fh:
                fh.write('#include "Arduino.h"\n' + to_arduino(SKETCH) + "\nint main() { setup(); loop(); return 0; }\n")
            p = subprocess.run([sys.executable, "-m", "ziglang", "c++", "-std=c++17", "-Wall", "-Werror", "-I", stub,
                                "-c", cpp, "-o", os.path.join(tmp, "sketch.o")], capture_output=True, timeout=300)
            self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))


class ExtensionPackageTest(unittest.TestCase):
    def test_marketplace_identity_and_new_settings(self):
        with open(os.path.join(ROOT, "editors", "vscode", "package.json"), encoding="utf-8") as fh:
            pkg = json.load(fh)
        self.assertEqual((pkg["publisher"], pkg["name"]), ("josna", "josna-language"))
        props = pkg["contributes"]["configuration"]["properties"]
        self.assertIn("josna.convertPastedPython", props)
        self.assertIn("josna.fixQuotes", props)
        cmds = {c["command"] for c in pkg["contributes"]["commands"]}
        self.assertTrue({"josna.buildArduino", "josna.buildMicropython", "josna.buildExe"} <= cmds)


if __name__ == "__main__":
    unittest.main()
