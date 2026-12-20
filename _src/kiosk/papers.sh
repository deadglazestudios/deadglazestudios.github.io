#!/bin/sh
# Снимает papers.html в $1 (PNG с прозрачностью)
D=$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")
"${CHROME:-C:/Program Files/Google/Chrome/Application/chrome.exe}" --headless=new --user-data-dir="$(cygpath -m "$1").profile" --no-first-run --hide-scrollbars --allow-file-access-from-files --force-device-scale-factor=1 --window-size=4096,2048 --default-background-color=00000000 --screenshot="$(cygpath -m "$1")" "file:///$D/papers.html"
