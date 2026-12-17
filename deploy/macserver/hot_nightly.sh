#!/usr/bin/env bash
# Lượt đêm phân tích video hot của đối thủ trên máy nhà (macserver, Ubuntu). Xem docs/ops/hot_analyze.md mục 9.
#
#   cron (máy để giờ UTC, 03:00 giờ VN):  0 20 * * * /bin/bash "$HOME/vietneu-tts/deploy/macserver/hot_nightly.sh"
#
# 1. git pull --ff-only (hỏng thì chạy với bản đang có);
# 2. chọn file intel MỚI NHẤT docs/intel/daily/YYYY/MM/YYYY-MM-DD.json (03:00 thường chưa có file hôm nay);
# 3. (ngày đó chưa có summary.json ok/partial/blocked_by_bot) python -m tools.hot_analyze run --date <ngày đó> --intel-json <file> --out ~/hot_out;
# 4. rsync CHỈ ~/hot_out/<ngày>/ (*.json, *.md) sang hộp thư máy research (phía kia khoá bằng `rrsync -wo <hộp thư>`,
#    nên đích là đường dẫn TƯƠNG ĐỐI trong hộp thư). Máy đích lấy từ HOT_INBOX_HOST trong ~/.config/hot/env.
#
# Mã thoát: mã của hot_analyze (0 ok/partial/no_input/skipped_cooldown, 1 lỗi công cụ, 3 bị chặn bot -> để lại file
# đánh dấu ~/hot_out/logs/<ngày>.blocked_by_bot); 0 mà đẩy hỏng -> 4; thiếu intel JSON/venv -> 5; thiếu cấu hình -> 6.
# Không `set -e`: bước hỏng được ghi log rồi đi tiếp/thoát có mã, không chết giữa chừng.
set -u

main() {
  local repo="${HOT_REPO:-$HOME/vietneu-tts}"
  local out="${HOT_OUT:-$HOME/hot_out}"
  local venv="${HOT_VENV:-$HOME/hot/venv}"
  local env_file="${HOT_ENV_FILE:-$HOME/.config/hot/env}"
  local key="${HOT_SSH_KEY:-$HOME/.ssh/hot_to_oracle}"
  local logs="$out/logs"
  mkdir -p "$logs" || exit 6

  # Một bản chạy duy nhất: flock nếu có (Ubuntu), không thì khoá bằng mkdir.
  local lock="$out/.hot_nightly.lock"
  if command -v flock >/dev/null 2>&1; then
    exec 9>"$lock"
    if ! flock -n 9; then
      echo "$(date -u +%FT%TZ) hot_nightly: đang có bản khác chạy, thoát" >>"$logs/lock.log"
      exit 0
    fi
  else
    if ! mkdir "$lock.d" 2>/dev/null; then
      echo "$(date -u +%FT%TZ) hot_nightly: đang có bản khác chạy, thoát" >>"$logs/lock.log"
      exit 0
    fi
    trap 'rmdir "$lock.d" 2>/dev/null' EXIT
  fi

  # Biến cấu hình: đọc KEY=VALUE, KHÔNG source (file không được chạy lệnh). Chỉ nhận HOT_INBOX_HOST.
  if [ -z "${HOT_INBOX_HOST:-}" ] && [ -f "$env_file" ]; then
    local k v
    while IFS='=' read -r k v || [ -n "$k" ]; do
      k="${k#"${k%%[![:space:]]*}"}"
      case "$k" in
        HOT_INBOX_HOST)
          v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
          HOT_INBOX_HOST="$v" ;;
      esac
    done <"$env_file"
  fi
  local host="${HOT_INBOX_HOST:-}"

  local pull_log
  pull_log="$(cd "$repo" 2>&1 && git pull --ff-only 2>&1)"
  local pull_rc=$?

  local intel="" f name
  for f in "$repo"/docs/intel/daily/[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].json; do
    [ -f "$f" ] || continue
    name="$(basename "$f")"
    if [ -z "$intel" ] || [[ "$name" > "$(basename "$intel")" ]]; then
      intel="$f"
    fi
  done
  local day
  if [ -n "$intel" ]; then
    day="$(basename "$intel" .json)"
  else
    day="$(TZ=Asia/Ho_Chi_Minh date +%F)"
  fi
  local log="$logs/$day.log"
  exec >>"$log" 2>&1
  echo "=== $(date -u +%FT%TZ) hot_nightly ngày $day"
  echo "git pull (rc=$pull_rc): $pull_log"
  if [ -z "$intel" ]; then
    echo "không có docs/intel/daily/*/*/<ngày>.json nào; dừng"
    exit 5
  fi
  if [ ! -x "$venv/bin/python" ]; then
    echo "thiếu venv $venv/bin/python; dừng"
    exit 5
  fi
  echo "intel: ${intel#"$repo"/}"

  local rc=0 done_status=""
  # Ngày này đã có kết quả xong (git pull hỏng, PR intel bị giữ, hay chạy lại sau lỗi rsync): KHÔNG chạy lại, vì lượt
  # sau chọn 0 video (đã phân tích) và sẽ ghi đè summary.json tốt thành no_input. Chỉ đẩy lại.
  if [ -f "$out/$day/summary.json" ]; then
    done_status="$(grep -Eo '"status": *"(ok|partial|blocked_by_bot)"' "$out/$day/summary.json" | head -n 1 \
      | sed -E 's/.*"([a-z_]+)"$/\1/')"
  fi
  if [ -n "$done_status" ]; then
    echo "ngày $day đã có summary.json ($done_status); bỏ qua phân tích, chỉ đẩy lại"
    [ "$done_status" = "blocked_by_bot" ] && rc=3
  else
    (cd "$repo" && PATH="$venv/bin:$PATH" HOT_ANALYZE_WHISPER_DIR="${HOT_ANALYZE_WHISPER_DIR:-$HOME/.cache/hot_analyze/whisper}" \
      "$venv/bin/python" -m tools.hot_analyze run --date "$day" --intel-json "$intel" --out "$out") || rc=$?
  fi
  echo "hot_analyze rc=$rc"
  if [ "$rc" -eq 3 ]; then
    echo "BỊ CHẶN BOT ngày $day — báo Lead; hai đêm sau công cụ tự nghỉ" | tee "$logs/$day.blocked_by_bot"
  fi

  local push_rc=0
  if [ ! -d "$out/$day" ]; then
    echo "không có $out/$day để đẩy"
    push_rc=1
  elif [ -z "$host" ]; then
    echo "thiếu HOT_INBOX_HOST (đặt trong $env_file); không đẩy"
    [ "$rc" -eq 0 ] && exit 6
    exit "$rc"
  else
    rsync -a --include='*/' --include='*.json' --include='*.md' --exclude='*' \
      -e "ssh -i $key -o BatchMode=yes" "$out/$day/" "intel@${host}:$day/" || push_rc=$?
    echo "rsync rc=$push_rc"
  fi
  echo "=== xong $(date -u +%FT%TZ)"
  if [ "$rc" -ne 0 ]; then
    exit "$rc"
  fi
  [ "$push_rc" -eq 0 ] || exit 4
  exit 0
}

main "$@"
