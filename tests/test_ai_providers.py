"""এআই সেবা (Gemini, Groq …): চাবি রাখা, সেবা বাছা, অনুরোধ আর ভুলের বার্তা — নিজের কম্পিউটারের নকল সার্ভার দিয়ে।"""

import contextlib
import http.server
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from josna import ai_providers as ai  # noqa: E402
from josna import run_source  # noqa: E402

_ALL_ENV = {var: "" for p in ai.PROVIDERS.values() for var in p["env"]}


def _sse(*events):
    lines = [": অপেক্ষা", ""]
    for e in events:
        lines += ["data: " + (e if isinstance(e, str) else json.dumps(e, ensure_ascii=False)), ""]
    return "\n".join(lines).encode("utf-8")


def _delta(text, **extra):
    return {"choices": [dict({"delta": {"content": text}}, **extra)]}


class _Handler(http.server.BaseHTTPRequestHandler):
    def _reply(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(size)) if size else None
        self.server.seen.append((self.path, dict(self.headers), body))
        code, ctype, data, extra = self.server.reply
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _reply

    def log_message(self, *args):
        pass


class AIBase(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="josna-ai-test-")
        self.addCleanup(shutil.rmtree, self.home, True)
        for p in (mock.patch.dict(os.environ, dict(_ALL_ENV, JOSNA_HOME=self.home)),
                  mock.patch("josna.assistant._has_cli_profile", return_value=False)):
            p.start()
            self.addCleanup(p.stop)
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.srv.seen = []
        threading.Thread(target=self.srv.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_port}"

    def reply(self, data, code=200, ctype="text/event-stream", **headers):
        if not isinstance(data, bytes):
            data, ctype = json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json"
        self.srv.reply = (code, ctype, data, headers)

    def point(self, pid):
        """সেবাটির ঠিকানা নকল সার্ভারে।"""
        p = mock.patch.dict(ai.PROVIDERS[pid], {"base": self.base})
        p.start()
        self.addCleanup(p.stop)


class SettingsTest(AIBase):
    def test_nothing_configured(self):
        from josna import assistant
        self.assertEqual(ai.active(), "")
        r = assistant.ask("hint", "দেখাও(১)")
        self.assertFalse(r["ai"])
        self.assertIn("Gemini", r["note"])

    def test_names(self):
        self.assertEqual([ai.resolve(n) for n in ("জেমিনি", "Gemini", "GROQ", "ক্লড", "ওপেন রাউটার", "grok")],
                         ["gemini", "gemini", "groq", "anthropic", "openrouter", "grok"])
        for bad in ("গ্রক", "অজানা"):
            with self.assertRaises(ai.AIError):
                ai.resolve(bad)

    def test_keys_are_kept_apart_and_never_shown(self):
        from josna import assistant
        assistant.save_key("sk-ant-1")
        ai.configure("gemini", key=" AIza-2 ")
        st = assistant.status()
        self.assertEqual((st["provider"], st["key"], st["ready"]), ("gemini", "saved", True))
        self.assertNotIn("AIza-2", json.dumps(st))
        self.assertNotIn("sk-ant-1", json.dumps(st))
        ai.configure("gemini", key="")
        self.assertEqual(ai.saved_key("anthropic"), "sk-ant-1")
        # চাবি মুছলে চুপচাপ অন্য কোম্পানিতে যাওয়া নয়
        self.assertEqual(ai.active(), "gemini")
        self.assertFalse(assistant.ask("hint", "")["ai"])

    def test_paid_key_in_environment_is_not_used_by_itself(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "k"}):
            self.assertEqual(ai.active(), "")
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "k", "OPENAI_API_KEY": "k"}):
            self.assertEqual(ai.active(), "groq")

    def test_bad_key_and_address(self):
        for key in ("চাবি", "ab cd", "ab\ncd"):
            with self.assertRaises(ai.AIError):
                ai.configure("groq", key=key)
        for url in ("http://example.com/v1", "ftp://x", "https://u:p@x.com", "https://", "x", "https://x.com/v1?a=1"):
            with self.assertRaises(ai.AIError, msg=url):
                ai.configure("custom", base=url)
        ai.configure("custom", base="https://x.com/v1/chat/completions/", key="k1")
        self.assertEqual(ai.base_of("custom"), "https://x.com/v1")
        ai.configure("custom", base="https://y.com/v1")
        self.assertEqual(ai.saved_key("custom"), "")  # পুরনো চাবি নতুন ঠিকানায় যায় না

    def test_damaged_settings_file(self):
        for text in ("[]", "{", '{"ai": 5}', '{"ai": {"provider": ["x"], "keys": 3, "models": null}}'):
            with open(os.path.join(self.home, "config.json"), "w", encoding="utf-8") as fh:
                fh.write(text)
            self.assertEqual(ai.active(), "", text)
            ai.configure("groq", key="k", model="m")
            self.assertEqual((ai.active(), ai.key_of("groq"), ai.model_of("groq")), ("groq", ("k", "saved"), "m"))


