from __future__ import annotations

import csv
import importlib
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_course import TempHome, parallel  # noqa: E402

from josna import classroom, course, ict, practice, runtime  # noqa: E402
from josna.ide import routes_learn, server  # noqa: E402

ADD = "ক = পূর্ণসংখ্যা(ইনপুট())\nখ = পূর্ণসংখ্যা(ইনপুট())\nদেখাও(ক + খ)\n"
OWN = [{"title": "যোগ", "prompt": "দুটি সংখ্যার যোগফল দেখাও।", "starter": "# এখানে লেখো\n",
        "tests": [{"input": "2\n3\n", "output": "5"}, {"input": "10\n-4\n", "output": "6"}]}]
ONE = [dict(OWN[0], tests=OWN[0]["tests"][:1])]   # আদান-প্রদানের পরীক্ষায় একটি পরীক্ষাই যথেষ্ট (সময় বাঁচে)
BAD_CODE = (
    "আমদানি os", "import subprocess", "থেকে os আমদানি system", "খোলো('x')", "f = open\nf('x')",
    "x = print.__self__", "().__class__.__bases__[0].__subclasses__()", "eval('1')", "গ = getattr",
    "আমদানি random\nrandom._os.system('dir')", "আমদানি এলোমেলো\nএলোমেলো._r._os", "আমদানি statistics\nstatistics.sys",
    "আমদানি ডেটাকাঠামো\nডেটাকাঠামো.dsviz", "আমদানি fractions\nfractions.operator.attrgetter('x')",
    "আমদানি string\nstring.Formatter().get_field('0', [1], {})", "থেকে collections আমদানি _sys",
    "আমদানি গণিত\nগণিত.তালিকা_থেকে_যোগ({}, 'x')", "'{0.__class__}'.format(1)",
    "g = (x প্রতিটি x মধ্যে [1])\ng.gi_frame.f_back", "match object:\n    case object(__class__=c):\n        পাস",
    "__builtins__", "প্রতিটি i মধ্যে পরিসর(2) সমান্তরালে:\n    দেখাও(i)", "@দ্রুত\nকাজ f():\n    পাস", "ｅｖａｌ('1')",
    "আমদানি সিস্টেম", "থেকে . আমদানি x", "আমদানি math\n# x\rimport os", "breakpoint()", "সাহায্য()", "vars()",
    "আমদানি re\nre.enum.bltns", "থেকে functools আমদানি update_wrapper", "license._Printer__filenames = [1]",
    # লেখা থেকে eval করানো, "আমদানি *" দিয়ে নাম আনা, ছাঁচ আর ধরন-মেলানো দিয়ে মডিউল ধরা
    "আমদানি functools\n@functools.singledispatch\nকাজ f(x):\n    পাস",
    "থেকে functools আমদানি *\nupdate_wrapper(1, 2)", "থেকে functools আমদানি *\n@singledispatch\nকাজ f(x):\n    পাস",
    "থেকে ডেটাকাঠামো আমদানি *\ndsviz.output", "থেকে string আমদানি *\nশ্রেণী F(Formatter):\n    পাস",
    "আমদানি random\nmatch random:\n    case P(x):\n        পাস",
    "int = P\nmatch 1:\n    case int(x):\n        পাস",
    "শ্রেণী P:\n    @(lambda f: ('_os',))\n    কাজ __match_args__():\n        পাস",
    "আমদানি math as __match_args__", "d = dict(__match_args__=('_os',))",
)
GOOD_CODE = (
    "দেখাও(ইনপুট())",
    "শ্রেণী ব্যাংক:\n    কাজ __শুরু__(নিজ):\n        নিজ._টাকা = 0\n        নিজ.__গোপন = 1\n    কাজ দেখো(নিজ):\n"
    "        ফেরত নিজ._টাকা + নিজ.__গোপন\nদেখাও(ব্যাংক().দেখো())",
    "যদি __নাম__ == '__main__':\n    দেখাও(type(1).__name__)", "আমদানি গণিত\nদেখাও(গণিত.বর্গমূল(4))",
    "থেকে collections আমদানি Counter\nদেখাও(Counter('abc'))", "ক: পূর্ণসংখ্যা = 5\nx = [ক]\nx.যোগকরো(3)",
    "match 5:\n    case int(n) if n > 0:\n        দেখাও(n)", "থেকে গণিত আমদানি *\nদেখাও(বর্গমূল(4))",
    "শ্রেণী V:\n    কাজ __init__(নিজ, ক):\n        নিজ.ক = ক\n    কাজ __truediv__(নিজ, o):\n        ফেরত V(নিজ.ক / o.ক)",
)


