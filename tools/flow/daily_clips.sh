#!/bin/bash
# Chạy hàng đợi clip Flow của hôm nay (Veo 3.1 Lite, tối đa 5 clip / 50 credit mỗi ngày).
# Mặc định mỗi lượt tạo một project Flow mới (FLOW_NEW_PROJECT=1, URL ghi vào $FLOW_LIB/projects.log) nên không cần
# FLOW_PROJECT_URL; đặt FLOW_NEW_PROJECT=0 để dùng project cố định trong FLOW_PROJECT_URL. Tuỳ chọn: FLOW_LIB (mặc định ~/flowlib), FLOW_MCP_CMD, FLOW_DAILY_CREDITS...
# Hàng đợi: $FLOW_LIB/clips_queue_YYYY-MM-DD.md (xem docs/ops/flow.md).
FLOW_LIB="${FLOW_LIB:-$HOME/flowlib}"
export FLOW_LIB
export FLOW_NEW_PROJECT="${FLOW_NEW_PROJECT:-1}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
Q="$FLOW_LIB/clips_queue_$(date +%F).md"
[ -f "$Q" ] || { echo "no queue $Q"; exit 0; }
mkdir -p "$FLOW_LIB"
cd "$FLOW_LIB" && python3 "$HERE/flowloop.py" --video --queue "$Q" >> run.log 2>&1
