#!/bin/zsh
# Cổng review CHỈ ĐỌC cho ticket/PR của thợ. Gom ticket + diff + file đính kèm thành MỘT prompt bằng shell
# (Lead không đọc nội dung vào ngữ cảnh của mình), gửi agy Mac (máy C tạm bỏ khỏi hàng agent từ 12/11);
# cả hai hỏng thì exit 5 (Lead quyết: Codex / sub-agent); reviewer sửa worktree thì exit 6. Không đổi index của worktree.
# Dùng: review_gate.sh <ticket.md> <worktree> <report_out.md> [file đính kèm thêm...]
# Prompt giữ lại ở <report_out>.prompt.txt để tra lại. Xem docs/agents/agy-machine-c.md.
set -u
[ $# -ge 3 ] || { echo "Dùng: review_gate.sh <ticket.md> <worktree> <report_out.md> [file thêm...]" >&2; exit 2; }
ticket="$1"; wt="$2"; out="$3"; shift 3
[ -f "$ticket" ] || { echo "review_gate: không thấy ticket $ticket" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$here/../.." && pwd)"
py="$root/.venv/bin/python"; [ -x "$py" ] || py="$(command -v python3)"
model="${REVIEW_MODEL:-gemini-4-neon-high}"  # 01/12: agy đổi tên model (gemini-3.8-* không còn)
name="$(basename "$ticket" .md)"
mkdir -p "$(dirname "$out")"
prompt="$out.prompt.txt"
{
  echo "CHỈ ĐỌC: không sửa file, không chạy lệnh. Review nội dung dán dưới đây và trả lời bằng văn bản."
  echo "Bạn là reviewer. Review thay đổi cho ticket dưới đây. Tìm lỗi THẬT (sai yêu cầu ticket, hồi quy, tất định,"
  echo "off-by-one, test thiếu). Mỗi lỗi ghi file:dòng + cách sửa. Kết luận một dòng: APPROVE hoặc REQUEST_CHANGES."
  echo; echo "## TICKET"; cat "$ticket"
  echo; echo "## DIFF (đã theo dõi, so với HEAD)"; echo '```diff'; git -C "$wt" diff HEAD; echo '```'
  # File mới chưa theo dõi: bỏ log, ghi chú thợ (TICKET_/FIX_/REPORT_) và file nhị phân; mỗi file tối đa 60 KB.
  git -C "$wt" ls-files --others --exclude-standard | while IFS= read -r f; do
    case "$f" in *.log|*.mp3|*.mp4|*.wav|*.png|*.jpg|*.jpeg|*.webp|TICKET_*|FIX_*|REPORT_*) continue;; esac
    grep -Iq . "$wt/$f" 2>/dev/null || continue
    echo; echo "## FILE MỚI $f"; echo '```'; head -c 61440 "$wt/$f"; echo '```'
  done
  for f in "$@"; do echo; echo "## FILE $f"; echo '```'; cat "$f"; echo '```'; done
} > "$prompt"

ledger() { "$py" "$here/agent_ledger.py" "$@" >/dev/null 2>&1 || true; }
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# 12/11 PO: tạm bỏ máy C khỏi hàng agent. agy_c.sh vẫn giữ để bật lại khi PO cho.
# 29/11: agy (không --sandbox) đã TỰ SỬA skill trong worktree lúc review "chỉ đọc" -> luôn --sandbox
# và chụp trạng thái worktree trước/sau; đổi thì exit 6, Lead xem diff rồi tự quyết giữ/bỏ.
snap() {  # trạng thái + diff file theo dõi + NỘI DUNG file chưa theo dõi (reviewer sửa file mới cũng bị bắt)
  { git -C "$wt" status --porcelain; git -C "$wt" diff HEAD
    git -C "$wt" ls-files --others --exclude-standard -z | (cd "$wt" && xargs -0 shasum 2>/dev/null); } | shasum | cut -d' ' -f1
}
before="$(snap)"
host=local; started="$(now)"; ledger start "$name" agy_local --role reviewer
# Prompt lớn vượt giới hạn tham số dòng lệnh (28/11: 1,6 MB -> "argument list too long", exit 127).
# Khi > 200 KB thì đưa đường dẫn file cho agy đọc (vẫn chỉ đọc, sandbox).
if [ "$(wc -c < "$prompt")" -gt 204800 ]; then
  agy -p "Đọc toàn bộ file $prompt (chỉ đọc, không sửa file nào, không chạy lệnh khác) rồi làm đúng yêu cầu ghi ở đầu file đó." \
    --model "$model" --sandbox > "$out" 2> "$out.err" < /dev/null; rc=$?
else
  agy -p "$(cat "$prompt")" --model "$model" --sandbox > "$out" 2> "$out.err" < /dev/null; rc=$?
fi
# agy có lúc thoát 0 mà không trả chữ nào (12/11): coi như hỏng.
[ $rc -eq 0 ] && ! grep -q '[^[:space:]]' "$out" && { echo "review_gate: agy trả kết quả rỗng" >> "$out.err"; rc=4; }
ledger end "$name" agy_local --role reviewer --started-at "$started" --report "$out" --exit-code $rc
if [ "$(snap)" != "$before" ]; then
  echo "review_gate: CẢNH BÁO reviewer đã SỬA worktree $wt (chỉ được đọc). File đổi:" >&2
  git -C "$wt" status --short >&2
  exit 6
fi
[ $rc -eq 0 ] || { echo "review_gate: agy Mac hỏng (exit $rc) -> Lead quyết (Codex / sub-agent)" >&2; exit 5; }
echo "review_gate: xong trên máy $host -> $out"
grep -oE "APPROVE|REQUEST_CHANGES" "$out" | tail -1
