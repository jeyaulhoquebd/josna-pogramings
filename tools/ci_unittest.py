"""CI তে ইউনিট টেস্ট: সাধারণ unittest ই, সাথে ব্যর্থ টেস্টগুলো GitHub এর সারাংশে (annotation)।

লগ পড়তে GitHub এ সাইন-ইন লাগে, কিন্তু সারাংশ সবাই দেখতে পায় — তাই কোন পাইথনে কী ভেঙেছে এক নজরে বোঝা যায়।
চালাতে (রিপোর মূল ফোল্ডার থেকে):  python tools/ci_unittest.py
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 9  # GitHub একটি ধাপে ১০টির বেশি দেখায় না


def escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, ROOT)
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
    bad = result.errors + result.failures + [(t, "ব্যর্থ হওয়ার কথা ছিল, কিন্তু সফল") for t in result.unexpectedSuccesses]
    if os.environ.get("GITHUB_ACTIONS"):
        sys.stderr.flush()
        for test, trace in bad[:LIMIT]:
            title = escape(str(getattr(test, "id", lambda: test)())).replace(":", "%3A").replace(",", "%2C")
            print(f"::error title={title}::{escape(trace[-1500:])}")
        if len(bad) > LIMIT:
            print(f"::error::আরও {len(bad) - LIMIT}টি: " + escape(", ".join(str(t) for t, _ in bad[LIMIT:])[:1500]))
        sys.stdout.flush()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
