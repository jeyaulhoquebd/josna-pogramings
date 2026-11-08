"""জোছনা এডিটরের (josna ide) সার্ভারের পরীক্ষা: ফাইলের কাজ, নিরাপত্তা, চালানো আর ভাষার কাজ।"""

import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from josna.ide import server as ide


class IdeServerTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="josna-ide-test-")
        self.state = ide.State(self.root)

    def tearDown(self):
        for r in self.state.runs.values():
            r.stop()
        shutil.rmtree(self.root, ignore_errors=True)

    def test_files(self):
        ide.fs_create(self.state, {"path": "ফোল্ডার/প্রথম.jn", "text": "দেখাও(১)\n"})
        listing = ide.fs_list(self.state, {"path": "ফোল্ডার"})
        self.assertEqual([i["name"] for i in listing["items"]], ["প্রথম.jn"])
        r = ide.fs_read(self.state, {"path": "ফোল্ডার/প্রথম.jn"})
        self.assertEqual(r["text"], "দেখাও(১)\n")
        w = ide.fs_write(self.state, {"path": "ফোল্ডার/প্রথম.jn", "text": "দেখাও(২)\n", "mtime": r["mtime"]})
        self.assertIn("mtime", w)
        # বাইরে বদলালে এডিটরকে জানানো
        time.sleep(0.05)
        with open(os.path.join(self.root, "ফোল্ডার", "প্রথম.jn"), "w", encoding="utf-8") as fh:
            fh.write("বাইরে বদলানো\n")
        os.utime(os.path.join(self.root, "ফোল্ডার", "প্রথম.jn"), (w["mtime"] + 5, w["mtime"] + 5))
        self.assertTrue(ide.fs_write(self.state, {"path": "ফোল্ডার/প্রথম.jn", "text": "x", "mtime": w["mtime"]})["conflict"])
        ide.fs_rename(self.state, {"path": "ফোল্ডার/প্রথম.jn", "to": "দ্বিতীয়.jn"})
        self.assertIn("দ্বিতীয়.jn", ide.fs_walk(self.state, {})["files"])

    def test_outside_and_empty_paths_rejected(self):
        for bad in ("../বাইরে.jn", os.path.join(os.path.dirname(self.root), "x.jn")):
            with self.assertRaises(ide.ApiError):
                ide.fs_read(self.state, {"path": bad})
        for fn, req in ((ide.fs_rename, {"path": "", "to": "x"}), (ide.fs_delete, {}), (ide.fs_write, {"text": "x"})):
            with self.assertRaises(ide.ApiError):
                fn(self.state, req)
        self.assertTrue(os.path.isdir(self.root))

    def test_run_with_input(self):
        ide.fs_create(self.state, {"path": "নাম.jn", "text": 'ন = ইনপুট("নাম? ")\nদেখাও("স্বাগতম", ন)\n'})
        rid = ide.run_start(self.state, {"kind": "file", "path": "নাম.jn"})["id"]
        ide.run_input(self.state, {"id": rid, "text": "রাফি\n"})
        out, since, done = "", 0, False
        deadline = time.time() + 60
        while not done and time.time() < deadline:
            d = ide.run_poll(self.state, {"id": rid, "since": since, "wait": 5})
            since = d["next"]
            out += "".join(c["text"] for c in d["chunks"])
            done = d["done"]
        self.assertTrue(done)
        self.assertIn("স্বাগতম রাফি", out)
        self.assertEqual(d["code"], 0)

    def test_only_safe_commands(self):
        with self.assertRaises(ide.ApiError):
            ide.run_start(self.state, {"kind": "command", "command": ["--python", "x"]})

    def test_language(self):
        r = ide.lang(self.state, {"op": "check", "source": "দেখাও(নমা)\n", "path": "<জোছনা>"})
        self.assertTrue(r["problems"])
        r = ide.lang(self.state, {"op": "complete", "source": "দে", "line": 1, "col": 2})
        self.assertIn("দেখাও", [i["label"] for i in r["items"]])
        code = "যদি সত্য:" + chr(10) + "    পাস" + chr(10)
        self.assertIn("if True", ide.translate(self.state, {"source": code})["text"])

    def test_http_needs_token(self):
        port = [0]
        srv = ThreadingHTTPServer(("127.0.0.1", 0), ide.make_handler(self.state, port))
        port[0] = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{port[0]}/api/info"

            def post(token):
                req = urllib.request.Request(url, data=b"{}", method="POST",
                                             headers={"X-Josna-Token": token, "Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req) as resp:
                        return resp.status, json.loads(resp.read())
                except urllib.error.HTTPError as e:
                    return e.code, None

            self.assertEqual(post("wrong-token")[0], 403)
            status, data = post(self.state.token)
            self.assertEqual(status, 200)
            self.assertEqual(data["root"], self.root)
            with urllib.request.urlopen(f"http://127.0.0.1:{port[0]}/index.html") as resp:
                self.assertIn("জোছনা এডিটর", resp.read().decode("utf-8"))
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
