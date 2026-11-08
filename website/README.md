# জোছনার ডাউনলোড ওয়েবসাইট

ব্যবহারকারীরা এখান থেকে `JosnaSetup.exe` নামিয়ে জোছনা ইনস্টল করতে পারেন।

## ফোল্ডারে কী আছে

| ফাইল | কাজ |
|---|---|
| `index.html` | ওয়েবসাইটের পাতা। এটা নিজে লিখবেন না, `build.py` বানায় |
| `src/index.html` | পাতার আসল লেখা। কিছু বদলাতে হলে এখানে বদলান |
| `src/input.css` | রং আর সাজ (Tailwind CSS) |
| `assets/styles.css` | Tailwind থেকে বানানো চূড়ান্ত CSS |
| `assets/script.js` | কপি বোতাম, লাইট/ডার্ক থিম, মোবাইল মেনু |
| `downloads/JosnaSetup-*.exe` | ইনস্টলার, যেটা ব্যবহারকারীরা নামান |
| `_headers` | Cloudflare Pages এ .exe যেন সবসময় ডাউনলোড হয় |

## নতুন সংস্করণে হালনাগাদ

জোছনার মূল ফোল্ডারে চালান:

```bash
python tools/build_installer.py
python website/build.py
```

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

### GitHub Pages

রিপোজিটরির **Settings → Pages** এ যান। Branch দিন `main`। ফোল্ডার হিসেবে GitHub Pages শুধু `/` বা `/docs` নেয়, তাই এই ফোল্ডারের জন্য GitHub Actions দিয়ে প্রকাশ করতে হবে। সহজ পথ হলো Cloudflare Pages।

## মনে রাখবেন

- **Windows এর সতর্কতা:** `.exe` টা এখনও ডিজিটাল স্বাক্ষর (code signing) করা নয়। তাই কিছু কম্পিউটারে Windows "protected your PC" দেখায়, আর পাতায় **More info → Run anyway** চাপতে বলা আছে। পুরোপুরি দূর করতে code-signing সার্টিফিকেট লাগে।
- **SHA-256:** যতবার `.exe` বদলাবেন, `build.py` আবার চালাবেন। তাহলে পাতার SHA-256 নতুন ফাইলের সাথে মিলবে।
