"""`josna build` এ তৈরি পাইথন ফাইলের প্রথমে `import josna.auto` থাকে।

এটা বাংলা বিল্ট-ইন (দেখাও, দৈর্ঘ্য ...), .jn আমদানি আর জোছনার
স্ট্যান্ডার্ড লাইব্রেরি চালু করে।
"""

from .runtime import setup

setup()
