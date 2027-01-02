from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import course, practice  # noqa: E402
from josna.ide import routes_learn, server  # noqa: E402


def run_code(code: str, stdin: str = "") -> tuple:
    """একটি জোছনা প্রোগ্রাম খালি ফোল্ডারে চালিয়ে (প্রস্থান-কোড, আউটপুট, ভুল)।"""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "উদাহরণ.jn")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(code)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=ROOT, JOSNA_NO_CACHE="1")
        p = subprocess.run([sys.executable, "-m", "josna", path], cwd=folder, input=stdin.encode("utf-8"),
                           capture_output=True, env=env, timeout=30)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def grade_code(code: str, item: dict) -> list:
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "সমাধান.jn")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(code)
        return practice.grade(path, item, exact=True)


def parallel(fn, items) -> list:
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(fn, items))


class TempHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = os.path.join(self.tmp.name, "home")
        self.work = os.path.join(self.tmp.name, "work")
        os.makedirs(self.work)
        patch = mock.patch.dict(os.environ, {"JOSNA_HOME": self.home})
        patch.start()
        self.addCleanup(patch.stop)
        old = os.getcwd()
        os.chdir(self.work)
        self.addCleanup(os.chdir, old)

    def cli(self, fn, *args) -> tuple:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch("sys.stdin", io.StringIO("")):
            code = fn(list(args))
        return code, out.getvalue()

    def finish_all(self):
        for step in course.all_steps():
            course.mark_done(course.PROGRESS, step["id"])


class Content(unittest.TestCase):
    def test_structure(self):
        data = course.load_course()
        steps = course.all_steps()
        self.assertEqual(len(data["units"]), 8)
        self.assertTrue(32 <= len(steps) <= 40, len(steps))
        self.assertEqual([s["id"] for s in steps], list(range(1, len(steps) + 1)))
        for s in steps:
            with self.subTest(step=s["id"]):
                self.assertTrue(s["title"])
                if s["kind"] == "read":
                    self.assertTrue(1 <= len(s["text"]) <= 5)
                    self.assertTrue(s["code"].strip())
                elif s["kind"] == "quiz":
                    self.assertTrue(3 <= len(s["choices"]) <= 4)
                    self.assertTrue(0 <= s["answer"] < len(s["choices"]))
                    self.assertTrue(all(c["why"] and c["text"] for c in s["choices"]))
                else:
                    self.assertEqual(s["kind"], "code")
                    self.assertTrue(all(s[k].strip() for k in ("task", "hint", "solution")))
                    self.assertTrue(s["tests"])

    def test_every_example_runs(self):
        reads = [s for s in course.all_steps() if s["kind"] == "read"]
        for step, (code, out, err) in zip(reads, parallel(lambda s: run_code(s["code"], s.get("input") or ""), reads)):
            with self.subTest(step=step["id"]):
                self.assertEqual(code, 0, err)
                self.assertTrue(out.strip())

    def test_quiz_answers_match_real_output(self):
        stdin = {7: "৫\n"}
        quizzes = [s for s in course.all_steps() if s["kind"] == "quiz" and s.get("code")]
        runs = parallel(lambda s: run_code(s["code"], stdin.get(s["id"], "")), quizzes)
        for step, (code, out, err) in zip(quizzes, runs):
            right = step["choices"][step["answer"]]["text"]
            with self.subTest(step=step["id"]):
                if right.startswith("ভুল হবে"):
                    self.assertNotEqual(code, 0)
                    continue
                self.assertEqual(code, 0, err)
                shown = ", তারপর ".join(out.strip().splitlines()[-2:] if "তারপর" in right else out.strip().splitlines()[-1:])
                shown = shown.replace("সংখ্যা: ", "")
                self.assertEqual(practice._normalize(shown), practice._normalize(right))

    def test_every_solution_passes_and_starter_does_not(self):
        steps = [s for s in course.all_steps() if s["kind"] == "code"]
        for step, results in zip(steps, parallel(lambda s: grade_code(s["solution"], s), steps)):
            with self.subTest(solution=step["id"]):
                self.assertEqual([r for r in results if not r["ok"]], [])
        for step, results in zip(steps, parallel(lambda s: grade_code(s["starter"], s), steps)):
            with self.subTest(starter=step["id"]):
                self.assertTrue(any(not r["ok"] for r in results))


