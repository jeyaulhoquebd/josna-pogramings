/** জোছনা ডাউনলোড ওয়েবসাইটের Tailwind সেটিং।
 *  রংগুলো CSS চলক (src/input.css) থেকে আসে, তাই লাইট আর ডার্ক দুই থিমেই কাজ করে। */
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

module.exports = {
  content: ["./src/**/*.html", "./src/**/*.js", "./assets/script.js"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        page: token("page"),
        surface: token("surface"),
        ink: token("ink"),
        muted: token("muted"),
        line: token("line"),
        night: token("night"),
        "night-ink": token("night-ink"),
        "night-muted": token("night-muted"),
        moon: token("moon"),
        accent: token("accent"),
        "accent-ink": token("accent-ink"),
        "accent-soft": token("accent-soft"),
        code: token("code"),
        ok: token("ok"),
      },
      fontFamily: {
        display: ['"Tiro Bangla"', '"Nirmala UI"', '"Noto Serif Bengali"', "serif"],
        body: ['"Hind Siliguri"', '"Nirmala UI"', '"Noto Sans Bengali"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', '"Hind Siliguri"', '"Nirmala UI"', "ui-monospace", "monospace"],
      },
      maxWidth: { page: "72rem" },
    },
  },
  plugins: [],
};
