"""কণ্ঠ আর ক্লড_কোড লাইব্রেরি: নকল সার্ভার আর নকল claude প্রোগ্রাম দিয়ে (কোনো শব্দ বাজে না, রেকর্ডও হয় না)।"""

import base64
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from josna import ai_providers as ai  # noqa: E402
from josna import run_source  # noqa: E402
from tests.test_ai_providers import AIBase, _Handler  # noqa: E402


def _library(name):
    with contextlib.redirect_stdout(io.StringIO()):
        return run_source(f"আমদানি {name} হিসেবে ল\n", "<পরীক্ষা>")["ল"]


def _wav_bytes(frames=b"\x01\x00" * 100):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(frames)
    return out.getvalue()


class _Raw(_Handler):
    """অনুরোধের দেহ যেমন আছে তেমনই রাখে (multipart JSON নয়)।"""

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.seen.append((self.path, dict(self.headers), body))
        data = json.dumps(self.server.answer, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class _Base(AIBase):
    def setUp(self):
        super().setUp()
        self.srv.RequestHandlerClass = _Raw
        for pid in ("gemini", "groq", "openai"):
            self.point(pid)


class ProviderAudioTest(_Base):
    def test_transcription_is_multipart(self):
        self.srv.answer = {"text": " আমার সোনার বাংলা \n"}
        sound = _wav_bytes()
        for pid, model, field in (("groq", "whisper-large-v3-turbo", "language"),
                                  ("openai", "gpt-transcribe", "languages[]")):
            ai.configure(pid, key="k-" + pid)
            self.assertEqual(ai.transcribe(pid, sound, ".WAV"), "আমার সোনার বাংলা")
            path, headers, body = self.srv.seen[-1]
            self.assertEqual((path, headers["Authorization"]), ("/audio/transcriptions", "Bearer k-" + pid))
            boundary = headers["Content-Type"].split("boundary=")[1].encode()
            self.assertEqual(body.count(b"--" + boundary), 4)
            self.assertIn(f'name="model"\r\n\r\n{model}\r\n'.encode(), body)
            self.assertIn(f'name="{field}"\r\n\r\nbn\r\n'.encode(), body)
            self.assertIn(b'filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n' + sound, body)

    def test_transcription_limits(self):
        for data, ext in ((b"x", ".exe"), (b"0" * (ai.AUDIO_LIMIT + 1), ".wav")):
            with self.assertRaises(ai.AIError):
                ai.transcribe("groq", data, ext)
        self.assertEqual(self.srv.seen, [])

    def test_gemini_speech(self):
        ai.configure("gemini", key="AIza")
        pcm = b"\x02\x00" * 50
        self.srv.answer = {"steps": [{"type": "thought"}, {"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(pcm).decode(), "mime_type": "audio/l16"}]}]}
        with mock.patch.dict(ai.PROVIDERS["gemini"], {"base": self.base + "/openai"}):
            sound = ai.speech("gemini", "হ্যালো")
        with wave.open(io.BytesIO(sound)) as w:
            self.assertEqual((w.getframerate(), w.readframes(999)), (24000, pcm))
        path, headers, body = self.srv.seen[-1]
        body = json.loads(body)
        headers = {k.lower(): v for k, v in headers.items()}
        self.assertEqual((path, headers.get("x-goog-api-key"), headers.get("authorization")), ("/interactions", "AIza", None))
        self.assertEqual((body["store"], body["input"][0]["content"][0]["text"]), (False, "হ্যালো"))

    def test_openai_speech_and_empty_answer(self):
        ai.configure("openai", key="sk")
        sound = _wav_bytes()
        self.srv.answer = {"choices": [{"message": {"audio": {"data": base64.b64encode(sound).decode()}}}]}
        self.assertEqual(ai.speech("openai", "হ্যালো"), sound)
        body = json.loads(self.srv.seen[-1][2])
        self.assertEqual((body["modalities"], body["audio"]["format"]), (["text", "audio"], "wav"))
        for answer in ({}, {"choices": [{"message": {"audio": {"data": "!!!"}}}]}):
            self.srv.answer = answer
            with self.assertRaises(ai.AIError):
                ai.speech("openai", "হ্যালো")
        with self.assertRaises(ai.AIError):
            ai.speech("openai", "ক" * (ai.SPEECH_CHARS + 1))


class VoiceLibraryTest(_Base):
    def setUp(self):
        super().setUp()
        self.lib = _library("কণ্ঠ")
        p = mock.patch.object(self.lib, "_কম্পিউটারের_কণ্ঠ", return_value=("", ""))
        p.start()
        self.addCleanup(p.stop)

    def test_saved_to_file_online(self):
        ai.configure("openai", key="sk")
        sound = _wav_bytes()
        self.srv.answer = {"choices": [{"message": {"audio": {"data": base64.b64encode(sound).decode()}}}]}
        path = os.path.join(self.home, "কথা.wav")
        self.assertEqual(self.lib.ফাইলে_রাখো("হ্যালো", path), path)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), sound)
        # ব্যর্থ হলে আগের ফাইল যেমন ছিল তেমনই থাকে, আর কোনো অস্থায়ী ফাইল পড়ে থাকে না
        self.srv.answer = {}
        before = sorted(os.listdir(self.home))
        with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি):
            self.lib.ফাইলে_রাখো("আবার", path)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), sound)
        self.assertEqual(sorted(os.listdir(self.home)), before)
        for text, name in (("", path), ("হ্যালো", path + ".mp3"), ("ক" * 30000, path)):
            with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি):
                self.lib.ফাইলে_রাখো(text, name)

    def test_long_text_goes_in_parts_and_is_joined(self):
        ai.configure("openai", key="sk")
        self.srv.answer = {"choices": [{"message": {"audio": {"data": base64.b64encode(_wav_bytes()).decode()}}}]}
        path = os.path.join(self.home, "a.wav")
        text = "আমি ভাত খাই। " * 500
        self.lib.ফাইলে_রাখো(text, path)
        self.assertEqual(len(self.srv.seen), 2)
        with wave.open(path) as w:
            self.assertEqual(w.getnframes(), 200)
        pieces = self.lib._ভাগ(text, 100)
        self.assertEqual("".join(pieces), text)
        self.assertTrue(all(len(p) <= 100 for p in pieces))

    def test_paid_service_needs_a_saved_key(self):
        choose = self.lib._সেবা_খোঁজো
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "k"}):
            self.assertEqual(choose("", ("gemini", "openai")), "")
            self.assertEqual(choose("openai", ("gemini", "openai")), "openai")
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "k"}):
            self.assertEqual(choose("", ("groq", "openai")), "groq")
        ai.configure("openai", key="sk")
        self.assertEqual(choose("", ("groq", "openai")), "openai")
        ai.configure("ollama")  # নিজের কম্পিউটার বেছে নিলে বাইরে কিছু যায় না
        self.assertEqual(choose("", ("groq", "openai")), "")
        with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি):
            choose("ollama", ("gemini", "openai"))

    def test_listen(self):
        path = os.path.join(self.home, "r.wav")
        with open(path, "wb") as fh:
            fh.write(_wav_bytes())
        with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি) as caught:
            self.lib.শোনো(path)
        self.assertIn("console.groq.com", str(caught.exception))
        ai.configure("groq", key="gsk")
        self.srv.answer = {"text": "শুভ সকাল"}
        self.assertEqual(self.lib.শোনো(path), "শুভ সকাল")
        with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি):
            self.lib.শোনো(path + ".নেই.wav")

    def test_what_is_available(self):
        ai.configure("gemini", key="k")
        got = self.lib.আছে()
        self.assertEqual((got["বলতে_পারে"], got["বলার_সেবা"], got["শুনে_লিখতে_পারে"]), (True, "gemini", False))
        self.assertEqual(got["বাংলা_কণ্ঠ"], "")

    def test_record_length_is_checked(self):
        for seconds in (0, -1, 601):
            with self.assertRaises(self.lib.কণ্ঠ_ত্রুটি):
                self.lib.রেকর্ড(seconds)

    def test_text_is_never_part_of_the_command(self):
        secret = 'লেখা"; Remove-Item $env:USERPROFILE `n & calc'
        seen = []

        def fake(command, **kw):
            files = [kw["env"]["JOSNA_TTS_TEXT"]] if kw.get("env") else []
            content = [pathlib.Path(f).read_text(encoding="utf-8") for f in files]
            seen.append((command, kw.get("input"), content))
            return subprocess.CompletedProcess(command, 0, b"", b"")

        out = os.path.join(self.home, "o.wav")
        with mock.patch.object(subprocess, "run", fake):
            for engine in ("windows", "say", "espeak-ng", "spd-say"):
                self.lib._কম্পিউটারে_তৈরি(engine, "bn", secret, out)
        self.assertEqual(len(seen), 4)
        for command, data, content in seen:
            self.assertIsInstance(command, list)
            self.assertFalse(any(secret in part or "calc" in part for part in command), command)
        self.assertEqual(seen[0][2], [secret])
        self.assertEqual(seen[2][1], secret.encode("utf-8"))


