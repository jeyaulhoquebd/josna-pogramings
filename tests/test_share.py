"""শেয়ার-লিংক, প্রদর্শনী আর প্যাকেজ জমা দেওয়ার পরীক্ষা। কোনো পরীক্ষা ইন্টারনেটে কিছু পাঠায় না।"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
import random
import tempfile
import unittest
import urllib.parse
import zlib
from unittest import mock

from josna import packages, share
from josna.ide import routes_share
from josna.ide import server as ide

# আসল চাবির মতো দেখতে নকল লেখা; টুকরো জুড়ে বানানো, যাতে রিপোজিটরির গোপন-খোঁজার যন্ত্র ভুল না বোঝে
FAKE_KEYS = ["sk-" + "a1" * 20, "sk-ant-" + "b2" * 20, "gsk_" + "c3" * 20, "AIza" + "d4" * 18,
             "ghp_" + "e5" * 18, "nfp_" + "f6" * 18, "AKIA" + "ABCDEFGH12345678", "-----BEGIN RSA " + "PRIVATE KEY-----"]
CODE = 'নাম = "রিমা"\nপ্রতিটি i মধ্যে পরিসর(৩):\n    দেখাও(f"নমস্কার {নাম}")\n'


def _write(folder, name, text):
    path = os.path.join(folder, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def _run(fn, args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(args)
    return code, out.getvalue(), err.getvalue()


def _payload(data: bytes) -> str:
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    return "#jn1=" + base64.urlsafe_b64encode(packer.compress(data) + packer.flush()).rstrip(b"=").decode()


class TempCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        before = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, before)
        env = mock.patch.dict(os.environ, {"JOSNA_NO_BROWSER": "1", "JOSNA_HOME": os.path.join(self.tmp, "home")})
        env.start()
        self.addCleanup(env.stop)


class LinkTest(unittest.TestCase):
    def test_roundtrip_and_format(self):
        link, warning = share.make_link(CODE)
        self.assertTrue(link.startswith("https://josna.pages.dev/playground.html#jn1="))
        payload = link.split("#jn1=")[1]
        self.assertRegex(payload, r"^[A-Za-z0-9_-]+$")
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        self.assertEqual(zlib.decompress(raw, -15).decode("utf-8"), CODE)   # zlib মাথা ছাড়া deflate
        self.assertEqual(share.decode(link), CODE)
        self.assertEqual(share.decode("#jn1=" + payload), CODE)
        self.assertEqual(share.decode(link[:60] + "\n  " + link[60:]), CODE)  # চ্যাট অ্যাপে ভেঙে যাওয়া লিংক
        self.assertIn("সার্ভারে পাঠায় না", warning)
        self.assertIn("পড়তে পারবে", warning)

    def test_windows_newlines_become_unix(self):
        self.assertEqual(share.decode(share.make_link("ক = ১\r\nদেখাও(ক)\r\n")[0]), "ক = ১\nদেখাও(ক)\n")

    def test_keys_are_refused(self):
        for key in FAKE_KEYS:
            with self.subTest(key=key[:6]), self.assertRaises(share.ShareError) as caught:
                share.make_link(f'চাবি_নং = "{key}"\n')
            self.assertIn("১ নম্বর লাইনে", str(caught.exception))
            self.assertNotIn(key, str(caught.exception))

    def test_ordinary_code_is_not_a_key(self):
        for text in ('দেখাও("task-list-of-the-whole-week-for-everyone")', 'ক = "sk-ছোট"', "risk-assessment-of-the-project = 1"):
            self.assertEqual(share.find_keys(text), [], text)

    def test_password_only_warns(self):
        link, warning = share.make_link('দেখাও("শুরু")\nপাসওয়ার্ড = "আমার১২৩"\n')
        self.assertTrue(link)
        self.assertIn("২ নম্বর লাইনে পাসওয়ার্ডের মতো", warning)
        self.assertEqual(share.find_passwords('পাসওয়ার্ড = ইনপুট("পাসওয়ার্ড দিন: ")\nযদি পাসওয়ার্ড == "abcd":\n'), [])

    def test_length_limits(self):
        rng = random.Random(1)
        noise = lambda n: "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789 ") for _ in range(n))
        link, warning = share.make_link("# " + noise(15000))
        self.assertGreater(len(link), share.WARN_LINK)
        self.assertIn("লম্বা", warning)
        with self.assertRaises(share.ShareError):
            share.make_link("# " + noise(120000))
        with self.assertRaises(share.ShareError):
            share.make_link("   \n")
        with self.assertRaises(share.ShareError):
            share.make_link("#" * (share.MAX_SOURCE + 1))

    def test_bad_links(self):
        good = share.encode(CODE)
        for bad in ["https://example.com/", "#jn1=", "#jn1=***", "#jn1=abcde", good[:-8],
                    _payload(b"\xff\xfe"), _payload(b"a\x00b"), "#jn1=" + "A" * (3 * 1024 * 1024)]:
            with self.subTest(link=bad[:30]), self.assertRaises(share.ShareError):
                share.decode(bad)

    def test_decompression_bomb(self):
        bomb = _payload(b"a" * (20 * 1024 * 1024))
        self.assertLess(len(bomb), 40000)
        with self.assertRaises(share.ShareError) as caught:
            share.decode(bomb)
        self.assertIn("১ MB", str(caught.exception))


class CommandTest(TempCase):
    def test_json_output(self):
        _write(self.tmp, "a.jn", CODE)
        code, out, _ = _run(share.main, ["a.jn", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(sorted(data), ["link", "warning"])
        self.assertEqual(share.decode(data["link"]), CODE)
        code, out, _ = _run(share.main, ["নেই.jn", "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["link"], "")
        self.assertIn("পাওয়া যায়নি", json.loads(out)["warning"])

    def test_plain_output_keeps_link_alone_on_stdout(self):
        _write(self.tmp, "a.jn", CODE)
        code, out, err = _run(share.main, ["a.jn"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), share.make_link(CODE)[0])
        self.assertIn("পড়তে পারবে", err)

    def test_open_never_overwrites(self):
        link = share.encode(CODE)
        _write(self.tmp, "শেয়ার.jn", "আমার পুরনো কোড\n")
        code, out, _ = _run(share.main, ["--খোলো", link])
        self.assertEqual(code, 0)
        self.assertIn("শেয়ার-২.jn", out)
        with open("শেয়ার-২.jn", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), CODE)
        code, _, err = _run(share.main, ["--খোলো", link, "-o", "শেয়ার.jn"])
        self.assertEqual(code, 1)
        self.assertIn("আগে থেকেই", err)
        with open("শেয়ার.jn", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "আমার পুরনো কোড\n")

    def test_showcase_url(self):
        _write(self.tmp, "a.jn", CODE)
        code, out, _ = _run(share.main, ["--প্রদর্শনী", "a.jn", "--শিরোনাম", "খেলা ঘর", "--বিবরণ", "ছোট খেলা",
                                         "--লেখক", "রিমা", "--ধরন", "খেলা", "--ব্রাউজার-ছাড়া"])
        self.assertEqual(code, 0)
        url = next(line for line in out.splitlines() if line.startswith(share.REPO))
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(query["template"], ["new-project.yml"])
        self.assertEqual(query["project"], ["খেলা ঘর"])
        self.assertEqual(query["author"], ["রিমা"])
        self.assertEqual(share.decode(query["link"][0]), CODE)

    def test_showcase_long_link_is_left_out(self):
        rng = random.Random(2)
        source = "# " + "".join(rng.choice("abcdefghijklmnop ") for _ in range(20000))
        result = share.project_submission(source, "বড়", "অনেক কোড", "রিমা")
        self.assertIn("link", result["omitted"])
        self.assertLessEqual(len(result["url"]), share.MAX_ISSUE_URL)
        self.assertEqual(share.decode(result["link"]), source)

    def test_showcase_needs_answers(self):
        _write(self.tmp, "a.jn", CODE)
        with mock.patch("sys.stdin", io.StringIO()):
            code, _, err = _run(share.main, ["--প্রদর্শনী", "a.jn"])
        self.assertEqual(code, 1)
        self.assertIn("--শিরোনাম", err)
        with self.assertRaises(share.ShareError):
            share.project_submission(CODE, "", "ক", "খ")

    def test_issue_forms_have_the_prefilled_fields(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name, ids in (("new-project.yml", ["project", "summary", "author", "kind", "link"]),
                          ("new-package.yml", ["package", "version", "summary", "author", "sha256"])):
            with open(os.path.join(root, ".github", "ISSUE_TEMPLATE", name), encoding="utf-8") as fh:
                form = fh.read()
            for field in ids:
                self.assertIn(f"    id: {field}\n", form, f"{name}: {field}")


class PackageSubmitTest(TempCase):
    def _package(self, **extra):
        meta = {"নাম": "গণিত_২", "সংস্করণ": "০.১.০", "বিবরণ": "কয়েকটি কাজ", "লেখক": "রিমা"}
        meta.update(extra)
        _write(self.tmp, "pkg/josna.json", json.dumps(meta, ensure_ascii=False))
        _write(self.tmp, "pkg/গণিত_২.jn", "কাজ যোগ(ক, খ):\n    ফেরত ক + খ\n")
        _write(self.tmp, "pkg/.env", "KEY=" + FAKE_KEYS[0] + "\n")      # লুকানো ফাইল zip এ যায় না
        return os.path.join(self.tmp, "pkg")

    def test_submission(self):
        info = packages.submission(self._package())
        with open(info["zip"], "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), info["sha256"])
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(info["url"]).query)
        self.assertEqual(query["template"], ["new-package.yml"])
        self.assertEqual((query["package"], query["version"], query["sha256"]),
                         (["গণিত_২"], ["০.১.০"], [info["sha256"]]))
        self.assertEqual(info["warnings"], [])

    def test_command(self):
        code, out, _ = _run(packages.cmd_package, [self._package(), "--জমা", "--ব্রাউজার-ছাড়া"])
        self.assertEqual(code, 0)
        self.assertIn("issues/new?template=new-package.yml", out)

    def test_refuses_secrets(self):
        for name, text in (("key.pem", "x"), ("data.sqlite", "x"), ("credentials.json", "{}"),
                           ("cfg.jn", f'চাবিটা = "{FAKE_KEYS[2]}"\n')):
            with self.subTest(file=name):
                folder = self._package()
                path = _write(self.tmp, "pkg/" + name, text)
                with self.assertRaises(packages.PackageError) as caught:
                    packages.submission(folder)
                self.assertIn(name, str(caught.exception))
                self.assertFalse(os.path.exists(os.path.join(folder, "dist")))
                os.remove(path)

    def test_needs_version_and_summary(self):
        for extra in ({"সংস্করণ": "নতুন"}, {"বিবরণ": ""}, {"নাম": "../x"}):
            with self.subTest(extra=extra), self.assertRaises(packages.PackageError):
                packages.submission(self._package(**extra))

    def test_online_search(self):
        index = _write(self.tmp, "index.json", json.dumps({"packages": {
            "ছবি_কাজ": {"url": "https://example.com/a.zip", "সংস্করণ": "১.০.০", "বিবরণ": "ছবি ছোট করা"},
            "hisab": {"url": "https://example.com/b.zip", "description": "হিসাব রাখা", "author": "Rima"}}},
            ensure_ascii=False))
        code, out, _ = _run(packages.cmd_list, ["--অনলাইন", "--তালিকা", index])
        self.assertEqual(code, 0)
        self.assertIn("ছবি_কাজ", out)
        self.assertIn("hisab", out)
        code, out, _ = _run(packages.cmd_list, ["--online", "rima", "--index", index])
        self.assertIn("hisab", out)
        self.assertNotIn("ছবি_কাজ", out)
        code, out, _ = _run(packages.cmd_list, ["--অনলাইন", "নেই", "--তালিকা", index])
        self.assertIn("মেলে এমন কোনো প্যাকেজ নেই", out)


class EditorRouteTest(TempCase):
    def test_link_project_and_package(self):
        state = ide.State(self.tmp)
        data = routes_share.ROUTES["share/link"](state, {"source": CODE})
        self.assertEqual(share.decode(data["link"]), CODE)
        with self.assertRaises(ide.ApiError):
            routes_share.ROUTES["share/link"](state, {"source": ""})
        made = routes_share.ROUTES["share/project"](state, {"source": CODE, "title": "ক", "summary": "খ", "author": "গ"})
        self.assertIn("new-project.yml", made["url"])
        _write(self.tmp, "p/josna.json", json.dumps({"নাম": "p", "সংস্করণ": "১.০", "বিবরণ": "ক"}))
        _write(self.tmp, "p/p.jn", "ক = ১\n")
        info = routes_share.ROUTES["share/package"](state, {"folder": "p"})
        self.assertEqual(info["zip"], "p/dist/p-১.০.zip")
        with self.assertRaises(ide.ApiError):
            routes_share.ROUTES["share/package"](state, {"folder": ".."})


if __name__ == "__main__":
    unittest.main()
