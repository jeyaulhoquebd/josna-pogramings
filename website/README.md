# জোছনার ডাউনলোড ওয়েবসাইট

ব্যবহারকারীরা এখান থেকে `JosnaSetup.exe` নামিয়ে জোছনা ইনস্টল করতে পারেন।

## ফোল্ডারে কী আছে

| ফাইল | কাজ |
|---|---|
| `index.html` | ওয়েবসাইটের পাতা। এটা নিজে লিখবেন না, `build.py` বানায় |
| `src/index.html` | পাতার আসল লেখা। কিছু বদলাতে হলে এখানে বদলান |
| `src/input.css` | রং আর সাজ (Tailwind CSS) |
| `assets/extra.css` | হাতে লেখা বাড়তি সাজ। Tailwind ছাড়াই খাটে |
| `assets/styles.css` | Tailwind থেকে বানানো চূড়ান্ত CSS |
| `assets/script.js` | কপি বোতাম, লাইট/ডার্ক থিম, মোবাইল মেনু |
| `assets/editor.js` | "এখনই চেষ্টা করুন" এর কোড লেখার জানালা: সাজেশন, লাল দাগে ভুল, চালানো। `build.py` বানায় |
| `assets/josna-words.js` | সাজেশনের শব্দকোষ। পাতার সাথেই আসে। `build.py` বানায় |
| `assets/josna-files.js` | ব্রাউজারে জোছনা চালানোর ফাইল। শুধু কোড চালানোর সময় আসে। `build.py` বানায় |
| `src/editor-shell.js` | ৭টি উদাহরণ, "বদলে দেখুন" ঘর, লাইন ধরে ব্যাখ্যা আর চ্যালেঞ্জ। নতুন উদাহরণ যোগ করতে `EXAMPLES` এ লিখুন |
| `book.html` | বই "এআই এর যুগে জোছনা প্রোগ্রামিং" অনলাইনে পড়ার পাতা। `build.py` বানায় `src/book.html` থেকে |
| `assets/reader.js` | বই পড়ার পাতার কাজ: পাতা আনা, canvas এ আঁকা, সূচিপত্র, জুম, আগের জায়গা মনে রাখা, কপি/সেভ/ছাপা বন্ধ |
| `assets/book-data.js`, `book/<ছাপ>/pNNN.js` | বইয়ের পাতা, সাংকেতিক অবস্থায়। `build.py` বানায় `book/out` এর PDF থেকে; PDF নিজে সাইটে যায় না |
| `downloads/JosnaSetup-*.exe` | ইনস্টলার, যেটা ব্যবহারকারীরা নামান |
| `_headers` | Cloudflare Pages এর হেডার: কয়েকটি সুরক্ষা, আর .exe যেন সবসময় ডাউনলোড হয় |
| `src/share.html`, `assets/share.js` | "প্যাকেজ ও প্রজেক্ট" পাতা: `packages/index.json` আর `projects/index.json` দেখায় |
| `src/learn.html` | শেখার পাতা। কোর্স আর আইসিটির রূপরেখা আসে `josna/course.json` ও `josna/ict.json` থেকে |
| `assets/blocks.js`, `assets/blocks.css` | খেলার মাঠের ব্লক। `build.py` কপি করে `josna/ide/static/` থেকে, এখানে বদলাবেন না |
| `uninstall.sh` | `build.py` কপি করে `installer/uninstall.sh` থেকে |
| `src/release.json` | পাতায় যে ইনস্টলারের তথ্য আছে। `build.py` লেখে, হাতে বদলাবেন না |
| `src/i18n/{en,hi,es}.json` | অনুবাদ। কোনো চাবি বাদ পড়লে বিল্ড থেমে যায় |

## নতুন সংস্করণে হালনাগাদ

জোছনার মূল ফোল্ডারে চালান:

```bash
python tools/build_installer.py
python website/build.py
```

ইনস্টলার, wheel আর `downloads/` ছাড়া শুধু পাতা দেখতে (প্রিভিউ):

```bash
python website/build.py --no-installer
python website/build.py --no-installer --installer পথ/JosnaSetup-1.2.0.exe
```

