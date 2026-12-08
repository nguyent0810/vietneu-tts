#!/usr/bin/env bash
# Tìm ảnh Wikimedia Commons theo từ khoá trên máy phụ (không cần khoá API).
#   fetch_media.sh <topic> "từ khoá 1" "từ khoá 2" ...
# Kết quả: ~/media/<topic>/ (commons.json + bảng ảnh). Pexels: đặt PEXELS_API_KEY trong ~/ops/env (không đưa vào repo).
set -euo pipefail
topic="$1"; shift
[ -f "$HOME/ops/env" ] && . "$HOME/ops/env"
cd "$HOME/vietneu-tts/creator_v2"
"$HOME/ops/venv/bin/python" motion/long/commons_find.py "$topic" "$@"
mkdir -p "$HOME/media/$topic"
cp -a "output/long/$topic/." "$HOME/media/$topic/"
echo "xong: ~/media/$topic"
