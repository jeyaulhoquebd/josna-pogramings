"""ওয়েবসাইট প্রকাশের পরীক্ষা। Netlify এর জায়গায় নকল স্থানীয় সার্ভার, GitHub এর জায়গায় স্থানীয় bare রিপো।"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from josna import publish
from josna.ide import routes_share
from josna.ide import server as ide

FAKE_KEY = "sk-" + "z9" * 20
PROGRAM = '''আমদানি ওয়েবসাইট

সাইট = ওয়েবসাইট.সাইট("আমার দোকান")
সাইট.স্থির_ফোল্ডার("static")


@সাইট.পাতা("/")
কাজ প্রথম(অনুরোধ):
    ফেরত ওয়েবসাইট.পাতা_বানাও("স্বাগতম", '<a href="/হ্যালো/করিম">করিম</a> <a href="/সম্পর্কে#নিচে">সম্পর্কে</a>'
                              ' <a href="https://example.com/x">বাইরে</a> <link rel="stylesheet" href="/static/a.css">')


@সাইট.পাতা("/সম্পর্কে")
কাজ সম্পর্কে(অনুরোধ):
    ফেরত "<a href='/'>ফিরুন</a><form method=post action='/জমা'></form>"


@সাইট.পাতা("/হ্যালো/<নাম>")
কাজ হ্যালো(অনুরোধ, নাম):
    ফেরত f"<h1>হ্যালো {নাম}</h1><a href='/'>প্রথম</a>"


@সাইট.পাতা("/পুরনো")
কাজ পুরনো(অনুরোধ):
    ফেরত ওয়েবসাইট.ফেরত_পাঠাও("/সম্পর্কে")


@সাইট.পাতা("/জমা", পদ্ধতি=["POST"])
কাজ জমা(অনুরোধ):
    ফেরত "ok"


@সাইট.পাতা("/গোপন/<নাম>")
কাজ আড়াল(অনুরোধ, নাম):
    ফেরত "কোনো লিংক নেই"


সাইট.চালাও()
'''


def _write(folder, name, text):
    path = os.path.join(folder, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def _read(plan, name):
    with open(os.path.join(plan["stage"], *name.split("/")), encoding="utf-8") as fh:
        return fh.read()


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch("sys.stdin", io.StringIO()):
        code = publish.main(args)
    return code, out.getvalue(), err.getvalue()


class TempCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.site = os.path.join(self.tmp, "সাইটের ফোল্ডার")
        os.makedirs(self.site)
        env = mock.patch.dict(os.environ, {"JOSNA_NO_BROWSER": "1", "JOSNA_HOME": os.path.join(self.tmp, "home"),
                                           "NETLIFY_AUTH_TOKEN": "", "JOSNA_NETLIFY_POLL": "0.01"})
        env.start()
        self.addCleanup(env.stop)

    def plan(self, path=None):
        plan = publish.prepare(path or self.site)
        self.addCleanup(publish.discard, plan)
        return plan

    def static_site(self):
        _write(self.site, "index.html", "<h1>স্বাগতম</h1>")
        _write(self.site, "css/a.css", "body{}")


class ExportTest(TempCase):
    def test_imports(self):
        found = publish.imported_modules("আমদানি json, ওয়েবসাইট হিসেবে ও\nথেকে flask.helpers আমদানি x\n"
                                         "# আমদানি django\nimport os.path\n")
        self.assertEqual(found, {"json", publish.normalize_word("ওয়েবসাইট"), "flask", "os"})

    def test_website_program_becomes_static_pages(self):
        _write(self.site, "main.jn", PROGRAM)
        _write(self.site, "static/a.css", "body{}")
        _write(self.site, "static/.env", "SECRET=1")
        plan = self.plan()
        names = [name for name, _ in plan["files"]]
        self.assertEqual(sorted(names), sorted(["index.html", "static/a.css", "সম্পর্কে/index.html",
                                                "হ্যালো/করিম/index.html", "পুরনো/index.html"]))
        home = _read(plan, "index.html")
        self.assertIn('href="হ্যালো/করিম/"', home)
        self.assertIn('href="সম্পর্কে/#নিচে"', home)
        self.assertIn('href="static/a.css"', home)
        self.assertIn('href="https://example.com/x"', home)
        self.assertIn("href='../../'", _read(plan, "হ্যালো/করিম/index.html"))
        self.assertIn('url=../সম্পর্কে/"', _read(plan, "পুরনো/index.html"))
        self.assertEqual([name for name, _ in plan["skipped"]], ["static/.env"])
        warnings = "\n".join(plan["warnings"])
        self.assertIn("POST", warnings)
        self.assertIn("/গোপন/<নাম>", warnings)

    def test_rupantori_method_refuses_foreign_folder(self):
        _write(self.site, "main.jn", PROGRAM.replace("সাইট.চালাও()", 'সাইট.রপ্তানি("বের")'))
        _write(self.site, "বের/আমার.txt", "রাখো")
        done = subprocess.run([publish.sys.executable, "-m", "josna", "run", "main.jn"], cwd=self.site,
                              capture_output=True, timeout=60, env=dict(
                                  os.environ, PYTHONIOENCODING="utf-8",
                                  PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(publish.__file__)))))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("আগে থেকে অন্য ফাইল", done.stderr.decode("utf-8", "replace"))
        self.assertEqual(os.listdir(os.path.join(self.site, "বের")), ["আমার.txt"])

    def test_program_without_run_and_dynamic_server(self):
        _write(self.site, "main.jn", "আমদানি ওয়েবসাইট\n")
        with self.assertRaises(publish.PublishError) as caught:
            publish.prepare(self.site)
        self.assertIn("চালাও", str(caught.exception))
        _write(self.site, "main.jn", "থেকে flask আমদানি Flask\n")
        with self.assertRaises(publish.PublishError) as caught:
            publish.prepare(self.site)
        self.assertIn("স্থির", str(caught.exception))

    def test_static_folder_skips_secrets(self):
        self.static_site()
        for name in (".env", ".git/config", "node_modules/x/a.js", "server.key", "data.db", "__pycache__/a.pyc"):
            _write(self.site, name, "x")
        _write(self.site, "config.js", f"const key = '{FAKE_KEY}';")
        plan = self.plan()
        self.assertEqual(sorted(name for name, _ in plan["files"]), ["css/a.css", "index.html"])
        skipped = " ".join(name for name, _ in plan["skipped"])
        for name in (".env", ".git/", "node_modules/", "server.key", "data.db", "config.js"):
            self.assertIn(name, skipped)

    def test_link_to_outside_is_not_published(self):
        self.static_site()
        outside = _write(self.tmp, "বাইরে/চাবি.txt", "আমার")
        try:
            os.symlink(outside, os.path.join(self.site, "link.txt"))
        except (OSError, NotImplementedError):
            self.skipTest("এই কম্পিউটারে symlink বানানোর অনুমতি নেই")
        self.assertNotIn("link.txt", [name for name, _ in self.plan()["files"]])

    def test_zip_does_not_overwrite_foreign_file(self):
        self.static_site()
        foreign = _write(self.site, "সাইট.zip", "আমার জরুরি ফাইল")
        code, out, _ = _run([self.site, "--জিপ", "--হ্যাঁ"])
        self.assertEqual(code, 0)
        self.assertIn(publish.NETLIFY_DROP, out)
        with open(foreign, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "আমার জরুরি ফাইল")
        made = os.path.join(self.site, "সাইট-২.zip")
        with zipfile.ZipFile(made) as zf:
            self.assertEqual(sorted(zf.namelist()), ["css/a.css", "index.html", "সাইট.zip"])
        _run([self.site, "--zip", "--yes"])          # নিজের বানানো zip আবার ভরা হয়, ভিতরে ঢোকে না
        with zipfile.ZipFile(made) as zf:
            self.assertNotIn("সাইট-২.zip", zf.namelist())
        self.assertFalse(os.path.exists(os.path.join(self.site, "সাইট-৩.zip")))

    def test_needs_a_yes(self):
        self.static_site()
        code, out, err = _run([self.site, "--জিপ"])
        self.assertEqual(code, 1)
        self.assertIn("index.html", out)
        self.assertIn("--হ্যাঁ", err)
        self.assertFalse(os.path.exists(os.path.join(self.site, "সাইট.zip")))
        self.assertEqual(_run([self.site, "--জিপ", "--নেটলিফাই"])[0], 2)
        self.assertEqual(_run([os.path.join(self.tmp, "নেই"), "--জিপ"])[0], 1)


class FakeNetlify(BaseHTTPRequestHandler):
    log = []
    sites = set()
    mode = "ok"

    def log_message(self, *args):
        pass

    def reply(self, code, data, headers=()):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.log.append((self.command, self.path, self.headers.get("Authorization"),
                         self.headers.get("Content-Type"), body))
        if self.mode == "unauthorized":
            return self.reply(401, {})
        if self.mode == "redirect":
            return self.reply(302, {}, [("Location", "/elsewhere")])
        url = "https://demo.netlify.app"
        if (self.command, self.path) == ("POST", "/sites"):
            ident = f"site{len(self.sites) + 1}"
            self.sites.add(ident)
            return self.reply(201, {"id": ident, "ssl_url": url, "admin_url": "https://app.netlify.com/sites/demo"})
        if self.command == "POST" and self.path.endswith("/deploys"):
            if self.path.split("/")[2] not in self.sites:
                return self.reply(404, {})
            return self.reply(200, {"id": "dep1", "state": "uploading"})
        if self.path == "/deploys/dep1":
            return self.reply(200, {"id": "dep1", "state": "ready", "ssl_url": url})
        return self.reply(404, {})

    do_GET = do_POST = handle_any


class NetlifyTest(TempCase):
    def setUp(self):
        super().setUp()
        FakeNetlify.log, FakeNetlify.sites, FakeNetlify.mode = [], set(), "ok"
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeNetlify)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        os.environ["JOSNA_NETLIFY_API"] = f"http://127.0.0.1:{server.server_address[1]}"
        self.static_site()

    def calls(self):
        return [(method, path) for method, path, *_ in FakeNetlify.log]

    def test_create_then_update_same_site(self):
        result = publish.netlify_publish(self.plan(), "tok-123")
        self.assertEqual((result["url"], result["created"], result["ready"]), ("https://demo.netlify.app", True, True))
        self.assertEqual(self.calls(), [("POST", "/sites"), ("POST", "/sites/site1/deploys"), ("GET", "/deploys/dep1")])
        _, _, auth, ctype, body = FakeNetlify.log[1]
        self.assertEqual((auth, ctype), ("Bearer tok-123", "application/zip"))
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            self.assertEqual(sorted(zf.namelist()), ["css/a.css", "index.html"])
        self.assertEqual(publish.saved_token(), "")      # না বললে টোকেন রাখা হয় না
        FakeNetlify.log.clear()
        again = publish.netlify_publish(self.plan(), "tok-123", remember=True)
        self.assertFalse(again["created"])
        self.assertEqual(self.calls()[0], ("POST", "/sites/site1/deploys"))
        self.assertEqual(publish.saved_token(), "tok-123")
        if os.name == "posix":
            self.assertEqual(os.stat(publish._config_path()).st_mode & 0o777, 0o600)
        self.assertTrue(publish.forget_token())
        self.assertEqual(publish.saved_token(), "")
        self.assertEqual(publish.saved_site(self.site)["id"], "site1")

    def test_deleted_site_is_made_again(self):
        publish.netlify_publish(self.plan(), "tok-123")
        FakeNetlify.sites.clear()
        FakeNetlify.sites.add("site9")
        result = publish.netlify_publish(self.plan(), "tok-123")
        self.assertTrue(result["created"])
        self.assertEqual(publish.saved_site(self.site)["id"], "site2")

    def test_errors_never_show_the_token(self):
        for mode, words in (("unauthorized", "টোকেনটি মানেনি"), ("redirect", "HTTP 302")):
            FakeNetlify.mode, FakeNetlify.log = mode, []
            with self.assertRaises(publish.PublishError) as caught:
                publish.netlify_publish(self.plan(), "tok-secret")
            self.assertIn(words, str(caught.exception))
            self.assertNotIn("tok-secret", str(caught.exception))
            self.assertEqual(len(FakeNetlify.log), 1)        # redirect ধরে টোকেন আবার পাঠানো হয়নি
        for bad in ("", "a b", "x\ny"):
            with self.assertRaises(publish.PublishError):
                publish.netlify_publish(self.plan(), bad)
        os.environ["JOSNA_NETLIFY_API"] = "http://example.com"
        with self.assertRaises(publish.PublishError):
            publish.netlify_publish(self.plan(), "tok")

    def test_command_with_env_token(self):
        os.environ["NETLIFY_AUTH_TOKEN"] = "env-token"
        code, out, _ = _run([self.site, "--নেটলিফাই", "--হ্যাঁ"])
        self.assertEqual(code, 0)
        self.assertIn("https://demo.netlify.app", out)
        self.assertNotIn("env-token", out)
        with open(publish._config_path(), encoding="utf-8") as fh:
            self.assertNotIn("env-token", fh.read())

    def test_editor_routes(self):
        state = ide.State(self.site)
        plan = routes_share.ROUTES["publish/plan"](state, {"path": ""})
        self.assertEqual((plan["count"], plan["netlify"]["hasToken"]), (2, False))
        run = routes_share.ROUTES["publish/run"]
        self.assertEqual(run(state, {"plan": plan["plan"], "target": "netlify"}), {"needToken": True})
        result = run(state, {"plan": plan["plan"], "target": "netlify", "token": "tok-123", "remember": True})
        self.assertEqual(result["url"], "https://demo.netlify.app")
        again = routes_share.ROUTES["publish/plan"](state, {"path": ""})
        self.assertTrue(again["netlify"]["hasToken"])
        self.assertNotIn("tok-123", json.dumps(again, ensure_ascii=False))
        self.assertEqual(run(state, {"plan": again["plan"], "target": "zip"})["zip"], "সাইট.zip")
        with self.assertRaises(ide.ApiError):
            run(state, {"plan": "অচেনা", "target": "zip"})
        with self.assertRaises(ide.ApiError):
            routes_share.ROUTES["publish/plan"](state, {"path": ".."})


@unittest.skipUnless(shutil.which("git"), "git নেই")
class GitHubTest(TempCase):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "পরীক্ষক", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "পরীক্ষক", "GIT_COMMITTER_EMAIL": "t@example.com"})
        env.start()
        self.addCleanup(env.stop)
        self.bare = os.path.join(self.tmp, "remote.git")
        self.git("init", "-q", "--bare", self.bare, cwd=self.tmp)
        self.git("init", "-q")
        self.git("remote", "add", "origin", self.bare)
        self.static_site()
        _write(self.site, ".env", "SECRET=1")
        _write(self.site, ".gitignore", "css/\n")     # উপেক্ষিত হলেও তোলার তালিকার ফাইল যায়
        self.git("add", "index.html")
        self.git("commit", "-q", "-m", "শুরু")
        _write(self.site, "index.html", "<h1>নতুন</h1>")      # কমিট করা হয়নি

    def git(self, *args, cwd=None):
        done = subprocess.run(["git", *args], cwd=cwd or self.site, capture_output=True, check=True, timeout=60)
        return done.stdout.decode("utf-8", "replace").strip()

    def remote_files(self):
        return sorted(self.git("-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "gh-pages",
                               cwd=self.bare).splitlines())

    def test_publish_without_touching_the_work_tree(self):
        before = (self.git("rev-parse", "HEAD"), self.git("status", "--porcelain"), self.git("branch"))
        result = publish.github_publish(self.plan())
        self.assertFalse(result["unchanged"])
        self.assertEqual(self.remote_files(), [".nojekyll", "css/a.css", "index.html"])
        self.assertEqual(self.git("show", "gh-pages:index.html", cwd=self.bare), "<h1>নতুন</h1>")
        self.assertEqual(before, (self.git("rev-parse", "HEAD"), self.git("status", "--porcelain"),
                                  self.git("branch")))
        self.assertTrue(publish.github_publish(self.plan())["unchanged"])
        first = self.git("rev-parse", "gh-pages", cwd=self.bare)
        _write(self.site, "index.html", "<h1>আরেকটু</h1>")
        publish.github_publish(self.plan())
        self.assertEqual(self.git("rev-parse", "gh-pages^", cwd=self.bare), first)   # ইতিহাস থাকে

    def test_foreign_branch_needs_consent(self):
        self.git("push", "-q", "origin", "HEAD:refs/heads/gh-pages")
        theirs = self.git("rev-parse", "gh-pages", cwd=self.bare)
        with self.assertRaises(publish.NeedConfirm):
            publish.github_publish(self.plan())
        code, _, err = _run([self.site, "--গিটহাব", "--হ্যাঁ"])      # --হ্যাঁ যথেষ্ট নয়
        self.assertEqual(code, 1)
        self.assertIn("--বদলে-দাও", err)
        self.assertEqual(self.git("rev-parse", "gh-pages", cwd=self.bare), theirs)
        code, out, _ = _run([self.site, "--গিটহাব", "--হ্যাঁ", "--বদলে-দাও"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git("rev-parse", "gh-pages^", cwd=self.bare), theirs)

    def test_without_repository_or_remote(self):
        self.git("remote", "remove", "origin")
        with self.assertRaises(publish.PublishError):
            publish.github_target(self.site)
        with self.assertRaises(publish.PublishError):
            publish.github_target(self.tmp)          # git রিপো নয়

    def test_pages_address(self):
        for url in ("https://github.com/Rima/dokan.git", "git@github.com:Rima/dokan.git",
                    "ssh://git@github.com/Rima/dokan", "https://x@github.com/Rima/dokan/"):
            self.assertEqual(publish.pages_address(url), "https://rima.github.io/dokan/", url)
        self.assertEqual(publish.pages_address("https://github.com/rima/rima.github.io"), "https://rima.github.io/")
        self.assertEqual(publish.pages_address("https://gitlab.com/rima/dokan"), "")
        self.assertEqual(publish._hide_secret("https://user:tok@github.com/a/b"), "https://github.com/a/b")


if __name__ == "__main__":
    unittest.main()
