#!/bin/bash
# Start Virality Labs on the local machine only. The demo never requires a key.
set -eu
cd "$(dirname "$0")"
umask 077
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
PORT="${PORT:-8766}"
case $PORT in *[!0-9]*|'') echo 'Set PORT to a number.' >&2; exit 1;; esac
url="http://127.0.0.1:$PORT"
if curl -fsS --max-time 2 "$url/api/status" 2>/dev/null | grep -q '"devin_mode"'; then
    echo "Virality Labs is already running at $url"
    exit 0
fi
for tool in ffmpeg ffprobe; do
    command -v "$tool" >/dev/null || { echo "Install $tool before starting. See README.md." >&2; exit 1; }
done
if [ ! -s web/dist/index.html ]; then
    (cd web && npm ci --no-audit --no-fund && npm run build)
fi
mkdir -p .runtime
if [ -x "${VIRTUAL_ENV:-.venv}/bin/python" ]; then
    py="${VIRTUAL_ENV:-.venv}/bin/python"
else
    py=""
    for candidate in python3.14 python3.13 python3.12 python3; do
        if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys;assert sys.version_info>=(3,12)' >/dev/null 2>&1; then
            py="$candidate"
            break
        fi
    done
    [ -n "$py" ] || { echo 'Python 3.12+ is required. The release uses 3.14.' >&2; exit 1; }
    "$py" -m venv .venv
    py=.venv/bin/python
fi
if ! "$py" - <<'PY' 2>/dev/null
from pathlib import Path
from importlib.metadata import version
for spec in Path('requirements.txt').read_text().splitlines():
    name,want=spec.split('==')
    if version(name)!=want: raise SystemExit(1)
PY
then
    "$py" -m pip install -r requirements.txt
fi
if [ -s .runtime/ggml-tiny.bin ] && ! "$py" -c 'import pywhispercpp' >/dev/null 2>&1; then
    "$py" -m pip install pywhispercpp==1.5.1 || echo 'Optional speech extractor unavailable.'
fi
if [ "$(uname)" = Darwin ] && [ ! -x .runtime/ocr ] && command -v swiftc >/dev/null && xcode-select -p >/dev/null 2>&1; then
    swiftc -O lab/ocr.swift -o .runtime/ocr || echo 'Optional Apple Vision extractor unavailable.'
fi
echo "Virality Labs is starting at $url"
exec "$py" -m uvicorn lab.server:app --host 127.0.0.1 --port "$PORT"
