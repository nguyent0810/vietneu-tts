#!/usr/bin/env bash
# Classify a render log. Exit codes: transient=0, deterministic=1, other=2, disk=3.
set -u
if [ "${1:-}" != classify ] || [ "$#" -ne 2 ] || [ ! -f "$2" ]; then
  echo "usage: $0 classify <log>" >&2
  exit 64
fi
log=$2
if grep -Eqi 'Low disk|đĩa không đủ chỗ|disk_shortfall|no space left on device|disk full' "$log"; then
  echo disk; exit 3
fi
if grep -Eqi 'HyperFramesError|trùng hệt|media local phải|không thấy file|vừa có ảnh vừa nằm trong sơ đồ' "$log"; then
  echo deterministic; exit 1
fi
if grep -Eqi 'TTS từng câu lỗi|TTS hỏng|render lỗi:|chương [^ ]+ lỗi:|nối chương lỗi|Pexels Long|timeout|timed out' "$log"; then
  echo transient; exit 0
fi
echo other
exit 2
