#!/usr/bin/env bash
# জোছনা প্রোগ্রামিং ভাষা — Linux আর macOS এর ইনস্টলার
#
#   জোছনার ফোল্ডার থেকে:   bash installer/install.sh
#   অথবা ইন্টারনেট থেকে:   curl -fsSL https://josna.pages.dev/install.sh | bash
#
# যা করে (Administrator/sudo লাগে না, সব কিছু আপনার নিজের ফোল্ডারে):
#   ১. পাইথন ৩.৯+ আছে কিনা দেখে
#   ২. ~/.local/share/josna/venv এ আলাদা পরিবেশে জোছনা বসায় (আপনার অন্য পাইথন লাইব্রেরিতে হাত দেয় না)
#   ৩. ~/.local/bin/josna কমান্ড বানায়
#   ৪. Linux: অ্যাপের তালিকায় "জোছনা এডিটর", .jn ফাইলের আইকন আর ডাবল-ক্লিক
#      macOS: ~/Applications এ "Josna Editor" অ্যাপ
#   ৫. VS Code থাকলে জোছনার এক্সটেনশন
#
# পরিবেশ চলক:  JOSNA_YES=1 (সব প্রশ্নে হ্যাঁ)   JOSNA_EXTRAS=ai,fast (বাড়তি লাইব্রেরি)
#              JOSNA_WHEEL_URL আর JOSNA_WHEEL_SHA256 (অন্য জায়গার প্যাকেজ, হ্যাশ মিলিয়ে)
# সরাতে:       bash installer/uninstall.sh
set -euo pipefail

say()  { printf '\033[1;33m•\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✓\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
yes_no() {
  [ "${JOSNA_YES:-}" = "1" ] && return 0
  [ -t 0 ] || return 1
  read -r -p "$1 [হ্যাঁ = y / না = n] " a
  case "$a" in y|Y|yes|হ্যাঁ|হ) return 0 ;; *) return 1 ;; esac
}

OS="$(uname -s)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/josna"
VENV="$APP/venv"
BIN="$HOME/.local/bin"
# `curl … | bash` দিলে BASH_SOURCE থাকে না। তখন SRC ফাঁকাই থাকে: এখনকার ফোল্ডারের পাশে কী আছে তা দেখা হয় না,
# নইলে সেখানে রাখা অন্য কারও pyproject.toml যাচাই করা প্যাকেজের বদলে বসে যেত
SELF="${BASH_SOURCE[0]:-}"
SRC=""
if [ -n "$SELF" ] && [ -f "$SELF" ]; then
  HERE="$(cd "$(dirname "$SELF")" && pwd)"
  if [ -f "$HERE/../pyproject.toml" ] && grep -q 'name = "josna"' "$HERE/../pyproject.toml"; then
    SRC="$(cd "$HERE/.." && pwd)"
  fi
fi

echo
echo "  🌙  জোছনা প্রোগ্রামিং ভাষা — ইনস্টল"
echo

# ─── ১. পাইথন ───
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -z "$PY" ]; then
  echo "পাইথন ৩.৯ বা নতুন পাওয়া যায়নি। আগে ইনস্টল করুন:"
  if [ "$OS" = "Darwin" ]; then
    echo "   brew install python        (অথবা https://www.python.org/downloads/ থেকে)"
  else
    echo "   Ubuntu/Debian:  sudo apt install python3 python3-venv"
    echo "   Fedora:         sudo dnf install python3"
    echo "   Arch:           sudo pacman -S python"
  fi
  exit 1
fi
ok "পাইথন: $("$PY" --version 2>&1)"
"$PY" -c 'import venv, ensurepip' 2>/dev/null || fail "পাইথনের venv নেই। Ubuntu/Debian এ চালান:  sudo apt install python3-venv"

# ─── ২. জোছনা বসানো ───
say "আলাদা পরিবেশ বানানো হচ্ছে: $VENV"
mkdir -p "$APP"
"$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --upgrade pip
EXTRAS=""
[ -n "${JOSNA_EXTRAS:-}" ] && EXTRAS="[${JOSNA_EXTRAS}]"
if [ -n "$SRC" ]; then
  say "এই ফোল্ডার থেকে জোছনা বসানো হচ্ছে: $SRC"
  "$VENV/bin/python" -m pip install --quiet "$SRC$EXTRAS"
