#!/bin/bash
# Kiểm bố cục spec VSD TRƯỚC khi xếp hàng render (Lead 16/11, workflow (a)).
# Dựng job (không render) + hyperframes check đúng mốc studio --qa dùng, in lỗi layout/contrast.
# Dùng: pipelines/vsd/check_layout.sh <spec_id>...   (spec ở output/cl_staging/vsd/specs/)
# Mỗi mục in: "<id> OK" | "<id> ERR n" + dòng lỗi | "<id> RUNTIME_FAIL ..." (trình duyệt không mở: CHƯA đo, không phải OK)
# | "<id> BUILD_FAIL ...". Kết thúc bằng CHECK_DONE.
cd "$(dirname "$0")/../.."; export HF_HUB_OFFLINE=1
# Cùng hạn nạp trang với render (pipeline next-render); mặc định 10 s của check hay hết giờ trên máy 2 nhân.
export PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=${PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS:-300000}
# Trình duyệt: /usr/bin/chromium trên Oracle là snap -> chết dưới systemd NoNewPrivileges (vsd-autoloop.service) với
# "snap-confine ... cap_dac_override" (đo 18/12). Đã đặt HYPERFRAMES_BROWSER_PATH thì giữ; không thì ưu tiên Chromium của
# Playwright (không cần setuid, đo được dưới setpriv --no-new-privs), cuối cùng mới tới /usr/bin/chromium.
if [ -z "${HYPERFRAMES_BROWSER_PATH:-}" ]; then
  pw=$(ls -d "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null | sort -V | tail -1)
  if [ -n "$pw" ] && [ -x "$pw" ]; then export HYPERFRAMES_BROWSER_PATH="$pw"
  elif [ -x /usr/bin/chromium ]; then export HYPERFRAMES_BROWSER_PATH=/usr/bin/chromium; fi
fi
source ~/.nvm/nvm.sh >/dev/null 2>&1; nvm use 22 >/dev/null 2>&1
SUMMARY="$PWD/pipelines/vsd/layout_summary.py"
for id in "$@"; do
  .venv/bin/python studio.py build output/cl_staging/vsd/specs/$id.json --no-ledger > /tmp/chk_$id.log 2>&1 || { echo "$id BUILD_FAIL $(tail -2 /tmp/chk_$id.log)"; continue; }
  cd hyperframes_short/jobs/$id
  m=$(python3 -c "import json;print(\",\".join(\"%.2f\"%((a+b)/2) for a,b in json.load(open(\"plan.json\"))[\"windows\"]))")
  timeout 900 npx --yes hyperframes@0.8.75 check --json --at $m 2>/dev/null > /tmp/chk_$id.json
  python3 "$SUMMARY" "$id" /tmp/chk_$id.json
  cd - >/dev/null
done
echo CHECK_DONE
