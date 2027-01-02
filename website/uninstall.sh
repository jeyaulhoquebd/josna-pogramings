#!/usr/bin/env bash
# জোছনা সরানো (Linux / macOS)। আপনার নিজের .jn ফাইল আর পাইথন থেকে যায়।
#   bash installer/uninstall.sh            জোছনা সরাও
#   bash installer/uninstall.sh --সব        ~/.josna (অনুশীলনের অগ্রগতি, প্যাকেজ, এআই চাবি) ও সরাও
set -eu
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$DATA/josna"
rm -f "$HOME/.local/bin/josna"
rm -f "$DATA/applications/josna-editor.desktop" "$DATA/applications/josna-run.desktop" "$DATA/mime/packages/josna.xml"
rm -f "$DATA"/icons/hicolor/256x256/apps/josna.png "$DATA"/icons/hicolor/256x256/apps/josna.svg
command -v update-mime-database >/dev/null && update-mime-database "$DATA/mime" >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" >/dev/null 2>&1 || true
[ "$(uname -s)" = "Darwin" ] && rm -rf "$HOME/Applications/Josna Editor.app"
case "${1:-}" in --সব|--all) rm -rf "$HOME/.josna" ;; esac
echo "✓ জোছনা সরানো হলো। (~/.bashrc বা ~/.zshrc এ PATH এর লাইনটি থাকলে নিজে মুছে দিতে পারেন।)"
