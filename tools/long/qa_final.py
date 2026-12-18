"""QA kỹ thuật bản Long đã render (học creator_v2 #692 qa_on_mac): một lượt ffmpeg đo
`blackdetect=d=2:pix_th=0.08` (đoạn đen >= 2 s), `silencedetect=n=-50dB:d=2` (lặng >= 2 s) và `ebur128` (độ to tích hợp).

    .venv/bin/python tools/long/qa_final.py L_fs_2027_kichhinh          # out/<id>.mp4 -> out/<id>.qa_final.json
    .venv/bin/python tools/long/qa_final.py duong/dan/video.mp4 [--night]

ĐẠT khi: không đoạn đen; không đoạn lặng dài hơn SILENCE_MAX_S (tập đêm Đêm nghe: SILENCE_MAX_S_NIGHT); độ to trong
LOUD_TARGET["long"] (hyperframes_bridge, -16 LUFS) ± LOUD_TOL. Mã thoát 1 khi có lỗi, 2 khi không đo được.
render_long.sh chạy lệnh này sau qa_gate (lỗi = cảnh báo + mã thoát lô khác 0, không xoá gì).
Tập đêm: plan `"kind": "night"` (xem tools/long/dark_clips.is_night) hoặc cờ --night.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DATA = ROOT / "output/cl_staging/long"

BLACK_D, BLACK_PIX_TH = 2, 0.08
SILENCE_DB, SILENCE_D = -50, 2
# Quãng lặng CHO PHÉP tối đa (gồm cả biên): lặng dài hơn mức này là lỗi — cùng một luật cho Long thường và tập đêm.
SILENCE_MAX_S = 2.0          # Long thường: lặng > 2,0 s là lỗi (silencedetect d=2 chỉ báo đoạn >= 2 s)
SILENCE_MAX_S_NIGHT = 4.0    # Đêm nghe BUD: lặng > 4,0 s là lỗi
LOUD_TOL = 1.5
EDGE_S = 1.0                 # lặng chạm mép đầu/cuối <= 1 s ngoài phần cho phép (fade) không tính

_NUM = r"([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)"   # ffmpeg in %g: có thể là 3.33333e-05
_BLACK_RE = re.compile(rf"black_start:\s*{_NUM}\s+black_end:\s*{_NUM}\s+black_duration:\s*{_NUM}")
_SIL_START_RE = re.compile(rf"silence_start:\s*{_NUM}")
_SIL_END_RE = re.compile(rf"silence_end:\s*{_NUM}\s*\|\s*silence_duration:\s*{_NUM}")
_LUFS_RE = re.compile(r"Integrated loudness:\s*\n\s*I:\s*(-?[0-9.]+|-inf)\s*LUFS")
_DUR_RE = re.compile(r"Duration:\s*(\d+):(\d+):([0-9.]+)")


def loud_target() -> float:
    try:
        from hyperframes_bridge import LOUD_TARGET  # noqa: PLC0415
        return float(LOUD_TARGET["long"])
    except Exception:  # noqa: BLE001
        return -16.0


def parse(stderr: str, duration: float | None = None) -> dict:
    """Tách {black, silence, lufs, duration} từ stderr ffmpeg (blackdetect + silencedetect + ebur128 summary)."""
    if duration is None and (m := _DUR_RE.search(stderr)):
        duration = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    black = [{"start": float(a), "end": float(b), "dur": float(d)} for a, b, d in _BLACK_RE.findall(stderr)]
    silence, open_start = [], None
    for line in stderr.splitlines():
        if (m := _SIL_START_RE.search(line)):
            open_start = max(0.0, float(m[1]))
        elif (m := _SIL_END_RE.search(line)):
            end, dur = float(m[1]), float(m[2])
            silence.append({"start": round(max(0.0, end - dur), 3), "end": end, "dur": dur})
            open_start = None
    if open_start is not None:   # lặng kéo tới hết file: ffmpeg không in silence_end
        # audio có thể dài hơn header Duration: không để dur âm; silencedetect chỉ in start khi đã lặng đủ SILENCE_D
        end = max(duration or 0.0, open_start + SILENCE_D)
        silence.append({"start": open_start, "end": round(end, 3), "dur": round(end - open_start, 3)})
    lufs = None
    if (m := _LUFS_RE.search(stderr)):
        lufs = None if m[1] == "-inf" else float(m[1])
    return {"black": black, "silence": silence, "lufs": lufs, "duration": duration}


def issues(rep: dict, night: bool = False, target: float | None = None) -> list[str]:
    target = loud_target() if target is None else target
    out = [f"ĐEN {b['start']:.1f}-{b['end']:.1f}s ({b['dur']:.1f}s)" for b in rep["black"]]
    allow = SILENCE_MAX_S_NIGHT if night else SILENCE_MAX_S
    total = rep.get("duration")
    for s in rep["silence"]:
        dur = s["dur"]
        if dur <= allow:
            continue
        at_edge = s["start"] <= 0.05 or (total and s["end"] >= total - 0.05)
        if at_edge and dur <= allow + EDGE_S:
            continue
        out.append(f"LẶNG {s['start']:.1f}-{s['end']:.1f}s ({dur:.1f}s > {allow:g}s)")
    if rep["lufs"] is None:
        out.append("ĐỘ_TO: không đo được (không có tiếng?)")
    elif abs(rep["lufs"] - target) > LOUD_TOL:
        out.append(f"ĐỘ_TO {rep['lufs']:.1f} LUFS lệch mục tiêu {target:g} ±{LOUD_TOL:g}")
    return out


def run_ffmpeg(mp4: Path) -> str:
    def call(eb: str) -> subprocess.CompletedProcess:
        return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-threads", "2", "-i", str(mp4),
                               "-vf", f"blackdetect=d={BLACK_D}:pix_th={BLACK_PIX_TH}",
                               "-af", f"silencedetect=n={SILENCE_DB}dB:d={SILENCE_D},{eb}", "-f", "null", "-"],
                              capture_output=True, text=True, check=False)
    proc = call("ebur128=framelog=quiet")
    if proc.returncode != 0 and "framelog" in proc.stderr:   # ffmpeg cũ không có framelog
        proc = call("ebur128")
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else f"ffmpeg exit {proc.returncode}")
    return proc.stderr


def summary(name: str, rep: dict, bad: list[str], night: bool) -> str:
    lufs = "?" if rep["lufs"] is None else f"{rep['lufs']:.1f}"
    head = (f"{name}: QA kỹ thuật {'ĐẠT' if not bad else 'LỖI'} | {rep.get('duration') or 0:.0f}s | đen {len(rep['black'])} | "
            f"lặng {len(rep['silence'])} | {lufs} LUFS" + (" | tập đêm" if night else ""))
    return "\n".join([head] + [f"  !! {x}" for x in bad])


def target_for_row(row: dict | None) -> float:
    """Mục tiêu LUFS của tập: plan khai `loudness` thì theo đó (HB.long_loudness), không thì như cũ (-16)."""
    if not row or row.get("loudness") is None:
        return loud_target()
    try:
        from hyperframes_bridge import long_loudness  # noqa: PLC0415
        return float(long_loudness(row.get("loudness"))[0])
    except Exception:  # noqa: BLE001
        return loud_target()


def _row_for(pid: str) -> dict | None:
    try:
        from tools.long import qa_gate as QG
        return QG.find_row(pid)
    except Exception:  # noqa: BLE001
        return None


def _night_for(pid: str) -> bool:
    try:
        from tools.long import dark_clips as DC
        from tools.long import qa_gate as QG
        row = QG.find_row(pid)
        return bool(row and DC.is_night(row))
    except Exception:  # noqa: BLE001
        return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="render id (out/<id>.mp4) hoặc đường dẫn mp4")
    ap.add_argument("--night", action="store_true", help="tập đêm: cho phép lặng tới SILENCE_MAX_S_NIGHT")
    a = ap.parse_args(argv)
    p = Path(a.target)
    if p.suffix.lower() in (".mp4", ".mov", ".mkv") or "/" in a.target or "\\" in a.target:   # đường dẫn, kể cả chưa có
        mp4, pid = p, None
    else:
        pid, mp4 = a.target, DATA / "out" / f"{a.target}.mp4"
    if not mp4.is_file():
        print(f"thiếu {mp4}")
        return 2
    night = a.night or (pid is not None and _night_for(pid))
    try:
        rep = parse(run_ffmpeg(mp4))
    except (OSError, RuntimeError) as e:
        print(f"{mp4.name}: QA kỹ thuật không chạy được ({e})")
        return 2
    bad = issues(rep, night, target_for_row(_row_for(pid) if pid is not None else None))
    print(summary(pid or mp4.name, rep, bad, night))
    if pid is not None:
        try:
            (DATA / "out" / f"{pid}.qa_final.json").write_text(json.dumps(
                {**rep, "night": night, "issues": bad, "status": "fail" if bad else "pass"}, ensure_ascii=False, indent=1),
                encoding="utf-8")
        except OSError:
            pass
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
