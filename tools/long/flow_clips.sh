#!/bin/zsh
# Clip Flow (Omni 1.2) cho Long: mỗi id một clip (mặc định clip_01 = cold open), khung đầu là ảnh trong
# research/ai_media/<key>/, prompt trong grokbot/<key>/clips.md. Giãn cách 90–180 s, trần 20 clip/ngày,
# dừng ngay khi Flow báo bất thường (PO 26/11). Port từ grokbot/d25_flow_clips.sh (28/11).
#   IDS="L_fs_d25_p1988 L_fs_d25_btuetrung" tools/long/flow_clips.sh
# FLOW_WT: thư mục creator_v2 có `webauto flow` (mặc định output/worktrees/wt_flow_ui3/creator_v2 — nhánh chưa merge).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
G="$ROOT/output/cl_staging/grokbot"; M="$ROOT/output/cl_staging/long/research/ai_media"
WT="${FLOW_WT:-$ROOT/output/worktrees/wt_flow_ui3/creator_v2}"; PY="$ROOT/creator_v2/.venv/bin/python"; CLIP=${CLIP:-clip_01}
[ -d "$WT" ] || { echo "không thấy FLOW_WT=$WT"; exit 2; }
n=0
for id in ${=IDS}; do
  k=${id#L_}
  [ -f "$M/$k/$CLIP.mp4" ] && { echo "$k có sẵn $CLIP"; continue; }
  [ -f "$G/$k/clips.md" ] || { echo "$k thiếu clips.md -- bỏ"; continue; }
  spec=$("$PY" - "$G/$k/clips.md" "$CLIP" <<'E'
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
  # clip cũ của lần trước: dời sang _cu (không xoá) để lần lỗi này không nhận nhầm file cũ
  for old in "$d/out/${CLIP}_"*.mp4(N); do mv "$old" "$d/out/_cu/$(date +%s)_${old:t}"; done
  (cd "$WT" && "$PY" -m webauto flow generate --mode video --model "Omni 1.2" --duration 6 --quality 1080p \
     --image "$M/$k/$img.png" --prompts-file "$d/$CLIP.txt" --out "$d/out" --purpose "$id" < /dev/null > "$d/$CLIP.log" 2>&1)
  ret=$?
  if grep -qiE "unusual activity|unusual|blocked|limit" "$d/$CLIP.log"; then echo "$(date +%H:%M) $k Flow báo bất thường -- DỪNG"; exit 4; fi
  f=$(ls -t "$d/out/${CLIP}_"*.mp4 2>/dev/null | head -1)
  if [ $ret -eq 0 ] && [ -n "$f" ]; then cp "$f" "$M/$k/$CLIP.mp4"; echo "$(date +%H:%M) $k $CLIP OK ($img)"; n=$((n+1));
  else echo "$(date +%H:%M) $k $CLIP LỖI: $(tail -1 "$d/$CLIP.log")"; fi
  [ $n -ge 20 ] && { echo "trần 20 clip/ngày"; exit 0; }
  sleep $((90 + RANDOM % 91))
done
echo FLOW_DONE
