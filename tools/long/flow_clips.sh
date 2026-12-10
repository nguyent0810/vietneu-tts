#!/bin/zsh
# Clip cho Long: mỗi id một clip (mặc định clip_01 = cold open), khung đầu là ảnh trong research/ai_media/<key>/,
# prompt trong grokbot/<key>/clips.md (`## clip_0N`, tên `ai_xxx.png`, dòng `Prompt: ...`). Trần 20 clip/lần chạy.
#   IDS="L_fs_d25_p1988 L_bw_c2_patacara" tools/long/flow_clips.sh
# Thứ tự nguồn (PO 02/12/2026): Gemini web (lượt ngày, gói Pro ~5 clip/ngày/tài khoản) -> Flow (credit) -> Grok.
#   ENGINE=auto (mặc định) đi đủ chuỗi; ENGINE=gemini|flow|grok ép một nguồn.
#   Gemini hết lượt -> bỏ Gemini tới hết lần chạy. Flow hết credit -> bỏ Flow; Flow báo bất thường -> DỪNG (exit 4).
#   Grok bật Zero Data Retention -> DỪNG (exit 3). ENGINE=gemini hết lượt -> exit 5; ENGINE=flow hết credit -> exit 4.
# Mọi id: clip tạo xong có `<clip>.src.json` (engine, ref, sha256 mp4 + khung đầu) cạnh mp4 — `media_plan check` đối chiếu;
#   sổ hạn mức (tools/long/source_capacity.py, SOURCE_CAPACITY=<file>) được ghi. Hai việc này chỉ ghi file, không đổi
#   đầu ra/mã thoát.
# Id ĐÃ CÂN LẠI (shotlist có khối `rebalance`, hoặc CLIP_FALLBACK=1) — thiết kế 02/12 §4, có nguồn dự phòng nên KHÔNG dừng lô:
#   nguồn sổ báo không ok (kể cả dùng hết cap/ngày) thì bỏ từ đầu; Flow bất thường / Grok ZDR -> ghi `blocked`, bỏ nguồn đó
#   tới hết lần chạy, chạy tiếp; hết nguồn AI -> in `CLIP_FALLBACK <id> <clip>`, ghi grokbot/<key>/flow/<clip>.fallback;
#   bước sau `media_plan.py clips <id> --write` gắn Pexels video / pdvideo / pano / parallax. Id chưa cân lại: như cũ.
# Hồ sơ Gemini theo kênh (mỗi kênh một tài khoản): key fs_* -> GEMINI_PROFILE_FS (mặc định ~/creator_v2/gemini_profile),
#   bud_*/bw_* -> GEMINI_PROFILE_BUD (mặc định ~/.webauto_profiles/gemini_bud); kênh khác/chưa có hồ sơ thì bỏ qua Gemini.
#   Đăng nhập: cd creator_v2 && .venv/bin/python -m webauto gemini-video login --profile <hồ sơ>
# FLOW_WT: thư mục creator_v2 có `webauto` (mặc định creator_v2 của repo).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
G="${CLIPS_G:-$ROOT/output/cl_staging/grokbot}"; M="${CLIPS_M:-$ROOT/output/cl_staging/long/research/ai_media}"
WT="${FLOW_WT:-$ROOT/creator_v2}"; PY="${FLOW_PY:-$ROOT/creator_v2/.venv/bin/python}"; CLIP=${CLIP:-clip_01}
ENGINE=${ENGINE:-auto}; GPY="${GROK_PY:-$ROOT/.venv/bin/python}"; GCLIP="${GROK_CLIP:-$ROOT/tools/long/grok_clip.py}"
GEM_FS="${GEMINI_PROFILE_FS:-$HOME/creator_v2/gemini_profile}"; GEM_BUD="${GEMINI_PROFILE_BUD:-$HOME/.webauto_profiles/gemini_bud}"
CAP_PY="${CAP_PY:-${PARSE_PY:-$PY}}"; CAP="$ROOT/tools/long/source_capacity.py"
SL="${CLIPS_SL:-$ROOT/output/cl_staging/long/shotlist}"
pause() { sleep ${CLIP_SLEEP:-$(( $1 + RANDOM % ($1 + 1) ))}; }  # CLIP_SLEEP=0 cho test
case $ENGINE in auto|gemini|flow|grok) ;; *) echo "ENGINE phải là auto|gemini|flow|grok"; exit 2;; esac
[ "$ENGINE" = grok ] || [ -d "$WT" ] || { echo "không thấy FLOW_WT=$WT"; exit 2; }
use() { [ "$ENGINE" = auto ] || [ "$ENGINE" = "$1" ]; }
typeset -A GEM_SPENT; FLOW_OK=1; GROK_OK=1   # GEM_SPENT[<hồ sơ>]=1: tài khoản đó hết lượt hôm nay (mỗi kênh một tài khoản)
gem_profile() { case $1 in fs_*) echo "$GEM_FS";; bud_*|bw_*) echo "$GEM_BUD";; *) echo "";; esac; }
chan() { case $1 in fs_*) echo fs;; bud_*|bw_*) echo bud;; *) echo shared;; esac; }
# sổ hạn mức: chỉ ghi file, lỗi ghi sổ không bao giờ làm hỏng lần chạy
cap_mark() { "$CAP_PY" "$CAP" mark "$1" "$2" --n "${3:-0}" --reason "${4:-}" > /dev/null 2>&1 || true; }
cap_down() { "$CAP_PY" "$CAP" ok "$1" > /dev/null 2>&1; [ $? -eq 3 ]; }   # 3 = sổ báo đang cạn/chặn/hết cap ngày
is_rebal() {  # id đã cân lại -> có nguồn dự phòng, không dừng lô
  [ "${CLIP_FALLBACK:-0}" = 1 ] && return 0
  [ -f "$SL/$1.json" ] || return 1
  "$CAP_PY" -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1], encoding="utf-8")).get("rebalance") else 1)' "$SL/$1.json" 2>/dev/null
}
write_src() {  # do CHÍNH công cụ tạo clip ghi: engine + băm mp4 + băm khung đầu (media_plan check đối chiếu)
  "$CAP_PY" - "$M/$k/$CLIP.mp4" "$1" "$M/$k/$img.png" "$prompt" "$id" <<'E' > /dev/null 2>&1 || true
import datetime, hashlib, json, sys
from pathlib import Path
mp4, engine, ref, prompt, pid = sys.argv[1:6]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
Path(mp4).with_suffix(".src.json").write_text(json.dumps({
    "engine": engine, "tool": "flow_clips.sh", "ref": Path(ref).name, "ref_sha256": sha(ref), "sha256": sha(mp4),
    "prompt": prompt, "plan": pid, "created": datetime.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False),
    encoding="utf-8")
E
}

gemini_one() {  # 0 ok | 5 hết lượt | 6 không có hồ sơ kênh | khác: lỗi
  local prof; prof=$(gem_profile "$k"); [ -n "$prof" ] && [ -d "$prof" ] || return 6
  (cd "$WT" && "$PY" -m webauto gemini-video generate --profile "$prof" --image "$M/$k/$img.png" --prompt "$prompt" \
     --out "$M/$k/$CLIP.mp4" --headless < /dev/null > "$d/$CLIP.gemini.log" 2>&1)
}
flow_one() {  # 0 ok | 4 bất thường | 7 hết credit / hết lượt (webauto exit 75 = LIMIT_EXIT, dòng LIMIT_MISSING) | khác: lỗi
  for old in "$d/out/${CLIP}_"*.mp4(N); do mv "$old" "$d/out/_cu/$(date +%s)_${old:t}"; done  # không nhận nhầm file cũ
  echo "$CLIP | $prompt" > "$d/$CLIP.txt"
  (cd "$WT" && "$PY" -m webauto flow generate --mode video --model "Omni 1.2" --duration 6 --quality 1080p \
     --image "$M/$k/$img.png" --prompts-file "$d/$CLIP.txt" --out "$d/out" --purpose "$id" < /dev/null > "$d/$CLIP.log" 2>&1)
  local ret=$? f
  grep -qiE "unusual activity|unusual|blocked" "$d/$CLIP.log" && return 4
  f=$(ls -t "$d/out/${CLIP}_"*.mp4 2>/dev/null | head -1)
  if [ $ret -eq 0 ] && [ -n "$f" ]; then cp "$f" "$M/$k/$CLIP.mp4"; return 0; fi
  [ $ret -eq 75 ] && return 7   # creator_v2 #639: webauto flow thoát 75 khi chạm giới hạn dùng
  grep -qE "LIMIT_MISSING" "$d/$CLIP.log" && return 7
  grep -qiE "not enough credits|out of credits|insufficient credits|reached your (daily |usage )?limit" "$d/$CLIP.log" && return 7
  return 1
}
grok_one() {  # 0 ok | 3 Zero Data Retention | khác: lỗi
  "$GPY" "$GCLIP" --image "$M/$k/$img.png" --prompt "$prompt" --out "$M/$k/$CLIP.mp4" \
    --duration 6 < /dev/null > "$d/$CLIP.grok.log" 2>&1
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
  d="$G/$k/flow"; mkdir -p "$d/out/_cu"
  done_by=""; ch=$(chan "$k"); REB=0; is_rebal "$id" && REB=1
  prof=$(gem_profile "$k"); flow_called=0
  if [ $REB -eq 1 ]; then   # đã cân lại: nguồn sổ báo không ok (cạn/chặn/hết cap ngày) thì bỏ, không gọi
    use gemini && [ -n "$prof" ] && [ -z "${GEM_SPENT[$prof]}" ] && cap_down "gemini_clip:$ch" && {
      echo "$(date +%H:%M) sổ hạn mức: Gemini ($ch) không ok -> bỏ Gemini"; GEM_SPENT[$prof]=1; }
    [ $FLOW_OK -eq 1 ] && use flow && cap_down flow:shared && { echo "$(date +%H:%M) sổ hạn mức: Flow không ok -> bỏ Flow"; FLOW_OK=0; }
    [ $GROK_OK -eq 1 ] && use grok && cap_down grok_clip:shared && { echo "$(date +%H:%M) sổ hạn mức: Grok không ok -> bỏ Grok"; GROK_OK=0; }
  fi
  if use gemini && [ -n "$prof" ] && [ -z "${GEM_SPENT[$prof]}" ]; then
    gemini_one; r=$?
    case $r in
      0) done_by=gemini; cap_mark "gemini_clip:$ch" ok 1;;
      5) echo "$(date +%H:%M) Gemini (${prof:t}) hết lượt hôm nay -> các clip cùng tài khoản bỏ Gemini"; GEM_SPENT[$prof]=1
         cap_mark "gemini_clip:$ch" limited 0 "exit 5"
         [ "$ENGINE" = gemini ] && [ $REB -eq 0 ] && { echo "Gemini hết lượt -- DỪNG (ENGINE=gemini)"; exit 5; };;
      6) ;;
      *) echo "$(date +%H:%M) $k $CLIP Gemini lỗi: $(tail -1 "$d/$CLIP.gemini.log" | cut -c1-80)"
         cap_mark "gemini_clip:$ch" error 0 "exit $r";;
    esac
  fi
  if [ -z "$done_by" ] && use flow && [ $FLOW_OK -eq 1 ]; then
    flow_one; r=$?; flow_called=1
    case $r in
      0) done_by=flow; cap_mark flow:shared ok 1;;
      4) cap_mark flow:shared blocked 0 "unusual activity"
         if [ $REB -eq 1 ]; then echo "$(date +%H:%M) $k Flow báo bất thường -> bỏ Flow tới hết lần chạy (đã ghi sổ blocked)"; FLOW_OK=0
         else echo "$(date +%H:%M) $k Flow báo bất thường -- DỪNG"; exit 4; fi;;
      7) cap_mark flow:shared exhausted 0 "hết credit"
         [ "$ENGINE" = flow ] && [ $REB -eq 0 ] && { echo "$(date +%H:%M) $k Flow hết credit / giới hạn -- DỪNG"; exit 4; }
         echo "$(date +%H:%M) Flow hết credit -> các clip sau bỏ Flow"; FLOW_OK=0;;
      *) echo "$(date +%H:%M) $k $CLIP Flow lỗi: $(tail -1 "$d/$CLIP.log" | cut -c1-80)"
         cap_mark flow:shared error 0 "exit $r";;
    esac
  fi
  if [ -z "$done_by" ] && use grok && [ $GROK_OK -eq 1 ]; then
    grok_one; r=$?
    if [ $r -eq 3 ]; then
      cap_mark grok_clip:shared blocked 0 "Zero Data Retention"
      if [ $REB -eq 1 ]; then echo "$(date +%H:%M) Grok bật Zero Data Retention -> bỏ Grok tới hết lần chạy (grok -> /privacy -> Opt in)"; GROK_OK=0
      else echo "$(date +%H:%M) Grok bật Zero Data Retention -- DỪNG (grok -> /privacy -> Opt in)"; exit 3; fi
    elif [ $r -eq 0 ]; then done_by=grok; cap_mark grok_clip:shared ok 1
    else
      echo "$(date +%H:%M) $k $CLIP Grok lỗi: $(tail -1 "$d/$CLIP.grok.log" | cut -c1-80)"
      if grep -qiE "(^|[^0-9])402([^0-9]|$)|balance" "$d/$CLIP.grok.log" 2>/dev/null; then
        cap_mark grok_clip:shared exhausted 0 "402/balance"; [ $REB -eq 1 ] && GROK_OK=0
      else cap_mark grok_clip:shared error 0 "exit $r"; fi
    fi
  fi
  if [ -n "$done_by" ]; then write_src "$done_by"; echo "$(date +%H:%M) $k $CLIP OK $done_by ($img)"; n=$((n+1));
  else echo "$(date +%H:%M) $k $CLIP LỖI: không nguồn nào tạo được"
    [ $REB -eq 1 ] && { echo "CLIP_FALLBACK $id $CLIP"; : > "$d/$CLIP.fallback"; }
  fi
  [ $n -ge 20 ] && { echo "trần 20 clip/lần chạy"; exit 0; }
  pause $([ $flow_called -eq 1 ] && echo 90 || echo 30)   # đã gọi Flow (kể cả lỗi) thì giãn 90–180 s
done
echo FLOW_DONE
