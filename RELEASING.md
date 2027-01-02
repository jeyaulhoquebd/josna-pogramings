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

## স্বয়ংক্রিয় প্রকাশ: GitHub থেকে PyPI (Trusted Publishing)

`.github/workflows/release.yml` তৈরি আছে। একবার সেটআপ করলে আর কোনো টোকেন লাগে না:

১. pypi.org এ লগইন করে **Your projects → Publishing → Add a new pending publisher** এ দিন:
   রিপোজিটরির মালিক ও নাম, workflow `release.yml`, environment `pypi`।
২. GitHub রিপোজিটরির **Settings → Environments** এ `pypi` নামে একটা environment বানান।
৩. তারপর প্রতিবার: `josna/_version.py` এ সংস্করণ বাড়িয়ে commit করুন, আর

```bash
git tag v0.9.0
git push --tags
```

workflow নিজেই প্যাকেজ বানায়, ট্যাগ আর সংস্করণ মেলে কিনা দেখে, তারপর PyPI তে তোলে।

## Windows ইনস্টলারে ডিজিটাল স্বাক্ষর

স্বাক্ষর না থাকলে নতুন কম্পিউটারে "Windows protected your PC" দেখায়। স্বাক্ষরের জন্য
একটি কোড-সাইনিং সার্টিফিকেট লাগে (এটা আপনাকেই নিতে হবে; কিছু উপায়):

- **SignPath Foundation:** ওপেন সোর্স প্রকল্পের জন্য বিনামূল্যে।
- **Azure Trusted Signing:** মাসে অল্প খরচে, যাচাই করা পরিচয় লাগে।
- যেকোনো সার্টিফিকেট বিক্রেতার OV/EV কোড-সাইনিং সার্টিফিকেট।

সার্টিফিকেট পেলে `python tools/build_installer.py` চালানোর আগে পরিবেশ চলকে বলে দিন — বাকিটা নিজে হয়:

```powershell
$env:JOSNA_SIGN_PFX = "C:\certs\josna.pfx"; $env:JOSNA_SIGN_PASSWORD = "…"   # .pfx ফাইল হলে
$env:JOSNA_SIGN_THUMBPRINT = "…"                                                 # Windows এর সার্টিফিকেট-ভাণ্ডারে থাকলে
$env:JOSNA_SIGN_COMMAND = "নিজের কমান্ড {file}"                                  # Azure/SignPath এর নিজের টুল হলে
```

`signtool.exe` আসে Windows SDK এর সাথে। পাসওয়ার্ড কখনও ফাইলে বা git এ রাখবেন না।

## জোছনার প্যাকেজ-তালিকা

`josna install <নাম>` পড়ে `https://josna.pages.dev/packages/index.json`। নতুন প্যাকেজ যোগ করতে
[website/packages/README.md](website/packages/README.md) দেখুন, তারপর ওয়েবসাইট আবার তুলুন।

## VS Code Marketplace এ এক্সটেনশন হালনাগাদ

Marketplace এ নতুন সংস্করণ না ওঠা পর্যন্ত ওয়েবসাইট থেকে .vsix নামে। ওঠার পরে `website/build.py` এ `MARKET = True` করুন।
তখন ব্যবহারকারীরা Marketplace থেকে বসায়:
https://marketplace.visualstudio.com/items?itemName=josna.josna-language

নতুন সংস্করণ তুলতে (publisher `josna` এর Personal Access Token লাগে — এটা আপনার নিজের, কাউকে দেবেন না):

```bash
cd editors/vscode
npx @vscode/vsce login josna          # একবারই; টোকেন চাইবে
npx @vscode/vsce publish              # package.json এর version তুলে দেয়
```

অথবা https://marketplace.visualstudio.com/manage এ গিয়ে `editors/josna-language-<সংস্করণ>.vsix` হাতে তুলে দিন।
