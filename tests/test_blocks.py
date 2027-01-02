"""ব্লক দিয়ে কোড (josna/ide/static/blocks.js) এর পরীক্ষা।

blocks.js ব্রাউজারের কোড, তাই node লাগে; না থাকলে পরীক্ষাগুলো বাদ যায়।
"""

from __future__ import annotations

import ast
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from josna.builtins_bn import BN_BUILTINS
from josna.keywords import ALIASES, KEYWORDS
from josna.translator import translate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")
SCRIPT = os.path.join(ROOT, "tests", "blocks_test.mjs")


def node(*args: str) -> str:
    r = subprocess.run([NODE, SCRIPT, *args], cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return r.stdout


def josna(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", JOSNA_OUTPUT="bn", PYTHONPATH=ROOT)
    return subprocess.run([sys.executable, "-m", "josna", *args], env=env, capture_output=True,
                          encoding="utf-8", timeout=60)


def tree(source: str) -> str:
    """কোডের অর্থ: অনুবাদ করা পাইথনের গাছ (ফাঁকা, মন্তব্য, বাড়তি বন্ধনী বাদ)।"""
    return ast.dump(Flatten().visit(ast.parse(translate(source))))


class Flatten(ast.NodeTransformer):
    """`(a অথবা b) অথবা c` আর `a অথবা b অথবা c` একই অর্থ, গাছটাও একই করা।"""

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        values = []
        for value in node.values:
            same = isinstance(value, ast.BoolOp) and type(value.op) is type(node.op)
            values.extend(value.values if same else [value])
        node.values = values
        return node


@unittest.skipUnless(NODE, "node নেই")
class BlocksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(node("--emit"))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = []
        for i, program in enumerate(cls.data["programs"]):
            path = os.path.join(cls.tmp.name, f"p{i:02}.jn")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(program["code"])
            cls.files.append(path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_node_tests(self):
        node()

    def test_generated_programs_pass_check(self):
        self.assertGreaterEqual(len(self.files), 20)
        r = josna("check", "--strict", self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_generated_programs_run(self):
        runnable = [(p, f) for p, f in zip(self.data["programs"], self.files) if not p.get("norun")]
        self.assertGreaterEqual(len(runnable), 20)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda item: josna(item[1]), runnable))
        for (program, _), r in zip(runnable, results):
            with self.subTest(program["name"]):
                self.assertEqual(r.returncode, 0, program["code"] + r.stderr)
                self.assertEqual(r.stdout.replace("\r\n", "\n"), program["output"], program["code"])

    def test_brackets_keep_the_meaning(self):
        for short, full in self.data["precedence"]:
            self.assertEqual(tree(short), tree(full), f"{short!r} != {full!r}")

    def test_reserved_names_match_the_language(self):
        """নতুন কিওয়ার্ড বা বিল্ট-ইন যোগ হলে blocks.js এর তালিকাতেও দিতে হবে।"""
        missing = (set(KEYWORDS) | set(ALIASES) | set(ALIASES.values()) | set(BN_BUILTINS)) - set(self.data["reserved"])
        self.assertEqual(sorted(missing), [])

    def test_existing_programs_keep_their_meaning(self):
        files = sorted(glob.glob(os.path.join(ROOT, "examples", "*.jn")) + glob.glob(os.path.join(ROOT, "josna", "lessons", "*.jn"))
                       + glob.glob(os.path.join(ROOT, "josna", "stdlib", "*.jn")) + glob.glob(os.path.join(ROOT, "tests", "*.jn")))
        self.assertGreater(len(files), 50)
        for path, result in zip(files, json.loads(node("--roundtrip", *files))):
            with self.subTest(os.path.relpath(path, ROOT)):
                with open(path, encoding="utf-8-sig") as fh:
                    self.assertEqual(tree(result), tree(fh.read()))


if __name__ == "__main__":
    unittest.main()