else
  # ওয়েবসাইট থেকে নামানো install.sh এ এখানে জোছনার প্যাকেজের ঠিকানা বসানো থাকে (website/build.py)
  # আর সেই প্যাকেজের SHA-256 — নামানো ফাইল পথে বদলে গেলে বা নষ্ট হলে বসানো হয় না
  WHEEL="${JOSNA_WHEEL_URL:-https://josna.pages.dev/downloads/josna-1.2.0-py3-none-any.whl}"
  WHEEL_SHA="${JOSNA_WHEEL_SHA256:-c2c08837f8bef4c3bf79067143dc0ee4e4defa730edca5c582eed62524eb73bd}"
  case "$WHEEL" in
    __*) say "PyPI থেকে জোছনা নামানো হচ্ছে…"; "$VENV/bin/python" -m pip install --quiet "josna$EXTRAS" ;;
    *)
      say "জোছনা নামানো হচ্ছে: $WHEEL"
      case "$WHEEL_SHA" in
        __*|"")
          "$VENV/bin/python" -m pip install --quiet "josna$EXTRAS @ $WHEEL" ;;
        *)
          WHEEL_DIR="$(mktemp -d)"
          WHEEL_FILE="$WHEEL_DIR/${WHEEL##*/}"
          # curl/wget সিস্টেমের সার্টিফিকেট ব্যবহার করে; macOS এর python.org পাইথনে urllib প্রায়ই https
          # যাচাই করতে পারে না, তাই পাইথন দিয়ে নামানো শুধু শেষ উপায়
          if command -v curl >/dev/null 2>&1; then
            curl -fsSL -o "$WHEEL_FILE" "$WHEEL" || fail "প্যাকেজ নামানো যায়নি: $WHEEL"
          elif command -v wget >/dev/null 2>&1; then
            wget -q -O "$WHEEL_FILE" "$WHEEL" || fail "প্যাকেজ নামানো যায়নি: $WHEEL"
          else
            "$VENV/bin/python" -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' \
              "$WHEEL" "$WHEEL_FILE" || fail "প্যাকেজ নামানো যায়নি: $WHEEL"
          fi
          GOT_SHA="$("$VENV/bin/python" -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$WHEEL_FILE")"
          WANT_SHA="$(printf '%s' "$WHEEL_SHA" | tr 'A-F' 'a-f')"
          [ "$GOT_SHA" = "$WANT_SHA" ] || fail "নামানো প্যাকেজের SHA-256 মিলছে না — বসানো হলো না।"
          ok "প্যাকেজের SHA-256 মিলেছে"
          "$VENV/bin/python" -m pip install --quiet "$WHEEL_FILE$EXTRAS"
          rm -rf "$WHEEL_DIR"
          ;;
      esac
      ;;
  esac
fi
ok "জোছনা $("$VENV/bin/josna" --version | head -1)"

# ─── ৩. কমান্ড ───
mkdir -p "$BIN"
cat > "$BIN/josna" <<EOF
#!/bin/sh
exec "$VENV/bin/josna" "\$@"
EOF
chmod +x "$BIN/josna"
ok "কমান্ড: $BIN/josna"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *)
    RC="$HOME/.bashrc"; [ "${SHELL##*/}" = "zsh" ] && RC="$HOME/.zshrc"
    if yes_no "$BIN আপনার PATH এ নেই। $RC এ যোগ করব?"; then
      printf '\n# জোছনা\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$RC"
      ok "$RC এ যোগ হলো — নতুন টার্মিনাল খুললে josna চলবে"
    else
      say "নিজে যোগ করুন:  export PATH=\"\$HOME/.local/bin:\$PATH\""
    fi
    ;;
esac

# ─── ৪. অ্যাপের তালিকা, আইকন, .jn ফাইল ───
ICON_SRC="$("$VENV/bin/python" - <<'EOF'
import os, josna
base = os.path.dirname(os.path.dirname(josna.__file__))
for p in (os.path.join(base, "docs", "logo.png"), os.path.join(os.path.dirname(josna.__file__), "ide", "static", "logo.svg")):
    if os.path.isfile(p):
        print(p); break
EOF
)"
[ -z "$ICON_SRC" ] && [ -n "$SRC" ] && ICON_SRC="$SRC/docs/logo.png"