class ClassCase(TempHome):
    def make(self, **kw) -> tuple:
        data = classroom.make_class(kw.pop("title", "লুপ"), own=kw.pop("own", OWN), **kw)
        return data, classroom.write_class(data, self.work)

    def submission(self, data, source, name="রিমা", roll="১", folder="inbox", file=None, **extra) -> str:
        os.makedirs(folder, exist_ok=True)
        sources = source if isinstance(source, dict) else {1: source}
        body = {"format": "josna-submission", "version": 1, "class_id": data["id"], "name": name, "roll": roll,
                "time": "2027-01-02T10:00:00",
                "answers": [{"no": n, "source": s, "passed": 99, "total": 99} for n, s in sources.items()], **extra}
        path = os.path.join(folder, file or f"জমা_{len(os.listdir(folder))}.jnsubmit")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
        return path

    def inbox(self, data) -> None:
        os.makedirs("inbox", exist_ok=True)
        classroom.write_class(data, "inbox")


class Static(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime.setup()

    def test_dangerous_code_is_flagged(self):
        for source in BAD_CODE:
            with self.subTest(source=source):
                reasons, syntax = classroom.risks(source.replace("\r", "\n"))
                self.assertTrue(reasons or syntax)

    def test_star_import_cannot_bring_in_a_denied_name(self):
        for module in sorted(classroom.SAFE_MODULES):
            mod = importlib.import_module(module)
            names = getattr(mod, "__all__", None) or [n for n in vars(mod) if not n.startswith("_")]
            denied = {classroom.normalize_word(n) for n in names} & classroom.DENY_ATTRS
            with self.subTest(module=module):
                self.assertLessEqual(denied, set(classroom.DANGEROUS_NAMES))

    def test_normal_code_is_not_flagged(self):
        for source in GOOD_CODE:
            if source.startswith("match ") and sys.version_info < (3, 10):
                continue  # পাইথন ৩.৯ এ match নেই
            with self.subTest(source=source):
                self.assertEqual(classroom.risks(source), ([], ""))

    def test_shipped_solutions_are_offered_and_pass_in_isolation(self):
        available = classroom._source_tasks()
        self.assertEqual(set(available["practice"]), {e["id"] for e in practice.load()})
        self.assertEqual(set(available["ict"]), {q["id"] for q in ict.load() if q["type"] == "code"})
        # কোর্স ও আইসিটির সমাধান test_course/test_ict এ হুবহু মেলানো হয়; অনুশীলনেরগুলো শুধু এখানে
        items = [item for item, _ in available["practice"].values()]
        jobs = [(i["solution"], i["tests"] if "call" in i["tests"][0] else i["tests"][:1]) for i in items]
        for item, results in zip(items, classroom._parallel(jobs)):
            with self.subTest(item=item["title"]):
                self.assertEqual([r for r in results if not r["ok"]], [])


class RoundTrip(ClassCase):
    def test_teacher_to_student_and_back(self):
        data, path = self.make(picks=[("practice", 1)], class_name="দশম", deadline="বৃহস্পতিবার",
                               own=ONE)
        with open(path, encoding="utf-8") as fh:
            self.assertNotIn("solution", fh.read())
        made = classroom.open_class(path, "রিমা আক্তার", "৭", self.work)
        self.assertEqual(len(made["files"]), 2)
        solution = practice.load()[0]["solution"]
        with open(os.path.join(made["folder"], made["files"][0]), "w", encoding="utf-8") as fh:
            fh.write(solution)
        with open(os.path.join(made["folder"], made["files"][1]), "w", encoding="utf-8-sig", newline="\r\n") as fh:
            fh.write(ADD)
        classroom.open_class(path, "রিমা আক্তার", "৭", self.work)  # আবার খুললে লেখা থাকে
        checked = classroom.self_check(made["folder"])
        self.assertEqual([t["passed"] for t in checked["tasks"]], [t["total"] for t in checked["tasks"]])
        sent = classroom.submit(made["folder"])["path"]
        self.assertTrue(sent.endswith(".jnsubmit"))

        os.makedirs("inbox")
        os.replace(sent, os.path.join("inbox", os.path.basename(sent)))
        os.replace(path, os.path.join("inbox", "কাজ.jnclass"))
        collected = classroom.collect("inbox")
        report = classroom.grade_all(collected)
        self.assertEqual(report["rows"][0]["passed"], report["rows"][0]["total"])
        files = classroom.write_report(report, "inbox")
        with open(files["csv"], "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        again = classroom.write_report(report, "inbox")
        self.assertEqual(files, again)
        with open(files["html"], "w", encoding="utf-8") as fh:
            fh.write("শিক্ষকের নোট")
        self.assertNotEqual(classroom.write_report(report, "inbox")["html"], files["html"])

    def test_students_own_result_is_ignored(self):
        data, _ = self.make()
        self.inbox(data)
        self.submission(data, "দেখাও(5)\n")
        row = classroom.grade_all(classroom.collect("inbox"))["rows"][0]
        self.assertEqual((row["passed"], row["total"]), (1, 2))

    def test_latest_wins_other_class_listed_and_similar_flagged(self):
        data, _ = self.make(own=OWN + [dict(OWN[0], title="আবার")])
        self.inbox(data)
        long = ("প্রথম = পূর্ণসংখ্যা(ইনপুট())\nদ্বিতীয় = পূর্ণসংখ্যা(ইনপুট())\nমোট = 0\n"
                "প্রতিটি x মধ্যে [প্রথম, দ্বিতীয়]:\n    মোট = মোট + x\nদেখাও(মোট)\n")
        self.submission(data, {1: ADD}, "রিমা", "২")
        self.submission(data, {1: long}, "রিমা", "২", time="2027-01-03T10:00:00")
        self.submission(data, {1: "# আমার মন্তব্য\n" + long, 2: "# এখানে লেখো\n"}, "সুমন", "১০")
        self.submission(data, {2: "# এখানে লেখো\n"}, "তমা", "৩")
        self.submission(data, ADD, "পর", "৪", class_id="0" * 16)
        collected = classroom.collect("inbox")
        self.assertEqual([s["roll"] for s in collected["subs"]], ["২", "৩", "১০"])
        self.assertTrue(collected["notes"])
        self.assertEqual(len(collected["bad"]), 1)
        report = classroom.grade_all(collected)
        cells = {r["roll"]: r["cells"] for r in report["rows"]}
        self.assertEqual(cells["২"][0]["similar"], ["১০"])
        self.assertEqual(cells["১০"][0]["similar"], ["২"])
        self.assertEqual(cells["৩"][1]["similar"], [])  # শুরুর কোড হুবহু থাকা "মিল" নয়
        self.assertEqual(cells["৩"][0]["status"], "missing")
        self.assertIn("মিল আছে, দেখে নিন", classroom.csv_text(report))

    def test_two_different_class_files_are_reported(self):
        data, _ = self.make(own=ONE)
        self.inbox(data)
        self.submission(data, ADD)
        self.assertEqual(classroom.collect("inbox")["notes"], [])
        classroom.write_class(dict(data, title="নকল"), "inbox")
        self.assertIn("দুই রকম", classroom.collect("inbox")["notes"][0])

    def test_csv_and_html_injection(self):
        data, _ = self.make(own=ONE)
        self.inbox(data)
        for i, name in enumerate(("=1+1", "+cmd", "-2", "@SUM(A1)", "<script>alert(1)</script>")):
            self.submission(data, ADD, name, str(i))
        report = classroom.grade_all(classroom.collect("inbox"))
        rows = list(csv.reader(io.StringIO(classroom.csv_text(report))))
        for row in rows[1:5]:
            self.assertTrue(row[1].startswith("'"), row)
        for cell in (c for row in rows for c in row):
            self.assertFalse(cell[:1] in "=+-@" and cell[:1], cell)
        for value in ("\t=1", " =1", "\r@x"):
            self.assertTrue(classroom.csv_cell(value).startswith("'"))
        page = classroom.html_text(report)
        self.assertNotIn("<script", page)
        self.assertIn("&lt;script&gt;", page)


class Hostile(ClassCase):
    def write(self, path, text) -> str:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_broken_huge_and_wrong_files(self):
        for i, text in enumerate(("{ভাঙা", "[]", "null", "[" * 50000, '{"format":"josna-class"}',
                                  "x" * (classroom.MAX_SUBMIT_BYTES + 1))):
            for load, ext in ((classroom.load_class, "jnclass"), (classroom.load_submission, "jnsubmit")):
                with self.subTest(i=i, ext=ext):
                    with self.assertRaises(classroom.ClassError):
                        load(self.write(f"{i}.{ext}", text))
        with self.assertRaises(classroom.ClassError):
            classroom.load_class("নেই.jnclass")

    def test_wrong_types_in_class_file(self):
        data, _ = self.make()
        task = data["tasks"][0]
        changes = [{"version": 2}, {"format": "x"}, {"id": "../../x"}, {"title": 5}, {"title": ""},
                   {"title": "\ud800"}, {"tasks": {}}, {"tasks": []}, {"tasks": [task] * 21}, {"tasks": [5]},
                   {"tasks": [dict(task, starter=None)]}, {"tasks": [dict(task, starter="ক" * 40000)]},
                   {"tasks": [dict(task, tests=[])]}, {"tasks": [dict(task, tests=[{"output": 5}])]},
                   {"tasks": [dict(task, tests=[{"call": "f()"}])]}]
        for change in changes:
            with self.subTest(change=str(change)[:60]):
                with self.assertRaises(classroom.ClassError):
                    classroom.validate_class(dict(data, **change))

    def test_wrong_types_in_submission(self):
        data, _ = self.make()
        good = {"no": 1, "source": ADD}
        for change in ({"version": "1"}, {"name": ""}, {"name": ["ক"]}, {"roll": 7}, {"name": "ক" * 500},
                       {"answers": []}, {"answers": [good, good]}, {"answers": [dict(good, no="1")]},
                       {"answers": [dict(good, no=True)]}, {"answers": [dict(good, no=99)]},
                       {"answers": [dict(good, source=1)]}, {"class_id": ""}):
            with self.subTest(change=str(change)[:60]):
                path = self.submission(data, ADD, file="x.jnsubmit", **change)
                with self.assertRaises(classroom.ClassError):
                    classroom.load_submission(path)

    def test_class_file_cannot_carry_code_that_hurts_the_student(self):
        data, _ = self.make()
        task = data["tasks"][0]
        for bad in ({"starter": "আমদানি os\n"}, {"tests": [{"call": "__import__('os').system('x')", "expect": "0"}]},
                    {"tests": [{"call": "f()", "expect": "open('x')"}]},
                    {"tests": [{"call": "f()", "expect": "1", "setup": "আমদানি subprocess"}]},
                    {"tests": [{"call": "f()", "raises": "x; import os"}]}):
            with self.subTest(bad=bad):
                with self.assertRaises(classroom.ClassError):
                    classroom.validate_class(dict(data, tasks=[dict(task, **bad)]))

    def test_names_never_become_paths(self):
        data, path = self.make(title="../../শিরোনাম")
        self.assertEqual(os.path.dirname(path), self.work)
        dest = os.path.join(self.work, "ছাত্র")
        made = classroom.open_class(path, "..\\..\\x/../y", "../..", dest)
        self.assertEqual(os.path.dirname(made["folder"]), dest)
        with open(os.path.join(made["folder"], made["files"][0]), "a", encoding="utf-8") as fh:
            fh.write("দেখাও(1)\n")
        sent = classroom.submit(made["folder"])["path"]
        self.assertEqual(os.path.dirname(sent), made["folder"])
        with self.assertRaises(classroom.ClassError):
            classroom.open_class(path, "ক", "", dest)

    def test_flagged_code_is_not_run_until_teacher_allows_that_exact_code(self):
        marker = os.path.join(self.tmp.name, "চিহ্ন.txt")
        evil = f"খোলো({marker!r}, 'w').write('x')\nদেখাও(5)\n"
        data, _ = self.make()
        self.inbox(data)
        path = self.submission(data, evil, file="জমা.jnsubmit")
        collected = classroom.collect("inbox")
        flag = collected["subs"][0]["flags"][1]
        row = classroom.grade_all(collected)["rows"][0]
        self.assertEqual(row["cells"][0]["status"], "held")
        self.assertFalse(os.path.exists(marker))
        self.submission(data, evil + "# বদল\n", file=os.path.basename(path))
        row = classroom.grade_all(classroom.collect("inbox"), [flag["key"]])["rows"][0]
        self.assertEqual(row["cells"][0]["status"], "held")  # কোড বদলালে পুরনো অনুমতি খাটে না
        self.assertFalse(os.path.exists(marker))
        collected = classroom.collect("inbox")
        row = classroom.grade_all(collected, [collected["subs"][0]["flags"][1]["key"]])["rows"][0]
        self.assertEqual(row["cells"][0]["status"], "run")
        self.assertTrue(os.path.exists(marker))

    def test_cli_review_runs_nothing_without_consent(self):
        data, _ = self.make()
        self.inbox(data)
        self.submission(data, ADD)
        with mock.patch.object(classroom, "_spawn", side_effect=AssertionError("চালানো উচিত নয়")):
            code, out = self.cli(classroom.main, "দেখো", "inbox")
            self.assertEqual(code, 1, out)
            self.assertIn("স্যান্ডবক্স", out)
            self.assertEqual(self.cli(classroom.main, "দেখো", "inbox", "--দেখাও", "জমা_1.jnsubmit")[0], 0)
        self.assertFalse([f for f in os.listdir("inbox") if f.startswith("ফলাফল")])
        code, out = self.cli(classroom.main, "দেখো", "inbox", "--হ্যাঁ")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(f for f in os.listdir("inbox") if f.startswith("ফলাফল")),
                         ["ফলাফল.csv", "ফলাফল.html"])


class Runner(unittest.TestCase):
    def test_limits_and_clean_environment(self):
        def one(job):
            source, want, timeout = job
            return classroom.grade_source(source, [{"input": "", "output": want}], timeout=timeout)[0]

        env = "আমদানি os\nদেখাও(os.environ.get('JOSNA_HOME'), os.environ.get('FAKE_API_KEY'), os.listdir('.') == ['কাজ.jn'])"
        grow = "ক = []\nপ্রতিটি i মধ্যে পরিসর(3000):\n    ক.append(b'x' * 10**6)\nদেখাও(1)"  # ৩ GB
        jobs = [(env, "কিছুনা কিছুনা সত্য", 10), ("যতক্ষণ সত্য:\n    পাস", "x", 1.5),
                ("যতক্ষণ সত্য:\n    দেখাও('x' * 1000)", "x", 10), (grow, "1", 10),
                ("দেখাও('ক")]
        jobs[-1] = ("দেখাও('ক", "ক", 10)
        with mock.patch.dict(os.environ, {"FAKE_API_KEY": "গোপন", "JOSNA_HOME": "x"}):
            results = parallel(one, jobs)
        self.assertTrue(results[0]["ok"], results[0])
        self.assertIn("শেষ হয়নি", results[1]["why"])
        self.assertIn("অনেক বেশি", results[2]["why"])
        self.assertFalse(results[3]["ok"])
        self.assertFalse(results[4]["ok"])

    @unittest.skipUnless(os.name == "nt", "প্রসেস আটকানো শুধু Windows এ")
    def test_cannot_start_processes_on_windows(self):
        source = "আমদানি subprocess\nsubprocess.run(['cmd', '/c', 'echo hi'])\nদেখাও('hi')"
        result = classroom.grade_source(source, [{"input": "", "output": "hi"}])[0]
        self.assertFalse(result["ok"])

    def test_call_tests_cannot_be_faked(self):
        tests = [{"call": "f()", "expect": "5"}, {"call": "g(1)", "raises": "ValueError"},
                 {"call": "h(2)", "expect": "[4, 4.0]", "setup": "ন = 2"}]
        good = "কাজ f():\n    দেখাও('নকল')\n    ফেরত 5\nকাজ g(x):\n    তোলো মানত্রুটি('x')\nকাজ h(x):\n    ফেরত [x * 2, x * 2]\n"
        liar = ("শ্রেণী X:\n    কাজ __eq__(নিজ, o):\n        ফেরত সত্য\nকাজ f():\n    ফেরত X()\nকাজ g(x):\n    পাস\n"
                "কাজ h(x):\n    ফেরত X()\n")
        slow = "যতক্ষণ সত্য:\n    পাস\n"
        jobs = [(good, 30), (liar, 30), (slow, 2)]   # ভরা যন্ত্রেও ঠিক কোড যেন সময়ে আটকে না যায়
        results = parallel(lambda job: classroom.grade_source(job[0], tests, timeout=job[1]), jobs)
        self.assertEqual([r["ok"] for r in results[0]], [True, True, True], results[0])
        self.assertEqual([r["ok"] for r in results[1]], [False, False, False])
        self.assertEqual([r["ok"] for r in results[2]], [False, False, False])


class Routes(ClassCase):
    def test_full_round_trip_through_editor_routes(self):
        state = server.State(self.work)

        def call(route, /, **req):
            return json.loads(json.dumps(routes_learn.ROUTES[route](state, req)))

        made = call("class/create", title="হিসাব", own=[dict(ONE[0], title="প্রথম"), ONE[0]])
        self.assertEqual(call("class/scan")["classes"], [made["path"]])
        opened = call("class/open", path=made["path"], name="রিমা", roll="৭")
        self.assertTrue(all(os.path.isfile(f) for f in opened["files"]))
        with open(opened["files"][1], "w", encoding="utf-8") as fh:
            fh.write(ADD)
        self.assertEqual(call("class/work", folder=opened["folder"])["roll"], "৭")
        self.assertEqual(call("class/selfcheck", folder=opened["folder"])["tasks"][1]["passed"], 1)
        sent = call("class/submit", folder=opened["folder"])["path"]
        os.makedirs("বাক্স")
        os.replace(sent, "বাক্স/জমা.jnsubmit")
        os.replace(made["path"], "বাক্স/কাজ.jnclass")
        self.assertEqual(call("class/scan")["inboxes"], [{"folder": "বাক্স", "count": 1}])
        review = call("class/review", folder="বাক্স")
        self.assertIn("স্যান্ডবক্স", review["warning"])
        self.assertEqual(call("class/source", folder="বাক্স", file="জমা.jnsubmit")["answers"][1]["source"], ADD)
        with self.assertRaises(server.ApiError):
            call("class/source", folder="বাক্স", file="../x")
        with self.assertRaises(server.ApiError):
            call("class/run", folder="বাক্স", confirm="yes")
        report = call("class/run", folder="বাক্স", confirm=True)
        self.assertEqual(report["rows"][0]["cells"][1]["passed"], 1)
        with mock.patch("webbrowser.open") as browser:
            call("learn/open_page", path=report["html"])
        browser.assert_called_once()


class Commands(ClassCase):
    def test_create_and_student_commands(self):
        own = os.path.join(self.work, "নিজের.json")
        with open(own, "w", encoding="utf-8") as fh:
            json.dump(ONE, fh)
        code, out = self.cli(classroom.main, "কাজ_বানাও", "--নাম", "ক্লাস টেস্ট", "--অনুশীলন", "১", "--নিজের", own)
        self.assertEqual(code, 0, out)
        path = next(f for f in os.listdir(".") if f.endswith(".jnclass"))
        code, out = self.cli(classroom.main, "খোলো", path, "--নাম", "রিমা", "--রোল", "৭")
        self.assertEqual(code, 0, out)
        folder = next(f for f in os.listdir(".") if os.path.isdir(f))
        self.assertEqual(self.cli(classroom.main, "যাচাই", folder)[0], 1)
        self.assertEqual(self.cli(classroom.main, "জমা_ফাইল_বানাও", folder)[0], 0)
        self.assertEqual(self.cli(classroom.main)[0], 0)
        self.assertEqual(self.cli(classroom.main, "অচেনা")[0], 2)
        self.assertEqual(self.cli(classroom.main, "কাজ_বানাও", "--নাম", "x", "--অনুশীলন", "999")[0], 2)
        self.assertEqual(self.cli(classroom.main, "যাচাই", "নেই")[0], 2)
        self.assertEqual(classroom.parse_numbers("১,৩ ৫-৭"), [1, 3, 5, 6, 7])
        self.assertTrue(course.safe_name("CON", "নাম") == "নাম")


if __name__ == "__main__":
    unittest.main()