দ্বিতীয় কমান্ডে মাপ আর SHA-256 দেওয়া ফাইলটি থেকে নেওয়া হয়। `installer/dist` এ এখনকার সংস্করণের
ইনস্টলার থাকলে `--installer` না দিলেও সেটিই ধরা হয়। প্রিভিউ বিল্ডে wheel বানানো হয় না, Tailwind
জমা না থাকলে আগের `styles.css` থাকে। তাই প্রকাশের আগে পুরো বিল্ড চালান।

`build.py` এর দুটি সুইচ:
- `MARKET = False`: VS Code Marketplace এ এখনকার এক্সটেনশন উঠলে `True` করুন। তার আগে পাতা থেকে `.vsix` ফাইলটি নামে।
- `PYPI = False`: PyPI তে প্রকাশ হলে `True` করুন, তখন পাতায় `pip install "josna[ai,fast]"` দেখাবে।
- `APK = False`: সই করা APK আসল ফোনে পরীক্ষা করে `downloads/josna-<সংস্করণ>.apk` রাখলে `True` করুন।

`build.py` যা করে:
- নতুন `.exe` টা `downloads/` এ রাখে, আর পুরনোটা মুছে দেয়।
- সংস্করণ, মাপ, তারিখ আর SHA-256 (নিরাপত্তা যাচাইয়ের সংখ্যা) পাতায় বসায়।
- Tailwind দিয়ে CSS নতুন করে বানায়। এর জন্য Node.js লাগে।

## অনলাইনে প্রকাশ

পুরো `website` ফোল্ডারটিই একটি স্ট্যাটিক ওয়েবসাইট। কোনো সার্ভার লাগে না।

### Cloudflare Pages (বিনামূল্যে, `*.pages.dev` ঠিকানা)

1. [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages → Create → Pages → Upload assets** এ যান।
2. প্রোজেক্টের নাম দিন, যেমন `josna`। ঠিকানা হবে `josna.pages.dev`।
3. `website` ফোল্ডারটি টেনে এনে ছেড়ে দিন, তারপর **Deploy** চাপুন।

পরে হালনাগাদ করতে একই প্রোজেক্টে **Create new deployment** দিয়ে আবার ফোল্ডারটি তুলুন।
টার্মিনাল থেকে করতে চাইলে চালান:

```bash
npx wrangler pages deploy website --project-name josna
```


## মনে রাখবেন

- **বই:** বই বদলালে আগে `python book/build_book.py`, তারপর `python website/build.py`। পাতাগুলো ছবি করে XOR দিয়ে সাংকেতিক করা হয়, তাই ফাইল সরাসরি খুললে বা নামালে কিছু পড়া যায় না; ডান-ক্লিক, লেখা বাছাই, Ctrl+S/P/C আর ছাপাও বন্ধ। তবে ব্রাউজারে যা দেখা যায় তার স্ক্রিনশট নেওয়া ১০০% আটকানোর কোনো উপায় ওয়েবে নেই — এটা শুধু সাধারণ ব্যবহারকারীকে আটকায়।

- **এখনই চেষ্টা করুন:** এই অংশে কোড চলে ব্যবহারকারীর ব্রাউজারেই, Pyodide দিয়ে, তাই কোনো সার্ভার লাগে না। জানালাটি চোখে পড়লে তবেই ব্রাউজার প্রায় ১০ MB এর পাইথন নামায়, পাতা খোলার সাথে সাথে নয়। সাজেশন ইন্টারনেট ছাড়াই কাজ করে।

- **Windows এর সতর্কতা:** `.exe` টা এখনও ডিজিটাল স্বাক্ষর (code signing) করা নয়। তাই কিছু কম্পিউটারে Windows "protected your PC" দেখায়, আর পাতায় **More info → Run anyway** চাপতে বলা আছে। পুরোপুরি দূর করতে code-signing সার্টিফিকেট লাগে।
- **SHA-256:** যতবার `.exe` বদলাবেন, `build.py` আবার চালাবেন। তাহলে পাতার SHA-256 নতুন ফাইলের সাথে মিলবে।
