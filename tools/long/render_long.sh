#!/bin/zsh
# Render Long TUẦN TỰ, không tự vá plan (PO 28/11: vòng render 6 lần + script vá cắt cảnh đã che lỗi cổng).
#   tools/long/render_long.sh L_fs_d25_p1988 [L_... ]
# Mỗi id: kiểm đĩa -> media_plan.py check (lỗi thì DỪNG id đó) -> render -> mặc định lỗi là DỪNG (không vá, không
# render lại); chỉ lỗi thoáng qua (TTS, Chromium/ffmpeg của chương, nối chương, mạng Pexels) được render lại đúng 1 lần
# -> tools/long/qa_gate.py (khung trống + tờ khung 15 s). Duyệt QA (--approve) và đăng do Lead làm tay.
if [ -n "${BASH_VERSION:-}" ]; then exec zsh "$0" "$@"; fi
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
L=output/cl_staging/long; PY=.venv/bin/python
MIN_FREE_GB=${MIN_FREE_GB:-5}
TRANSIENT_RE='TTS từng câu lỗi|TTS hỏng|render lỗi:|chương [^ ]+ lỗi:|nối chương lỗi|Pexels Long'
DETERMINISTIC_RE='HyperFramesError|câu [0-9]+:|trùng hệt|media local phải|không thấy file'
rc_all=0
for id in "$@"; do
  echo "== $id $(date +%H:%M)"
  fr=$(df -g "$ROOT" | awk 'NR==2{print $4}')
  [ "$fr" -lt "$MIN_FREE_GB" ] && { echo "   CẦN ĐỔ RÁC: còn ${fr}GB (< ${MIN_FREE_GB}GB) -- dừng"; exit 4; }
  out=$( $PY tools/long/media_plan.py check "$id" ); rc=$?; echo "$out" | sed 's/^/   /'
  [ $rc -eq 0 ] || { echo "   $id phần hình chưa sẵn sàng -- bỏ qua"; rc_all=1; continue; }
  [ -f "$L/plan_$id.json" ] || { echo "   thiếu plan_$id.json -- dừng id"; rc_all=1; continue; }
  mkdir -p "$L/out"; log="$L/out/$id.render.log"; ok=0
  for t in 1 2; do
    runlog="$L/out/$id.render.$t.log"
    $PY hf_batch_render.py $L --only "$id" --quality looks > "$runlog" 2>&1
    r=$(grep -E "^\[1/1\] .+ +$id([[:space:]]|$)" "$runlog" | cut -c1-200); echo "   $(date +%H:%M) render lần $t: $r"
    echo "$r" | grep -q "✓" && { ok=1; break; }
    bash tools/long/disk_error_gate.sh "$runlog"; [ $? -eq 3 ] && { echo "   HẾT ĐĨA -- dừng"; exit 3; }
    if ! echo "$r" | grep -qE "$TRANSIENT_RE" || echo "$r" | grep -qE "$DETERMINISTIC_RE"; then
      echo "   lỗi cổng/plan -- sửa plan rồi chạy lại (không render lại tự động)"; break
    fi
  done
  [ $ok = 1 ] || { echo "   $id CHƯA RENDER ĐƯỢC -- xem $log"; rc_all=1; continue; }
  out=$( $PY tools/long/qa_gate.py "$id" ); rc=$?; echo "$out" | sed 's/^/   /'
  if [ $rc -eq 0 ]; then
    echo "   $(date +%H:%M) $id XONG -- Lead mở tờ khung rồi: $PY tools/long/qa_gate.py $id --approve"
  else
    echo "   $(date +%H:%M) $id QA LỖI (khung trống/visual) -- sửa rồi render lại, KHÔNG duyệt"; rc_all=1
  fi
done
echo RENDER_LONG_DONE
exit $rc_all
