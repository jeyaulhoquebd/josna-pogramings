from __future__ import annotations

import itertools
import os
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_course import TempHome, grade_code, parallel, run_code  # noqa: E402

from josna import course, ict, practice  # noqa: E402

DIGITS = "0123456789ABCDEF"


def convert(value: str, source: int, target: int) -> str:
    """সংখ্যা পদ্ধতির রূপান্তর (ভগ্নাংশসহ), আইসিটির উত্তর মেলানোর জন্য নিজে হিসাব।"""
    whole, _, fraction = value.partition(".")
    number = int(whole, source)
    part = sum(int(d, source) / source ** i for i, d in enumerate(fraction, 1))
    if target == 10:
        return str(number + part) if fraction else str(number)
    assert not fraction
    out = ""
    while number:
        number, rest = divmod(number, target)
        out = DIGITS[rest] + out
    return out or "0"


def logic(expr: str, values: dict) -> int:
    return int(bool(eval(expr, {"__builtins__": {}}, {k: bool(v) for k, v in values.items()})))


def table(expr: str, names: str) -> list:
    return [logic(expr, dict(zip(names, row))) for row in itertools.product((0, 1), repeat=len(names))]


class Content(unittest.TestCase):
    def test_structure(self):
        items = ict.load()
        self.assertGreaterEqual(len(items), 55)
        self.assertEqual([q["id"] for q in items], list(range(1, len(items) + 1)))
        for q in items:
            with self.subTest(q=q["id"]):
                self.assertIn(q["class"], ict.CLASSES)
                self.assertTrue(q["chapter"])
                if q["type"] == "mcq":
                    self.assertEqual(len(q["choices"]), 4)
                    self.assertEqual(len(set(q["choices"])), 4)
                    self.assertIn(q["answer"], range(4))
                    self.assertTrue(q["explain"] and q["question"])
                else:
                    self.assertEqual(q["type"], "code")
                    self.assertTrue(all(q[k].strip() for k in ("title", "task", "hint", "solution")))
                    self.assertTrue(q["tests"])

    def test_computable_answers(self):
        seen = set()
        for q in ict.load():
            check = q.get("check")
            if not check or check["op"] == "run":
                continue
            op, choices = check["op"], q.get("choices")
            seen.add(op)
            with self.subTest(q=q["id"], op=op):
                right = choices[q["answer"]]
                if op == "convert":
                    self.assertEqual(right, convert(check["value"], check["from"], check["to"]))
                elif op == "add":
                    total = int(check["a"], check["base"]) + int(check["b"], check["base"])
                    self.assertEqual(right, convert(str(total), 10, check["base"]))
                elif op == "twos":
                    bits = check["bits"]
                    self.assertEqual(right, format((1 << bits) - check["value"], f"0{bits}b"))
                elif op == "max":
                    self.assertEqual(right, str(2 ** check["bits"] - 1))
                elif op == "bcd":
                    self.assertEqual(right, " ".join(format(int(d), "04b") for d in check["value"]))
                elif op == "choose":
                    fits = [i for i, c in enumerate(choices) if logic(
                        check["expr"], {k: int(v) for k, v in re.findall(r"([A-Z])=([01])", c)}) == check["want"]]
                    self.assertEqual(fits, [q["answer"]])
                elif op == "column":
                    self.assertEqual(right, "".join(map(str, table(check["expr"], check["vars"]))))
                elif op == "ones":
                    self.assertEqual(right, str(sum(table(check["expr"], check["vars"]))))
                else:
                    self.fail(f"অচেনা যাচাই: {op}")
        self.assertTrue({"convert", "add", "twos", "max", "bcd", "choose", "column", "ones"} <= seen)

    def test_number_and_gate_questions_are_computed(self):
        numbers = [q for q in ict.load() if q["type"] == "mcq" and q["chapter"] == "সংখ্যা পদ্ধতি"]
        self.assertTrue(numbers)
        self.assertEqual([q["id"] for q in numbers if "check" not in q], [])
        # যেগুলো তথ্যমূলক (নাম, উপপাদ্য), সেগুলোর উপপাদ্য আলাদাভাবে মেলানো
        self.assertEqual(table("not (A or B)", "AB"), table("(not A) and (not B)", "AB"))
        self.assertEqual(table("A and B", "AB"), [int(a + b >= 2) for a, b in itertools.product((0, 1), repeat=2)])

    def test_output_questions(self):
        asked = [q for q in ict.load() if (q.get("check") or {}).get("op") == "run"]
        self.assertTrue(asked)
        for q, (code, out, err) in zip(asked, parallel(lambda q: run_code(q["josna"]), asked)):
            with self.subTest(q=q["id"]):
                self.assertEqual(code, 0, err)
                self.assertEqual(practice._normalize(out), practice._normalize(q["choices"][q["answer"]]))

    def test_every_solution_passes_and_starter_does_not(self):
        items = [q for q in ict.load() if q["type"] == "code"]
        for q, results in zip(items, parallel(lambda q: grade_code(q["solution"], q), items)):
            with self.subTest(solution=q["id"]):
                self.assertEqual([r for r in results if not r["ok"]], [])
        for q, results in zip(items, parallel(lambda q: grade_code(q["starter"], q), items)):
            with self.subTest(starter=q["id"]):
                self.assertTrue(any(not r["ok"] for r in results))


