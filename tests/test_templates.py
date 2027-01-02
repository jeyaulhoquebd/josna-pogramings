"""তৈরি নমুনা (josna/templates/) আর `josna new` এর পরীক্ষা।

প্রতিটি নমুনা আলাদা অস্থায়ী ফোল্ডারে বানিয়ে আসলেই চালিয়ে দেখা হয়। জানালা, ইন্টারনেট বা
কোনো আসল চাবি লাগে না।
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from josna import templates
from josna.ai_providers import PROVIDERS
from josna.arduino import to_arduino
from josna.checker import check_source

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = ["চ্যাটবট", "খেলা", "ওয়েবসাইট", "দোকানের_হিসাব", "কুইজ", "আর্ডুইনো_আলো", "এআই_মডেল"]

# আসল tkinter এর জায়গায়: জানালা ছাড়াই খেলার ঘড়ি কয়েক হাজার ধাপ চালায়
_FAKE_TK = r'''
import sys, types

class TclError(Exception):
    pass

class Canvas:
    def __init__(self, *a, **k):
        self.items, self.text, self.n = {}, {}, 0
        Canvas.last = self
    def _new(self, coords, **k):
        self.n += 1
        self.items[self.n] = list(coords)
        self.text[self.n] = k.get("text", "")
        return self.n
    def create_oval(self, *c, **k):
        return self._new(c, **k)
    create_rectangle = create_line = create_oval
    def create_text(self, x, y, **k):
        return self._new((x, y, x, y), **k)
    def bbox(self, i):
        return tuple(self.items.get(i, (0, 0, 0, 0)))
    def move(self, i, dx, dy):
        c = self.items[i]
        self.items[i] = [c[0] + dx, c[1] + dy, c[2] + dx, c[3] + dy]
    def itemconfigure(self, i, **k):
        if "text" in k:
            self.text[i] = k["text"]
    def itemcget(self, i, key):
        return self.text[i]
    def delete(self, i):
        self.items.pop(i, None)
    def pack(self):
        pass
    def bind(self, *a):
        pass

class Tk:
    def __init__(self):
        self.queue = []
    def title(self, *a):
        pass
    resizable = bind = destroy = title
    def after(self, ms, fn):
        self.queue.append(fn)
    def mainloop(self):
        for _ in range(20000):
            if not self.queue:
                break
            self.queue.pop(0)()

fake = types.ModuleType("tkinter")
fake.Tk, fake.Canvas, fake.TclError, fake.PhotoImage = Tk, Canvas, TclError, None
sys.modules["tkinter"] = fake
'''


def clean_env(home: str) -> dict:
    """পরীক্ষার পরিবেশ: আসল কোনো চাবি বা নেটওয়ার্ক নেই।"""
    secret = {name for p in PROVIDERS.values() for name in p["env"]}
    env = {k: v for k, v in os.environ.items() if k not in secret and not k.startswith("ANTHROPIC_")}
    env.update(PYTHONIOENCODING="utf-8", PYTHONPATH=ROOT, JOSNA_HOME=os.path.join(home, "josna-home"),
               ANTHROPIC_CONFIG_DIR=os.path.join(home, "no-anthropic"), NO_COLOR="1",
               HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9")
    return env


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="josna-templates-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make(self, template: str) -> str:
        folder = os.path.join(self.tmp, "প্রকল্প_" + template)
        templates.create(template, folder)
        return folder

    def python(self, folder: str, args: list, text: str = ""):
        proc = subprocess.run([sys.executable] + args, cwd=folder, env=clean_env(self.tmp),
                              input=text.encode("utf-8"), capture_output=True, timeout=90)
        out = proc.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        err = proc.stderr.decode("utf-8", "replace")
        self.assertEqual(proc.returncode, 0, out + err)
        return out + err

    def josna(self, folder: str, args: list, text: str = ""):
        return self.python(folder, ["-m", "josna"] + args, text)


class Catalogue(Base):
    def test_list(self):
        items = templates.templates()
        self.assertEqual([t["id"] for t in items], IDS)
        for item in items:
            self.assertEqual(set(item), {"id", "title", "about", "needs"})
            self.assertTrue(all(item.values()))
        self.assertEqual(templates.find("shop")["id"], "দোকানের_হিসাব")
        self.assertIsNone(templates.find("নেই"))
        self.assertIsNone(templates.find("../খেলা"))

    def test_every_template_is_complete_and_clean(self):
        for template in IDS:
            with self.subTest(template):
                folder = self.make(template)
                for name in ("main.jn", "README.md", ".gitignore", os.path.join(".vscode", "tasks.json")):
                    self.assertTrue(os.path.isfile(os.path.join(folder, name)), name)
                for name in os.listdir(folder):
                    if name.endswith(".jn"):
                        path = os.path.join(folder, name)
                        with open(path, encoding="utf-8") as fh:
                            self.assertEqual([p.format() if hasattr(p, "format") else p.message
                                              for p in check_source(fh.read(), path)], [])

    def test_never_overwrites(self):
        folder = os.path.join(self.tmp, "আমার")
        os.mkdir(folder)
        keep = os.path.join(folder, "main.jn")
        with open(keep, "w", encoding="utf-8") as fh:
            fh.write("আমার কোড")
        with self.assertRaises(FileExistsError):
            templates.create("খেলা", folder)
        with self.assertRaises(FileExistsError):
            templates.create("খেলা", keep)
        with open(keep, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "আমার কোড")
        self.assertEqual(os.listdir(folder), ["main.jn"])


class Command(Base):
    def run_new(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = templates.run_new(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_list_json(self):
        code, out, _ = self.run_new("--list", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), templates.templates())
        self.assertIn("এআই_মডেল", self.run_new("--তালিকা")[1])

    def test_create(self):
        for option, name in (("--নমুনা", "ক"), ("--template", "খ")):
            folder = os.path.join(self.tmp, name)
            code, out, err = self.run_new(folder, option, "কুইজ")
            self.assertEqual(code, 0, err)
            self.assertTrue(os.path.isfile(os.path.join(folder, "প্রশ্ন.txt")))
        code, _, err = self.run_new(os.path.join(self.tmp, "ক"), "--নমুনা", "কুইজ")
        self.assertEqual(code, 2)
        self.assertIn("আগে থেকেই আছে", err)

    def test_errors_and_plain_project(self):
        self.assertEqual(self.run_new()[0], 2)
        self.assertEqual(self.run_new("ক", "--নমুনা", "নেই")[0], 2)
        self.assertEqual(self.run_new("ক", "--অচেনা")[0], 2)
        self.assertFalse(os.path.exists("ক"))
        plain = os.path.join(self.tmp, "খালি")
        self.assertEqual(self.run_new(plain)[0], 0)
        self.assertTrue(os.path.isfile(os.path.join(plain, "test_main.jn")))


class Programs(Base):
    def test_own_tests_pass(self):
        for template in IDS:
            folder = self.make(template)
            if os.path.exists(os.path.join(folder, "test_main.jn")):
                with self.subTest(template):
                    self.assertIn("০টি ব্যর্থ, ০টি ত্রুটি", self.josna(folder, ["test"]))

    def test_chatbot_without_key(self):
        out = self.josna(self.make("চ্যাটবট"), ["main.jn"])
        self.assertIn("চাবি দেওয়া নেই", out)
        self.assertIn("আবার চালান", out)
        self.assertNotIn("Traceback", out)

    def test_game_runs_without_window(self):
        folder = self.make("খেলা")
        driver = _FAKE_TK + ("import random\nrandom.seed(1)\n"
                             "from josna import runtime\nruntime.setup()\n"
                             "import main\nmain.প্রধান()\n"
                             "print(sorted(t for t in Canvas.last.text.values() if t))\n")
        with open(os.path.join(self.tmp, "driver.py"), "w", encoding="utf-8") as fh:
            fh.write(driver)
        out = self.python(folder, ["-c", "import sys; sys.path.insert(0, '.'); "
                                   "exec(open(sys.argv[1], encoding='utf-8').read())",
                                   os.path.join(self.tmp, "driver.py")])
        self.assertIn("খেলা শেষ!", out)  # ঝুড়ি না নড়ালে একসময় তিনটি জীবনই যায়
        self.assertIn("জীবন: ০", out)

    def test_shop_accounts_saved(self):
        folder = self.make("দোকানের_হিসাব")
        # মাল তোলা, বাকিতে বিক্রি, বেশি বিক্রির চেষ্টা, বাকি জমা, মাসের মোট
        steps = ["২", "চাল", "৭০", "১০", "1", "চাল", "২", "১০০", "করিম", "১", "চাল", "৯৯", "০", "", "৫", "করিম", "৪০",
                 "৬", "৯", "০"]
        out = self.josna(folder, ["main.jn"], "\n".join(steps) + "\n")
        self.assertIn("মোট দাম ১৪০ টাকা", out)
        self.assertIn("মজুদ আছে ৮টি", out)
        self.assertIn("এখন বাকি ০ টাকা", out)
        self.assertIn("মোট বিক্রি: ১৪০ টাকা", out)
        with open(os.path.join(folder, "হিসাব.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual((data["মাল"]["চাল"]["সংখ্যা"], data["বাকি"]), (8, {}))
        self.assertFalse(os.path.exists(os.path.join(folder, "হিসাব.json.tmp")))

    def test_quiz(self):
        out = self.josna(self.make("কুইজ"), ["main.jn"], "১\n" * 5)
        self.assertIn("আপনি পেলেন ৫ এর মধ্যে", out)

    def test_arduino_light(self):
        folder = self.make("আর্ডুইনো_আলো")
        driver = ("import sys, time, runpy\n"
                  "from josna import runtime\nruntime.setup()\n"
                  "count = [0]\n"
                  "def sleep(s):\n"
                  "    count[0] += 1\n"
                  "    if count[0] > 6: raise SystemExit(0)\n"
                  "time.sleep = sleep\n"
                  "sys.path.insert(0, '.')\nimport main\n")
        self.assertIn("আলো (%):", self.python(folder, ["-c", driver]))
        with open(os.path.join(folder, "main.jn"), encoding="utf-8") as fh:
            sketch = to_arduino(fh.read(), "main.jn")
        self.assertIn("void loop()", sketch)
        self.assertIn("analogRead(14)", sketch)
        self.assertIn("digitalWrite(LED_BUILTIN, HIGH)", sketch)

    def test_ai_model(self):
        out = self.josna(self.make("এআই_মডেল"), ["main.jn"], "৫\n৭\n")
        if importlib.util.find_spec("sklearn") is None:
            self.assertIn("pip install numpy scikit-learn", out)
        else:
            self.assertIn("মডেলের অনুমান", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