_FAKE = r'''
import json, os, sys, time
request = sys.stdin.buffer.read().decode("utf-8")
with open(os.environ["FAKE_OUT"], "w", encoding="utf-8") as fh:
    json.dump({"args": sys.argv[1:], "stdin": request, "cwd": os.getcwd(),
               "safe": os.environ.get("NoDefaultCurrentDirectoryInExePath")}, fh)
mode = os.environ.get("FAKE_MODE", "ok")
def answer(code=0, **data):
    sys.stdout.buffer.write((json.dumps(dict({"type": "result"}, **data), ensure_ascii=False) + "\n").encode("utf-8"))
    sys.exit(code)
if mode == "hang":
    time.sleep(40)
if mode == "old":
    sys.stderr.write("error: unknown option '--restricted'\n")
    sys.exit(1)
if mode == "login":
    answer(1, subtype="success", is_error=True, result="Not logged in · Please run /login")
if mode == "turns":
    answer(1, subtype="error_max_turns", is_error=True)
if mode == "denied":
    answer(result="পড়লাম", is_error=False, permission_denials=[{"tool_name": "Edit"}])
answer(result="উত্তর: ঠিক আছে", is_error=False, subtype="success")
'''


class ClaudeCodeTest(unittest.TestCase):
    def setUp(self):
        self.lib = _library("ক্লড_কোড")
        self.dir = tempfile.mkdtemp(prefix="josna-claude-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.bin, self.project = os.path.join(self.dir, "bin"), os.path.join(self.dir, "project")
        os.mkdir(self.bin)
        os.mkdir(self.project)
        script = os.path.join(self.bin, "fake_claude.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(_FAKE)
        if os.name == "nt":
            with open(os.path.join(self.bin, "claude.cmd"), "w", encoding="mbcs") as fh:
                fh.write(f'@"{sys.executable}" "{script}" %*\n')
        else:
            path = os.path.join(self.bin, "claude")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
            os.chmod(path, 0o755)
        self.record = os.path.join(self.dir, "record.json")
        p = mock.patch.dict(os.environ, {"PATH": self.bin, "FAKE_OUT": self.record, "FAKE_MODE": "ok"})
        p.start()
        self.addCleanup(p.stop)

    def seen(self):
        with open(self.record, encoding="utf-8") as fh:
            return json.load(fh)

    def error(self, mode="ok", **kw):
        os.environ["FAKE_MODE"] = mode
        with self.assertRaises(self.lib.ক্লড_কোড_ত্রুটি) as caught:
            self.lib.জিজ্ঞেস_করো("কী?", ফোল্ডার=self.project, **kw)
        return str(caught.exception)

    def test_reading_is_the_default(self):
        question = 'এই প্রজেক্টটা কী করে? "--dangerously-skip-permissions" & echo'
        self.assertEqual(self.lib.জিজ্ঞেস_করো(question, ফোল্ডার=self.project), "উত্তর: ঠিক আছে")
        got = self.seen()
        self.assertEqual(got["stdin"], question)
        self.assertEqual(os.path.realpath(got["cwd"]), os.path.realpath(self.project))
        args = got["args"]
        self.assertEqual(args[:3], ["-p", "--output-format", "json"])
        self.assertIn("--restricted", args)
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
        self.assertEqual(args[args.index("--permission-mode") + 1], "dontAsk")
        self.assertFalse([a for a in args if "dangerously" in a or "bypass" in a.lower() or "প্রজেক্ট" in a])
        self.assertEqual(got["safe"], "1")
        self.lib.করাও("দেখো", ফোল্ডার=self.project)
        self.assertEqual(self.seen()["args"], args)

    def test_changing_files_needs_the_word(self):
        self.lib.করাও("লেখো", ফোল্ডার=self.project, অনুমতি="ফাইল_বদল", মডেল="sonnet")
        args = self.seen()["args"]
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep,Edit,Write")
        self.assertEqual(args[args.index("--permission-mode") + 1], "acceptEdits")
        self.assertEqual(args[-2:], ["--model", "sonnet"])
        for kw in ({"অনুমতি": "সব"}, {"মডেল": "a & calc"}):
            with self.assertRaises(self.lib.ক্লড_কোড_ত্রুটি):
                self.lib.করাও("লেখো", ফোল্ডার=self.project, **kw)

    def test_errors_are_in_bengali(self):
        self.assertIn("সাইন-ইন", self.error("login"))
        self.assertIn("claude update", self.error("old"))
        self.assertIn("ধাপের", self.error("turns"))
        os.environ["FAKE_MODE"] = "denied"
        self.assertIn("ফাইল_বদল", self.lib.জিজ্ঞেস_করো("কী?", ফোল্ডার=self.project))
        for bad in ({"ফোল্ডার": os.path.join(self.dir, "নেই")}, {"ফোল্ডার": self.project}):
            with self.assertRaises(self.lib.ক্লড_কোড_ত্রুটি):
                self.lib.জিজ্ঞেস_করো("কী?" if "নেই" in bad["ফোল্ডার"] else "  ", **bad)

    def test_not_installed(self):
        with mock.patch.dict(os.environ, {"PATH": self.project}):
            self.assertIn("claude.ai/install", self.error())
        # এখনকার ফোল্ডারে রাখা claude চালানো হয় না
        old = os.getcwd()
        os.chdir(self.bin)
        try:
            with mock.patch.dict(os.environ, {"PATH": os.pathsep.join([".", self.bin])}):
                self.assertIn("claude.ai/install", self.error())
        finally:
            os.chdir(old)

    def test_time_limit_stops_it(self):
        start = time.time()
        self.assertIn("থামানো", self.error("hang", সময়সীমা=2))
        self.assertLess(time.time() - start, 25)


if __name__ == "__main__":
    unittest.main()