class Use(TempHome):
    def test_choice_parsing(self):
        for text, want in (("ক", 0), ("ঘ", 3), ("খ)", 1), ("2", 1), ("৩", 2), ("b", 1), ("", -1), ("xyz", -1)):
            self.assertEqual(ict.parse_choice(text), want, text)

    def test_answer_and_progress(self):
        q = next(q for q in ict.load() if q["type"] == "mcq")
        self.assertFalse(ict.answer(q, (q["answer"] + 1) % 4)["correct"])
        self.assertFalse(ict.listing()["items"][q["id"] - 1]["done"])
        self.assertTrue(ict.answer(q, q["answer"])["correct"])
        self.assertTrue(ict.listing()["items"][q["id"] - 1]["done"])
        with self.assertRaises(course.CourseError):
            ict.answer(q, 7)
        for hidden in ("answer", "explain", "solution", "tests", "check"):
            self.assertNotIn(hidden, ict.public(q))

    def test_mock_and_score(self):
        questions = ict.mock("এসএসসি")
        self.assertTrue(questions)
        self.assertTrue(all(q["type"] == "mcq" and q["class"] == "এসএসসি" for q in questions))
        everything = ict.mock()
        self.assertEqual(len({q["id"] for q in everything}), ict.MOCK_SIZE)
        answers = {str(q["id"]): q["answer"] for q in everything}
        first = everything[0]
        answers[str(first["id"])] = None
        result = ict.score(answers)
        self.assertEqual((result["score"], result["total"]), (ict.MOCK_SIZE - 1, ict.MOCK_SIZE))
        self.assertEqual(result["wrong"][0]["right"], first["choices"][first["answer"]])
        with self.assertRaises(course.CourseError):
            ict.score({"9999": 0})

    def test_cli(self):
        code, out = self.cli(ict.main)
        self.assertEqual(code, 0)
        self.assertIn("বোর্ডের প্রশ্ন নয়", out)
        q = ict.find(1)
        self.assertEqual(self.cli(ict.main, "১", "--উত্তর", "কখগঘ"[q["answer"]])[0], 0)
        self.assertEqual(self.cli(ict.main, "১", "--উত্তর", "কখগঘ"[(q["answer"] + 1) % 4])[0], 1)
        self.assertEqual(self.cli(ict.main, "৯৯৯")[0], 2)
        self.assertEqual(self.cli(ict.main, "পরীক্ষা", "ক্লাস")[0], 2)
        with mock.patch("builtins.input", side_effect=["ক"] * 10):
            code, out = self.cli(ict.main, "পরীক্ষা")
        self.assertEqual(code, 0)
        self.assertIn("ফল:", out)

    def test_cli_code_question(self):
        q = next(q for q in ict.load() if q["type"] == "code")
        self.assertEqual(self.cli(ict.main, str(q["id"]), "--ইঙ্গিত")[0], 0)
        rel = ict.code_rel(q)
        self.assertEqual(ict.number_in_file(rel), q["id"])
        self.assertEqual(self.cli(ict.main, "--যাচাই", rel)[0], 1)
        with open(rel, "w", encoding="utf-8") as fh:
            fh.write(f"# আইসিটি প্রশ্ন {q['id']}: x\n" + q["solution"])
        code, out = self.cli(ict.main, "--যাচাই", rel)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
