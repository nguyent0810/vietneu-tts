#!/bin/bash
# Chạy hàng đợi clip Flow của hôm nay (Veo 3.1 Lite, tối đa 5 clip / 50 credit mỗi ngày).
# Cần: FLOW_PROJECT_URL (bắt buộc). Tuỳ chọn: FLOW_LIB (mặc định ~/flowlib), FLOW_MCP_CMD, FLOW_DAILY_CREDITS...
# Hàng đợi: $FLOW_LIB/clips_queue_YYYY-MM-DD.md (xem docs/ops/flow.md).
FLOW_LIB="${FLOW_LIB:-$HOME/flowlib}"
export FLOW_LIB
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
Q="$FLOW_LIB/clips_queue_$(date +%F).md"
[ -f "$Q" ] || { echo "no queue $Q"; exit 0; }
mkdir -p "$FLOW_LIB"
cd "$FLOW_LIB" && python3 "$HERE/flowloop.py" --video --queue "$Q" >> run.log 2>&1