class Progress(TempHome):
    def test_saved_and_only_right_answers_count(self):
        quiz = next(s for s in course.all_steps() if s["kind"] == "quiz")
        wrong = (quiz["answer"] + 1) % len(quiz["choices"])
        self.assertFalse(course.answer(quiz, wrong)["correct"])
        self.assertEqual(course.overview()["done"], 0)
        self.assertTrue(course.answer(quiz, quiz["answer"])["correct"])
        self.assertEqual(course.overview()["done"], 1)
        with self.assertRaises(course.CourseError):
            course.answer(quiz, 99)

    def test_damaged_progress_is_set_aside_not_lost(self):
        os.makedirs(self.home)
        path = os.path.join(self.home, course.PROGRESS)
        for bad in ("{ভাঙা", "[1, 2]", '{"done": 5}', "[" * 100000):
            with self.subTest(bad=bad[:10]):
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(bad)
                data = course.overview()
                self.assertIn("নষ্ট", data["warning"])
                self.assertEqual(data["done"], 0)
        aside = [f for f in os.listdir(self.home) if ".damaged-" in f]
        self.assertEqual(len(aside), 4)
        course.mark_done(course.PROGRESS, 1)
        self.assertEqual(course.overview()["done"], 1)
        self.assertFalse([f for f in os.listdir(self.home) if f.endswith(".josna-tmp")])

    def test_cli_never_overwrites_students_file(self):
        step = next(s for s in course.all_steps() if s["kind"] == "code")
        code, out = self.cli(course.main, str(step["id"]))
        self.assertEqual(code, 0)
        rel = course.code_rel(step)
        self.assertEqual(course.number_in_file(rel), step["id"])
        with open(rel, "w", encoding="utf-8") as fh:
            fh.write("# আমার লেখা\n")
        self.cli(course.main, str(step["id"]))
        with open(rel, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "# আমার লেখা\n")

    def test_cli_check_marks_done(self):
        step = next(s for s in course.all_steps() if s["kind"] == "code")
        self.cli(course.main, str(step["id"]))
        rel = course.code_rel(step)
        code, out = self.cli(course.main, "--যাচাই", rel)
        self.assertEqual(code, 1, out)
        with open(rel, "w", encoding="utf-8") as fh:
            fh.write(course.file_text(step).split("\n\n")[0] + "\n" + step["solution"])
        code, out = self.cli(course.main, "--যাচাই", rel)
        self.assertEqual(code, 0, out)
        self.assertEqual(course.overview()["done"], 1)

    def test_cli_other_paths(self):
        for args, expect in (([], 0), (["পরের"], 0), (["৪", "--উত্তর", "২"], 0), (["৯৯৯"], 2), (["কিছু"], 2),
                             (["--যাচাই"], 2)):
            with self.subTest(args=args):
                self.assertEqual(self.cli(course.main, *args)[0], expect)


