"""নিরাপত্তার সংশোধনগুলোর পরীক্ষা: প্যাকেজ সরানো/নামানো আর জোছনা এডিটরের সার্ভার।"""

import http.client
import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

from josna import checker, packages
from josna.ide import server as ide


class PackageSafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="josna-pkg-test-")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(os.path.join(self.home, "packages", "ভালো_প্যাক"))
        self.old_home = os.environ.get("JOSNA_HOME")
        os.environ["JOSNA_HOME"] = self.home

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("JOSNA_HOME", None)
        else:
            os.environ["JOSNA_HOME"] = self.old_home
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_uninstall_cannot_leave_packages_folder(self):
        outside = os.path.join(self.tmp, "আমার_কাজ")
        os.makedirs(outside)
        with open(os.path.join(self.home, "config.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        for name in ("..", ".", "../..", outside, "ভালো_প্যাক/..", "", "a/b", "a\\b"):
            with self.assertRaises(packages.PackageError, msg=name):
                packages.uninstall(name)
        self.assertTrue(os.path.isdir(outside))
        self.assertTrue(os.path.isfile(os.path.join(self.home, "config.json")))
        self.assertTrue(os.path.isdir(os.path.join(self.home, "packages", "ভালো_প্যাক")))
        # ঠিক নাম দিলে আগের মতোই সরে
        self.assertTrue(packages.uninstall("ভালো_প্যাক"))
        self.assertFalse(packages.uninstall("ভালো_প্যাক"))

    def test_uninstall_command_reports_bad_name(self):
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(packages.cmd_uninstall([".."]), 1)
        self.assertIn("প্যাকেজের নাম নয়", err.getvalue())
        self.assertTrue(os.path.isdir(self.home))

    def test_only_https_or_real_localhost(self):
        ok = ["https://example.com/x.zip", "http://localhost/x.zip", "http://localhost:8000/x.zip",
              "http://127.0.0.1:8000/x.zip", "http://[::1]:8000/x.zip"]
        bad = ["http://localhost.evil.com/x.zip", "http://127.0.0.1.evil.com/x.zip", "http://example.com/x.zip",
               "http://localhost@evil.com/x.zip", "ftp://example.com/x.zip", "file:///etc/passwd", "https://", "x.zip"]
        for url in ok:
            self.assertTrue(packages._allowed_url(url), url)
        for url in bad:
            self.assertFalse(packages._allowed_url(url), url)
            with self.assertRaises(packages.PackageError, msg=url):
                packages._download(url)

    def test_url_hash_fragment(self):
        self.assertEqual(packages._split_hash("https://a.b/x.zip#sha256=" + "ab" * 32),
                         ("https://a.b/x.zip", "ab" * 32))
        self.assertEqual(packages._split_hash("https://a.b/x.zip"), ("https://a.b/x.zip", None))
        self.assertEqual(packages._split_hash("নাম"), ("নাম", None))

    def test_index_entry_needs_sha256(self):
        idx = os.path.join(self.tmp, "index.json")
        with open(idx, "w", encoding="utf-8") as fh:
            json.dump({"packages": {"হ্যাশ_ছাড়া": {"url": "https://example.invalid/x.zip"}}}, fh, ensure_ascii=False)
        with self.assertRaises(packages.PackageError) as cm:
            packages.install("হ্যাশ_ছাড়া", index=idx)
        self.assertIn("SHA-256", str(cm.exception))


class IdeSecurityTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="josna-ide-sec-")
        self.state = ide.State(self.root)
        self.port = [0]
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), ide.make_handler(self.state, self.port))
        self.port[0] = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.root, ignore_errors=True)

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port[0], timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            return resp.status, dict(resp.getheaders()), resp.read()
        finally:
            conn.close()

    def post(self, name, obj, token=None, **headers):
        if token is not None:
            headers["X-Josna-Token"] = token
        headers.setdefault("Content-Type", "application/json")
        status, _, raw = self.request("POST", "/api/" + name, json.dumps(obj).encode("utf-8"), headers)
        return status, json.loads(raw or b"{}")

    def test_boot_code_works_once(self):
        code = self.state.boot_code
        self.assertNotEqual(code, self.state.token)
        self.assertEqual(self.post("boot", {"code": "ভুল"})[0], 403)
        self.assertEqual(self.post("boot", {"code": ["x"]})[0], 403)
        status, data = self.post("boot", {"code": code})
        self.assertEqual((status, data["token"]), (200, self.state.token))
        # একই কোড আর চলে না
        self.assertEqual(self.post("boot", {"code": code})[0], 403)
        self.assertEqual(self.post("info", {}, token=data["token"])[0], 200)

    def test_token_checked_before_body_and_safely(self):
        self.assertEqual(self.post("info", {})[0], 403)
        self.assertEqual(self.post("info", {}, token="ভুল-চাবি".encode("utf-8").decode("latin-1"))[0], 403)
        self.assertEqual(self.post("info", {}, token=self.state.token, Host="evil.example")[0], 403)
        # Content-Length সংখ্যা না হলে সার্ভার ভেঙে পড়ে না
        conn = http.client.HTTPConnection("127.0.0.1", self.port[0], timeout=10)
        try:
            conn.putrequest("POST", "/api/info")
            conn.putheader("Content-Length", "abc")
            conn.endheaders()
            self.assertEqual(conn.getresponse().status, 400)
        finally:
            conn.close()

    def test_page_has_content_security_policy(self):
        status, headers, body = self.request("GET", "/index.html")
        self.assertEqual(status, 200)
        csp = headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'none'", csp)
        script = [part for part in csp.split(";") if part.strip().startswith("script-src")][0]
        self.assertIn("'self'", script)
        self.assertNotIn("http", script)        # বাইরের কোনো ঠিকানা থেকে স্ক্রিপ্ট নয়
        self.assertNotIn("unsafe", script)
        # পাতার ভিতরে লেখা প্রতিটি ছোট স্ক্রিপ্টের হ্যাশ নীতিতে আছে
        self.assertEqual(script.count("'sha256-"), body.decode("utf-8").count("<script>"))

    def test_app_does_not_run_remote_scripts(self):
        with open(os.path.join(ide.STATIC, "app.js"), encoding="utf-8") as fh:
            app = fh.read()
        self.assertNotIn('createElement("script")', app)
        self.assertNotIn("window.JB", app)

    def test_output_is_capped_by_size(self):
        run = ide.Run.__new__(ide.Run)
        run.chunks, run.size, run._capped, run.cond = [], 0, False, threading.Condition()
        piece = "ক" * (1024 * 1024)
        for _ in range(64):
            run._add("out", piece)
        self.assertLessEqual(run.size, ide.MAX_OUTPUT_CHARS)
        self.assertTrue(run._capped)
        self.assertIn("আউটপুট অনেক বেশি", run.chunks[-1]["text"])