class RequestTest(AIBase):
    def setUp(self):
        super().setUp()
        self.point("groq")
        ai.configure("groq", key="gsk-secret123456")

    def ask(self):
        return ai.chat("groq", [{"role": "user", "content": "হ্যালো"}])

    def test_stream_and_request_shape(self):
        self.reply(_sse({"choices": []}, _delta("আস"), _delta("সালাম"), _delta(None, finish_reason="stop"), "[DONE]"))
        self.assertEqual(list(ai.stream("groq", [{"role": "user", "content": "হ্যালো"}])), ["আস", "সালাম"])
        path, headers, body = self.srv.seen[0]
        self.assertEqual(path, "/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer gsk-secret123456")
        self.assertTrue(headers["User-Agent"].startswith("josna/"))
        self.assertEqual((body["model"], body["messages"][0]["content"]), ("openai/gpt-oss-120b", "হ্যালো"))

    def test_plain_json_thinking_and_cut(self):
        self.reply({"choices": [{"message": {"content": "<think>ভাবি</think>\nউত্তর"}, "finish_reason": "length"}]})
        self.assertEqual(self.ask(), "উত্তর\n[উত্তর অনেক লম্বা হওয়ায় মাঝপথে থেমেছে]")
        self.reply(_sse(_delta("<thi"), _delta("nk>ক</th"), _delta("ink>"), _delta("খ"), "[DONE]"))
        self.assertEqual(self.ask(), "খ")
        self.reply(_sse(_delta("<"), _delta("৫ সত্য"), "[DONE]"))
        self.assertEqual(self.ask(), "<৫ সত্য")

    def test_errors_in_bangla(self):
        cases = [
            (401, {"error": {"message": "Invalid API Key"}}, "key"),
            (400, [{"error": {"code": 400, "message": "Please pass a valid API key"}}], "key"),
            (400, {"code": "invalid-argument", "error": "Incorrect API key provided."}, "key"),
            (401, {"detail": "Invalid API Key"}, "key"),
            (402, {"error": {"message": "Insufficient credits"}}, "credit"),
            (404, {"error": {"message": "model not found"}}, "model"),
            (413, {"error": {"message": "Request too large"}}, "size"),
            (429, {"error": {"message": "Rate limit"}}, "limit"),
            (503, {}, "server"),
        ]
        for code, data, kind in cases:
            self.reply(data, code=code)
            with self.assertRaises(ai.AIError) as ctx:
                self.ask()
            self.assertEqual(ctx.exception.kind, kind, (code, data))
        self.reply(_sse({"error": {"code": 429, "message": "busy"}}))
        with self.assertRaises(ai.AIError) as ctx:
            self.ask()
        self.assertEqual(ctx.exception.kind, "limit")

    def test_key_is_not_repeated_in_messages(self):
        self.reply({"error": {"message": "bad gsk-secret123456 and sk-abcdefghijkl"}}, code=422)
        with self.assertRaises(ai.AIError) as ctx:
            self.ask()
        self.assertNotIn("secret", str(ctx.exception))
        self.assertNotIn("abcdefgh", str(ctx.exception))

    def test_redirect_does_not_carry_the_key(self):
        self.reply({}, code=302, Location=self.base + "/elsewhere")
        with self.assertRaises(ai.AIError):
            self.ask()
        self.assertEqual(len(self.srv.seen), 1)

    def test_server_not_running(self):
        self.srv.shutdown()
        self.srv.server_close()
        with self.assertRaises(ai.AIError) as ctx:
            self.ask()
        self.assertEqual(ctx.exception.kind, "network")

    def test_models(self):
        self.reply({"data": [{"id": "models/z"}, {"id": "whisper-1"}, {"id": "b"}, {"id": "c:free"}, {"id": "gpt-image-1"},
                             {"id": "pic", "architecture": {"output_modalities": ["image"]}}]})
        self.assertEqual(ai.models("groq"), ["c:free", "b", "z"])

    def test_ollama_uses_the_first_model_without_a_key(self):
        self.point("ollama")
        self.reply({"data": [{"id": "qwen3:8b"}], "choices": [{"message": {"content": "হ্যাঁ"}}]})
        self.assertEqual(ai.chat("ollama", []), "হ্যাঁ")
        self.assertEqual(self.srv.seen[1][2]["model"], "qwen3:8b")
        self.assertNotIn("Authorization", self.srv.seen[1][1])


