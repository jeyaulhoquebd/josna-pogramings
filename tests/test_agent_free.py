"""Claude ছাড়া অন্য সেবায় এজেন্ট: টুল ডাকার চক্র, ভুল আর্গুমেন্ট, অচেনা টুল, ধাপের সীমা — নকল সার্ভার দিয়ে।"""

import contextlib
import io
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from josna import ai_providers as ai  # noqa: E402
from josna import run_source  # noqa: E402
from tests.test_ai_providers import AIBase, _Handler  # noqa: E402


class _Queue(_Handler):
    """প্রতিটি অনুরোধে তালিকার পরের উত্তরটি (ফুরিয়ে গেলে শেষেরটি)।"""

    def do_POST(self):
        queue = self.server.queue
        code, data = queue.pop(0) if len(queue) > 1 else queue[0]
        self.server.reply = (code, "application/json", json.dumps(data, ensure_ascii=False).encode("utf-8"), {})
        self._reply()


def _calls(*calls, **message):
    message["tool_calls"] = [dict({"type": "function", "function": {"name": name, "arguments": arguments}},
                                  **({"id": ident} if ident else {})) for ident, name, arguments in calls]
    return 200, {"choices": [{"message": dict({"role": "assistant", "content": None}, **message),
                              "finish_reason": "tool_calls"}]}


def _text(text, finish="stop"):
    return 200, {"choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": finish}]}


_PROGRAM = '''আমদানি এজেন্ট
এ = এজেন্ট.এজেন্ট('হিসাবরক্ষক'{extra})
@এ.টুল
কাজ দাম_বলো(পণ্য: লেখা) -> লেখা:
    """দাম বলে।"""
    ফেরত লেখা({{'চাল': ৬৫, 'ডাল': ১৪০}}[পণ্য])
'''


