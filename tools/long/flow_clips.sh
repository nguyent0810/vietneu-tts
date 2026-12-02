#!/bin/zsh
# Clip Flow (Omni 1.2) cho Long: mỗi id một clip (mặc định clip_01 = cold open), khung đầu là ảnh trong
# research/ai_media/<key>/, prompt trong grokbot/<key>/clips.md. Giãn cách 90–180 s, trần 20 clip/ngày,
# dừng ngay khi Flow báo bất thường (PO 26/11). Port từ grokbot/d25_flow_clips.sh (28/11).
#   IDS="L_fs_d25_p1988 L_fs_d25_btuetrung" tools/long/flow_clips.sh
# FLOW_WT: thư mục creator_v2 có `webauto flow` (mặc định creator_v2 của repo; giao diện Flow 12/2026 từ #609).
# ENGINE=auto (mặc định): Flow trước, Flow lỗi/hết credit thì Grok `image_to_video` (tools/long/grok_clip.py);
#   ENGINE=flow chỉ Flow; ENGINE=grok chỉ Grok (PO 02/12: hết credit Flow thì nhờ Grok). Grok bật ZDR -> dừng.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
G="${CLIPS_G:-$ROOT/output/cl_staging/grokbot}"; M="${CLIPS_M:-$ROOT/output/cl_staging/long/research/ai_media}"
WT="${FLOW_WT:-$ROOT/creator_v2}"; PY="${FLOW_PY:-$ROOT/creator_v2/.venv/bin/python}"; CLIP=${CLIP:-clip_01}
ENGINE=${ENGINE:-auto}; GPY="${GROK_PY:-$ROOT/.venv/bin/python}"; GCLIP="${GROK_CLIP:-$ROOT/tools/long/grok_clip.py}"
pause() { sleep ${CLIP_SLEEP:-$(( $1 + RANDOM % ($1 + 1) ))}; }  # CLIP_SLEEP=0 cho test
case $ENGINE in auto|flow|grok) ;; *) echo "ENGINE phải là auto|flow|grok"; exit 2;; esac
[ "$ENGINE" = grok ] || [ -d "$WT" ] || { echo "không thấy FLOW_WT=$WT"; exit 2; }
grok_one() {  # $1 key, $2 ảnh, $3 prompt -> research/ai_media/<key>/<CLIP>.mp4 (1920x1080, không tiếng)
  "$GPY" "$GCLIP" --image "$M/$1/$2.png" --prompt "$3" --out "$M/$1/$CLIP.mp4" \
    --duration 6 < /dev/null > "$G/$1/flow/$CLIP.grok.log" 2>&1
}
n=0
for id in ${=IDS}; do
  k=${id#L_}
  [ -f "$M/$k/$CLIP.mp4" ] && { echo "$k có sẵn $CLIP"; continue; }
  [ -f "$G/$k/clips.md" ] || { echo "$k thiếu clips.md -- bỏ"; continue; }
  spec=$("${PARSE_PY:-$PY}" - "$G/$k/clips.md" "$CLIP" <<'E'
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
for sec in re.split(r'\n(?=## clip_)', s):
    if re.match(r'##\s+' + re.escape(sys.argv[2]) + r'(?:\.mp4)?(?![\w])', sec):
        im = re.search(r'(ai_\w+)\.png', sec); p = re.search(r'Prompt[^:]*:\s*(.+)', sec)
        if im and p:
            print(im[1] + '\t' + p[1].strip().replace('\t', ' '))
            break
E
)
  [ -n "$spec" ] || { echo "$k: clips.md không có $CLIP đúng khuôn -- bỏ"; continue; }
  img=${spec%%$'\t'*}; prompt=${spec#*$'\t'}
  [ -f "$M/$k/$img.png" ] || { echo "$k: chưa có khung đầu $img.png -- bỏ (tạo ảnh trước)"; continue; }
  d="$G/$k/flow"; mkdir -p "$d/out/_cu"; echo "$CLIP | $prompt" > "$d/$CLIP.txt"
  if [ "$ENGINE" = grok ]; then
    grok_one "$k" "$img" "$prompt"; gr=$?
    [ $gr -eq 3 ] && { echo "$(date +%H:%M) Grok bật Zero Data Retention -- DỪNG (grok -> /privacy -> Opt in)"; exit 3; }
    if [ $gr -eq 0 ]; then echo "$(date +%H:%M) $k $CLIP OK grok ($img)"; n=$((n+1));
    else echo "$(date +%H:%M) $k $CLIP LỖI grok: $(tail -1 "$d/$CLIP.grok.log")"; fi
    [ $n -ge 20 ] && { echo "trần 20 clip/ngày"; exit 0; }
    pause 30; continue
  fi
  # clip cũ của lần trước: dời sang _cu (không xoá) để lần lỗi này không nhận nhầm file cũ
  for old in "$d/out/${CLIP}_"*.mp4(N); do mv "$old" "$d/out/_cu/$(date +%s)_${old:t}"; done
  (cd "$WT" && "$PY" -m webauto flow generate --mode video --model "Omni 1.2" --duration 6 --quality 1080p \
     --image "$M/$k/$img.png" --prompts-file "$d/$CLIP.txt" --out "$d/out" --purpose "$id" < /dev/null > "$d/$CLIP.log" 2>&1)
  ret=$?
  if grep -qiE "unusual activity|unusual|blocked" "$d/$CLIP.log"; then echo "$(date +%H:%M) $k Flow báo bất thường -- DỪNG"; exit 4; fi
  f=$(ls -t "$d/out/${CLIP}_"*.mp4 2>/dev/null | head -1)
  if [ $ret -eq 0 ] && [ -n "$f" ]; then cp "$f" "$M/$k/$CLIP.mp4"; echo "$(date +%H:%M) $k $CLIP OK ($img)"; n=$((n+1));
  else
    # Flow thật sự hỏng: hết credit / chạm giới hạn thì ENGINE=flow dừng, auto chuyển hẳn sang Grok sau clip này
    out_of=0; grep -qiE "not enough credits|out of credits|insufficient credits|reached your (daily |usage )?limit" "$d/$CLIP.log" && out_of=1
    [ $out_of -eq 1 ] && [ "$ENGINE" = flow ] && { echo "$(date +%H:%M) $k Flow hết credit / giới hạn -- DỪNG"; exit 4; }
    if [ "$ENGINE" = auto ]; then
      echo "$(date +%H:%M) $k $CLIP Flow lỗi ($(tail -1 "$d/$CLIP.log" | cut -c1-80)) -> thử Grok"
      grok_one "$k" "$img" "$prompt"; gr=$?
      [ $gr -eq 3 ] && { echo "$(date +%H:%M) Grok bật Zero Data Retention -- DỪNG (grok -> /privacy -> Opt in)"; exit 3; }
      if [ $gr -eq 0 ]; then echo "$(date +%H:%M) $k $CLIP OK grok ($img)"; n=$((n+1));
      else echo "$(date +%H:%M) $k $CLIP LỖI cả Flow lẫn Grok: $(tail -1 "$d/$CLIP.grok.log")"; fi
      [ $out_of -eq 1 ] && { echo "$(date +%H:%M) Flow hết credit -> các clip còn lại chạy Grok"; ENGINE=grok; }
    else echo "$(date +%H:%M) $k $CLIP LỖI: $(tail -1 "$d/$CLIP.log")"; fi
  fi
  [ $n -ge 20 ] && { echo "trần 20 clip/ngày"; exit 0; }
  pause 90
done
echo FLOW_DONE
