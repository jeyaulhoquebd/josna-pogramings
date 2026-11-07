# জোছনায় অবদান রাখা

## শুরু করা

```bash
pip install -e .
```

```bash
python -m unittest discover -s tests -v
```

## কোথায় কী বদলাবেন

| কী করতে চান | কোন ফাইল |
|---|---|
| নতুন কিওয়ার্ড বা মেথডের বাংলা নাম | [josna/keywords.py](josna/keywords.py) |
| নতুন বাংলা বিল্ট-ইন ফাংশন | [josna/builtins_bn.py](josna/builtins_bn.py) |
| ত্রুটি-বার্তার অনুবাদ | [josna/errors.py](josna/errors.py) |
| নতুন বাংলা লাইব্রেরি | `josna/stdlib/নাম.jn` (জোছনাতেই লিখুন) |
| VS Code হাইলাইটিং বা স্নিপেট | [editors/vscode](editors/vscode) |

## নিয়ম

1. **লাইন নম্বর বদলাবেন না:** ট্রান্সপাইলার কখনও নতুন লাইন যোগ বা বাদ দেবে না। এর ওপরেই ত্রুটির সঠিক লাইন নম্বর দেখানো নির্ভর করে।
2. **নামের সংঘাত এড়ান:** নতুন কিওয়ার্ড, উপনাম (alias) আর বিল্ট-ইনের নাম একে অপরের সাথে মিলবে না। `test_no_name_overlap` পরীক্ষাটা এটা যাচাই করে।
3. **ব্যবহারকারীর নাম ভাঙবেন না:** সাধারণ বাংলা শব্দকে কিওয়ার্ড বানানোর আগে ভাবুন। কিওয়ার্ড হয়ে গেলে ব্যবহারকারী সেই শব্দটা আর চলকের নাম হিসেবে ব্যবহার করতে পারবেন না।
4. **প্রতিটি পরিবর্তনে পরীক্ষা যোগ করুন:** পাইথনে [tests/test_josna.py](tests/test_josna.py) এ, অথবা জোছনায় [tests/test_stdlib.jn](tests/test_stdlib.jn) এ।
5. **কোড জমা দেওয়ার আগে চালান:**
   ```bash
   python -m josna check --strict examples josna/stdlib
   ```

## নতুন সংস্করণ প্রকাশ

1. [josna/_version.py](josna/_version.py) আর [editors/vscode/package.json](editors/vscode/package.json) এ সংস্করণ নম্বর বাড়ান।
2. [CHANGELOG.md](CHANGELOG.md) হালনাগাদ করুন।
3. `python -m build` দিয়ে প্যাকেজ বানান, তারপর `twine upload dist/*` দিয়ে PyPI তে প্রকাশ করুন।