class Certificate(TempHome):
    def test_incomplete_says_what_is_left(self):
        course.mark_done(course.PROGRESS, 1)
        code, out = self.cli(course.certificate_main, "রিমা")
        self.assertEqual(code, 1)
        self.assertIn("বাকি", out)
        with self.assertRaises(course.CourseError):
            course.make_certificate("রিমা", self.work)
        self.assertEqual(os.listdir(self.work), [])

    def test_escaped_honest_and_verifiable(self):
        self.finish_all()
        name = '<script>alert("x")</script> & রিমা'
        made = course.make_certificate(name, self.work, "2027-01-02")
        self.assertEqual(os.path.dirname(made["path"]), self.work)
        with open(made["path"], encoding="utf-8") as fh:
            page = fh.read()
        self.assertNotIn("<script", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("সরকারি বা শিক্ষা বোর্ডের সনদ নয়", page)
        self.assertNotRegex(page, r"https?://")
        self.assertTrue(course.verify(made["code"], name, "২ জানুয়ারি ২০২৭"))
        self.assertTrue(course.verify(made["code"].lower(), name, "2/1/2027"))
        self.assertFalse(course.verify(made["code"], "অন্য কেউ", "2027-01-02"))
        self.assertFalse(course.verify(made["code"], name, "2027-01-03"))
        with self.assertRaises(course.CourseError):
            course.verify(made["code"], name, "কবে যেন")

    def test_name_limit_and_existing_file(self):
        self.finish_all()
        for bad in ("", "   ", "ক" * 61):
            with self.assertRaises(course.CourseError):
                course.make_certificate(bad, self.work)
        first = course.make_certificate("../../রিমা", self.work, "2027-01-02")["path"]
        self.assertEqual(os.path.dirname(first), self.work)
        with open(first, "w", encoding="utf-8") as fh:
            fh.write("আমার বদল")
        second = course.make_certificate("../../রিমা", self.work, "2027-01-02")["path"]
        self.assertNotEqual(first, second)

    def test_cli(self):
        self.finish_all()
        code, out = self.cli(course.certificate_main, "রিমা", "আক্তার")
        self.assertEqual(code, 0, out)
        cert = out.split("যাচাই কোড: ")[1].split()[0]
        date = out.split("তারিখ: ")[1].split("    ")[0]
        self.assertEqual(self.cli(course.certificate_main, "--যাচাই", cert, "রিমা আক্তার", date)[0], 0)
        self.assertEqual(self.cli(course.certificate_main, "--যাচাই", cert, "অন্য", date)[0], 1)


class Routes(TempHome):
    def setUp(self):
        super().setUp()
        self.state = server.State(self.work)

    def call(self, route, /, **req):
        return routes_learn.ROUTES[route](self.state, req)

    def test_course_flow(self):
        step = self.call("course/step", id=2)
        self.assertNotIn("tests", step)
        opened = self.call("course/open", id=2)
        self.assertTrue(opened["created"])
        self.assertFalse(self.call("course/open", id=2)["created"])
        self.assertLess(self.call("course/check", id=2)["passed"], 1 + len(course.find_step(2)["tests"]))
        quiz = self.call("course/step", id=4)
        self.assertNotIn("answer", quiz)
        self.assertTrue(all(isinstance(c, str) for c in quiz["choices"]))

    def test_bad_requests_are_bengali_errors(self):
        for name, req in (("course/step", {"id": "1"}), ("course/step", {"id": 999}), ("course/check", {"id": 5}),
                          ("course/certificate", {"name": "ক"}), ("learn/open_page", {"path": "x.html"}),
                          ("learn/open_page", {"path": "../x.html"}), ("ict/mock_score", {"answers": []}),
                          ("class/open", {"path": "../x.jnclass", "name": "ক", "roll": "১"}),
                          ("class/run", {"folder": ""})):
            with self.subTest(route=name, req=req):
                with self.assertRaises(server.ApiError):
                    self.call(name, **req)

    def test_open_page_only_opens_pages_made_here(self):
        with open("সনদ_অন্য.html", "w", encoding="utf-8") as fh:
            fh.write("<script></script>")
        with mock.patch("webbrowser.open") as opened:
            with self.assertRaises(server.ApiError):
                self.call("learn/open_page", path="সনদ_অন্য.html")
            self.finish_all()
            made = self.call("course/certificate", name="রিমা")
            self.call("learn/open_page", path=made["path"])
        opened.assert_called_once()

    def test_routes_are_json(self):
        for name, req in (("course/overview", {}), ("course/step", {"id": 1}), ("ict/list", {}),
                          ("class/scan", {}), ("class/sources", {})):
            json.dumps(self.call(name, **req))


if __name__ == "__main__":
    unittest.main()