class AliasClashTest(unittest.TestCase):
    def codes(self, source):
        return [p.code for p in checker.check_source(source, "<পরীক্ষা>")]

    def test_bengali_alias_and_english_name_together(self):
        self.assertIn("alias-clash", self.codes("অবস্থান = ৫\nindex = ১০\nদেখাও(অবস্থান)\n"))
        self.assertIn("alias-clash", self.codes("আমদানি copy\nঅনুলিপি = copy.copy([১])\n"))

    def test_normal_use_is_quiet(self):
        self.assertEqual(self.codes("ক = [১, ২]\nদেখাও(ক.অবস্থান(২), ক.index(১))\n"), [])
        self.assertEqual(self.codes("অবস্থান = ৫\nদেখাও(অবস্থান)\n"), [])
        self.assertEqual(self.codes("শ্রেণী ক:\n    কাজ __শুরু__(নিজ):\n        অভিভাবক().__init__()\n"), [])


class CompletionSafetyTest(unittest.TestCase):
    """সাজেশন দেখাতে গিয়ে ইনস্টল করা লাইব্রেরি ছাড়া অন্য কারও .py যেন চালানো না হয়।"""

    def setUp(self):
        import sys
        self.tmp = tempfile.mkdtemp(prefix="josna-complete-test-")
        self.marker = os.path.join(self.tmp, "চলেছে.txt")
        body = f"open({self.marker!r}, 'w').close()\n\ndef নিরীহ_কাজ(ক, খ):\n    return ক + খ\n"
        with open(os.path.join(self.tmp, "josna_test_evil_mod.py"), "w", encoding="utf-8") as fh:
            fh.write(body)
        os.makedirs(os.path.join(self.tmp, "josna_test_evil_pkg"))
        with open(os.path.join(self.tmp, "josna_test_evil_pkg", "__init__.py"), "w", encoding="utf-8") as fh:
            fh.write(body)
        with open(os.path.join(self.tmp, "josna_test_evil_pkg", "ভিতরে.py"), "w", encoding="utf-8") as fh:
            fh.write("def ভিতরের_কাজ():\n    return 1\n")
        sys.path.insert(0, self.tmp)

    def tearDown(self):
        import sys
        sys.path.remove(self.tmp)
        for name in [m for m in sys.modules if m.startswith("josna_test_evil")]:
            del sys.modules[name]
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_untrusted_module_is_read_not_run(self):
        from josna import complete
        members = complete.module_members("josna_test_evil_mod", None)
        self.assertIn("নিরীহ_কাজ", members)
        self.assertFalse(os.path.exists(self.marker), "মডিউলটি চালানো হয়েছে")

    def test_listing_submodules_does_not_import_the_parent(self):
        from josna import complete
        inner = os.path.join(self.tmp, "josna_test_evil_pkg", "ভাগ")
        os.makedirs(inner)
        for name in ("__init__.py", "পাতা.py"):
            open(os.path.join(inner, name), "w").close()
        self.assertEqual(complete._package_dirs("josna_test_evil_pkg.ভাগ"), [inner])
        self.assertFalse(os.path.exists(self.marker), "প্যাকেজটি চালানো হয়েছে")
        self.assertTrue(complete._package_dirs("xml.etree"))  # পাইথনের নিজের লাইব্রেরি আগের মতোই

    def test_untrusted_package_parent_is_not_imported(self):
        from josna import complete
        members = complete.module_members("josna_test_evil_pkg.ভিতরে", None)
        self.assertIn("ভিতরের_কাজ", members)
        self.assertFalse(os.path.exists(self.marker), "প্যাকেজের __init__ চালানো হয়েছে")

    def test_installed_library_still_works(self):
        from josna import complete
        self.assertIn("dumps", complete.module_members("json", None))
        self.assertIn("join", complete.module_members("os.path", None))