if [ "$OS" = "Linux" ]; then
  ICONS="$DATA/icons/hicolor/256x256/apps"; mkdir -p "$ICONS"
  if [ -n "$ICON_SRC" ] && [ -f "$ICON_SRC" ]; then
    cp "$ICON_SRC" "$ICONS/josna.${ICON_SRC##*.}"
  fi
  mkdir -p "$DATA/applications" "$DATA/mime/packages"
  cat > "$DATA/applications/josna-editor.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=জোছনা এডিটর
Name[en]=Josna Editor
Comment=বাংলায় কোড লিখুন, চালান, শিখুন
Exec=$BIN/josna ide %f
Icon=josna
Terminal=false
Categories=Development;Education;IDE;
MimeType=text/x-josna;
StartupNotify=true
EOF
  cat > "$DATA/applications/josna-run.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=জোছনা দিয়ে চালাও
Exec=$BIN/josna %f
Icon=josna
Terminal=true
NoDisplay=true
MimeType=text/x-josna;
EOF
  cat > "$DATA/mime/packages/josna.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="text/x-josna">
    <comment>জোছনা কোড</comment>
    <sub-class-of type="text/plain"/>
    <icon name="josna"/>
    <glob pattern="*.jn"/>
  </mime-type>
</mime-info>
EOF
  command -v update-mime-database >/dev/null && update-mime-database "$DATA/mime" >/dev/null 2>&1 || true
  command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" >/dev/null 2>&1 || true
  command -v xdg-mime >/dev/null && xdg-mime default josna-editor.desktop text/x-josna >/dev/null 2>&1 || true
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q "$DATA/icons/hicolor" >/dev/null 2>&1 || true
  ok "অ্যাপের তালিকায় \"জোছনা এডিটর\", আর .jn ফাইলের আইকন"
elif [ "$OS" = "Darwin" ]; then
  MAC_APP="$HOME/Applications/Josna Editor.app"
  mkdir -p "$MAC_APP/Contents/MacOS" "$MAC_APP/Contents/Resources"
  cat > "$MAC_APP/Contents/MacOS/josna-editor" <<EOF
#!/bin/sh
exec "$VENV/bin/josna" ide "\$@"
EOF
  chmod +x "$MAC_APP/Contents/MacOS/josna-editor"
  cat > "$MAC_APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Josna Editor</string>
  <key>CFBundleDisplayName</key><string>জোছনা এডিটর</string>
  <key>CFBundleIdentifier</key><string>dev.josna.editor</string>
  <key>CFBundleExecutable</key><string>josna-editor</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>josna.png</string>
  <key>LSUIElement</key><false/>
  <key>CFBundleDocumentTypes</key><array><dict>
    <key>CFBundleTypeName</key><string>Josna source</string>
    <key>CFBundleTypeExtensions</key><array><string>jn</string></array>
    <key>CFBundleTypeRole</key><string>Editor</string>
  </dict></array>
</dict></plist>
EOF
  [ -n "$ICON_SRC" ] && [ -f "$ICON_SRC" ] && cp "$ICON_SRC" "$MAC_APP/Contents/Resources/josna.png" || true
  ok "অ্যাপ: $MAC_APP  (Launchpad / Spotlight এ \"Josna\" লিখে খুঁজুন)"
fi

# ─── ৫. VS Code এক্সটেনশন ───
if command -v code >/dev/null 2>&1; then
  VSIX=""
  if [ -n "$SRC" ]; then  # ঠিক এই সংস্করণেরটাই, পাশে পড়ে থাকা পুরনোটা নয়
    EXT_VER="$(sed -n 's/^ *"version": *"\([0-9.]*\)".*/\1/p' "$SRC/editors/vscode/package.json" | head -1)"
    [ -f "$SRC/editors/josna-language-$EXT_VER.vsix" ] && VSIX="$SRC/editors/josna-language-$EXT_VER.vsix"
  fi
  if [ -n "$VSIX" ] && yes_no "VS Code এ জোছনার এক্সটেনশন বসাব?"; then
    code --install-extension "$VSIX" >/dev/null 2>&1 && ok "VS Code এক্সটেনশন বসানো হলো" || say "VS Code এক্সটেনশন বসানো যায়নি"
  fi
fi

echo
ok "সব হয়ে গেছে! চেষ্টা করুন:"
echo "     josna -c 'দেখাও(\"আসসালামু আলাইকুম!\")'"
echo "     josna ide          # জোছনা এডিটর"
echo "     josna শেখো         # ১৫টি পাঠ"
echo "     josna অনুশীলন      # ৩৫টি সমস্যা"
echo
