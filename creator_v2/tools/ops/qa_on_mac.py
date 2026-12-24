"""Chạy soát kỹ thuật final.mp4 trên máy phụ (ffmpeg -threads 2), mang báo cáo về máy chính.

    python tools/ops/qa_on_mac.py <topic>

Dùng bản trong kho lưu (<MAC_ARCHIVE_ROOT>/long/<topic>/final.mp4) nếu cùng cỡ với final.mp4 ở máy này, không thì gửi file lên ~/qa/<topic>/.
Một lượt giải mã: blackdetect (d=2, pix_th=0.08), ebur128 (I, LRA, true peak), silencedetect (-50 dB, 2 s).
Lưới 4x4 khung hình lấy bằng 16 lần tua. Kết quả: output/long/<topic>/qa_mac/{report.json,grid.jpg}.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _macssh import ARCHIVE_ROOT, CREATOR_ROOT, scp_from, scp_to, say, ssh  # noqa: E402

REMOTE = r"""set -e
f="$1"; w="$2"; mkdir -p "$w"; cd "$w"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
echo "$dur" > dur.txt
nice -n 10 ffmpeg -nostdin -hide_banner -nostats -threads 2 -i "$f" \
  -vf "blackdetect=d=2:pix_th=0.08" \
  -af "ebur128=peak=true,silencedetect=n=-50dB:d=2" -f null - 2> pass.log
rm -f g_*.jpg
for i in $(seq 0 15); do
  t=$(python3 -c "print(round($dur*($i+0.5)/16,2))")
  nice -n 10 ffmpeg -nostdin -hide_banner -loglevel error -threads 2 -ss "$t" -i "$f" -frames:v 1 -vf scale=480:-2 -y $(printf 'g_%02d.jpg' $i)
done
ffmpeg -nostdin -hide_banner -loglevel error -framerate 1 -i g_%02d.jpg -vf tile=4x4 -frames:v 1 -y grid.jpg
echo done
"""


def parse(log: str, dur: float) -> dict:
    blacks = [{"start": float(s), "end": float(e)} for s, e in
              re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    sil = [{"start": float(s), "end": float(e)} for s, e in
           re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", log)]
    summ = log[log.rfind("Summary:"):] if "Summary:" in log else ""
    def g(p):
        m = re.search(p, summ); return float(m.group(1)) if m else None
    return {"duration_s": dur, "blackdetect": blacks, "silencedetect": sil,
            "loudness": {"integrated_lufs": g(r"I:\s+(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s+([\d.]+) LU"),
                         "true_peak_dbfs": g(r"Peak:\s+(-?[\d.]+) dBFS")}}


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("topic")
    ap.add_argument("--collect", action="store_true", help="chỉ lấy kết quả của lượt đã chạy xong trên máy phụ")
    a = ap.parse_args()
    src = CREATOR_ROOT / "output" / "long" / a.topic
    arch = f"{ARCHIVE_ROOT}/long/{a.topic}/final.mp4"
    t0 = time.time()
    local = src / "final.mp4"
    asz = ssh(f"stat -c %s '{arch}' 2>/dev/null", check=False).stdout.strip()
    # Bản dựng lại nằm ở máy này còn kho lưu vẫn giữ bản cũ (24/12/2026: QA đo nhầm bản cũ rồi báo đạt): khác cỡ thì gửi bản mới.
    if asz and (not local.is_file() or int(asz) == local.stat().st_size):
        remote_f, how = arch, "bản trong kho lưu"
    else:
        if not (src / "final.mp4").is_file():
            say("Không thấy final.mp4"); return 2
        ssh(f"mkdir -p ~/qa/{a.topic}")
        scp_to(["final.mp4"], f"qa/{a.topic}", cwd=src)
        remote_f, how = f"$HOME/qa/{a.topic}/final.mp4", "đã gửi lên ~/qa"
    work = f"qa/{a.topic}/work"  # tương đối so với HOME (scp không nở $HOME)
    if not a.collect:
        say(f"QA trên máy phụ ({how})...")
        r = ssh(f"bash -s -- \"{remote_f}\" \"$HOME/{work}\"", stdin=REMOTE, check=False, timeout=7200)  # QA video dài trên máy cũ: hàng chục phút
        if r.returncode:
            say("LỖI: " + r.stderr[-400:]); return 3
    out = CREATOR_ROOT / "output" / "long" / a.topic / "qa_mac"
    out.mkdir(parents=True, exist_ok=True)
    scp_from(f"{work}/pass.log", out); scp_from(f"{work}/grid.jpg", out)
    dur = float(ssh(f"cat ~/{work}/dur.txt").stdout.strip())
    rep = parse((out / "pass.log").read_text(encoding="utf-8", errors="replace"), dur)
    rep["elapsed_s"] = round(time.time() - t0)
    (out / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    say(f"blackdetect: {rep['blackdetect']}")
    say(f"loudness: {rep['loudness']}; silence: {len(rep['silencedetect'])} đoạn; {rep['elapsed_s']}s")
    say(f"-> {out.name}/report.json, grid.jpg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