class ApiKeyFileTest(unittest.TestCase):
    def test_key_file_is_private_from_the_start(self):
        from unittest import mock
        from josna import assistant
        tmp = tempfile.mkdtemp(prefix="josna-key-test-")
        try:
            with mock.patch.dict(os.environ, {"JOSNA_HOME": tmp}):
                assistant.save_key("sk-পরীক্ষা-123")
                path = os.path.join(tmp, "config.json")
                with open(path, encoding="utf-8") as fh:
                    self.assertEqual(json.load(fh)["anthropic_api_key"], "sk-পরীক্ষা-123")
                self.assertFalse(os.path.exists(path + ".tmp"))
                if os.name != "nt":
                    self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
                assistant.save_key("")
                with open(path, encoding="utf-8") as fh:
                    self.assertNotIn("anthropic_api_key", json.load(fh))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TempFolderTest(unittest.TestCase):
    def test_chart_folder_is_private_and_reused(self):
        from josna import rich
        first = rich._chart_folder()
        try:
            self.assertEqual(first, rich._chart_folder())
            self.assertNotEqual(os.path.basename(first), "josna-charts")
            if os.name != "nt":
                self.assertEqual(os.stat(first).st_mode & 0o777, 0o700)
        finally:
            shutil.rmtree(first, ignore_errors=True)
            rich._chart_dir = None


if __name__ == "__main__":
    unittest.main()
