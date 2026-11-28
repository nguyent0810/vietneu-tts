#!/bin/zsh
# Render Long TUẦN TỰ, không tự vá plan (PO 28/11: vòng render 6 lần + script vá cắt cảnh đã che lỗi cổng).
#   tools/long/render_long.sh L_fs_d25_p1988 [L_... ]
# Mỗi id: kiểm đĩa -> media_plan.py check (lỗi thì DỪNG id đó) -> render -> mặc định lỗi là DỪNG (không vá, không
# render lại); chỉ lỗi thoáng qua (TTS, Chromium/ffmpeg của chương, nối chương, mạng Pexels) được render lại đúng 1 lần
# -> tools/long/qa_gate.py (khung trống + tờ khung 15 s). Duyệt QA (--approve) và đăng do Lead làm tay.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
L=output/cl_staging/long; PY=.venv/bin/python
MIN_FREE_GB=${MIN_FREE_GB:-5}
TRANSIENT_RE='TTS từng câu lỗi|TTS hỏng|render lỗi:|chương [^ ]+ lỗi:|nối chương lỗi|Pexels Long'
DETERMINISTIC_RE='trùng hệt|media local phải|không thấy file'
rc_all=0
for id in "$@"; do
  echo "== $id $(date +%H:%M)"
  fr=$(df -g "$ROOT" | awk 'NR==2{print $4}')
  [ "$fr" -lt "$MIN_FREE_GB" ] && { echo "   CẦN ĐỔ RÁC: còn ${fr}GB (< ${MIN_FREE_GB}GB) -- dừng"; exit 4; }
  $PY tools/long/media_plan.py check "$id" | sed 's/^/   /'
  [ ${pipestatus[1]} -eq 0 ] || { echo "   $id phần hình chưa sẵn sàng -- bỏ qua"; rc_all=1; continue; }
  mkdir -p "$L/out"; log="$L/out/$id.render.log"; ok=0
  for t in 1 2; do
    $PY hf_batch_render.py $L --only "$id" --quality looks > "$log" 2>&1
    r=$(grep -E "^\[1/1\]" "$log" | cut -c1-200); echo "   $(date +%H:%M) render lần $t: $r"
    echo "$r" | grep -q "✓" && { ok=1; break; }
    grep -q "Low disk" "$log" && { echo "   HẾT ĐĨA -- dừng"; exit 3; }
    if ! echo "$r" | grep -qE "$TRANSIENT_RE" || echo "$r" | grep -qE "$DETERMINISTIC_RE"; then
      echo "   lỗi cổng/plan -- sửa plan rồi chạy lại (không render lại tự động)"; break
    fi
  done
  [ $ok = 1 ] || { echo "   $id CHƯA RENDER ĐƯỢC -- xem $log"; rc_all=1; continue; }
  $PY tools/long/qa_gate.py "$id" | sed 's/^/   /'
  if [ ${pipestatus[1]} -eq 0 ]; then
    echo "   $(date +%H:%M) $id XONG -- Lead mở tờ khung rồi: $PY tools/long/qa_gate.py $id --approve"
  else
    echo "   $(date +%H:%M) $id QA LỖI (khung trống/visual) -- sửa rồi render lại, KHÔNG duyệt"; rc_all=1
  fi
done
echo RENDER_LONG_DONE
exit $rc_all
