"""VS Code টার্মিনালে জোছনা চালায়: terminal.js এটাকে সরাসরি (কোনো শেল ছাড়া) চালু করে।

প্রোগ্রাম শেষ হলেই টার্মিনাল বন্ধ হয়ে যেত, আউটপুট পড়া যেত না — তাই শেষে Enter এর অপেক্ষা।
"""
import subprocess
import sys

try:
    code = subprocess.call([sys.executable] + sys.argv[1:])
except KeyboardInterrupt:
    code = 130
try:
    input(f"\n── শেষ (কোড {code})। বন্ধ করতে Enter চাপুন ──")
except (EOFError, KeyboardInterrupt):
    pass
sys.exit(code)
