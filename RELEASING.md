# জোছনা প্রকাশ করা: PyPI আর VS Code Marketplace

প্রকাশ করলে যে কেউ এক লাইনে জোছনা ইনস্টল করতে পারবে:

```bash
pip install josna            # শুধু জোছনা
pip install "josna[all]"     # এআই, ডেটা, চ্যাট, Jupyter, এডিটরের সব সুবিধাসহ
```

আর VS Code এর Extensions এ "Josna" লিখে খুঁজলেই এক্সটেনশন পাওয়া যাবে।

> **লক্ষ করুন:** অ্যাকাউন্ট, পাসওয়ার্ড আর টোকেন আপনার নিজের। এগুলো কাউকে দেবেন না,
> কোনো ফাইলে রাখবেন না, আর git এ commit করবেন না।

## ধাপ ০: প্রকাশের আগে সব পরীক্ষা

জোছনার মূল ফোল্ডারে:

```bash
python -m unittest discover -s tests
python -m josna test tests
python -m josna check --strict examples josna/stdlib josna/lessons tests
node editors/vscode/test/run_panel_test.js
```

সব পাস করলে তবেই প্রকাশ করুন। প্রতিবার প্রকাশের আগে সংস্করণ বাড়ান:
- পাইথন প্যাকেজ: `josna/_version.py`
- এক্সটেনশন: `editors/vscode/package.json` এর `"version"`
- আর `CHANGELOG.md` এ কী বদলেছে লিখুন

## ধাপ ১: PyPI তে পাইথন প্যাকেজ

১. [pypi.org](https://pypi.org/account/register/) এ অ্যাকাউন্ট খুলুন, আর দুই-ধাপের যাচাই (2FA) চালু করুন।
২. **Account settings → API tokens → Add API token** থেকে একটি টোকেন বানান।
৩. প্যাকেজ বানান:

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
```

৪. প্রথমে পরীক্ষামূলক সার্ভারে দেখে নিতে চাইলে (ঐচ্ছিক): [test.pypi.org](https://test.pypi.org) এ আলাদা অ্যাকাউন্ট খুলে

```bash
python -m twine upload --repository testpypi dist/*
```

৫. আসল প্রকাশ:

```bash
python -m twine upload dist/*
```

username চাইলে লিখুন `__token__`, আর password এর জায়গায় টোকেনটি দিন।

৬. যাচাই: নতুন একটি ফোল্ডারে `pip install josna`, তারপর `josna --version` চালান।

## ধাপ ২: VS Code Marketplace এ এক্সটেনশন

১. [Azure DevOps](https://dev.azure.com) এ একটি organization বানান, তারপর
   **User settings → Personal access tokens → New Token** থেকে টোকেন বানান।
   Organization হিসেবে **All accessible organizations** আর Scopes এ **Marketplace → Manage** দিন।
২. [marketplace.visualstudio.com/manage](https://marketplace.visualstudio.com/manage) এ একটি **publisher** বানান।
   ধরুন তার নাম `josna-lang`।
৩. `editors/vscode/package.json` এ `"publisher": "josna"` এর জায়গায় নিজের publisher এর নাম দিন।
   আর `"repository"` এ নিজের GitHub রিপোজিটরির ঠিকানা যোগ করুন।
৪. প্রকাশ:

```bash
cd editors/vscode
npx @vscode/vsce login josna-lang
npx @vscode/vsce publish
```

`login` টোকেনটি চাইবে।

৫. **Open VSX** (VSCodium, Cursor এর মতো এডিটরের জন্য, ঐচ্ছিক):
   [open-vsx.org](https://open-vsx.org) এ টোকেন নিয়ে চালান `npx ovsx publish -p <টোকেন>`।

## ধাপ ৩: GitHub এ কোড রাখা

১. [git-scm.com](https://git-scm.com/download/win) থেকে Git ইনস্টল করুন।
২. জোছনার ফোল্ডারে:

```bash
git add .
git commit -m "জোছনা প্রথম প্রকাশ"
```

৩. [github.com](https://github.com/new) এ নতুন রিপোজিটরি বানিয়ে সেখানে দেখানো `git remote add` আর `git push` কমান্ড চালান।

এরপর থেকে প্রতিটি push এ `.github/workflows/ci.yml` নিজে থেকেই Windows, Linux আর macOS এ সব পরীক্ষা চালাবে।

`docs/` ফোল্ডারে জোছনার ওয়েবসাইট আছে: অনলাইন খেলার মাঠ আর শব্দকোষ।
GitHub Pages চালু করলে এটা সবার জন্য খোলা থাকবে।
চালু করতে: **Settings → Pages → Branch: main, ফোল্ডার: /docs**।
ওয়েবসাইট নতুন করে বানাতে চালান `python tools/build_site.py`।
