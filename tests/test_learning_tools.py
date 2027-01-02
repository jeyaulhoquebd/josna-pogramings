"""০.৯.০ এর নতুন সরঞ্জামের পরীক্ষা: ত্রুটির ব্যাখ্যা, ধরনের ইঙ্গিত, অনুশীলন, প্যাকেজ,
কোড চলার ছবি, ডিবাগার আর এআই সহকারী।  চালাতে:  python -m unittest discover -s tests -v"""

import contextlib
import hashlib
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from josna import run_source  # noqa: E402
from josna.checker import check_source  # noqa: E402
from josna.errors import format_error  # noqa: E402

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=ROOT, JOSNA_COLOR="0")


def error_of(source, filename="<জোছনা-পরীক্ষা>"):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_source(source, filename)
    except BaseException as e:  # noqa: BLE001
        return format_error(e, e.__traceback__)
    raise AssertionError("ত্রুটি হওয়ার কথা ছিল")


class TempHome(unittest.TestCase):
    """প্রতিটি পরীক্ষা নিজের আলাদা ~/.josna তে, যাতে আসল অগ্রগতি বা প্যাকেজে হাত না পড়ে।"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")
        self.env_patch = mock.patch.dict(os.environ, {"JOSNA_HOME": self.home})
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path


class ErrorHelpTest(unittest.TestCase):
    def test_used_before_assignment(self):
        text = error_of("দেখাও(বয়স)\nবয়স = ২০\n")
        self.assertIn("লাইন ২ এ", text)
        self.assertIn("josna ব্যাখ্যা নাম-ত্রুটি", text)

    def test_method_typo_suggests_bangla_method(self):
        self.assertIn("'.যোগকরো'", error_of('ফল = ["আম"]\nফল.যোগকর("জাম")\n'))

    def test_key_error_lists_keys(self):
        text = error_of('ছাত্র = {"নাম": "রহিম", "বয়স": ১২}\nদেখাও(ছাত্র["বয়শ"])\n')
        self.assertIn("'বয়স'", text)

    def test_str_plus_int_hint(self):
        self.assertIn("f-লেখা", error_of('দেখাও("বয়স: " + ২০)\n'))

    def test_unbound_local_hint(self):
        self.assertIn("বৈশ্বিক গণনা", error_of("গণনা = ০\nকাজ ক():\n    গণনা = গণনা + ১\nক()\n"))

    def test_explain_command(self):
        from josna.explain import EXPLAIN, find, run_explain
        self.assertEqual(find("সূচক-ত্রুটি")[0], "IndexError")
        self.assertEqual(find("indexerror")[0], "IndexError")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(run_explain(["KeyError"]), 0)
        self.assertIn("ঠিক কোড", out.getvalue())
        # প্রতিটি উদাহরণের "ঠিক কোড" নিজেই যেন চলে (অন্তত বাক্যগঠন ঠিক থাকে)
        from josna.translator import translate
        for en, info in EXPLAIN.items():
            compile(translate(info["right"]), en, "exec")


class TypeHintTest(unittest.TestCase):
    def messages(self, src):
        return [p.message for p in check_source(src, "<t>") if p.code == "type"]

    def test_call_and_return_and_variable(self):
        src = ("কাজ যোগ(ক: পূর্ণসংখ্যা, খ: পূর্ণসংখ্যা) -> পূর্ণসংখ্যা:\n    ফেরত ক + খ\n"
               "কাজ নাম() -> লেখা:\n    ফেরত ৫\n"
               'বয়স: পূর্ণসংখ্যা = "বিশ"\nযোগ(২, "৩")\nযোগ(খ=১.৫, ক=১)\n')
        msgs = self.messages(src)
        self.assertEqual(len(msgs), 4, msgs)
        self.assertTrue(any("'যোগ' কাজের 'খ'" in m and "লেখা" in m for m in msgs))

    def test_compatible_values_are_quiet(self):
        src = ("কাজ গড়(ক: দশমিক, খ: তালিকা[পূর্ণসংখ্যা]) -> দশমিক:\n    ফেরত ক\n"
               "গড়(৫, [১, ২])\nদাম: দশমিক = ১০\nকাজ ভিতর() -> পূর্ণসংখ্যা:\n"
               "    কাজ সাহায্য():\n        ফেরত 'লেখা'\n    ফেরত ১\n")
        self.assertEqual(self.messages(src), [])


class PracticeTest(TempHome):
    def test_exercise_data_is_valid(self):
        from josna.practice import load
        items = load()
        self.assertGreaterEqual(len(items), 35)
        self.assertEqual(len({ex["id"] for ex in items}), len(items))
        for ex in items:
            self.assertTrue(ex["tests"], ex["title"])
            for key in ("title", "prompt", "starter", "solution", "hint"):
                self.assertTrue(ex.get(key), (ex["id"], key))

    def test_solutions_pass_and_starters_fail(self):
        from josna.practice import find, grade, load, starter_text
        items = load()
        for number in (2, 5, 20):  # ইনপুট/আউটপুট, কাজ, শ্রেণী — তিন ধরনই
            ex = find(items, number)
            good = self.write(f"s{number}.jn", ex["solution"])
            self.assertTrue(all(r["ok"] for r in grade(good, ex)), (number, grade(good, ex)))
            bad = self.write(f"b{number}.jn", starter_text(ex))
            self.assertFalse(all(r["ok"] for r in grade(bad, ex)), number)

    def test_ending_alone_is_not_enough(self):
        from josna.practice import find, grade, load
        ex = find(load(), 3)  # জোড় না বিজোড়
        always = self.write("odd.jn", 'ক = ইনপুট("সংখ্যা: ")\nদেখাও("বিজোড়")\n')
        self.assertFalse(all(r["ok"] for r in grade(always, ex)))
        labelled = self.write("label.jn", 'ক = পূর্ণসংখ্যা(ইনপুট("সংখ্যা: "))\n'
                              'দেখাও("উত্তর:", "জোড়" যদি ক % ২ == ০ নাহলে "বিজোড়")\n')
        self.assertTrue(all(r["ok"] for r in grade(labelled, ex)), grade(labelled, ex))

    def test_infinite_loop_times_out(self):
        from josna import practice
        ex = practice.find(practice.load(), 9)
        path = self.write("loop.jn", "কাজ ফ্যাক্টরিয়াল(ন):\n    যতক্ষণ সত্য:\n        পাস\n")
        with mock.patch.object(practice, "TIME_LIMIT", 3):
            results = practice.grade(path, ex)
        self.assertFalse(results[0]["ok"])
        self.assertIn("অসীম লুপ", results[0]["why"])

    def test_grade_command_records_progress(self):
        from josna.practice import load, load_progress, run_grade
        ex = load()[0]
        path = self.write("এক.jn", ex["solution"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run_grade([path, "১"]), 0)
        self.assertIn("1", load_progress()["solved"])


class PackageTest(TempHome):
    def make_package(self, name="শুভেচ্ছা_প্যাক"):
        src = os.path.join(self.tmp.name, "src")
        os.makedirs(src)
        with open(os.path.join(src, "josna.json"), "w", encoding="utf-8") as fh:
            json.dump({"নাম": name, "সংস্করণ": "০.১.০", "বিবরণ": "পরীক্ষা"}, fh, ensure_ascii=False)
        self.write(f"src/{name}.jn", 'কাজ সালাম(নাম):\n    ফেরত f"আসসালামু আলাইকুম, {নাম}!"\n')
        return src

    def test_build_install_import_uninstall(self):
        from josna import packages
        src = self.make_package()
        with contextlib.redirect_stdout(io.StringIO()):
            zpath = packages.build_zip(src, os.path.join(self.tmp.name, "dist"))
            with open(zpath, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            packages.install(zpath, sha256=digest)
        self.assertEqual([m["নাম"] for m in packages.installed()], ["শুভেচ্ছা_প্যাক"])
        code = 'আমদানি শুভেচ্ছা_প্যাক\nদেখাও(শুভেচ্ছা_প্যাক.সালাম("রহিম"))'
        p = subprocess.run([sys.executable, "-m", "josna", "-c", code], capture_output=True,
                           env=dict(ENV, JOSNA_HOME=self.home))
        self.assertIn("আসসালামু আলাইকুম, রহিম!", p.stdout.decode("utf-8"), p.stderr.decode("utf-8"))
        self.assertTrue(packages.uninstall("শুভেচ্ছা_প্যাক"))
        self.assertEqual(packages.installed(), [])

    def test_bad_hash_and_path_traversal_are_rejected(self):
        from josna import packages
        src = self.make_package()
        with contextlib.redirect_stdout(io.StringIO()):
            zpath = packages.build_zip(src, os.path.join(self.tmp.name, "dist"))
        with self.assertRaises(packages.PackageError):
            packages.install(zpath, sha256="0" * 64)
        evil = os.path.join(self.tmp.name, "evil.zip")
        with zipfile.ZipFile(evil, "w") as zf:
            zf.writestr("../../বাইরে.jn", "দেখাও(১)")
            zf.writestr("josna.json", '{"নাম": "খারাপ"}')
        with self.assertRaises(packages.PackageError):
            packages.install(evil)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "বাইরে.jn")))

    def test_index_lookup(self):
        from josna import packages
        idx = self.write("index.json", json.dumps({"packages": {}}))
        with self.assertRaises(packages.PackageError) as cm:
            packages.install("নেই", index=idx)
        self.assertIn("pip install", str(cm.exception))


class TracerTest(TempHome):
    def test_records_steps_frames_output_and_error(self):
        from josna.tracer import record
        path = self.write("v.jn", 'কাজ যোগ(ক, খ):\n    ফল = ক + খ\n    ফেরত ফল\n\nনাম = ইনপুট("নাম? ")\n'
                                   "সংখ্যা = [৩, ১]\nঅন্য = সংখ্যা\nসংখ্যা.যোগকরো(যোগ(৪, ৫))\n"
                                   "দেখাও(নাম)\nx = সংখ্যা[১০]\n")
        data = record(path, ["রহিম"])
        self.assertEqual(data["output"], "নাম? রহিম\nরহিম\n")
        self.assertEqual(data["steps"][-1]["event"], "exception")
        self.assertEqual(data["error"]["line"], 10)
        inside = [s for s in data["steps"] if len(s["frames"]) == 2]
        self.assertTrue(inside and inside[0]["frames"][1]["name"] == "যোগ")
        ret = [s for s in data["steps"] if s["event"] == "return"][0]
        self.assertEqual(ret["ret"]["v"], "৯")
        last = dict(data["steps"][-1]["frames"][0]["vars"])
        self.assertEqual(last["সংখ্যা"]["id"], last["অন্য"]["id"])  # একই তালিকা
        self.assertEqual([x["v"] for x in last["সংখ্যা"]["items"]], ["৩", "১", "৯"])

    def test_infinite_loop_is_cut(self):
        from josna.tracer import record
        data = record(self.write("l.jn", "যতক্ষণ সত্য:\n    পাস\n"), max_steps=50)
        self.assertTrue(data["truncated"])
        self.assertEqual(len(data["steps"]), 50)


class DebuggerTest(TempHome):
    def test_breakpoint_step_and_variables(self):
        path = self.write("d.jn", "ক = ১\nখ = ২\nকাজ দ্বিগুণ(ন):\n    ফল = ন * ২\n    ফেরত ফল\nগ = দ্বিগুণ(খ)\nদেখাও(গ)\n")
        lsock = socket.socket()
        lsock.bind(("127.0.0.1", 0))
        lsock.listen(1)
        lsock.settimeout(30)
        proc = subprocess.Popen([sys.executable, "-m", "josna.debugger", str(lsock.getsockname()[1]), "চাবি", path],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV)
        conn = None
        try:
            conn, _ = lsock.accept()
            conn.settimeout(30)
            rf = conn.makefile("r", encoding="utf-8")
            send = lambda o: conn.sendall((json.dumps(o, ensure_ascii=False) + "\n").encode("utf-8"))  # noqa: E731
            self.assertEqual(json.loads(rf.readline())["hello"], "চাবি")
            self.assertEqual(json.loads(rf.readline())["ev"], "ready")
            send({"cmd": "breakpoints", "bps": {path: [6]}})
            send({"cmd": "continue"})
            ev = json.loads(rf.readline())
            self.assertEqual((ev["ev"], ev["reason"], ev["line"]), ("paused", "breakpoint", 6))
            self.assertEqual(dict(ev["frames"][0]["vars"])["খ"]["v"], "২")
            send({"cmd": "step"})  # কাজের ভিতরে
            ev = json.loads(rf.readline())
            self.assertEqual((ev["line"], ev["frames"][-1]["name"]), (4, "দ্বিগুণ"))
            send({"cmd": "out"})
            ev = json.loads(rf.readline())
            self.assertEqual(ev["frames"][-1]["name"], "মূল অংশ")
            send({"cmd": "continue"})
            ev = json.loads(rf.readline())
            self.assertEqual((ev["ev"], ev["code"]), ("end", 0))
            out, _ = proc.communicate(timeout=30)
            self.assertIn("৪", out.decode("utf-8"))
        finally:
            proc.kill()
            if conn is not None:
                conn.close()
            lsock.close()


class AssistantTest(TempHome):
    def test_without_sdk_or_key_falls_back_to_explanations(self):
        from josna import assistant
        with mock.patch.object(assistant, "status", return_value={"sdk": False, "key": "", "model": "x"}):
            r = assistant.ask("error", "দেখাও(ক)", "নাম-ত্রুটি (NameError): …")
        self.assertFalse(r["ai"])
        self.assertIn("নাম-ত্রুটি", r["text"])
        self.assertIn("pip install anthropic", r["note"])

    def test_key_is_saved_locally(self):
        from josna import assistant
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": ""}):
            st = assistant.save_key("sk-ant-পরীক্ষা")
            self.assertEqual(st["key"], "saved")
            self.assertEqual(assistant._saved_key(), "sk-ant-পরীক্ষা")
            self.assertEqual(assistant.save_key("")["key"], "")

    def test_request_shape_with_fake_client(self):
        from josna import assistant
        fake_block = mock.Mock(type="text", text="ইঙ্গিত: লুপের শর্তটা দেখুন।")
        fake_msg = mock.Mock(stop_reason="end_turn", content=[fake_block])
        client = mock.Mock()
        client.beta.messages.create.return_value = fake_msg
        fake_sdk = mock.Mock(APIError=type("APIError", (Exception,), {}))
        with mock.patch.dict(sys.modules, {"anthropic": fake_sdk}), \
                mock.patch.object(assistant, "status", return_value={"sdk": True, "key": "env", "model": "m"}), \
                mock.patch.object(assistant, "_client", return_value=client):
            r = assistant.ask("hint", "যতক্ষণ সত্য:\n    পাস")
        self.assertTrue(r["ai"])
        self.assertIn("লুপের", r["text"])
        kwargs = client.beta.messages.create.call_args.kwargs
        self.assertEqual(kwargs["model"], assistant.MODEL)
        self.assertIn("জোছনা", kwargs["system"])
        self.assertIn("যতক্ষণ সত্য", kwargs["messages"][0]["content"])


class IdeRoutesTest(TempHome):
    def test_viz_practice_and_explain_routes(self):
        from josna.ide import server
        ws = os.path.join(self.tmp.name, "ws")
        os.makedirs(ws)
        state = server.State(ws)
        with open(os.path.join(ws, "ক.jn"), "w", encoding="utf-8") as fh:
            fh.write("ক = [১, ২]\nক.যোগকরো(৩)\nদেখাও(ক)\n")
        data = server.viz_trace(state, {"path": "ক.jn"})
        self.assertEqual(data["file"], "ক.jn")
        self.assertEqual(len(data["steps"]), 3)
        self.assertIn("[১, ২, ৩]", data["output"])
        items = server.practice_list(state, {})["items"]
        self.assertGreaterEqual(len(items), 35)
        rel = server.practice_open(state, {"id": 16})["path"]
        self.assertTrue(os.path.isfile(os.path.join(ws, rel)))
        res = server.practice_grade(state, {"path": rel})
        self.assertLess(res["passed"], res["total"])
        self.assertIn("ঠিক কোড", server.explain_error(state, {"name": "KeyError"})["text"])
        with self.assertRaises(server.ApiError):
            server.viz_trace(state, {"path": "../বাইরে.jn"})


if __name__ == "__main__":
    unittest.main()