class UseTest(AIBase):
    def setUp(self):
        super().setUp()
        self.point("gemini")

    def test_assistant_and_editor_routes(self):
        from josna.ide import server
        st = server.ai_config(None, {"provider": "gemini", "key": "AIzaTest"})
        self.assertTrue(st["ready"])
        server.ai_config(None, {"provider": "gemini", "model": "m2"})  # চাবি না পাঠালে আগেরটাই থাকে
        self.reply({"choices": [{"message": {"content": "ইঙ্গিত"}}]})
        r = server.ai_ask(None, {"mode": "error", "code": "দেখাও(ক)", "error": "নাম-ত্রুটি"})
        self.assertEqual((r["text"], r["ai"]), ("ইঙ্গিত", True))
        self.assertIn("Gemini", r["by"])
        body = self.srv.seen[0][2]
        self.assertEqual((body["model"], [m["role"] for m in body["messages"]]), ("m2", ["system", "user"]))
        self.assertIn("দেখাও(ক)", body["messages"][1]["content"])
        self.reply({"error": {"message": "slow down"}}, code=429)
        r = server.ai_ask(None, {"mode": "error", "code": "", "name": "NameError"})
        self.assertFalse(r["ai"])
        self.assertIn("সীমা", r["note"])
        for bad in ({"provider": "nope"}, {"provider": "custom", "base": "http://example.com"}):
            with self.assertRaises(server.ApiError):
                server.ai_config(None, bad)
        with self.assertRaises(server.ApiError):
            server.ai_models(None, {"provider": "gemini"})

    def test_chat_library_remembers(self):
        self.reply(_sse(_delta("উত্ত"), _delta("র"), "[DONE]"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ns = run_source("আমদানি চ্যাট\n"
                            "চ্যাট.চাবি_রাখো('জেমিনি', 'AIzaTest')\n"
                            "বট = চ্যাট.সহকারী('তুমি কবি')\n"
                            "এক = বট.বলো('প্রথম')\n"
                            "দুই = বট.জিজ্ঞেস_করো('দ্বিতীয়')\n"
                            "তিন = চ্যাট.জিজ্ঞেস_করো('একা', সেবা='gemini', মডেল='m3')\n", "<পরীক্ষা>")
        self.assertEqual((ns["এক"], ns["দুই"], ns["তিন"]), ("উত্তর",) * 3)
        self.assertEqual(out.getvalue().count("উত্তর\n"), 1)
        self.assertNotIn("AIzaTest", out.getvalue())
        sent = [b for _, _, b in self.srv.seen]
        self.assertEqual([m["role"] for m in sent[1]["messages"]], ["system", "user", "assistant", "user"])
        self.assertIn("তুমি কবি", sent[1]["messages"][0]["content"])
        self.assertEqual((len(sent[2]["messages"]), sent[2]["model"]), (2, "m3"))

    def test_chat_library_error(self):
        with contextlib.redirect_stdout(io.StringIO()):
            ns = run_source("আমদানি চ্যাট\nচেষ্টা:\n    চ্যাট.জিজ্ঞেস_করো('হ্যালো')\n"
                            "ধরো চ্যাট.চ্যাট_ত্রুটি হিসেবে ভ:\n    বার্তা = লেখা(ভ)\n", "<পরীক্ষা>")
        self.assertIn("চাবি", ns["বার্তা"])


if __name__ == "__main__":
    unittest.main()