class _Base(AIBase):
    def setUp(self):
        super().setUp()
        self.point("gemini")
        self.srv.RequestHandlerClass = _Queue
        self.srv.queue = [_text("ঠিক আছে")]

    def run_josna(self, code, extra=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ns = run_source(_PROGRAM.format(extra=extra) + code, "<পরীক্ষা>")
        return ns, out.getvalue()

    def bodies(self):
        return [b for _, _, b in self.srv.seen]


class FreeAgentTest(_Base):
    def setUp(self):
        super().setUp()
        ai.configure("gemini", key="AIza")
        # anthropic প্যাকেজ না থাকলেও চলতে হবে
        p = mock.patch.dict(sys.modules, {"anthropic": None})
        p.start()
        self.addCleanup(p.stop)

    def test_several_rounds(self):
        name = self.tool_name()  # টুলের নাম ASCII হয়ে যায়, তাই প্রথম অনুরোধ থেকে জেনে নেওয়া
        extra = {"extra_content": {"google": {"thought_signature": "sig"}}}
        first = _calls(("c1", name, '{"পণ্য": "চাল"}'))
        first[1]["choices"][0]["message"]["tool_calls"][0].update(extra)
        self.srv.queue = [first, _calls((None, name, '{"পণ্য": "ডাল"}')), _text("মোট ২০৫"), _text("আবার")]
        self.srv.seen.clear()
        ns, out = self.run_josna("এক = এ.জিজ্ঞেস_করো('চাল আর ডালের দাম?')\nদুই = এ.জিজ্ঞেস_করো('আবার?')\n")
        self.assertEqual((ns["এক"], ns["দুই"]), ("মোট ২০৫", "আবার"))
        self.assertIn("🔧 দাম_বলো(পণ্য='চাল') → ৬৫", out)
        self.assertIn("🔧 দাম_বলো(পণ্য='ডাল') → ১৪০", out)
        sent = self.bodies()
        tool = sent[0]["tools"][0]["function"]
        self.assertEqual((tool["name"], tool["description"], tool["parameters"]["required"]), (name, "দাম_বলো: দাম বলে।", ["পণ্য"]))
        self.assertEqual([m["role"] for m in sent[2]["messages"]],
                         ["system", "user", "assistant", "tool", "assistant", "tool"])
        self.assertEqual(sent[1]["messages"][2]["tool_calls"][0]["extra_content"], extra["extra_content"])
        self.assertEqual(sent[1]["messages"][3], {"role": "tool", "tool_call_id": "c1", "content": "65"})
        made = sent[2]["messages"][4]["tool_calls"][0]["id"]  # সেবা id না দিলে নিজে বানানো হয়
        self.assertEqual(sent[2]["messages"][5]["tool_call_id"], made)
        self.assertEqual([m["role"] for m in sent[3]["messages"]][-2:], ["assistant", "user"])
        self.assertEqual(len(sent[3]["messages"]), 8)

    def tool_name(self):
        self.run_josna("এ.জিজ্ঞেস_করো('x', মনে_রাখো=মিথ্যা)\n")
        return self.bodies()[-1]["tools"][0]["function"]["name"]

    def test_mistakes_are_reported_to_the_model(self):
        name = self.tool_name()  # টুলের নাম ASCII হয়ে যায়, তাই প্রথম অনুরোধ থেকে জেনে নেওয়া
        self.srv.queue = [_calls(("a", name, "{ভাঙা"), ("b", name, "[1]"), ("c", "delete_all", "{}"),
                                 ("d", name, '{"অন্য": 1}'), ("e", name, '{"পণ্য": "সোনা"}')), _text("বুঝেছি")]
        self.srv.seen.clear()
        ns, _ = self.run_josna("ফল = এ.জিজ্ঞেস_করো('?')\n")
        self.assertEqual(ns["ফল"], "বুঝেছি")
        results = {m["tool_call_id"]: m["content"] for m in self.bodies()[1]["messages"] if m["role"] == "tool"}
        self.assertIn("JSON", results["a"])
        self.assertIn("JSON", results["b"])
        self.assertIn("কোনো টুল নেই", results["c"])
        self.assertIn("TypeError", results["d"])
        self.assertIn("KeyError", results["e"])

    def test_step_limit_keeps_history_clean(self):
        name = self.tool_name()  # টুলের নাম ASCII হয়ে যায়, তাই প্রথম অনুরোধ থেকে জেনে নেওয়া
        self.srv.queue = [_calls(("a", name, '{"পণ্য": "চাল"}'))]
        self.srv.seen.clear()
        ns, _ = self.run_josna("ফল = এ.জিজ্ঞেস_করো('?')\nইতি = এ.ইতিহাস\n", extra=", সর্বোচ্চ_ধাপ=৩, দেখাবে=মিথ্যা")
        self.assertIn("ধাপেও কাজ শেষ হয়নি", ns["ফল"])
        self.assertEqual((len(self.srv.seen), ns["ইতি"]), (3, []))

    def test_cut_off_answer_and_thinking(self):
        self.srv.queue = [_text("<think>ভাবছি</think>অর্ধেক", finish="length")]
        ns, _ = self.run_josna("ফল = এ.জিজ্ঞেস_করো('?')\n")
        self.assertTrue(ns["ফল"].startswith("অর্ধেক"))
        self.assertIn(ai.CUT, ns["ফল"])

    def test_model_without_tools(self):
        self.srv.queue = [(400, {"error": {"message": "this model does not support tools"}})]
        with self.assertRaises(Exception) as caught:
            self.run_josna("এ.জিজ্ঞেস_করো('?')\n")
        self.assertIn("টুল", str(caught.exception))
        self.assertEqual(type(caught.exception).__name__, "চ্যাট_ত্রুটি")

    def test_named_service_and_model(self):
        self.point("groq")
        ai.configure("groq", key="gsk")
        ai.configure("gemini")
        self.run_josna("এ.জিজ্ঞেস_করো('?')\n", extra=", সেবা='groq', মডেল='m9'")
        self.assertEqual(self.bodies()[-1]["model"], "m9")
        self.assertEqual(self.srv.seen[-1][1]["Authorization"], "Bearer gsk")


class ChoiceTest(_Base):
    def test_only_a_claude_key_behaves_as_before(self):
        made = []

        def create(**kw):
            made.append(kw)
            return types.SimpleNamespace(stop_reason="end_turn",
                                         content=[types.SimpleNamespace(type="text", text="Claude বলছি")])

        fake = types.ModuleType("anthropic")
        fake.Anthropic = lambda **kw: types.SimpleNamespace(
            beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=create)))
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant"}), \
                mock.patch.dict(sys.modules, {"anthropic": fake}):
            ns, _ = self.run_josna("ফল = এ.জিজ্ঞেস_করো('কে?')\n")
        self.assertEqual(ns["ফল"], "Claude বলছি")
        self.assertEqual((made[0]["model"], made[0]["fallbacks"]), ("claude-opus-5-5", "default"))
        self.assertEqual(self.srv.seen, [])

    def test_no_key_at_all(self):
        with self.assertRaises(Exception) as caught:
            self.run_josna("এ.জিজ্ঞেস_করো('?')\n")
        self.assertIn("চাবি", str(caught.exception))
        self.assertEqual(self.srv.seen, [])


if __name__ == "__main__":
    unittest.main()
